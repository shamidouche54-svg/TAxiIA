import asyncio
import pytest
import routing

def station(identifier, km, fare=30):
    return {'id':identifier,'name':identifier,'distance_km':km,
      'lat':48.85+km/200,'lon':2.35,'fare_eur':fare,
      'wait_min':12,'travel_min':km*4,'ca_hour':36,'score':60}

def test_route_summary_live_traffic():
    result=routing.parse_summary({'routes':[{'summary':{
      'travelTimeInSeconds':1200,
      'noTrafficTravelTimeInSeconds':720,
      'trafficDelayInSeconds':480,
      'lengthInMeters':5900}}]})
    assert result['route_duration_min']==20
    assert result['traffic_delay_min']==8
    assert result['road_distance_km']==5.9
    assert result['traffic_level']=='moderate'

def test_route_summary_requires_actual_route():
    with pytest.raises(ValueError):
        routing.parse_summary({'routes':[]})

def test_score_penalizes_congestion():
    base=station('s1',2)
    fast=routing.rescore(base,{'route_duration_min':7,'routing_status':'live'})
    slow=routing.rescore(base,{'route_duration_min':25,'routing_status':'live'})
    assert slow['ca_hour']<fast['ca_hour']
    assert slow['score']<fast['score']

def test_shortlist_limits_external_requests():
    candidates=[station(str(i),float(i+1)) for i in range(35)]
    selected=routing.candidate_stations(candidates)
    assert len(selected)<=routing.MAX_ROUTES
    assert len({x['id'] for x in selected})==len(selected)

def test_no_key_never_claims_route(monkeypatch):
    monkeypatch.delenv('TOMTOM_API_KEY',raising=False)
    result=asyncio.run(routing.ranked_routes([station('a',1)],48.85,2.35))
    assert result['routing_status']=='needs_configuration'
    assert result['routed_count']==0
    assert result['stations'][0]['ranking_basis']=='assumptions_only'
