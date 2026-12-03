from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import asyncio
import pytest
import events

PARIS=ZoneInfo("Europe/Paris")

def fixture_record(now):
    start=now-timedelta(hours=1)
    end=now+timedelta(minutes=40)
    return {
        "title":"Concert de test","qfap_tags":"Musique;Concert",
        "event_id":123,"address_name":"Salle fictive",
        "locations":[{"address_lat_lon":"48.8566,2.3522"}],
        "occurrences":f"{start.isoformat()}_{end.isoformat()}",
        "date_start":(now-timedelta(days=70)).isoformat(),
        "date_end":(now+timedelta(days=70)).isoformat(),
        "url":"https://www.paris.fr/evenements/example",
    }

def test_true_published_occurrence_used_not_multi_day_end():
    now=datetime(2026,12,3,20,0,tzinfo=PARIS)
    r=fixture_record(now)
    found=events.from_record(r,48.8566,2.3522,now)
    assert len(found)==1
    assert found[0]["minutes_to_end"]==40
    assert found[0]["timing_source"]=="occurrence"
    assert found[0]["taxi_demand_measured"] is False
    assert found[0]["audience_count"] is None

def test_long_exhibition_does_not_invent_exit():
    now=datetime(2026,12,3,20,0,tzinfo=PARIS)
    r=fixture_record(now)
    r["occurrences"]=None
    assert events.from_record(r,48.8566,2.3522,now)==[]

def test_outdated_occurrences_not_replaced_by_global_end():
    now=datetime(2026,12,3,20,0,tzinfo=PARIS)
    r=fixture_record(now)
    a=now-timedelta(days=2)
    r["occurrences"]=f"{a.isoformat()}_{(a+timedelta(hours=1)).isoformat()}"
    assert events.from_record(r,48.8566,2.3522,now)==[]

def test_venues_without_coordinates_are_excluded():
    now=datetime(2026,12,3,20,0,tzinfo=PARIS)
    r=fixture_record(now)
    r["locations"]=[{"address_lat_lon":"0.0,0.0"}]
    assert events.from_record(r,48.8566,2.3522,now)==[]

def test_public_feed_unavailable_does_not_invent_events(monkeypatch):
    async def unavailable(now):return None,None,False
    monkeypatch.setattr(events,"cached_feed",unavailable)
    r=asyncio.run(events.events_radar(48.85,2.35))
    assert r["status"]=="unavailable" and r["events"]==[]
