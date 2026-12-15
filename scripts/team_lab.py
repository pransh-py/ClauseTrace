"""Local application exercise with overlapping fictional request identifiers."""
import argparse
import asyncio
from contextlib import AsyncExitStack
from pathlib import Path
from statistics import median
from time import perf_counter
import json
import os
import socket
import sys
import tempfile

import httpx

from clausetrace.config import HOME
from clausetrace.exhibits import BY_KEY
from scripts.isolation import instance, require

N = 6
ROUNDS = 17


def facts(i, turn):
    mask = (i + turn) % 8
    return dict(closing=bool(mask & 1), purpose=["A06"] if mask & 2 else [],
                consent=["A06"] if mask & 4 else [])


def check_note(note, who, entry, evidence, version):
    rows = note["requests"]
    require(len(rows)==6 and rows[-1]["id"]=="A06", "Unexpected request queue")
    current = rows[-1]
    require(current["recipient"]==who and current["file"]==entry["file"], "Session facts crossed")
    require(note["version"]==version and not note["preview"] and note["trial"]==evidence,
            "Evidence state drifted")
    category = entry["role"]=="lender" or (entry["role"]=="purchaser" and
               entry["date_on"]=="2014-07-03" and evidence["closing"])
    ready = bool(evidence["consent"] or (category and evidence["purpose"]))
    require(current["group"]==("ready" if ready else "missing"),"Incorrect file outcome")
    require(rows[4]["group"]=="history" and rows[3]["group"]=="ready", "Shared example drift")
    refs = note["citations"]
    for row in rows:
        for step in row["steps"] + row["alternative_steps"]:
            ref = step["ref"]
            require(type(ref) is int and 1<=ref<=len(refs), "Broken citation")
            cite = refs[ref-1]
            source = BY_KEY[cite["key"]]
            begin, end = cite["range"]
            require(cite["version"] and cite["digest"]==source.record()["digest"] and
                    source.text[begin:end]==cite["text"]==source.fragments[cite["part"]] and
                    cite["url"]==source.url, "Missing quote provenance")


async def exercise(url, gap):
    states = {}
    times = []
    revoked = 0
    begin = perf_counter()

    async def post(user, action, expected=200, **data):
        client, version = user["client"], user["version"]
        res = await client.post("/api/change",json={"version":version,"action":action,**data})
        require(res.status_code==expected, f"Unexpected {action} status {res.status_code}")
        if expected!=200:
            require("brief" not in res.json() and "rows" not in res.json(),"Invalid response disclosed a review")
        return res.json()

    async with AsyncExitStack() as stack:
        async def start(i, epoch):
            c = await stack.enter_async_context(httpx.AsyncClient(
                base_url=url,headers={"X-ClauseTrace":"1"},trust_env=False,timeout=15))
            init = (await c.post("/api/session",json={})).raise_for_status().json()
            require(len(init["rows"])==5 and not init["history"] and init["version"]==1, "Dirty start")
            c.headers["X-Review-ID"] = init["generation"]
            who = f"Fictional {i} round {epoch}"
            entry = dict(recipient=who,file="Synthetic file "+who,
                       role=("purchaser","lender","other")[i%3],
                       date_on="2014-07-03" if i%2 else "2014-07-02",purpose="unknown")
            user = dict(client=c,version=1,who=who,entry=entry,base=init["evidence"])
            result = await post(user,"add",entry=entry)
            require(result["added"]=="A06" and result["version"]==2,"Request creation failed")
            user["version"]=2
            states[i]=user

        async def close(i):
            nonlocal revoked
            user = states.pop(i)
            client = user["client"]
            cookie = client.cookies.get("ct_session")
            require(bool(cookie), "Missing session")
            res = await client.delete("/api/session")
            require(res.status_code==200,"Ending failed")
            # Challenge the server with both original values after explicit revocation.
            client.cookies.set("ct_session",cookie)
            await post(user,"brief",expected=401,evidence=user["base"])
            client.cookies.clear()
            revoked += 1

        async def reviewer(i, turn):
            user = states[i]
            proposal = facts(i,turn)
            result = await post(user,"apply",evidence=proposal)
            changed = proposal!=user["base"]
            if changed:
                await post(user,"brief",expected=409,evidence=proposal)
                user["version"]+=1
            require(result["version"]==user["version"],"Revision mismatch")
            user["base"]=proposal
            t0=perf_counter()
            output=await post(user,"brief",evidence=proposal)
            times.append(1000*(perf_counter()-t0))
            check_note(output["brief"],user["who"],user["entry"],proposal,user["version"])

        await asyncio.gather(*(start(i,0) for i in range(N)))
        schedule = perf_counter()
        for turn in range(ROUNDS):
            await asyncio.sleep(max(0, schedule+turn*gap-perf_counter()))
            if turn==8:
                await asyncio.gather(*(close(i) for i in range(0,N,2)))
                await asyncio.gather(*(start(i,1) for i in range(0,N,2)))
            await asyncio.gather(*(reviewer(i,turn) for i in range(N)))
            print(json.dumps(dict(round=turn+1,seconds=round(perf_counter()-begin,2),notes=len(times),
                                  revoked=revoked)),flush=True)
        await asyncio.gather(*(close(i) for i in range(N)))
    return dict(scope="local synthetic handoff, no model",reviewers=N,rounds=ROUNDS,
                seconds=round(perf_counter()-begin,2),notes=len(times),ended=revoked,
                median_note_ms=round(median(times),2),max_note_ms=round(max(times),2))


async def run(gap):
    HOME.mkdir(exist_ok=True,parents=True)
    async with instance() as (uri, token):
        with tempfile.TemporaryDirectory(dir=HOME,prefix="team-lab-") as root, socket.socket() as sock:
            key=Path(root)/"graph-token"
            key.touch(mode=0o600)
            key.write_text(token+"\n")
            sock.bind(("127.0.0.1",0))
            sock.listen(32)
            url="http://127.0.0.1:"+str(sock.getsockname()[1])
            env={**os.environ,"CT_HOME":root,"CT_GRAPH_PORT":uri.rsplit(":",1)[1]}
            server=await asyncio.create_subprocess_exec(
                sys.executable,"-m","uvicorn","clausetrace.web:app","--fd",str(sock.fileno()),
                "--no-access-log","--log-level","error",pass_fds=(sock.fileno(),),env=env)
            sock.close()
            try:
                async with httpx.AsyncClient(base_url=url,timeout=30,trust_env=False) as probe:
                    (await probe.get("/")).raise_for_status()
                result=await exercise(url,gap)
            finally:
                if server.returncode is None:
                    server.terminate()
                    try:
                        await asyncio.wait_for(server.wait(),15)
                    except TimeoutError:
                        server.kill()
                        await server.wait()
    print(json.dumps(result),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quick",action="store_true",help="Same cases with no minute-long intervals")
    asyncio.run(run(0 if parser.parse_args().quick else 60))
