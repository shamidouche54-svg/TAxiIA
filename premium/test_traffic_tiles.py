
import asyncio
import httpx
import pytest
import traffic_tiles as tr

def test_bounds_reject_unsafe_tiles():
    with pytest.raises(Exception) as e:
        tr.check_coords(9,256,256)
    assert e.value.status_code == 404
    with pytest.raises(Exception):
        tr.check_coords(13,-1,4096)
    with pytest.raises(Exception):
        tr.check_coords(13,1,1)

def test_paris_tile_coordinate_is_supported():
    z,x,y=tr.tile_indices(48.8566,2.3522)
    assert z==12
    tr.check_coords(z,x,y)

def test_missing_key_is_explicit(monkeypatch):
    monkeypatch.delenv("TOMTOM_API_KEY",raising=False)
    res=asyncio.run(tr.status(48.8566,2.3522))
    assert res["status"]=="needs_configuration"
    assert res["available"] is False

def test_real_png_only_cached_and_no_key_in_client_response(monkeypatch):
    monkeypatch.setenv("TOMTOM_API_KEY","fake-private-server-token")
    tr._CACHE.clear()
    tr._LOCKS.clear()
    tr._THROTTLE.clear()
    called=[]
    class MockReply:
        status_code=200
        content=tr.PNG_SIGNATURE+b"some PNG encoded image content"
        def raise_for_status(self):pass
    class FakeClient:
        def __init__(self,**kwargs):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def get(self,url,**kwargs):
            called.append((url,kwargs))
            return MockReply()
    monkeypatch.setattr(tr.httpx,"AsyncClient",FakeClient)
    z,x,y=tr.tile_indices(48.8566,2.3522)
    result=asyncio.run(tr.get_tile(z,x,y))
    assert result.startswith(tr.PNG_SIGNATURE)
    res=asyncio.run(tr.status(48.8566,2.3522))
    assert res["status"]=="live"
    assert res["available"] is True
    assert "fake-private-server-token" not in str(res)
    assert len(called)==1
    assert called[0][1]["params"]["key"]=="fake-private-server-token"

def test_provider_access_denied_never_becomes_live(monkeypatch):
    monkeypatch.setenv("TOMTOM_API_KEY","fake-private-server-token")
    tr._CACHE.clear()
    tr._THROTTLE.clear()
    class MockReply:
        status_code=403
        content=b"unauthorized"
    class FakeClient:
        def __init__(self,**kwargs):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def get(self,url,**kwargs):return MockReply()
    monkeypatch.setattr(tr.httpx,"AsyncClient",FakeClient)
    res=asyncio.run(tr.status(48.8566,2.3522))
    assert res["status"]=="auth_error"
    assert res["available"] is False

def test_invalid_png_never_exposed_as_verified(monkeypatch):
    monkeypatch.setenv("TOMTOM_API_KEY","fake-private-server-token")
    tr._CACHE.clear()
    tr._THROTTLE.clear()
    class MockReply:
        status_code=200
        content=b"<error>fake png</error>"
        def raise_for_status(self):pass
    class FakeClient:
        def __init__(self,**kwargs):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def get(self,url,**kwargs):return MockReply()
    monkeypatch.setattr(tr.httpx,"AsyncClient",FakeClient)
    res=asyncio.run(tr.status(48.8566,2.3522))
    assert res["status"]=="unavailable"
    assert res["available"] is False
