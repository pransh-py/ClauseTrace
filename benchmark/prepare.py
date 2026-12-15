"""Trusted input preparation. This process, unlike the engine, can read gold."""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
import time
import urllib.request

from .common import LABELS, canonical, digest, git_blob_hash, read_json, write_json

PINS_PATH = Path(__file__).with_name("pins.json")


def verify_bytes(raw: bytes, pin: dict) -> str:
    if len(raw) != pin["bytes"] or git_blob_hash(raw) != pin["git_blob_sha1"]:
        raise ValueError("Dataset size or pinned Git blob hash mismatch")
    sha = hashlib.sha256(raw).hexdigest()
    if pin.get("sha256") and sha != pin["sha256"]:
        raise ValueError("Dataset SHA-256 mismatch")
    return sha


def fetch(split: str, directory: Path, pins: dict) -> tuple[dict, dict]:
    pin = pins["splits"][split]
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / pin["file"]
    if path.exists():
        raise ValueError("Input directory must be fresh; refusing a result cache")
    url = pins["base_url"] + pin["file"]
    request = urllib.request.Request(url, headers={"User-Agent": "ClauseTrace-benchmark/1"})
    with urllib.request.urlopen(request, timeout=30) as response:
        raw = response.read(pin["bytes"] + 1)
    sha = verify_bytes(raw, pin)
    data = json.loads(raw)
    path.write_bytes(raw)
    return data, {"split": split, "url": url, "sha256": sha,
                  "git_blob_sha1": pin["git_blob_sha1"], "bytes": len(raw)}


def parse_dataset(data: dict, expected_documents: int | None = None,
                  expected_hypotheses: int | None = None) -> tuple[list[dict], dict, dict]:
    labels, documents = data["labels"], data["documents"]
    if not isinstance(labels, dict) or not labels or not isinstance(documents, list) or not documents:
        raise ValueError("Empty or malformed dataset")
    if expected_documents is not None and len(documents) != expected_documents:
        raise ValueError("Unexpected split size")
    if expected_hypotheses is not None and len(labels) != expected_hypotheses:
        raise ValueError("Unexpected hypothesis count")
    questions = {}
    for hid, meta in labels.items():
        if not isinstance(hid, str) or not isinstance(meta.get("hypothesis"), str) or not meta["hypothesis"]:
            raise ValueError("Malformed hypothesis")
        questions[hid] = meta["hypothesis"]
    clean, gold, seen = [], {}, set()
    for raw in documents:
        did, text, spans = str(raw["id"]), raw["text"], raw["spans"]
        if did in seen or not isinstance(text, str) or not isinstance(spans, list):
            raise ValueError("Duplicate document or malformed text/spans")
        seen.add(did)
        previous = 0
        for span in spans:
            if (not isinstance(span, list) or len(span) != 2 or
                any(type(x) is not int for x in span) or
                not (previous <= span[0] < span[1] <= len(text))):
                raise ValueError("Malformed, overlapping or unsorted source range")
            previous = span[1]
        sets = raw["annotation_sets"]
        if not isinstance(sets, list) or len(sets) != 1:
            raise ValueError("Expected one official annotation set")
        annotations = sets[0]["annotations"]
        if set(annotations) != set(questions):
            raise ValueError("Missing or extra gold question")
        gold[did] = {}
        for hid, annotation in annotations.items():
            evidence, label = annotation["spans"], annotation["choice"]
            if (label not in LABELS or not isinstance(evidence, list) or
                any(type(x) is not int or not 0 <= x < len(spans) for x in evidence) or
                len(evidence) != len(set(evidence))):
                raise ValueError("Malformed gold label/evidence")
            gold[did][hid] = {"label": label, "evidence": evidence}
        # Deliberate allowlist: no URL, metadata, labels, source title or annotation fields.
        clean.append({"id": did, "text": text, "spans": spans})
    return clean, questions, gold


def majority(gold: dict, questions: dict) -> dict:
    result = {}
    for hid in sorted(questions):
        counts = Counter(doc[hid]["label"] for doc in gold.values())
        result[hid] = max(LABELS, key=lambda label: counts[label])
    return result


def prepare(output: Path, split: str, limit_docs: int | None = None) -> dict:
    if split not in ("train", "dev", "test"):
        raise ValueError("Unknown split")
    if limit_docs is not None and (split == "test" or limit_docs <= 0):
        raise ValueError("A positive document limit is allowed only on train/dev")
    started = time.perf_counter_ns()
    pins = read_json(PINS_PATH)
    raw, input_record = fetch(split, output / "inputs", pins)
    docs, questions, gold = parse_dataset(raw, pins["splits"][split]["documents"], pins["hypotheses"])
    if limit_docs is not None:
        docs = docs[:limit_docs]
        gold = {d["id"]: gold[d["id"]] for d in docs}
    if split == "train":
        # The reference always uses the complete 423-document training split, even for a small smoke run.
        _, train_questions, train_gold = parse_dataset(raw, pins["splits"]["train"]["documents"], pins["hypotheses"])
        train_record = input_record
    else:
        train, train_record = fetch("train", output / "inputs", pins)
        _, train_questions, train_gold = parse_dataset(train, pins["splits"]["train"]["documents"], pins["hypotheses"])
    if questions != train_questions:
        raise ValueError("Split hypothesis text differs from training")
    sanitized = {"documents": docs, "questions": questions}
    write_json(output / "inference" / "dataset.json", sanitized)
    reference = majority(train_gold, questions)
    write_json(output / "scoring" / "gold.json", gold)
    write_json(output / "scoring" / "majority.json", reference)
    meta = {"split": split, "documents": len(docs), "hypotheses": len(questions),
            "expected_questions": len(docs) * len(questions), "limit_docs": limit_docs,
            "headline_eligible": split == "test" and limit_docs is None,
            "dataset_revision": pins["revision"], "pins_sha256": digest(pins),
            "inputs": {split: input_record, "train": train_record},
            "sanitized_digest": digest(sanitized),
            "gold_digest": digest(gold), "majority_digest": digest(reference),
            "document_digests": {d["id"]: {"text": digest(d["text"]), "spans": digest(d["spans"])} for d in docs},
            "elapsed_ms": (time.perf_counter_ns() - started) / 1e6}
    write_json(output / "prepared.json", meta)
    return meta


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--split", choices=("train", "dev", "test"), required=True)
    parser.add_argument("--limit-docs", type=int)
    args = parser.parse_args()
    prepare(args.output, args.split, args.limit_docs)


if __name__ == "__main__":
    main()
