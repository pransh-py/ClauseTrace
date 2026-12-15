from starlette.responses import JSONResponse
from starlette.testclient import TestClient

from clausetrace.edge import DemoGateway


async def origin(scope, receive, send):
    response=JSONResponse({"scheme":scope["scheme"]})
    response.set_cookie("ct_session","demo",secure=scope["scheme"]=="https")
    await response(scope, receive, send)


def test_origin_accepts_only_proxy_https_and_rates_session_creation():
    c=TestClient(DemoGateway(origin),client=("127.0.0.1",1122))
    headers={"x-forwarded-proto":"https","cf-connecting-ip":"192.0.2.1"}
    assert c.get("/").status_code==403
    assert c.get("/",headers={**headers,"x-forwarded-proto":"http"}).status_code==403
    result=c.post("/api/session",headers=headers,json={})
    assert result.status_code==200 and result.json()["scheme"]=="https"
    assert "Secure" in result.headers["set-cookie"]
    for _ in range(7):
        assert c.post("/api/session",headers=headers,json={}).status_code==200
    assert c.post("/api/session",headers=headers,json={}).status_code==429
    assert c.post("/api/session",headers={**headers,"cf-connecting-ip":"192.0.2.2"},json={}).status_code==200
    assert c.delete("/api/session",headers=headers).status_code==200
    assert c.get("/benchmark/results",headers=headers).status_code==404


def test_headers_cannot_impersonate_local_tunnel():
    c=TestClient(DemoGateway(origin),client=("192.0.2.5",1234))
    res=c.get("/",headers={"x-forwarded-proto":"https","cf-connecting-ip":"192.0.2.5"})
    assert res.status_code==403


def resources():
    from html.parser import HTMLParser
    from clausetrace.edge import app

    files=set()

    class Linked(HTMLParser):
        def handle_starttag(self, tag, attrs):
            values=dict(attrs)
            if tag in ("script","link"):
                files.add(values.get("src",values.get("href")))

    c=TestClient(app, client=("127.0.0.1",1122),
                 headers={"x-forwarded-proto":"https","cf-connecting-ip":"192.0.2.1"})
    desk=c.get("/?view=desk")
    assert desk.status_code==200
    Linked().feed(desk.text)
    return {path:c.get(path) for path in sorted(files | {"/workspace/unknown.js"})}


def test_workspace_asset_paths_reachable_through_gateway():
    items=resources()
    assert items.pop("/workspace/unknown.js").status_code==404
    assert items["/workspace/brief.js"].headers["content-type"].split(";")[0] in (
        "application/javascript","text/javascript")
    assert items["/workspace/brief.css"].headers["content-type"].startswith("text/css")
    assert all(r.status_code==200 and r.content for r in items.values())


if __name__=="__main__":
    print("GET /?view=desk   |   isolated HTTPS gateway adapter")
    for path,r in resources().items():
        print(f"{path:35} HTTP {r.status_code}   {r.headers['content-type'].split(';')[0]}")
