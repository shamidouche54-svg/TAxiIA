import asyncio
import httpx
import market
import rail

class Response:
    def __init__(self,status,body):
        self.status_code=status
        self.body=body
        self.is_success=200<=status<300
    def raise_for_status(self):
        if not self.is_success:
            raise httpx.HTTPStatusError("status",request=httpx.Request("GET","https://api.sncf.com"),
                response=httpx.Response(self.status_code,request=httpx.Request("GET","https://api.sncf.com")))
    def json(self):
        return self.body

def test_discovery_uses_basic_auth(monkeypatch):
    monkeypatch.setenv("SNCF_API_KEY","fake-test-token")
    market.CACHE.clear()
    visited=[]
    class Client:
        def __init__(self,**kwargs):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def get(self,url,**kwargs):
            visited.append((url,kwargs))
            return Response(200,{"places_nearby":[{"stop_area":{
                "id":"stop_area:TEST:1", "name":"Test station",
                "coord":{"lat":"48.8809","lon":"2.3553"}}}]})
    monkeypatch.setattr(rail.httpx,"AsyncClient",Client)
    result=asyncio.run(rail.discover_sncf(48.8809,2.3553))
    assert result["status"]=="live"
    assert result["data"][0]["id"]=="stop_area:TEST:1"
    assert isinstance(visited[0][1].get("auth"),httpx.BasicAuth)
    assert "Authorization" not in visited[0][1].get("headers",{})

def test_auth_error_is_clear_and_no_key_leaks(monkeypatch):
    monkeypatch.setenv("SNCF_API_KEY","fake-test-token")
    monkeypatch.delenv("SNCF_STOP_AREAS",raising=False)
    market.CACHE.clear()
    class Client:
        def __init__(self,**kwargs):pass
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def get(self,url,**kwargs):return Response(401,{})
    monkeypatch.setattr(rail.httpx,"AsyncClient",Client)
    result=asyncio.run(rail.sncf_arrivals(48.8809,2.3553))
    assert result["status"]=="auth_error"
    assert "fake-test-token" not in str(result)
