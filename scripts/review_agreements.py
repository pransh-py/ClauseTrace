"""Run an actual loopback upload, as-of query, and cleanup. No credentials or documents are written."""

import argparse
import base64
from contextlib import contextmanager
from pathlib import Path

import httpx


@contextmanager
def session(port):
    with httpx.Client(
        base_url=f"http://127.0.0.1:{port}/api/",
        headers={"x-clausetrace": "1"},
        timeout=135,
        trust_env=False,
    ) as client:
        start = client.post("agreements", json={})
        start.raise_for_status()
        client.headers["x-workspace"] = start.json()["key"]

        def request(**params):
            response = client.post("agreements", json=params)
            if response.status_code != 200:
                raise RuntimeError(response.json()["detail"])
            data = response.json()
            data.pop("key", None)
            return data

        try:
            yield request
        finally:
            closed = client.delete("agreements")
            if closed.status_code not in (200, 401) or client.get("agreements").status_code != 401:
                raise RuntimeError("Review cleanup could not be confirmed.")


def payload(paths):
    return [dict(name=p.name, data=base64.b64encode(p.read_bytes()).decode()) for p in paths]


def main():
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("files", type=Path, nargs="+", help="Original first, then amendments")
    cmd.add_argument("--port", type=int, default=8047)
    cmd.add_argument("--as-of")
    cmd.add_argument("--ask", action="append", default=[])
    cmd.add_argument("--claim", action="append", default=[])
    opt = cmd.parse_args()
    with session(opt.port) as send:
        state = send(documents=payload(opt.files), as_of=opt.as_of)
        print(len(state["clauses"]), "passages,", state["relationships"], "relationships")
        for doc in state["documents"]:
            print(doc["name"], doc["effective"], doc["basis"])
        for ch in state["changes"]:
            print(
                ch["date"],
                ch["kind"],
                ch["target"],
                ch["status"],
                ch["previous"],
                "->",
                ch["instruction"],
            )
        for note in state["warnings"]:
            print(note)
        for mode, questions in [("question", opt.ask), ("claim", opt.claim)]:
            for question in questions:
                result = send(question=question, mode=mode)
                print(result["label"], result["selected"], result["changes"])
                for row in state["clauses"]:
                    if row["id"] == result["selected"] or row["id"] in result["changes"]:
                        print(row["id"], row["text"])
    print("Closed. Session no longer accessible.")


if __name__ == "__main__":
    main()
