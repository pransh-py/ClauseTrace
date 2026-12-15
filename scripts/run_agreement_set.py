"""Collect fresh, sealed public agreement responses. Never read gold labels during selection."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from scripts.package import entries
from scripts.review_agreements import payload, session


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stamp():
    return datetime.now(timezone.utc).isoformat()


def inventory():
    return {k: sha(d) for k, d in entries(True)}


def collect(plan_path, source, folder, port=8047, lock=None):
    data = plan_path.read_bytes()
    plan = json.loads(data)
    expected = inventory()
    code = json.dumps(expected, sort_keys=True, indent=2).encode()
    if lock and sha(code) != lock:
        raise ValueError("The source inventory differs from the locked revision")
    names = set()
    tasks = []
    root = source.resolve()
    for c in plan["cases"]:
        name = c["id"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", name) or name in names:
            raise ValueError("Invalid case ID")
        names.add(name)
        paths = []
        for d in c["sources"]:
            file = (root / d["file"]).resolve()
            if not file.is_relative_to(root) or sha(file.read_bytes()) != d["sha256"]:
                raise ValueError("Source mismatch")
            paths.append(file)
        questions = [(q["task"], q["question"]) for q in c["questions"]]
        if [task for task, _ in questions] != ["amendment", "control"]:
            raise ValueError("Expected two questions")
        tasks.append(
            (name, paths, questions, [date.fromisoformat(d["date"]) for d in c["sources"][1:]])
        )
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    (folder / "plan.json").write_bytes(data)
    (folder / "frozen-code.json").write_bytes(code)
    raw = folder / "raw"
    raw.mkdir(mode=0o700)

    def save(file, x):
        with (raw / file).open("x") as f:
            json.dump(x, f, ensure_ascii=False, indent=1)

    for n, (name, paths, questions, dates) in enumerate(tasks, 1):
        if inventory() != expected:
            raise ValueError("The build changed")
        meta = dict(matter=name, started=stamp(), plan=sha(data), code=sha(code))
        save(name + ".start.json", meta)
        run = dict(**meta, calls=[], closed=False)
        print(n, name, meta["started"], flush=True)
        try:
            with session(port) as send:

                def request(op, **params):
                    started = time.perf_counter()
                    try:
                        reply = send(**params)
                    except Exception as e:
                        reply = dict(error=type(e).__name__)
                    duration = round(time.perf_counter() - started, 4)
                    row = dict(op=op, at=stamp(), seconds=duration, ok="error" not in reply)
                    save(name + "." + op + ".json", dict(**row, reply=reply))
                    run["calls"].append(row)
                    print(name, op, duration, "ok" if row["ok"] else reply["error"], flush=True)
                    return reply

                state = request("upload", documents=payload(paths))
                if "error" not in state:
                    for task, q in questions:
                        request(task, question=q, mode="question")
                    # All questions finish before any reference date enters the service.
                    when = max(dates)
                    request("before", as_of=(when - timedelta(days=1)).isoformat())
                    request("on", as_of=when.isoformat())
                    other = set(dates)
                    for z in state["changes"]:
                        if z.get("operative_date"):
                            other.add(date.fromisoformat(z["operative_date"]))
                    for day in sorted(other - {when}):
                        request("prior-" + str(day), as_of=(day - timedelta(days=1)).isoformat())
                        request("start-" + str(day), as_of=day.isoformat())
            run["closed"] = True
        except Exception as exc:
            run["session_error"] = type(exc).__name__
        run["ended"] = stamp()
        save(name + ".end.json", run)
    if inventory() != expected:
        raise ValueError("The build changed")
    save("hashes.json", {f.name: sha(f.read_bytes()) for f in sorted(raw.glob("*.json"))})
    print(
        "COMPLETE", stamp(), "raw evidence SHA-256", sha((raw / "hashes.json").read_bytes()), flush=True
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ["plan", "sources", "folder"]:
        parser.add_argument(key, type=Path)
    parser.add_argument("--port", type=int, default=8047)
    parser.add_argument("--lock")
    opts = parser.parse_args()
    collect(opts.plan, opts.sources, opts.folder, opts.port, opts.lock)
