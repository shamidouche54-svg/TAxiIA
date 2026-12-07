"""Server-side proxy for TomTom Raster Traffic Flow tiles (no key in APK).

Never substitutes estimates for provider traffic. Bounded to Île-de-France
and guarded with conservative in-process quotas; use managed quotas in production.
"""
import asyncio
import math
import os
import time
from datetime import datetime, timezone

import httpx
from fastapi import HTTPException

TILE_TTL_SEC = 90
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
# Includes tiles intersecting the Paris/IDF region and its immediate edge.
PARIS_BOUNDS = (47.7, 49.8, 0.7, 4.3)
_CACHE = {}
_LOCKS = {}
_THROTTLE = {}
_SEMAPHORE = asyncio.Semaphore(8)


def tile_center(z, x, y):
    """Web Mercator tile center, not latitude/longitude from untrusted query."""
    n=2**z
    latitude=math.degrees(math.atan(math.sinh(math.pi*(1-2*(y+.5)/n))))
    longitude=(x+.5)/n*360-180
    return latitude, longitude


def check_coords(z,x,y):
    if not (10 <= z <= 18 and 0 <= x < (1 << z) and 0 <= y < (1 << z)):
        raise HTTPException(status_code=404, detail="Traffic tile outside supported range")
    lat,lon=tile_center(z,x,y)
    a,b,c,d=PARIS_BOUNDS
    if not (a<=lat<=b and c<=lon<=d):
        raise HTTPException(status_code=404,detail="Traffic tiles available only near Paris")


def tile_indices(lat,lon,z=12):
    if not (48.0<=lat<=49.5 and 1.0<=lon<=4.0):
        raise HTTPException(status_code=422,detail="Traffic status limited to the Paris region")
    n=1<<z
    x=int((lon+180)/360*n)
    sin_y=math.sin(math.radians(lat))
    y=int((1-math.log((1+sin_y)/(1-sin_y))/(2*math.pi))/2*n)
    return z,x,y


def configured():
    return bool(os.environ.get("TOMTOM_API_KEY"))


def within_budget():
    """Limit upstream calls; explicit quota failure instead of silent fake tiles."""
    now=int(time.time())
    bucket=now//60
    day=now//86400
    minute=_THROTTLE.get("minute")
    daily=_THROTTLE.get("day")
    if minute is None or minute[0]!=bucket:
        minute=(bucket,0)
    if daily is None or daily[0]!=day:
        daily=(day,0)
    cap=int(os.environ.get("TAXISPOT_TRAFFIC_TILE_DAILY_LIMIT","1800"))
    cap=max(100,min(cap,10000))
    if minute[1]>=90 or daily[1]>=cap:
        return False
    _THROTTLE["minute"]=(bucket,minute[1]+1)
    _THROTTLE["day"]=(day,daily[1]+1)
    return True


async def get_tile(z,x,y):
    """Return bytes from a successful TomTom PNG only, else an explicit error."""
    check_coords(z,x,y)
    if not configured():
        raise HTTPException(status_code=503,detail="needs_configuration")
    key=(z,x,y)
    now=time.monotonic()
    existing=_CACHE.get(key)
    if existing is not None and now-existing[0] < TILE_TTL_SEC:
        return existing[1]
    lock=_LOCKS.setdefault(key,asyncio.Lock())
    async with lock:
        existing=_CACHE.get(key)
        if existing is not None and time.monotonic()-existing[0]<TILE_TTL_SEC:
            return existing[1]
        if not within_budget():
            raise HTTPException(status_code=429,detail="local_quota_exceeded")
        url=f"https://api.tomtom.com/traffic/map/4/tile/flow/relative0/{z}/{x}/{y}.png"
        try:
            async with _SEMAPHORE:
                async with httpx.AsyncClient(timeout=10) as client:
                    response=await client.get(url,params={
                        "key":os.environ["TOMTOM_API_KEY"],
                        "tileSize":256,
                    },headers={"Accept":"image/png, application/json"})
            if response.status_code in (401,403):
                raise HTTPException(status_code=502,detail="provider_access_denied")
            if response.status_code==429:
                raise HTTPException(status_code=429,detail="provider_rate_limited")
            response.raise_for_status()
            image=response.content
            if len(image)<12 or not image.startswith(PNG_SIGNATURE):
                raise HTTPException(status_code=502,detail="provider_invalid_tile")
        except HTTPException:
            raise
        except (httpx.HTTPError,ValueError,TypeError):
            raise HTTPException(status_code=503,detail="provider_unavailable")
        _CACHE[key]=(time.monotonic(),image)
        if len(_CACHE)>360:
            oldest=sorted(_CACHE.items(),key=lambda entry:entry[1][0])[:120]
            for k,_ in oldest:_CACHE.pop(k,None)
        if len(_LOCKS)>420:
            # Do not keep per-tile locks forever; only prune locks not held.
            for k,entry in list(_LOCKS.items())[:120]:
                if not entry.locked():_LOCKS.pop(k,None)
        return image


async def status(lat,lon):
    """Small probe: live means API tile responded, not road-by-road validation."""
    if not configured():
        return {"status":"needs_configuration","available":False,
            "checked_at":None,"source":"TomTom Raster Traffic Flow",
            "message":"Clé TomTom absente sur Render"}
    z,x,y=tile_indices(lat,lon)
    try:
        await get_tile(z,x,y)
    except HTTPException as error:
        code=str(error.detail)
        translation={
          "provider_access_denied":"Clé TomTom sans accès aux tuiles de trafic",
          "provider_rate_limited":"Quota TomTom temporairement dépassé",
          "local_quota_exceeded":"Limite de tuiles atteinte pour protéger la clé",
          "provider_invalid_tile":"Réponse TomTom non conforme",
        }
        st=("auth_error" if code=="provider_access_denied"
            else "rate_limited" if error.status_code==429
            else "unavailable")
        return {"status":st,"available":False,"checked_at":None,
           "source":"TomTom Raster Traffic Flow",
           "message":translation.get(code,"Couche trafic temporairement indisponible")}
    return {
       "status":"live","available":True,
       "checked_at":datetime.now(timezone.utc).isoformat(),
       "source":"TomTom Raster Traffic Flow",
       "message":"Tuiles TomTom disponibles à l'emplacement testé. Circulation réelle si publiée; pas une mesure de demande taxi.",
       "ttl_seconds":TILE_TTL_SEC,
    }
