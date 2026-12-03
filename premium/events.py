"""Paris public-event radar: published occurrence end times, never asserted taxi demand.

Source: Ville de Paris / Opendatasoft 'que-faire-a-paris-' ODbL.
"""
import asyncio
import math
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import httpx
from routing import one_route

PARIS = ZoneInfo("Europe/Paris")
API = "https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/que-faire-a-paris-/records"
_cached = {}
_guard = asyncio.Lock()

def date(value):
    if not value or not isinstance(value, str):return None
    try:
        x=datetime.fromisoformat(value.replace("Z","+00:00"))
        return x if x.tzinfo else x.replace(tzinfo=PARIS)
    except ValueError:return None

def coords(record):
    field=record.get("lat_lon") or record.get("address_lat_lon")
    if isinstance(field,dict):
        try:return float(field["lat"]),float(field["lon"])
        except (ValueError,TypeError,KeyError):pass
    if isinstance(field,str):
        try:
            a,b=(float(x.strip()) for x in field.split(",",1))
            if 48.0<=a<=49.5 and 1.5<=b<=3.7:return a,b
        except (ValueError,TypeError):pass
    for place in record.get("locations") or []:
        if not isinstance(place,dict):continue
        point=place.get("address_lat_lon")
        if point and isinstance(point,str):
            try:
                a,b=(float(x.strip()) for x in point.split(",",1))
                if 48.0<=a<=49.5 and 1.5<=b<=3.7:return a,b
            except (ValueError,TypeError):continue
    return None

def haversine(lat,lon,a,b):
    lat1,lat2=math.radians(lat),math.radians(a)
    k=(math.sin((lat2-lat1)/2)**2+
        math.cos(lat1)*math.cos(lat2)*math.sin(math.radians(b-lon)/2)**2)
    return 12742*math.asin(math.sqrt(min(1,k)))

def published_occurrences(record,now,horizon_hours=24):
    """Only real occurrences. date_end is not an evening exit for multi-day shows."""
    begin=now-timedelta(hours=2)
    finish=now+timedelta(hours=horizon_hours)
    raw=record.get("occurrences")
    events=[]
    if isinstance(raw,str) and raw.strip():
        for chunk in raw.split(";"):
            parts=chunk.split("_",1)
            if len(parts)!=2:continue
            start,end=date(parts[0]),date(parts[1])
            if start and end and end>=begin and start<=finish and end>start:
                events.append((start,end,"occurrence"))
    if events:return sorted(events,key=lambda e:e[1])[:8]
    if raw and isinstance(raw,str):
        return []  # Explicit occurrences provided, but none within window.
    start,end=date(record.get("date_start")),date(record.get("date_end"))
    if start and end and end>start and end>=begin and start<=finish:
        # only one-day programs may offer an explicit closing time; avoid exhibitions.
        if (end-start).total_seconds()<=14*3600:
            return [(start,end,"single_event")]
    return []

def genre(record):
    title=(record.get("title") or "").lower()
    raw=record.get("qfap_tags") or ""
    if isinstance(raw,list):raw=" ".join(str(x) for x in raw)
    tags=str(raw).lower()
    words=title+" "+tags
    if any(w in words for w in ("concert","musique","live","festival","dj","spectacle musical")):
        return "concert"
    if any(w in words for w in ("spectacle","théâtre","theatre","comédie","comedie","danse","opéra","opera","humour","stand-up")):
        return "spectacle"
    if any(w in words for w in ("salon","foire","congrès","congres","exposition","expo")):
        return "salon_expo"
    if any(w in words for w in ("sport","match","basket","football","course à pied")):
        return "sport"
    return "autre"

def from_record(record,lat,lon,now):
    if not record.get("title"):return []
    point=coords(record)
    if point is None:return []
    a,b=point
    distance=haversine(lat,lon,a,b)
    if distance>30:return []
    category=genre(record)
    # Events intended for taxis: keep curated nightlife/salons/sport, not all workshops.
    if category=="autre":return []
    output=[]
    for start,end,certainty in published_occurrences(record,now):
        remaining=round((end-now).total_seconds()/60)
        # Be selective: prioritize likely departures from 2h ahead to 30min past.
        if not -30<=remaining<=180:continue
        # Too speculative for a long expo; no claimed exodus.
        venue=record.get("address_name")
        if not venue and record.get("locations"):
            venue=(record["locations"][0] or {}).get("address_name")
        uid=str(record.get("event_id") or record.get("id") or record["title"][:30])
        output.append({
            "id":f"{uid}:{end.isoformat()}",
            "title":str(record["title"])[:110],
            "venue":str(venue or "Lieu non précisé")[:90],
            "category":category,"lat":a,"lon":b,
            "distance_km":round(distance,1),
            "start_local":start.astimezone(PARIS).strftime("%H:%M"),
            "end_local":end.astimezone(PARIS).strftime("%H:%M"),
            "end_at":end.isoformat(),
            "minutes_to_end":remaining,
            "timing_source":certainty,
            "url":str(record.get("url") or "")[:500],
            "source":"Ville de Paris — Que Faire à Paris",
            "audience_count":None,
            "taxi_demand_measured":False,
            "departure_signal":"possible_exit_window" if -10<=remaining<=75
                else "upcoming_program_end",
        })
    return output

