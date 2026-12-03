"""Traffic-aware routes to taxi ranks. Route times are live when TomTom replies,
but fares, waits and likelihood of getting a job remain assumptions."""
import asyncio
import math
import os
import time
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import quote

import httpx

_CACHE = {}
_LOCKS = {}
MAX_ROUTES = 10
TTL_SECONDS = 150


def candidate_stations(stations):
    """Cover both nearby ranks and promising ranked ranks without an API call per rank."""
    nearest = sorted(stations, key=lambda x: x["distance_km"])[:6]
    leading = stations[:6]
    chosen = []
    seen = set()
    for station in leading + nearest:
        if station["id"] not in seen:
            seen.add(station["id"])
            chosen.append(station)
        if len(chosen) == MAX_ROUTES:
            break
    return chosen


def parse_summary(payload):
    routes = payload.get("routes") or []
    if not routes:
        raise ValueError("No route")
    info = routes[0].get("summary") or {}
    seconds = float(info["travelTimeInSeconds"])
    if seconds < 0:
        raise ValueError("Invalid route duration")
    no_traffic = info.get("noTrafficTravelTimeInSeconds")
    if no_traffic is not None:
        no_traffic = max(0.0, float(no_traffic))
    seconds_without_delay = (no_traffic if no_traffic is not None else
        max(0, seconds - float(info.get("trafficDelayInSeconds") or 0)))
    delay = max(0.0, seconds - seconds_without_delay)
    distance_m = info.get("lengthInMeters")
    return {
        "route_duration_min": round(seconds / 60, 1),
        "free_flow_duration_min": round(seconds_without_delay / 60, 1),
        "traffic_delay_min": round(delay / 60, 1),
        "road_distance_km": round(float(distance_m) / 1000, 2) if distance_m is not None else None,
        "congestion_ratio": round(seconds / seconds_without_delay, 2) if seconds_without_delay > 0 else None,
        "traffic_level": ("heavy" if delay >= 10 or
                           (seconds_without_delay and seconds / seconds_without_delay >= 1.5)
                           else "moderate" if delay >= 4 or
                           (seconds_without_delay and seconds / seconds_without_delay >= 1.2)
                           else "light"),
        "routing_status": "live",
        "route_source": "TomTom Routing",
    }


async def one_route(client, origin_lat, origin_lon, station):
    key = os.environ.get("TOMTOM_API_KEY")
    if not key:
        raise ValueError("No TomTom key")
    origin = (round(origin_lat, 3), round(origin_lon, 3))
    cache_key = (origin, station["id"])
    cached = _CACHE.get(cache_key)
    if cached and time.monotonic() - cached[0] < TTL_SECONDS:
        return cached[1]
    lock = _LOCKS.setdefault(cache_key, asyncio.Lock())
    async with lock:
        cached = _CACHE.get(cache_key)
        if cached and time.monotonic() - cached[0] < TTL_SECONDS:
            return cached[1]
        coords = (f"{origin_lat:.6f},{origin_lon:.6f}:"
                  f"{station['lat']:.6f},{station['lon']:.6f}")
        url = f"https://api.tomtom.com/routing/1/calculateRoute/{coords}/json"
        response = await client.get(url, params={
            "key": key, "traffic": "true", "departAt": "now",
            "travelMode": "car", "routeType": "fastest",
            "computeTravelTimeFor": "all",
        })
        response.raise_for_status()
        result = parse_summary(response.json())
        result["route_as_of"] = datetime.now(timezone.utc).isoformat()
        _CACHE[cache_key] = (time.monotonic(), result)
        # Bound cache growth on a long-lived instance
        if len(_CACHE) > 2000:
            cutoff = time.monotonic() - TTL_SECONDS
            for k, item in list(_CACHE.items()):
                if item[0] < cutoff:
                    _CACHE.pop(k, None)
        return result


def rescore(station, route):
    """Use real empty-leg driving minutes, but keep fare and wait marked as assumed."""
    row = {**station, **route}
    assumed_fare = float(station["fare_eur"])
    assumed_wait = float(station["wait_min"])
    # The initial station heuristic uses different average journey durations for hubs.
    # Preserve the assumption rather than pretending we know the future fare or duration.
    assumed_ride = 25.0 if assumed_fare >= 30 else 18.0
    effective_empty = route["route_duration_min"]
    cycle = effective_empty + assumed_wait + assumed_ride
    if cycle <= 0:
        return row
    opportunity = 60 * assumed_fare / cycle
    # Driving time and congestion matter twice: idle time and fuel/operating opportunity cost.
    score = max(0, min(100, round(opportunity / 60 * 100)))
    row.update({
        "ca_hour": round(opportunity, 2),
        "score": score,
        "travel_min": effective_empty,
        "ranking_basis": "tomtom_live_route_plus_assumed_fare_and_wait",
        "confidence": "partielle",
        "reason": "Trajet TomTom actuel; recette, attente et course estimées",
    })
    return row


async def ranked_routes(rows, lat, lon):
    candidates = candidate_stations(rows)
    if not candidates:
        return {"stations": [], "routing_status": "no_stations", "routed_count": 0}
    if not os.getenv("TOMTOM_API_KEY"):
        return {
            "stations": [{**r, "routing_status": "needs_configuration",
                          "ranking_basis": "assumptions_only"} for r in candidates],
            "routing_status": "needs_configuration", "routed_count": 0,
        }
    semaphore = asyncio.Semaphore(4)
    async with httpx.AsyncClient(timeout=12) as client:
        async def route(station):
            async with semaphore:
                try:
                    path = await one_route(client, lat, lon, station)
                    return rescore(station, path)
                except (httpx.HTTPError, KeyError, ValueError, TypeError, TimeoutError):
                    return {**station, "routing_status": "unavailable",
                            "ranking_basis": "assumptions_only"}
        results = await asyncio.gather(*(route(s) for s in candidates))
    # Never allow an unverified route to beat a verified route solely because
    # guessed driving time looks better.
    results.sort(key=lambda s: (
        0 if s["routing_status"] == "live" else 1,
        -float(s["ca_hour"]), float(s["distance_km"])))
    count = sum(x["routing_status"] == "live" for x in results)
    return {
        "stations": results,
        "routing_status": "live" if count == len(results) else
            "partial" if count else "unavailable",
        "routed_count": count,
        "candidates_evaluated": len(candidates),
        "ranking_disclaimer": (
            "TomTom times reflect traffic near the time of request. "
            "Future customer demand, expected fare and wait are assumptions. "
            "Only candidate stations are routed; this is not an exhaustive "
            "ranking of every station."
        )
    }
