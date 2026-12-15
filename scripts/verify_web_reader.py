"""Seal first attempts on public uploads separately from checking evidence anchors."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path

from clausetrace.agreements import read_sources
from clausetrace.config import MODELS
from clausetrace.web_reader import verify_sources
from scripts.review_agreements import payload, session

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def write(path, data):
    with path.open("x") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, allow_nan=False)
        f.write("\n")


def revision():
    paths = [
        "Makefile",
        "compose.yaml",
        "requirements*.txt",
        "clausetrace/*.py",
        "clausetrace/workspace/agreements.*",
        "clausetrace/workspace/impact.*",
        "benchmark/evidence/*.py",
        "benchmark/evidence/*.json",
        "scripts/verify_web_reader.py",
        "scripts/review_agreements.py",
        "tests/test_web_reader.py",
        "tests/upload-reader.cjs",
    ]
    files = {
        str(f.relative_to(ROOT)): digest(f)
        for pattern in paths
        for f in sorted(ROOT.glob(pattern))
        if f.is_file()
    }
    files["scope.npz"] = digest(MODELS / "scope-v2" / "scope.npz")
    fingerprint = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    return dict(sha256=fingerprint, files=files)


def validate(answer, state, docs, checkpoint):
    meta = answer["reader"]
    if (
        meta["method"] != "evidence-v2"
        or meta["checkpoint_sha256"] != checkpoint
        or answer["as_of"] != state["as_of"]
    ):
        raise ValueError("Reader or date mismatch")
    for note in answer.get("review_excerpts", []):
        doc = docs[note["file"] - 1]
        if not any(
            c["id"] == note["id"]
            and c["doc"] + 1 == note["file"]
            and c["status"] == "review"
            and c["start"] == note["start"]
            and c["end"] == note["end"]
            for c in state["clauses"]
        ):
            raise ValueError("Missing review source")
        if doc.text[note["start"] : note["end"]] != note["text"]:
            raise ValueError("Unconfirmed quote changed")
    if answer["selection"] == "needs_review":
        if not answer["review_excerpts"] or answer["citations"] or answer["selected"]:
            raise ValueError("Unconfirmed edit passed off as an answer")
        return 0
    if answer["selection"] == "abstained":
        if answer["citations"] or answer["selected"]:
            raise ValueError("Abstention has a direct answer")
        return 0
    citations = answer["citations"]
    if (
        not citations
        or not answer["answer"].strip()
        or answer["answer"] not in "\n\n".join(r["text"] for r in citations)
    ):
        raise ValueError("Answer is not bound to the citations")
    count = 0
    for r in citations:
        verify_sources(r, state)
        for p in r["sources"]:
            if (
                docs[p["file"] - 1].text[p["start"] : p["end"]] != p["text"]
                or p["id"] not in r["path"]["via"]
            ):
                raise ValueError("Offset or path mismatch")
            count += 1
    return count


def attempt(case, base, port, checkpoint):
    paths = []
    for source in case["sources"]:
        path = (base / source["file"]).resolve()
        if not path.is_relative_to(base) or digest(path) != source["sha256"]:
            raise ValueError("Public input changed")
        paths.append(path)
    answers = []
    record = dict(id=case["id"], answers=answers, closed=False)
    try:
        with session(port) as send:
            files = payload(paths)
            start = time.monotonic()
            state = send(documents=files)
            record.update(
                upload_seconds=time.monotonic() - start,
                documents=state["documents"],
                warnings=state["warnings"],
                relationships=state["relationships"],
                changes=[
                    {
                        k: c[k]
                        for k in ("instruction", "kind", "date", "target", "status")
                    }
                    for c in state["changes"]
                ],
            )
            docs = read_sources(files).docs
            today = state["as_of"]
            for query in case["questions"]:
                day = query.get("as_of") or today
                row = dict(id=query["id"], kind=query["kind"], as_of=day)
                answers.append(row)
                start = time.monotonic()
                try:
                    answer = send(
                        question=query["question"], mode="question", as_of=day
                    )
                    row["seconds"] = time.monotonic() - start
                    state = answer.pop("snapshot", state)
                    row["response"] = answer
                    if day != state["as_of"]:
                        raise ValueError("Wrong snapshot")
                    row["verified_fragments"] = validate(
                        answer, state, docs, checkpoint
                    )
                except Exception as exc:
                    row["error"] = f"{type(exc).__name__} {exc}"
        record["closed"] = True
    except Exception as exc:
        record["error"] = f"{type(exc).__name__} {exc}"
    return record


def cases(plan):
    data = read(plan)
    return data if isinstance(data, list) else data["cases"]


def collect(plan, gold, out, port):
    out.mkdir(parents=True, exist_ok=False)
    rev = revision()
    lock = dict(
        revision=rev,
        plan=digest(plan),
        gold=digest(gold),
        start=datetime.now(UTC).isoformat(),
    )
    write(out / "lock.json", lock)
    print("Locked", rev["sha256"], flush=True)
    results = {}
    for index, case in enumerate(cases(plan), 1):
        if revision() != rev:
            raise ValueError("Code changed during run")
        record = attempt(case, plan.parent.resolve(), port, rev["files"]["scope.npz"])
        path = out / f"attempt-{index:02}.json"
        write(path, record)
        results[path.name] = digest(path)
        print(
            index,
            len(record["answers"]),
            "responses, closed",
            record["closed"],
            "errors",
            int("error" in record) + sum("error" in r for r in record["answers"]),
            flush=True,
        )
    if (
        revision() != rev
        or digest(plan) != lock["plan"]
        or digest(gold) != lock["gold"]
    ):
        raise ValueError("Code or inputs changed")
    write(
        out / "seal.json",
        dict(
            attempts=results,
            lock=digest(out / "lock.json"),
            end=datetime.now(UTC).isoformat(),
        ),
    )
    print("Seal", digest(out / "seal.json"))


def norm(value):
    return re.sub(r"[\W_]+", " ", value.casefold()).strip()


def audit(plan, gold, out):
    seal = read(out / "seal.json")
    lock = read(out / "lock.json")
    if (
        seal["lock"] != digest(out / "lock.json")
        or lock["plan"] != digest(plan)
        or lock["gold"] != digest(gold)
        or len(seal["attempts"]) != len(cases(plan))
        or any(digest(out / name) != sha for name, sha in seal["attempts"].items())
    ):
        raise ValueError("Inputs or predictions changed")
    labels = read(gold)["cases"]
    for case, name in zip(cases(plan), seal["attempts"], strict=True):
        record = read(out / name)
        if record["id"] != case["id"]:
            raise ValueError("Mismatched attempt")
        for q in case["questions"]:
            row = next((r for r in record["answers"] if r["id"] == q["id"]), {})
            response = row.get("response", {})
            evidence = labels[case["id"]][q["id"]]["evidence"]
            parts = [p for r in response.get("citations", []) for p in r["sources"]]
            matched = [
                any(
                    case["sources"][p["file"] - 1]["file"] == e["file"]
                    and norm(e["quote"]) in norm(p["text"])
                    for p in parts
                )
                for e in evidence
            ]
            print(
                case["id"],
                q["id"],
                response.get("selection", "error"),
                row.get("verified_fragments", "error"),
                "fragments,",
                sum(matched),
                "/",
                len(evidence),
                "same-file literal anchors",
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["collect", "audit"])
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8047)
    args = parser.parse_args()
    if args.phase == "collect":
        collect(args.plan, args.gold, args.output, args.port)
    else:
        audit(args.plan, args.gold, args.output)


if __name__ == "__main__":
    main()
