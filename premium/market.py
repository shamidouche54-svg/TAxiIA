"""Live data connectors. Unknown is never represented as zero demand."""
import asyncio, json, os, time, math, hashlib, hmac
from datetime import datetime, timezone
from urllib.parse import quote
from zoneinfo import ZoneInfo
import httpx
from fastapi import HTTPException

CACHE, LOCKS, REPORTS = {}, {}, {}
def active(name): return bool(os.getenv(name))
def config_list(name):
    try:
        x=json.loads(os.getenv(name,'[]'))
        return [v for v in x if isinstance(v,dict)] if isinstance(x,list) else []
    except (ValueError,TypeError): return []
def km(lat,lon,x):
    try:
        a,b=math.radians(lat),math.radians(float(x['lat']))
        h=math.sin((b-a)/2)**2+math.cos(a)*math.cos(b)*math.sin(math.radians(float(x['lon'])-lon)/2)**2
        return 12742*math.asin(math.sqrt(min(1,h)))
    except (TypeError,KeyError,ValueError): return 999
async def cache(name,ttl,point,fn,enabled=True):
    if not enabled: return {'status':'needs_configuration','data':None,'source':name,'at':None}
    key=(name,round(point[0],2),round(point[1],2))
    entry=CACHE.get(key)
    if entry and time.monotonic()-entry[0]<ttl:
        return {'status':'live','data':entry[1],'source':name,'at':entry[2]}
    lock=LOCKS.setdefault(key,asyncio.Lock())
    async with lock:
        entry=CACHE.get(key)
        if entry and time.monotonic()-entry[0]<ttl:
            return {'status':'live','data':entry[1],'source':name,'at':entry[2]}
        try:
            result=await fn()
            stamp=datetime.now(timezone.utc).isoformat()
            CACHE[key]=(time.monotonic(),result,stamp)
            return {'status':'live','data':result,'source':name,'at':stamp}
        except (httpx.HTTPError,ValueError,TypeError,KeyError,IndexError,TimeoutError):
            if entry and time.monotonic()-entry[0]<3600:
                return {'status':'stale','data':entry[1],'source':name,'at':entry[2]}
            return {'status':'unavailable','data':None,'source':name,'at':None}

async def traffic(lat,lon):
    async def fetch():
        async with httpx.AsyncClient(timeout=10) as c:
            r=await c.get('https://api.tomtom.com/traffic/services/4/flowSegmentData/absolute/10/json',
               params={'key':os.environ['TOMTOM_API_KEY'],'point':f'{lat},{lon}'})
            r.raise_for_status()
            d=r.json()['flowSegmentData']
        current,free=d.get('currentSpeed'),d.get('freeFlowSpeed')
        return {'current_speed_kmh':current,'free_flow_speed_kmh':free,
                'speed_ratio':round(current/free,2) if current is not None and free else None,
                'road_closure':d.get('roadClosure'),
                'scope':'nearest_road_segment_not_full_route'}
    return await cache('TomTom Traffic',180,(lat,lon),fetch,active('TOMTOM_API_KEY'))

async def sncf(lat,lon):
    stops=sorted((x for x in config_list('SNCF_STOP_AREAS')
        if x.get('id') and km(lat,lon,x)<25),key=lambda x:km(lat,lon,x))[:3]
    async def fetch():
        async with httpx.AsyncClient(timeout=12) as c:
            async def one(s):
                url='https://api.sncf.com/v1/coverage/sncf/stop_areas/'+quote(str(s['id']),safe='')+'/arrivals'
                r=await c.get(url,auth=httpx.BasicAuth(os.environ['SNCF_API_KEY'], ''),params={'count':25})
                r.raise_for_status()
                result=[]
                for x in r.json().get('arrivals',[]):
                    stop=x.get('stop_date_time') or {}
                    if stop.get('arrival_date_time'):
                        result.append({'arrival':stop['arrival_date_time'],
                            'freshness':stop.get('data_freshness','unknown'),
                            'line':(x.get('display_informations') or {}).get('label')})
                return {'station':s.get('name',s['id']),'distance_km':round(km(lat,lon,s),1),
                        'arrivals':result[:25]}
            return await asyncio.gather(*(one(s) for s in stops))
    return await cache('SNCF Navitia',120,(lat,lon),fetch,
        active('SNCF_API_KEY') and bool(stops))

async def rer(lat,lon):
    stops=sorted((x for x in config_list('PRIM_STOP_REFS')
        if x.get('ref') and km(lat,lon,x)<20),key=lambda x:km(lat,lon,x))[:3]
    async def fetch():
        async with httpx.AsyncClient(timeout=12) as c:
            async def one(s):
                url='https://prim.iledefrance-mobilites.fr/marketplace/stop-monitoring/'+quote(str(s['ref']),safe='')
                r=await c.get(url,headers={'apikey':os.environ['PRIM_API_KEY']})
                r.raise_for_status()
                delivery=(r.json().get('Siri') or {}).get('ServiceDelivery') or {}
                entries=[]
                for d in delivery.get('StopMonitoringDelivery') or []:
                    for v in d.get('MonitoredStopVisit') or []:
                        vehicle=v.get('MonitoredVehicleJourney') or {}
                        call=vehicle.get('MonitoredCall') or {}
                        entries.append({'line':vehicle.get('PublishedLineName'),
                            'expected_arrival':call.get('ExpectedArrivalTime'),
                            'expected_departure':call.get('ExpectedDepartureTime')})
                return {'stop':s.get('name',s['ref']),'passages':entries[:25],
                    'note':'Passages prevus, pas nombre de voyageurs sortants'}
            return await asyncio.gather(*(one(s) for s in stops))
    return await cache('IDFM PRIM',120,(lat,lon),fetch,active('PRIM_API_KEY') and bool(stops))