async def fetch_records(now):
    # Paris Open Data public API: no token required.
    end=(now+timedelta(hours=26)).astimezone(timezone.utc).isoformat()
    start=(now-timedelta(hours=2)).astimezone(timezone.utc).isoformat()
    where=f"date_end >= '{start}' AND date_start <= '{end}'"
    async with httpx.AsyncClient(timeout=18) as client:
        async def page(offset):
            response=await client.get(API,params={
                "where":where,"limit":100,"offset":offset,
                "order_by":"date_start DESC",
            })
            response.raise_for_status()
            return response.json().get("results") or []
        # Limit pagination for provider fair use and bounded response time.
        pages=await asyncio.gather(page(0),page(100),page(200))
        return [r for p in pages for r in p if isinstance(r,dict)]

async def cached_feed(now):
    key=now.astimezone(PARIS).strftime("%Y%m%d%H")[:10]
    previous=_cached.get(key)
    clock=datetime.now(timezone.utc)
    if previous and (clock-previous[0]).total_seconds()<900:
        return previous[1],previous[0],False
    async with _guard:
        previous=_cached.get(key)
        if previous and (clock-previous[0]).total_seconds()<900:
            return previous[1],previous[0],False
        try:
            data=await fetch_records(now)
            _cached[key]=(clock,data)
            if len(_cached)>6:_cached.clear();_cached[key]=(clock,data)
            return data,clock,False
        except (httpx.HTTPError,ValueError,TypeError,KeyError,TimeoutError):
            if previous and (clock-previous[0]).total_seconds()<3600:
                return previous[1],previous[0],True
            return None,None,False

async def event_routes(items,lat,lon):
    if not os.getenv("TOMTOM_API_KEY"):
        return items
    # Only the three most relevant event venues; never route every record.
    selected=items[:3]
    async with httpx.AsyncClient(timeout=13) as client:
        async def attach(e):
            try:
                route=await one_route(client,lat,lon,e)
                return {**e,"route_duration_min":route["route_duration_min"],
                        "traffic_delay_min":route["traffic_delay_min"],
                        "route_status":"live"}
            except (httpx.HTTPError,KeyError,ValueError,TypeError,TimeoutError):
                return {**e,"route_status":"unavailable"}
        enriched=await asyncio.gather(*(attach(x) for x in selected))
    return enriched+items[3:]

async def events_radar(lat,lon):
    now=datetime.now(PARIS)
    rows,updated,stale=await cached_feed(now)
    if rows is None:
        return {"source":"Ville de Paris — Que Faire à Paris",
            "status":"unavailable","events":[],"updated_at":None,
            "disclaimer":"Agenda inaccessible; aucune donnée inventée."}
    items=[]
    for r in rows:
        try:items.extend(from_record(r,lat,lon,now))
        except (ValueError,TypeError,KeyError):continue
    # Event timing relevance before distance. 0-75m remaining is most actionable.
    items.sort(key=lambda e:(
        0 if e["departure_signal"]=="possible_exit_window" else 1,
        abs(e["minutes_to_end"]-25),
        e["distance_km"]))
    seen=set()
    distinct=[]
    for x in items:
        if x["id"] in seen:continue
        seen.add(x["id"])
        distinct.append(x)
        if len(distinct)==12:break
    distinct=await event_routes(distinct,lat,lon)
    return {
        "source":"Ville de Paris — Que Faire à Paris",
        "status":"stale" if stale else "live",
        "updated_at":updated.isoformat() if updated else None,
        "events":distinct,
        "total_candidates_processed":len(rows),
        "disclaimer":(
            "Agenda public participatif, non exhaustif : ni capacité réelle, "
            "ni spectateurs sortants, ni demandes de taxi mesurées. "
            "Heures de fin publiées non garanties. Aller aux stations taxi autorisées."
        )
    }
