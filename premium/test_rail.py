from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import asyncio
import rail
import pytest

PARIS=ZoneInfo("Europe/Paris")

def test_navitia_time_and_utc():
    a=rail.parse_navitia_time("20261203T171200")
    b=rail.parse_navitia_time("2026-12-03T16:12:00Z")
    assert a.hour==17 and a.minute==12
    assert b.astimezone(PARIS).hour==17

def test_events_include_only_upcoming_window():
    now=datetime(2026,12,3,17,0,tzinfo=PARIS)
    data=[
      {"arrival":"20261203T170900","line":"RER A"},
      {"arrival":"20261203T191000","line":"Late"},
      {"arrival":"20261203T164000","line":"Past"},
      {"arrival":"not_a_time","line":"Invalid"}
    ]
    events=rail.upcoming(data,now,45)
    assert len(events)==1
    assert events[0]["minutes_until"]==9

def test_missing_sncf_key_not_faked(monkeypatch):
    monkeypatch.delenv("SNCF_API_KEY",raising=False)
    result=asyncio.run(rail.sncf_arrivals(48.85,2.35))
    assert result["status"]=="needs_configuration"
    assert result["stations"]==[]

def test_missing_prim_stops_not_faked(monkeypatch):
    monkeypatch.setenv("PRIM_API_KEY","test-key")
    monkeypatch.delenv("PRIM_STOP_REFS",raising=False)
    result=asyncio.run(rail.rer_arrivals(48.85,2.35))
    assert result["status"]=="needs_configuration"

def test_hotspots_are_low_confidence_only():
    data={"source":"SNCF Navitia","status":"live",
          "stations":[{"name":"Gare test","arrivals":[
              {"minutes_until":4},{"minutes_until":18},
              {"minutes_until":30}]}]}
    hot=rail.signals(data,{"status":"needs_configuration"})
    assert len(hot)==1
    assert hot[0]["next_25_min"]==2
    assert hot[0]["confidence"]=="low"
    assert "demande taxi" in hot[0]["note"]
