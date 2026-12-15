"""Compare identical warm inference and revocation on a disposable graph and app."""
import asyncio
from pathlib import Path
import os,secrets,socket,subprocess,sys,tempfile,time
import httpx

root=Path(os.environ.get("CT_HOME",".runtime")).resolve()
base="http://127.0.0.1:8037"
claim="Either party may terminate this MNDA for any or no reason upon written notice to the other party."
async def probe(server):
    async with httpx.AsyncClient(base_url=base,headers={"X-ClauseTrace":"1"},timeout=45) as a, httpx.AsyncClient(base_url=base,headers={"X-ClauseTrace":"1"},timeout=45) as b:
        for _ in range(60):
            if server.poll() is not None:
                raise RuntimeError("Isolated app did not start")
            try:
                if (await a.get("/")).status_code==200: break
            except httpx.HTTPError: pass
            await asyncio.sleep(.25)
        else:
            raise TimeoutError("Isolated app unavailable")
        for c in (a,b):
            s=await c.post("/api/session",json={})
            s.raise_for_status()
            c.headers["X-Review-ID"]=s.json()["generation"]
        data={"version":1,"action":"claim","claim":claim,"corpus":"commonpaper"}
        warm=await a.post("/api/change",json=data)
        warm.raise_for_status()
        assert len(warm.json()["result"]["contexts"])==3
        await asyncio.sleep(3.1)
        async def timed(c,method,url,**more):
            t=time.perf_counter()
            response=await c.request(method,url,**more)
            return response,1000*(time.perf_counter()-t)
        pending=asyncio.create_task(timed(a,"POST","/api/change",json=data))
        await asyncio.sleep(.50)
        assert not pending.done()
        (status,sm),(end,em)=await asyncio.gather(timed(b,"GET","/api/status"),timed(a,"DELETE","/api/session"))
        response,cm=await pending
        later=await a.get("/api/status")
        await b.delete("/api/session")
        print("Public NDA  /  three model readings  /  concurrent requests at +500 ms")
        print(f"Other session  GET status     HTTP {status.status_code}      {sm:8.1f} ms")
        print(f"Active tab     DELETE session HTTP {end.status_code}      {em:8.1f} ms")
        print(f"In-flight      POST claim     HTTP {response.status_code}      {cm:8.1f} ms")
        print(f"Claim returned an answer: {'yes' if 'result' in response.json() else 'no'}     Next session check: HTTP {later.status_code}")
        assert (status.status_code,end.status_code,response.status_code,later.status_code)==(200,200,401,401)
        assert "result" not in response.json()
        assert max(sm,em)<500

if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="revocation-",dir=root) as folder:
        home=Path(folder)
        name="ct-probe-"+secrets.token_hex(7)
        env={**os.environ,"CT_HOME":folder,"CT_MODELS":str(root/"models"),"CT_GRAPH_PORT":"17693","COMPOSE_PROJECT_NAME":name}
        def run(*cmd): subprocess.run(cmd,check=True,env=env,timeout=100,stdout=sys.stderr)
        for port in [8037,17693]:
            with socket.socket() as s: s.bind(("127.0.0.1",port))
        app=None
        try:
            run(sys.executable,"-m","clausetrace.prepare","--token-only")
            (home/"sources").mkdir()
            (home/"sources/Mutual-NDA.md").write_bytes((root/"sources/Mutual-NDA.md").read_bytes())
            run("docker","compose","up","-d")
            run(sys.executable,"-m","clausetrace.health")
            app=subprocess.Popen([sys.executable,"-m","uvicorn","clausetrace.web:app","--host","127.0.0.1","--port","8037","--no-access-log"],env=env,stdout=sys.stderr)
            asyncio.run(probe(app))
        finally:
            if app is not None:
                app.terminate()
                try: app.wait(35)
                except subprocess.TimeoutExpired: app.kill();app.wait()
            run("docker","compose","down","--volumes")
