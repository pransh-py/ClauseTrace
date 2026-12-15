"""Build shared Qwen heads from verified public training data only."""

from __future__ import annotations

import argparse
from pathlib import Path
import json
import time

import numpy as np
from benchmark.common import file_hash, read_json, write_json
from benchmark.prepare import PINS_PATH, fetch, parse_dataset, verify_bytes
from clausetrace.graph import passages
from clausetrace.prepare import verify_models
from clausetrace.scope_reader import FrozenQwen, load_heads
from .fit import fit

EPOCHS = {"rank": 25, "reader": 30}
SEED = 70
MODEL_NAME = "scope.npz"


def training_data(source):
    raw = Path(source).read_bytes()
    pins = read_json(PINS_PATH)
    verify_bytes(raw, pins["splits"]["train"])
    return parse_dataset(json.loads(raw), pins["splits"]["train"]["documents"], pins["hypotheses"])


def design(source):
    docs, questions, gold = training_data(source)
    statements = list(questions.values())
    texts = list(dict.fromkeys(statements + [t for doc in docs for t in passages(doc)]))
    lookup = {t: i for i, t in enumerate(texts)}
    ids = []
    labels = []
    lengths = []
    for doc in docs:
        candidates = passages(doc)
        ids.extend(lookup[t] for t in candidates)
        y = np.zeros((len(candidates), len(statements), 2), dtype=np.float32)
        for j, hid in enumerate(questions):
            row = gold[doc["id"]][hid]
            evidence = row["evidence"]
            if (row["label"] == "NotMentioned") != (not evidence):
                raise ValueError("Inconsistent training annotations")
            if evidence:
                y[evidence, j, int(row["label"] == "Contradiction")] = 1 / len(evidence)
        lengths.append(len(candidates))
        labels.append(y)
    return texts, ids, [lookup[t] for t in statements], np.array(lengths), np.concatenate(labels)


def encode(texts):
    """Compute each distinct train string once. Never read a pre-computed score."""
    qwen = FrozenQwen()
    vectors = []
    for i in range(0, len(texts), 512):
        vectors.append(qwen.encode(texts[i : i + 512]))
        print("Encoded", min(i + 512, len(texts)), "of", len(texts), "training strings", flush=True)
    return np.concatenate(vectors)


def build(source, target, recipe):
    start = time.perf_counter()
    verify_models()
    texts, ids, queries, lengths, y = design(source)
    vectors = encode(texts)
    fit_start = time.perf_counter()
    result = {}
    for name, epochs in EPOCHS.items():
        targets = y.sum(axis=2, keepdims=True) if name == "rank" else y
        weights = fit(vectors[ids], vectors[queries], lengths, targets, epochs=epochs, seed=SEED)
        result.update({name + "_" + key: val for key, val in weights.items()})
    with target.open("xb") as stream:
        np.savez(stream, **result)
    meta = dict(
        split="train",
        source_sha256=file_hash(source),
        documents=len(lengths),
        unique_sequences=len(texts),
        questions=len(lengths) * len(queries),
        epochs=EPOCHS,
        recipe_sha256=recipe,
        seed=SEED,
        sha256=file_hash(target),
        training_seconds=time.perf_counter() - start,
        fit_seconds=time.perf_counter() - fit_start,
    )
    write_json(target.with_suffix(".json"), meta)
    return meta


def check_model(path, recipe):
    _, _, meta = load_heads(path)
    if (
        meta["source_sha256"] != read_json(PINS_PATH)["splits"]["train"]["sha256"]
        or meta["recipe_sha256"] != recipe
        or meta["epochs"] != EPOCHS
        or meta["seed"] != SEED
        or meta["documents"] != 423
        or meta["questions"] != 7191
    ):
        raise ValueError("Unexpected fitted model provenance")
    return meta


def main():
    from .protocol import check_code

    ap = argparse.ArgumentParser()
    ap.add_argument("directory", type=Path)
    ap.add_argument("--source", type=Path, help="A local copy of the pinned public train.json")
    opt = ap.parse_args()
    recipe = check_code()
    target = opt.directory / MODEL_NAME
    if not target.exists():
        opt.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        source = opt.source
        if source is None:
            source = opt.directory / "train.json"
            if not source.exists():
                fetch("train", opt.directory, read_json(PINS_PATH))
        build(source, target, recipe)
    if check_code() != recipe:
        raise ValueError("Training code changed")
    print(json.dumps(check_model(target, recipe), indent=2))


if __name__ == "__main__":
    main()
