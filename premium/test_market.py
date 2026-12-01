import asyncio
import pytest
import market

def test_missing_keys_never_fake_data(monkeypatch):
    for name in ('TOMTOM_API_KEY','SNCF_API_KEY','PRIM_API_KEY','AVIATIONSTACK_API_KEY'):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv('SNCF_STOP_AREAS', raising=False)
    monkeypatch.delenv('PRIM_STOP_REFS', raising=False)
    async def run():
        for fn in (market.traffic, market.sncf, market.rer, market.airports):
            result=await fn(48.85,2.35)
            assert result['status']=='needs_configuration'
            assert result['data'] is None
    asyncio.run(run())

def test_unauthenticated_observation_is_rejected(monkeypatch):
    monkeypatch.setenv('TAXI_REPORT_KEY','safe-test-key')
    with pytest.raises(Exception) as e:
        market.add_observation('S1',5,'driver0001','bad',{'S1'})
    assert e.value.status_code==403

def test_reports_do_not_become_total_taxis(monkeypatch):
    monkeypatch.setenv('TAXI_REPORT_KEY','safe-test-key')
    market.REPORTS.clear()
    result=market.add_observation('S1',6,'driver0001','safe-test-key',{'S1'})
    assert result['status']=='unverified_reports'
    assert result['reports']==1
    assert result['observed_taxis_median']==6
    assert market.observed('UNKNOWN')['observed_taxis_median'] is None

def test_forecast_does_not_claim_training():
    source={'status':'needs_configuration','data':None}
    result=market.demand_index(source,source,source,source,None,market.observed('UNKNOWN'))
    assert result['trained_on_actual_courses'] is False
    assert result['confidence']=='limited'
    assert 'probabilite' in result['label']
