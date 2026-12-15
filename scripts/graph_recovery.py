"""Observe a worker crash with real, supervisor-owned volatile graph resources."""
import asyncio
import json
import multiprocessing
import signal
from time import monotonic

from clausetrace.config import HOME
from scripts.isolation import instance, topics, require


def worker(connection, ready):
    # The only input is a disposable node allocated by the parent. No graph
    # token or source is passed on the command line or written to the report.
    try:
        result = asyncio.run(topics(connection, "The recipient may disclose the synthetic appendix to employees."))
        ready.send("topic:share" in result)
    finally:
        ready.close()
    signal.pause()


def interrupted_write(node):
    ctx=multiprocessing.get_context("spawn")
    parent, child=ctx.Pipe(duplex=False)
    job=ctx.Process(target=worker,args=(node,child))
    try:
        job.start()
        child.close()
        require(parent.poll(30) and parent.recv() is True,"Worker did not confirm the marker")
        require(job.is_alive(),"Worker exited early")
        job.kill()
        job.join(5)
        require(job.exitcode==-signal.SIGKILL,"Could not confirm the isolated worker crash")
    finally:
        try:
            if job.pid is not None and job.is_alive():
                job.kill()
                job.join(5)
            if job.pid is not None:
                require(job.exitcode is not None,"Worker exit could not be verified")
        finally:
            parent.close()
            child.close()
            if not job.is_alive():
                job.close()


async def run():
    HOME.mkdir(exist_ok=True,parents=True)
    async with instance() as b:
        baseline=await topics(b,"The recipient shall destroy the synthetic appendix.")
        require(bool(baseline) and "topic:share" not in baseline,"Wrong peer marker")
        async with instance() as a:
            require(a!=b and a[1]!=b[1],"Expected independent credentials")
            require(not await topics(a),"Worker graph is not fresh")
            interrupted_write(a)
            require("topic:share" in await topics(a),"Missing committed marker after worker crash")
            require(await topics(b)==baseline,"Worker changed peer")
            start=monotonic()
        disposal_ms=1000*(monotonic()-start)
        require(await topics(b)==baseline,"Disposing A changed peer")
        async with instance() as c:
            require(c[1] not in (a[1],b[1]),"Reused credential")
            require(not await topics(c),"New graph contains old links")
        require(await topics(b)==baseline,"Disposing C changed peer")
    return {"scope":"isolated synthetic graph client crash after committed insert",
            "worker_exit":"SIGKILL","marker_visible_before_disposal":True,
            "sibling_unchanged":True,"fresh_node_empty":True,"credentials_distinct":True,
            "owned_containers_and_key_paths_removed":True,"node_a_disposal_ms":disposal_ms}


if __name__=="__main__":
    print(json.dumps(asyncio.run(run()),indent=2))
