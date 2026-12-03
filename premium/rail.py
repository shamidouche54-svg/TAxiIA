"""Rail arrival radar. An arriving train is NOT proof that passengers will request a taxi."""
import asyncio
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from urllib.parse import quote
import httpx
from market import cache, config_list, km, active

PARIS=ZoneInfo("Europe/Paris")

def parse_navitia_time(value):
    """Navitia uses YYYYMMDDTHHMMSS local time; PRIM often uses ISO UTC."""
    if not value: return None
    try:
        if len(value)==15 and value[8]=='T':
            return datetime.strptime(value,"%Y%m%dT%H%M%S").replace(tzinfo=PARIS)
        dt=datetime.fromisoformat(value.replace("Z","+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=PARIS)
    except (ValueError,TypeError):
        return None

def upcoming(raw, moment=None, minutes=45):
    now=moment or datetime.now(PARIS)
    result=[]
    for e in raw:
        dt=parse_navitia_time(e.get("arrival"))
        if dt is None:continue
        delta=(dt-now).total_seconds()/60
        if -5<=delta<=minutes:
            result.append({**e, "minutes_until":round(delta),
                           "arrival_local":dt.astimezone(PARIS).strftime("%H:%M")})
    return sorted(result,key=lambda x:x["minutes_until"])

async def discover_sncf(lat,lon):
    """Find real stop-area IDs from coordinates, not handwritten/invented IDs."""
    async def fetch():
        url=f"https://api.sncf.com/v1/coverage/sncf/coords/{lon:.5f};{lat:.5f}/places_nearby"
        async with httpx.AsyncClient(timeout=15) as client:
            response=await client.get(url,auth=httpx.BasicAuth(_key(), ""),
                params={"type[]":"stop_area","distance":6000,"count":20})
            response.raise_for_status()
            raw=response.json().get("places_nearby",[])
        output=[]
        for item in raw:
            station=item.get("stop_area") or {}
            coord=station.get("coord") or {}
            try:
                la,lo=float(coord["lat"]),float(coord["lon"])
            except (KeyError,ValueError,TypeError):
                continue
            if km(lat,lon,{"lat":la,"lon":lo})>7:
                continue
            sid=station.get("id")
            if not sid or not station.get("name"):continue
            output.append({"id":sid,"name":station["name"],
                "lat":la,"lon":lo})
        dedup={x["id"]:x for x in output}
        return sorted(dedup.values(),key=lambda x:km(lat,lon,x))[:4]
    return await cache("SNCF discovered stations",1800,(lat,lon),fetch,active("SNCF_API_KEY"))

def _key():
    import os
    return os.environ["SNCF_API_KEY"]

async def sncf_arrivals(lat,lon):
    if not active("SNCF_API_KEY"):
        return {"source":"SNCF Navitia","status":"needs_configuration",
                "stations":[],"note":"Ajouter SNCF_API_KEY sur Render"}
    selected=[s for s in config_list("SNCF_STOP_AREAS")
              if s.get("id") and km(lat,lon,s)<15]
    selected=sorted(selected,key=lambda s:km(lat,lon,s))[:4]
    discovery=None
    if not selected:
        discovery=await discover_sncf(lat,lon)
        selected=discovery.get("data") or []
    if not selected:
        # Diagnose credentials separately from geographic results without exposing tokens.
        problem = "no_stations"
        detail = "Aucune gare SNCF compatible détectée dans le secteur"
        if discovery and discovery["status"] == "unavailable":
            problem = "unavailable"
            detail = "Recherche SNCF indisponible (réseau ou serveur distant)"
            try:
                async with httpx.AsyncClient(timeout=10) as client:
                    r = await client.get("https://api.sncf.com/v1/coverage/sncf",
                        auth=httpx.BasicAuth(_key(), ""))
                    if r.status_code == 401 or r.status_code == 403:
                        problem = "auth_error"
                        detail = "Clé SNCF refusée, vérifier le token et ses droits"
                    elif r.status_code == 429:
                        problem = "rate_limited"
                        detail = "Quota SNCF dépassé, réessayer ultérieurement"
                    elif r.is_success:
                        detail = "Clé SNCF acceptée, mais recherche géographique indisponible"
            except httpx.HTTPError:
                pass
        return {"source":"SNCF Navitia", "status":problem,
            "stations":[], "note":detail}
    async def fetch():
        async with httpx.AsyncClient(timeout=13) as client:
            async def station_result(st):
                url=("https://api.sncf.com/v1/coverage/sncf/stop_areas/"
                     +quote(str(st["id"]),safe="")+"/arrivals")
                try:
                    r=await client.get(url,auth=httpx.BasicAuth(_key(), ""),
                        params={"count":35,"duration":3600})
                    r.raise_for_status()
                    payload=r.json()
                    events=[]
                    for value in payload.get("arrivals",[]):
                        times=value.get("stop_date_time") or {}
                        display=value.get("display_informations") or {}
                        date_value=(times.get("arrival_date_time")
                            or times.get("base_arrival_date_time"))
                        if date_value:
                            events.append({
                                "arrival":date_value,
                                "freshness":times.get("data_freshness","unknown"),
                                "line":display.get("label") or display.get("code"),
                                "destination":display.get("direction"),
                                "source":"SNCF",
                            })
                    return {"name":st["name"],"id":st["id"],
                        "distance_km":round(km(lat,lon,st),1),
                        "lat":st["lat"],"lon":st["lon"],
                        "status":"available", "arrivals":upcoming(events)[:20]}
                except (httpx.HTTPError,ValueError,KeyError,TypeError):
                    return {"name":st.get("name","Gare"),"status":"unavailable",
                        "arrivals":[]}
            return await asyncio.gather(*(station_result(st) for st in selected))
    result=await cache("SNCF upcoming arrivals",120,(lat,lon),fetch,True)
    arr=result.get("data") or []
    status = result["status"]
    if arr and all(s.get("status") == "unavailable" for s in arr):
        status = "unavailable"
    return {"source":"SNCF Navitia","status":status,
        "stations":arr,"as_of":result["at"],
        "note":"Arrivées ferroviaires, pas nombre de voyageurs ni demande de taxis"}

async def rer_arrivals(lat,lon):
    import os
    refs=[s for s in config_list("PRIM_STOP_REFS")
          if s.get("ref") and km(lat,lon,s)<15]
    refs=sorted(refs,key=lambda s:km(lat,lon,s))[:4]
    if not active("PRIM_API_KEY") or not refs:
        return {"source":"IDFM PRIM","status":"needs_configuration",
            "stations":[],"note":"PRIM_API_KEY et PRIM_STOP_REFS requis"}
    async def fetch():
        async with httpx.AsyncClient(timeout=13) as client:
            async def station_result(st):
                # Stop monitoring unitary endpoint with MonitoringRef path.
                url=("https://prim.iledefrance-mobilites.fr/marketplace/stop-monitoring/"
                     +quote(str(st["ref"]),safe=""))
                try:
                    r=await client.get(url,headers={"apikey":os.environ["PRIM_API_KEY"]})
                    r.raise_for_status()
                    delivery=(r.json().get("Siri") or {}).get("ServiceDelivery") or {}
                    records=[]
                    for d in delivery.get("StopMonitoringDelivery") or []:
                        for visit in d.get("MonitoredStopVisit") or []:
                            journey=visit.get("MonitoredVehicleJourney") or {}
                            call=journey.get("MonitoredCall") or {}
                            dt=(call.get("ExpectedArrivalTime") or call.get("AimedArrivalTime")
                                or call.get("ExpectedDepartureTime"))
                            if dt:
                                line=journey.get("PublishedLineName")
                                if isinstance(line,list):
                                    line=", ".join(str(x.get("value",x)) if isinstance(x,dict)
                                                   else str(x) for x in line)
                                records.append({"arrival":dt,"line":line,"source":"PRIM",
                                    "freshness":"expected" if call.get("ExpectedArrivalTime") else "scheduled"})
                    return {"name":st.get("name",st["ref"]),"id":st["ref"],
                        "distance_km":round(km(lat,lon,st),1),
                        "status":"available","arrivals":upcoming(records)[:20]}
                except (httpx.HTTPError,ValueError,TypeError,KeyError):
                    return {"name":st.get("name",st["ref"]),"status":"unavailable",
                            "arrivals":[]}
            return await asyncio.gather(*(station_result(s) for s in refs))
    result=await cache("IDFM upcoming stops",120,(lat,lon),fetch,True)
    return {"source":"IDFM PRIM","status":result["status"],
        "stations":result.get("data") or [],"as_of":result.get("at"),
        "note":"PRIM passages aux arrêts configurés, non comptage de personnes"}

def signals(sncf_data,rer_data):
    stations=[]
    for source in (sncf_data,rer_data):
        if source["status"] not in ("live","stale"):continue
        for st in source.get("stations",[]):
            events=st.get("arrivals") or []
            soon=sum(0<=e["minutes_until"]<=25 for e in events)
            if soon:
                stations.append({
                    "name":st.get("name","Gare"),"source":source["source"],
                    "next_25_min":soon,
                    "confidence":"low",
                    "status":"potential_arrival_cluster",
                    "note":"Signal ferroviaire : ni affluence mesurée ni demande taxi garantie",
                    "distance_km":st.get("distance_km")})
    return sorted(stations,key=lambda x:(-x["next_25_min"],x.get("distance_km") or 99))[:8]

async def rail_pulse(lat,lon):
    s,r=await asyncio.gather(sncf_arrivals(lat,lon),rer_arrivals(lat,lon))
    return {"as_of":datetime.now(timezone.utc).isoformat(),
      "sncf":s,"rer":r,"potential_hotspots":signals(s,r),
      "disclaimer":"Départs et arrivées de trains ne prouvent pas que des clients taxi sont présents. Les réponses peuvent être théoriques, partielles ou retardées."}
