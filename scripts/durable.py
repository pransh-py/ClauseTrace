"""Verify graph readback across restart using a new, disposable Compose project."""
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile


def main():
    with tempfile.TemporaryDirectory(prefix="ct-restart-", dir=os.environ["CT_HOME"]) as directory:
        name="ct-restart-"+secrets.token_hex(12)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1",0))
            port=listener.getsockname()[1]
        env={**os.environ,"CT_HOME":directory,"CT_GRAPH_PORT":str(port),"COMPOSE_PROJECT_NAME":name}
        compose=["docker","compose","-p",name]
        def run(*args):
            subprocess.run(args,check=True,env=env,timeout=120)
        run(sys.executable,"-m","clausetrace.prepare","--token-only")
        try:
            run(*compose,"up","-d")
            run(sys.executable,"-m","clausetrace.health")
            run(sys.executable,"-m","scripts.durable","save")
            run(*compose,"restart","graph")
            run(sys.executable,"-m","clausetrace.health")
            run(sys.executable,"-m","scripts.durable","read")
        finally:
            run(*compose,"down","--volumes")


async def check(action):
    from clausetrace.exhibits import DealLedger
    import json
    p=Path(os.environ["CT_HOME"])/"review.json"
    ledger=DealLedger()
    try:
        if action=="save":
            await ledger.load()
            rows=await ledger.read()
            p.write_text(json.dumps({"namespace":ledger.ns,"versions":ledger.versions,"edges":rows,"expected":ledger.expected}))
        else:
            saved=json.loads(p.read_text())
            ledger.ns=saved["namespace"]
            ledger.expected=saved["expected"]
            ledger.versions=saved["versions"]
            await ledger.graph.initialize()
            actual=await ledger.read()
            if not actual or actual!=saved["edges"]:
                raise ValueError("Persisted edges or quotes changed")
            print("PASS · original typed edges, offsets and exhibit hashes after graph restart")
    finally:
        await ledger.close()


if __name__=="__main__":
    if len(sys.argv)==1:
        main()
    else:
        import asyncio
        asyncio.run(check(sys.argv[1]))
