"""Disposable lab only. The only inputs are built-in synthetic sentences."""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import secrets
import socket
import subprocess
import tempfile

from selfgraph import SelfGraph, HydraDBStore
from clausetrace.config import GRAPH_IMAGE, HOME
from clausetrace.graph import ClauseExtractor


def docker(*args):
    return subprocess.run(["docker",*args],check=True,capture_output=True,text=True,timeout=90).stdout.strip()


def require(condition, explanation):
    if not condition:
        raise RuntimeError(explanation)


@asynccontextmanager
async def instance():
    """A new loopback node with a random credential and volatile graph storage."""
    name="ct-synthetic-"+secrets.token_hex(12)
    folder=Path(tempfile.mkdtemp(prefix="isolation-",dir=HOME))
    key=folder/"key"
    key.touch(mode=0o600)
    key.write_text(secrets.token_hex(32)+"\n")
    config={
        "GRAPH_USAGE_REPORT_ENABLED":"false","CLOUD_PROVIDER":"local","LOCAL_PATH":"/data",
        "GRAPH_NAMESPACE":"default","GRAPH_ID":"default","GRAPH_CELL_ID":"cell-0","GRAPH_CELLS":"cell-0",
        "GRAPH_NODE_ID":"node-0","GRAPH_ADVERTISED_BOLT_ADDR":"127.0.0.1:7687",
        "GRAPH_BOLT_NODE_ADDRESSES":"node-0=127.0.0.1:7687","GRAPH_AUTH_TOKEN_FILE":"/run/key",
        "GRAPH_ALLOW_PLAINTEXT":"true","GRAPH_WAL_FLUSH_INTERVAL_MS":"1"}
    env=[a for k,v in config.items() for a in ("-e",k+"="+v)]
    cid=None
    try:
        cid=docker("create","--name",name,"--label","clausetrace.lab="+name,
              "--read-only","--tmpfs","/data:rw,uid=10001,gid=10001,mode=0700,size=192m",
              "--tmpfs","/var/cache/slatedb:rw,uid=10001,gid=10001,mode=0700,size=128m",
              "--tmpfs","/tmp:rw,mode=1777,size=32m","--log-driver","none",
              "--mount","type=bind,src="+str(key)+",dst=/run/key,readonly",
              "-p","127.0.0.1::7687",*env,GRAPH_IMAGE)
        docker("start",cid)
        addr=docker("port",cid,"7687/tcp")
        require(addr.startswith("127.0.0.1:"),"Expected a loopback-only binding")
        for _ in range(120):
            try:
                with socket.create_connection(("127.0.0.1",int(addr.split(":")[-1])),timeout=.4):
                    break
            except OSError:
                await asyncio.sleep(.25)
        else:
            raise RuntimeError("Synthetic database unavailable")
        yield "bolt://"+addr,key.read_text().strip()
    finally:
        if cid:
            docker("rm","-f","-v",cid)
            require(not docker("ps","-a","--filter","id="+cid,"--format","{{.ID}}"),
                    "Disposable database cleanup pending")
        key.unlink(missing_ok=True)
        folder.rmdir()
        require(not folder.exists(),"Lab credential cleanup pending")


async def topics(instance, clause=None):
    uri,key=instance
    doc=None
    if clause:
        doc={"id":"same-document","text":clause,"spans":[[0,len(clause)]]}
    graph=SelfGraph(HydraDBStore(uri,auth=key),namespace="same_deal",extractor=ClauseExtractor(doc))
    try:
        await graph.initialize()
        if clause:
            await graph.insert.text(clause,source_id=doc["id"])
        result=await graph.run_cypher("MATCH (a:Entity)-[r:RELATES]->(b:Entity) "
             "WHERE a.ns = $n AND b.ns = $n AND r.ns = $n AND r.is_current = true "
             "RETURN b.sid AS topic",{"n":"same_deal"})
        return {row["topic"] for row in result.rows}
    finally:
        await graph.close()


async def lab():
    HOME.mkdir(parents=True,exist_ok=True)
    async with instance() as b:
        async with instance() as a:
            original=await topics(a,"The recipient may disclose the synthetic appendix to employees.")
            other=await topics(b,"The recipient shall destroy the synthetic appendix.")
            require("topic:share" in original and "topic:share" not in other and other,
                    "Two independent workspaces failed the marker check")
            require(await topics(a)==original,"Second workspace affected the first")
        require(await topics(b)==other,"Removing A changed B")
        async with instance() as c:
            require(not await topics(c),"Fresh workspace unexpectedly found old relations")
    print("PASS · session A removed · session B intact · fresh node empty · test containers and keys removed")


if __name__=="__main__":
    asyncio.run(lab())