async def airports(lat,lon):
    async def fetch():
        async with httpx.AsyncClient(timeout=14) as c:
            async def one(code):
                r=await c.get('https://api.aviationstack.com/v1/flights',
                    params={'access_key':os.environ['AVIATIONSTACK_API_KEY'],
                            'arr_iata':code,'limit':35})
                r.raise_for_status()
                data=r.json()
                if 'error' in data: raise ValueError('Flight access tier not supported')
                result=[]
                for flight in data.get('data') or []:
                    arr=flight.get('arrival') or {}
                    result.append({'flight':(flight.get('flight') or {}).get('iata'),
                        'scheduled':arr.get('scheduled'),'estimated':arr.get('estimated'),
                        'actual':arr.get('actual'),'terminal':arr.get('terminal'),
                        'status':flight.get('flight_status')})
                return {'airport':code,'flights':result}
            return await asyncio.gather(one('CDG'),one('ORY'))
    return await cache('Aviationstack',300,(48.85,2.4),fetch,active('AVIATIONSTACK_API_KEY'))

def observed(station_id):
    values=REPORTS.get(station_id,{})
    cutoff=time.time()-1800
    for key,(stamp,_) in list(values.items()):
        if stamp<cutoff: del values[key]
    observations=sorted(count for _,count in values.values())
    return {'status':'unverified_reports' if observations else 'unknown',
        'reports':len(observations),
        'observed_taxis_median':observations[len(observations)//2] if observations else None,
        'max_age_minutes':30,'source':'voluntary_driver_reports',
        'note':'Non-exhaustive observations; temporary memory only, reset on restart'}

def add_observation(station_id,count,reporter_id,provided_key,station_ids):
    key=os.getenv('TAXI_REPORT_KEY')
    if not key: raise HTTPException(503,'Signalements non configures')
    if not hmac.compare_digest(str(provided_key),key): raise HTTPException(403,'Acces refuse')
    if station_id not in station_ids: raise HTTPException(404,'Station inconnue')
    if not 0<=count<=80 or not 8<=len(reporter_id)<=80:
        raise HTTPException(422,'Signalement invalide')
    user=hashlib.sha256((key+reporter_id).encode()).hexdigest()
    d=REPORTS.setdefault(station_id,{})
    previous=d.get(user)
    if previous and time.time()-previous[0]<120:
        raise HTTPException(429,'Limite de deux minutes')
    d[user]=(time.time(),count)
    return observed(station_id)

def demand_index(t,train,rer_data,flights,weather,report):
    # Provisional heuristic, never labelled as a trained machine-learning system.
    hr=datetime.now(ZoneInfo('Europe/Paris')).hour
    value=42+(10 if 7<=hr<10 or 17<=hr<21 else 0)
    reasons=[]; count=0
    flow=t['data'] if t['status']=='live' else None
    if flow and flow.get('speed_ratio') is not None:
        count+=1
        if flow['speed_ratio']<0.6:
            value-=6;reasons.append('Congestion du troncon voisin')
    if weather and weather.get('rain_signal')=='rain_now':
        count+=1;value+=7;reasons.append('Pluie actuelle')
    arrivals=train['data'] if train['status']=='live' else None
    if arrivals:
        count+=1
        value+=min(8,sum(len(s['arrivals']) for s in arrivals)//5)
        reasons.append('Arrivees de trains, sans comptage des voyageurs')
    if rer_data['status']=='live':
        count+=1;reasons.append('Prochains passages transport disponibles')
    flight_data=flights['data'] if flights['status']=='live' else None
    if flight_data:
        count+=1
        value+=min(6,sum(len(a['flights']) for a in flight_data)//10)
        reasons.append('Vols repertories, sans nombre de passagers')
    if report['status']=='unverified_reports':
        count+=1
        if (report['observed_taxis_median'] or 0)>10:value-=8
        reasons.append('Observation volontaire de taxis, non verifiee')
    return {'index':max(0,min(100,value)),
        'method':'transparent_heuristic_untrained','trained_on_actual_courses':False,
        'confidence':'limited' if count<3 else 'moderate',
        'live_signals_used':count,'reasons':reasons,
        'label':'Indice exploratoire de contexte, pas une probabilite de course'}

async def overview(lat,lon,weather=None,station_id=None):
    tr,rail,rerv,air=await asyncio.gather(traffic(lat,lon),sncf(lat,lon),rer(lat,lon),airports(lat,lon))
    reports=observed(station_id) if station_id else observed('')
    return {'as_of':datetime.now(timezone.utc).isoformat(),
        'traffic':tr,'sncf':rail,'rer':rerv,'airports':air,'taxi_count':reports,
        'forecast':demand_index(tr,rail,rerv,air,weather,reports),
        'configured':{v:active(v) for v in ('TOMTOM_API_KEY','SNCF_API_KEY',
            'PRIM_API_KEY','AVIATIONSTACK_API_KEY','TAXI_REPORT_KEY')},
        'disclaimer':'Missing key/coverage is unknown, not zero; passenger numbers are not known.'}
