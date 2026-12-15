"""Inject inconsistent database replies into the public workspace, off-network."""
from copy import deepcopy
import json
from types import SimpleNamespace as Result
from unittest.mock import patch, MagicMock

from fastapi.testclient import TestClient

from clausetrace.exhibits import DealExtractor, DealLedger
from clausetrace import web
from tests.test_sessions import NoModelEngine, WRITE


class ScratchGraph:
    def __init__(self):
        self.rows = []
        self.insert = self
        self.inconsistent_role = False

    async def initialize(self):
        pass

    async def close(self):
        pass

    async def text(self, text, source_id):
        extracted = await DealExtractor().extract(Result(text=text))
        relations = []
        for r in extracted.relations:
            rid = f"local-{len(self.rows)}"
            row = dict(src=r.from_entity, rel=r.type, dst=r.to_entity, rid=rid)
            meta = deepcopy(r.properties)
            payload = dict(id=rid, ns="disposable", revision=1, is_current=True,
                           properties_json=json.dumps(meta))
            self.rows.append(dict(row, payload=json.dumps(payload)))
            relations.append(Result(id=rid, revision=1, properties=meta, from_entity=r.from_entity,
                                    type=r.type, to_entity=r.to_entity))
        return Result(source_version=1, relations=relations)

    async def run_cypher(self, query, args):
        if "predecessor" not in query:
            return Result(rows=deepcopy(self.rows))
        if self.inconsistent_role and args["rel"]=="REQUIRES":
            return Result(rows=[dict(predecessor="role:lender")])
        return Result(rows=[dict(predecessor=r["src"]) for r in self.rows
                            if r["dst"] in args["targets"] and r["rel"]==args["rel"]])


class ScratchLedger(DealLedger):
    def __init__(self):
        with (patch("clausetrace.exhibits.SelfGraph",return_value=ScratchGraph()),
              patch("clausetrace.exhibits.HydraDBStore"),
              patch("clausetrace.exhibits.HOME", MagicMock())):
            super().__init__()
        self.ns="disposable"


def corrupt(graph, case):
    row = next(r for r in graph.rows if r["dst"]=="gate:closing")
    payload = json.loads(row["payload"])
    props = json.loads(payload["properties_json"])
    if case=="recipient changed":
        row["src"]="role:lender"
    elif case=="other excerpt":
        other=next(r for r in graph.rows if r["src"]=="gate:closing")
        props=json.loads(json.loads(other["payload"])["properties_json"])
    elif case=="invalid part":
        props["part"]=-1
    elif case=="duplicate":
        graph.rows.append(deepcopy(row))
    elif case=="revised":
        payload["revision"]+=1
    elif case=="different id":
        payload["id"]="a-different-relation"
    elif case=="other namespace":
        payload["ns"]="other"
    elif case=="withdrawn":
        payload["is_current"]=False
    elif case=="spoofed properties":
        props["rel"]="NO_CONDITION"
    elif case=="boolean offset":
        props["start"]=False
    elif case=="reverse role":
        graph.inconsistent_role=True
    else:
        raise ValueError("Unknown case")
    payload["properties_json"]=json.dumps(props)
    row["payload"]=json.dumps(payload)


def check():
    with patch.object(web, "DealLedger", ScratchLedger), patch.object(web, "Engine", NoModelEngine):
        with TestClient(web.app) as client:
            graph=web.app.state.ledger.graph
            clean=deepcopy(graph.rows)
            for case in ("original","recipient changed","other excerpt","invalid part","duplicate",
                         "revised","different id","other namespace","withdrawn","spoofed properties",
                         "boolean offset","reverse role","restored"):
                graph.rows=deepcopy(clean)
                graph.inconsistent_role=False
                if case not in ("original","restored"):
                    corrupt(graph,case)
                response=client.post("/api/overview",headers=WRITE,json={})
                result=response.json()
                yield case,response.status_code,len(result.get("rows",[]))


def test_stale_or_inconsistent_links_withhold_all_results():
    results=list(check())
    assert results[0]==("original",200,5)
    assert results[-1]==("restored",200,5)
    assert all((status,count)==(503,0) for case,status,count in results[1:-1]),results


if __name__=="__main__":
    print("POST /api/overview    |   disposable graph adapter")
    for case,status,count in check():
        print(f"{case:22} HTTP {status}    {count} decisions")
