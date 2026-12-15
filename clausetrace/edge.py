"""Single public-demo origin behind a loopback cloudflared HTTPS tunnel."""
from collections import deque
from hashlib import blake2b
from ipaddress import ip_address
import secrets
import time

from starlette.requests import Request
from starlette.responses import JSONResponse

from .web import app as origin, COOKIE


class DemoGateway:
    def __init__(self, inner):
        self.inner = inner
        self.key = secrets.token_bytes(32)
        self.rates = {}
        self.next_cleanup = 0

    def admit(self, visitor, creating):
        now = time.monotonic()
        if now >= self.next_cleanup:
            self.rates = {k:v for k,v in self.rates.items() if v and v[-1]>now-60}
            self.next_cleanup = now+60
        for kind, limit in (("write",80),("new",8)):
            if kind=="new" and not creating:
                continue
            k=(visitor,kind)
            if k not in self.rates and len(self.rates)>=2500:
                return False
            calls = self.rates.setdefault(k,deque())
            while calls and calls[0]<=now-60:
                calls.popleft()
            if len(calls)>=limit:
                return False
            calls.append(now)
        return True

    async def __call__(self,scope,receive,send):
        if scope["type"]!="http":
            return await self.inner(scope,receive,send)

        async def refuse(status,message):
            await JSONResponse({"detail":message},status,headers={"Cache-Control":"no-store"})(scope,receive,send)

        req = Request(scope)
        try:
            if not req.client or not ip_address(req.client.host).is_loopback:
                raise ValueError
            client = ip_address(req.headers.get("cf-connecting-ip",""))
            if req.headers.get("x-forwarded-proto")!="https":
                raise ValueError
        except ValueError:
            return await refuse(403,"Open the HTTPS demo URL.")
        path=scope["path"]
        if (path not in ("/", "/api/overview", "/api/session", "/api/change", "/api/status",
                         "/workspace/brief.js", "/workspace/brief.css",
                         "/workspace/review.js", "/workspace/counsel.js")
                and not path.startswith("/assets/")):
            return await refuse(404,"Unknown page.")
        if req.method=="POST":
            sessions=getattr(getattr(self.inner,"state",None),"sessions",{})
            creating=path=="/api/session" and req.cookies.get(COOKIE) not in sessions
            visitor=blake2b(client.packed,key=self.key,digest_size=16).digest()
            if not self.admit(visitor,creating):
                return await refuse(429,"Demo limit reached. Wait a minute and retry.")
            if creating and len(sessions)>=100:
                return await refuse(429,"All demo sessions are busy. Please retry shortly.")
        await self.inner({**scope,"scheme":"https"},receive,send)


app=DemoGateway(origin)
