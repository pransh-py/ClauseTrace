"""Paired NDA evidence diagnostic, isolated from the official ContractNLI harness.

The inference process receives only file bytes and ordinary questions. Score after
both arms finish. Keep the same primary selection and abstention logic in each arm.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import statistics
import subprocess
import sys
import time
import unicodedata
from collections import defaultdict
from pathlib import Path

from clausetrace.agreements import read_sources
from clausetrace.contract_reader import ContractReader
from scripts.review_agreements import payload


class DenseControl(ContractReader):
    """Cosine top eight. No state graph, term weighting or validity filtering."""

    def rank(self, question, state):
        from clausetrace.retrieval import PREFIX

        vector = self.encoder.encode([PREFIX + question])[0]
        scores = self.vectors @ vector
        indices = sorted(range(len(scores)), key=lambda i: -float(scores[i]))[:8]
        return [
            dict(id=c.id, doc=c.doc, text=c.text, status="source", path=[c.id])
            for i in indices
            for c in [state["source"][i]]
        ], defaultdict(list)


def dense_run(request):
    started = time.perf_counter()
    bundle = read_sources(request["documents"])
    reader = DenseControl(bundle)
    elapsed = time.perf_counter() - started
    state = dict(source=bundle.clauses, changes=[])
    results = []
    for question in request["questions"]:
        started = time.perf_counter()
        answer = reader.ask(question, state)
        results.append(dict(seconds=time.perf_counter() - started, reply=answer))
    return dict(
        index_seconds=elapsed,
        answers=results,
        source_hash=passage_hash([(c.id, c.doc, c.text) for c in bundle.clauses]),
    )


def passage_hash(rows):
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False).encode()).hexdigest()


def normalize(text):
    return (
        " " + " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKC", text).casefold())) + " "
    )


def coverage(rows, question, keys):
    texts = [
        normalize(rows[key]["text"])
        for key in keys
        if key and rows[key]["doc"] == question["evidence_document_index"]
    ]
    return all(any(normalize(phrase) in t for t in texts) for phrase in question["phrases"])


def collect(folder, root):
    control = folder / "vector"
    control.mkdir(mode=0o700)
    for case in json.loads((folder / "plan.json").read_bytes())["cases"]:
        files = []
        for d in case["sources"]:
            file = (root / d["file"]).resolve()
            if (
                not file.is_relative_to(root.resolve())
                or hashlib.sha256(file.read_bytes()).hexdigest() != d["sha256"]
            ):
                raise ValueError("Source manifest mismatch")
            files.append(file)
        request = dict(documents=payload(files), questions=[q["question"] for q in case["questions"]])
        name = case["id"]
        if not re.fullmatch(r"[\w-]+", name):
            raise ValueError("Invalid case ID")
        path = control / (name + ".json")
        with path.open("x") as stream:
            run = subprocess.run(
                [sys.executable, "-m", "scripts.compare_agreement_readers", "worker"],
                input=json.dumps(request),
                capture_output=True,
                text=True,
            )
            if run.returncode:
                result = dict(error="worker failure", answers=[])
            else:
                result = json.loads(run.stdout)
            json.dump(result, stream, indent=2)
        print(name, "vector", len(result["answers"]), "answers", flush=True)
    manifest = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in control.glob("*.json")}
    (control / "hashes.json").write_text(json.dumps(manifest, indent=2))


def score(folder):
    for sub in ("vector", "raw"):
        root = folder / sub
        hashes = json.loads((root / "hashes.json").read_bytes())
        if {
            f.name: hashlib.sha256(f.read_bytes()).hexdigest()
            for f in root.glob("*.json")
            if f.name != "hashes.json"
        } != hashes:
            raise ValueError("Changed prediction ledger")
    rows = []
    for c in json.loads((folder / "plan.json").read_bytes())["cases"]:
        name = c["id"]

        def graph(task):
            file = folder / "raw" / (name + "." + task + ".json")
            return json.loads(file.read_bytes()) if file.exists() else {}

        dense = json.loads((folder / "vector" / (name + ".json")).read_bytes())
        doc = graph("upload")
        passages = doc.get("reply", {}).get("clauses", [])
        if not passages:
            raise ValueError("No common passages for paired scoring")
        fingerprint = passage_hash([(p["id"], p["doc"], p["text"]) for p in passages])
        if dense.get("answers") and dense.get("source_hash") != fingerprint:
            raise ValueError("Reader input inconsistency")
        idx = {p["id"]: p for p in passages}
        for i, q in enumerate(c["questions"]):
            pair = dict(id=name, task=q["task"])
            for arm, record, setup in (
                ("graph", graph(q["task"]), doc.get("seconds")),
                (
                    "vector",
                    dense["answers"][i] if dense.get("answers") else {},
                    dense.get("index_seconds"),
                ),
            ):
                reply = record.get("reply", {})
                if reply and "error" not in reply and reply.get("model") != "Qwen3 1.7B":
                    raise ValueError("Unexpected answer model")
                keys = [node["id"] for node in reply.get("path", [])]
                lead = reply.get("selected")
                if len(keys) > 8 or (lead and lead not in keys):
                    raise ValueError("Unexpected evidence budget or selection")
                pair[arm] = dict(
                    lead=lead,
                    correct=coverage(idx, q, [lead]),
                    retrieved=coverage(idx, q, keys),
                    seconds=record.get("seconds"),
                    setup_seconds=setup,
                    metered_usd=0,
                    passages=keys,
                )
            rows.append(pair)
    summary = {}
    for arm in ["graph", "vector"]:
        rr = [row[arm] for row in rows]
        times = [r["seconds"] for r in rr if r["seconds"] is not None]
        summary[arm] = dict(
            count=len(rr),
            lead=sum(r["correct"] for r in rr),
            retrieved=sum(r["retrieved"] for r in rr),
            wins=sum(
                r[arm]["correct"] and r["graph"]["correct"] != r["vector"]["correct"] for r in rows
            ),
            mean_seconds=statistics.mean(times) if times else None,
            mean_with_setup=statistics.mean(
                [r["seconds"] + r["setup_seconds"] / 2 for r in rr if r["seconds"] is not None]
            )
            if times
            else None,
            failures=len(rr) - len(times),
            metered_usd=0,
        )
    (folder / "paired.json").write_text(json.dumps(dict(summary=summary, rows=rows), indent=2))
    print(json.dumps(summary))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("worker", "collect", "score"))
    parser.add_argument("folder", type=Path, nargs="?")
    parser.add_argument("sources", type=Path, nargs="?")
    opt = parser.parse_args()
    if opt.action == "worker":
        print(json.dumps(dense_run(json.load(sys.stdin))))
    elif opt.action == "collect":
        collect(opt.folder, opt.sources)
    else:
        score(opt.folder)


if __name__ == "__main__":
    main()
