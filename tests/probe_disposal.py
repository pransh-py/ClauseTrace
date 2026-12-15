"""Local synthetic API probe. No connection to a user's browser, model or graph."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch

from fastapi.testclient import TestClient

from clausetrace import web
from tests.test_sessions import FakeLedger, NoModelEngine, start, change, session_for


def simulate():
    entered, release = Event(), Event()

    class ProbeEngine(NoModelEngine):
        async def setup(self):
            self.encoder = self.answerer = object()

        async def index(self, doc):
            self.doc_id = doc["id"]

        async def ask(self, did, claim, arm):
            if claim == "Queued synthetic statement":
                entered.set()
                if not release.wait(5):
                    raise TimeoutError
            return dict(label="NOT_A_LABEL", retrieved=[0], cited=[0], source_tokens=8,
                        cost_usd=0, attempts=[{"retrieval_ms":.1,"inference_ms":1.2}],
                        path=[{"span":0,"via":"rrf","rank":1}])

    with (patch.object(web, "DealLedger", FakeLedger), patch.object(web, "Engine", ProbeEngine),
          TestClient(web.app) as client):
        print("ClauseTrace    /    Local API    /    Synthetic data only")
        print()
        _, headers = start(client)
        invalid = change(client, headers, 1, "claim", claim="Malformed synthetic statement")
        print("POST /api/change    model returns NOT_A_LABEL")
        print("HTTP", invalid.status_code, invalid.json().get("detail", ""))
        print("Label sent to browser:", invalid.json().get("result", {}).get("label"))
        print()
        client.cookies.clear()
        _, headers = start(client)
        state = web.app.state
        state.next_ask = 0
        s = session_for(client)
        assert change(client, headers, 1, "add", entry={"recipient":"Fictional Example",
                      "file":"Example.txt","role":"other","date_on":"2014-07-03"}).status_code == 200
        assert change(client, headers, 2, "apply", evidence={"consent":["A06"]}).status_code == 200
        assert change(client, headers, 3, "notice", event_id="example",
                      event_date="2017-02-09").status_code == 200
        print("DELETE /api/session    one model request still running")
        def snapshot():
            return f"rows={len(s.rows)}  revisions={len(s.history)}  notices={len(s.tasks)}  consents={len(s.base.consent)}"
        with ThreadPoolExecutor(max_workers=1) as pool:
            job = pool.submit(change, client, headers, 4, "claim", claim="Queued synthetic statement")
            try:
                assert entered.wait(3)
                print("Before deletion:  ", snapshot())
                ended = client.delete("/api/session", headers=headers)
                print("HTTP", ended.status_code, "ended =", ended.json()["ended"], "  pending =", not job.done())
                print("Retained object:  ", snapshot())
            finally:
                release.set()
            done = job.result(timeout=4)
        print("Late response:     HTTP", done.status_code, "  result returned =", "result" in done.json())


if __name__ == "__main__":
    simulate()
