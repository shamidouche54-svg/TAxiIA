"""Live context radar: weather is current/model data; locations are OSM POI, not taxi ranks."""
import asyncio
import math
import time
from datetime import datetime, timezone
import httpx

_cache = {}
_locks = {}

def _key(source, lat, lon):
    step = 0.1 if source == "weather" else 0.06
    return (source, round(lat / step), round(lon / step))

async def _cached(source, lat, lon, ttl, fetch):
    key = _key(source, lat, lon)
    cached = _cache.get(key)
    if cached and time.monotonic() - cached[0] < ttl:
        return cached[1], "available"
    lock = _locks.setdefault(key, asyncio.Lock())
    async with lock:
        cached = _cache.get(key)
        if cached and time.monotonic() - cached[0] < ttl:
            return cached[1], "available"
        try:
            result = await fetch(lat, lon)
            _cache[key] = (time.monotonic(), result)
            return result, "available"
        except (httpx.HTTPError, ValueError, KeyError, TypeError, TimeoutError):
            if cached and time.monotonic() - cached[0] < 7200:
                return cached[1], "stale"
            return None, "unavailable"

async def weather(lat, lon):
    params = {
        "latitude":lat, "longitude":lon,
        "current":"temperature_2m,precipitation,wind_speed_10m",
        "hourly":"precipitation_probability",
        "forecast_days":2, "timezone":"Europe/Paris"
    }
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get("https://api.open-meteo.com/v1/forecast", params=params)
        response.raise_for_status()
        data = response.json()
    current = data["current"]
    times = data.get("hourly",{}).get("time", [])
    probs = data.get("hourly",{}).get("precipitation_probability", [])
    nowhour = str(current.get("time",""))[:13]
    relevant = [probs[i] for i,t in enumerate(times)
                if i < len(probs) and probs[i] is not None and
                nowhour <= t[:13]][:3]
    probability = max(relevant) if relevant else None
    rain = float(current.get("precipitation") or 0)
    return {
        "source":"Open-Meteo",
        "as_of":current.get("time"),
        "temperature_c":current.get("temperature_2m"),
        "precipitation_mm":rain,
        "rain_probability_next_3h_pct":probability,
        "rain_signal":"rain_now" if rain>=0.2 else (
            "rain_possible" if probability is not None and probability >=65 else "none")
    }

def km(a,b,c,d):
    p,q=math.radians(a), math.radians(c)
    h=math.sin((q-p)/2)**2+math.cos(p)*math.cos(q)*math.sin(math.radians(d-b)/2)**2
    return 12742*math.asin(math.sqrt(min(1,h)))

async def places(lat, lon):
    q = ("[out:json][timeout:18];("
      f'node["railway"="station"](around:5500,{lat},{lon});'
      f'way["railway"="station"](around:5500,{lat},{lon});'
      f'node["tourism"="hotel"](around:4000,{lat},{lon});'
      f'way["tourism"="hotel"](around:4000,{lat},{lon});'
      f'node["amenity"="theatre"](around:5000,{lat},{lon});'
      f'way["amenity"="theatre"](around:5000,{lat},{lon});'
      ");out center 80;")
    async with httpx.AsyncClient(timeout=25,
      headers={"User-Agent":"TaxiSpotAI/1.2 public OSM geographic data"}) as client:
        response = await client.post("https://overpass.kumi.systems/api/interpreter",
                                     data={"data":q})
        response.raise_for_status()
        data = response.json()
    result, seen = [], set()
    for e in data.get("elements",[]):
        tags = e.get("tags") or {}
        name = tags.get("name")
        loc = e.get("center") or e
        a,b = loc.get("lat"),loc.get("lon")
        if not name or a is None or b is None: continue
        category = ("gare" if tags.get("railway")=="station" else
           "hotel" if tags.get("tourism")=="hotel" else "spectacle")
        key = (category,name.casefold())
        if key in seen: continue
        seen.add(key)
        result.append({
            "name":name[:85], "category":category,
            "lat":float(a), "lon":float(b),
            "distance_km":round(km(lat,lon,float(a),float(b)),2),
            "status":"geographic_only", "taxi_rank_verified":False
        })
    priority = {"gare":0,"spectacle":1,"hotel":2}
    result.sort(key=lambda p:(priority[p["category"]],p["distance_km"]))
    return result[:22]

async def get_insights(lat,lon):
    (w,wstatus),(p,pstatus)=await asyncio.gather(
        _cached("weather",lat,lon,600,weather),
        _cached("places",lat,lon,3600,places))
    signals=[]
    if w and w["rain_signal"] in ("rain_now","rain_possible"):
        signals.append({
            "label":"Pluie observée" if w["rain_signal"]=="rain_now" else "Pluie possible",
            "description":"Indicateur météo, pas une mesure de demandes de taxi."
        })
    if p:
        stations=sum(1 for x in p if x["category"]=="gare")
        if stations:
            signals.append({"label":f"{stations} gare(s) identifiée(s)",
                "description":"Lieux géographiques, pas des arrivées de trains en direct."})
    return {
        "as_of":datetime.now(timezone.utc).isoformat(),
        "weather":w,"places":p or [],"signals":signals,
        "quality":{"weather":wstatus,"places":pstatus,
            "live_taxi_demand":"unavailable","taxi_queue":"unavailable",
            "road_traffic":"unavailable","rail_arrivals":"unavailable",
            "airport_arrivals":"unavailable"},
        "disclaimer":"Météo actualisée et POI géographiques uniquement. Aucun comptage live de clients ou taxis; aucun droit de stationner déduit des POI."
    }
