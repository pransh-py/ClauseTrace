"""Replay a sealed comparison. The allowlisted export excludes labels and NDA text."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import re
from shutil import copyfile
import tempfile

from benchmark.common import (
    ARMS,
    BOOTSTRAP_DRAWS,
    SEED,
    canonical,
    file_hash,
    read_json,
    read_jsonl,
)
from benchmark.evidence.protocol import check_code
from benchmark.score import paired

FIELDS = (
    "agreement_id",
    "hypothesis_id",
    "arm",
    "correct",
    "elapsed_ms",
    "cost_usd",
    "fully_loaded_cost_usd",
    "source_tokens",
    "citation_valid",
    "failed",
    "retrieved_count",
    "cited_count",
    "complete_evidence",
    "correct_with_gold_citation",
    "linked_spans",
    "expanded_spans",
    "different_graph_hybrid_context",
    "different_graph_hybrid_answer",
)
FILES = (
    "README.md",
    "summary.json",
    "questions.csv",
    "context.json",
    "registration.json",
    "manifest.json",
    "predictions.seal.json",
    "evidence.seal.json",
    "measurements.json",
)
NAMES = dict(dense="Vector", hybrid="Reranked hybrid", graph="Graph")


def triples(rows):
    grouped = {}
    for r in rows:
        arm = r["arm"]
        case = grouped.setdefault((r["agreement_id"], r["hypothesis_id"]), {})
        if arm not in ARMS or arm in case:
            raise ValueError("Duplicate or unexpected arm")
        if [p["span"] for p in r["path"]] != r["retrieved"]:
            raise ValueError("A path does not resolve to its source")
        if any(
            p.get("via") == "HydraDB" and (arm != "graph" or not p.get("edges")) for p in r["path"]
        ):
            raise ValueError("Unbound graph passage")
        case[arm] = r
    for case in grouped.values():
        if (
            set(case) != set(ARMS)
            or len({(r["gold"], tuple(r["gold_evidence"])) for r in case.values()}) != 1
        ):
            raise ValueError("Each question must have three strictly paired answers")
        yield case


def matched(row):
    return bool(row["correct"] and set(row["cited"]).intersection(row["gold_evidence"]))


def summarize_paths(rows):
    result = dict(
        changed=0,
        graph_augmented=0,
        expanded=0,
        answer_changed=0,
        evidence_gained=0,
        evidence_lost=0,
        linked_citation=0,
        linked_correct=0,
        selected_spans={arm: 0 for arm in ARMS},
        with_matching_citation={arm: 0 for arm in ARMS},
    )
    eligible = {k: [] for k in ARMS}
    for case in triples(rows):
        g, h = case["graph"], case["hybrid"]
        for arm, row in case.items():
            result["selected_spans"][arm] += len(row["retrieved"])
        linked = {p["span"] for p in g["path"] if p["via"] == "HydraDB"}
        result["graph_augmented"] += bool(linked)
        result["expanded"] += any(p.get("expanded") for p in g["path"])
        result["linked_citation"] += bool(linked.intersection(g["cited"]))
        result["linked_correct"] += bool(
            g["correct"] and linked.intersection(g["cited"], g["gold_evidence"])
        )
        result["changed"] += g["retrieved"] != h["retrieved"]
        result["answer_changed"] += g["label"] != h["label"]
        if g["gold_evidence"]:
            result["evidence_gained"] += g["evidence_complete"] and not h["evidence_complete"]
            result["evidence_lost"] += h["evidence_complete"] and not g["evidence_complete"]
            for arm, row in case.items():
                result["with_matching_citation"][arm] += matched(row)
                eligible[arm].append(
                    dict(
                        agreement_id=row["agreement_id"],
                        hypothesis_id=row["hypothesis_id"],
                        correct=row["evidence_complete"],
                    )
                )
    if eligible["graph"]:
        result["complete_evidence_vs_hybrid"] = paired(
            eligible["graph"], eligible["hybrid"], SEED, BOOTSTRAP_DRAWS
        )
    return result


def export_rows(rows):
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow(FIELDS)
    for case in triples(rows):
        g, h = case["graph"], case["hybrid"]
        for arm in ARMS:
            row = case[arm]
            did, hid = row["agreement_id"], row["hypothesis_id"]
            if not re.fullmatch(r"[0-9]+", did) or not re.fullmatch(r"nda-[0-9]+", hid):
                raise ValueError("Unexpected public benchmark identifier")
            scored = bool(row["gold_evidence"])
            writer.writerow(
                [
                    did,
                    hid,
                    arm,
                    int(row["correct"]),
                    row["elapsed_ms"],
                    row["cost_usd"],
                    row["fully_loaded_cost_usd"],
                    row["source_tokens"],
                    int(row["citation_valid"]),
                    int(bool(row["error"])),
                    len(row["retrieved"]),
                    len(row["cited"]),
                    int(row["evidence_complete"]) if scored else "",
                    int(matched(row)) if scored else "",
                    sum(p["via"] == "HydraDB" for p in row["path"]),
                    sum(bool(p.get("expanded")) for p in row["path"]),
                    int(g["retrieved"] != h["retrieved"]),
                    int(g["label"] != h["label"]),
                ]
            )
    return text.getvalue()


def render(data, ctx, reg):
    arms = data["arms"]
    n = arms["graph"]["questions"]
    test = data["split"] == "test"
    cap = arms["graph"]["annotated_questions"]
    train = reg["training"]
    command = "make eval" if test else "make evidence-dev"
    lines = [
        f"# ContractNLI {'official test' if test else 'development'} · evidence reader",
        "",
        f"{n // 17} NDAs, 17 statements per agreement and {n:,} decisions per method. "
        "Every failure counts as wrong. Scores include all three labels.",
        "",
        "| Method | Correct | Accuracy | Macro F1 | Contradiction recall | All evidence retrieved | Correct with a matching citation | Invalid |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key in ARMS:
        a = arms[key]
        lines.append(
            f"| {NAMES[key]} | {a['correct']:,} | {a['accuracy']:.2%} | {a['macro_f1']:.4f} | "
            f"{a['contradiction_recall']:.2%} | {a['complete_evidence_coverage']:.2%} | "
            f"{ctx['with_matching_citation'][key] / cap:.2%} | {a['invalid_predictions']} |"
        )
    ref = arms["train_majority"]
    lines.extend(
        [
            "",
            f"The training-majority reference scored {ref['correct']:,}/{n:,} ({ref['accuracy']:.2%}). "
            f"The last two evidence metrics cover {cap:,} statements with annotated sources. "
            "A matching citation requires a correct verdict and at least one cited gold passage. "
            "A valid offset alone does not establish support.",
            "",
            "## Paired comparisons",
            "",
        ]
    )

    def change(label, d):
        lo, hi = d["ci95"]
        counts = ", ".join(
            f"{d[key]:,} {single if d[key] == 1 else plural}"
            for key, single, plural in (
                ("wins", "gain", "gains"),
                ("losses", "loss", "losses"),
                ("ties", "tie", "ties"),
            )
        )
        lines.append(
            f"- **{label}** {100 * d['accuracy_difference']:+.2f} percentage points "
            f"(95% interval {100 * lo:+.2f} to {100 * hi:+.2f}). "
            f"{counts}." + (" The interval includes zero." if d["gain_uncertain"] else "")
        )

    for other in ("dense", "hybrid"):
        change(
            "Graph accuracy versus " + NAMES[other].lower(),
            data["comparisons"]["graph-minus-" + other],
        )
    change("Full evidence versus reranked hybrid (exploratory)", ctx["complete_evidence_vs_hybrid"])
    lines.extend(
        [
            "",
            "Intervals use 2,000 paired agreement bootstrap draws, seed 70. "
            "The primary comparison measures the whole retrieval pipeline against vector search. "
            "Only the hybrid comparison isolates traversal. A zero-crossing interval leaves the effect uncertain.",
            "",
            f"HydraDB links contributed passages on {ctx['graph_augmented']:,} checks, "
            f"including {ctx['expanded']:,} with passages beyond the initial candidate pool. "
            f"Disabling those links changed the selected context on {ctx['changed']:,} checks and "
            f"the label on {ctx['answer_changed']:,}. Graph answers cited a linked span on "
            f"{ctx['linked_citation']:,} checks. On {ctx['linked_correct']:,}, the verdict was correct "
            "and at least one linked citation matched a gold source.",
            "",
            "Average selected passages per question were "
            + ", ".join(
                f"{NAMES[arm].lower()} {ctx['selected_spans'][arm] / n:.2f}" for arm in ARMS
            )
            + ". The model sums passage evidence against one null option. Both passage count "
            "and wording can affect a prediction. Edges guide retrieval only.",
            "",
            "## Per-question measurements",
            "",
            "| Method | Mean | Median | p95 | Mean with setup | API cost with setup | Timeouts |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for key in ARMS:
        a = arms[key]
        cost = a["fully_loaded_cost_per_question_usd"]
        fee = f"${cost:.6f}" if cost is not None else "unknown"
        lines.append(
            f"| {NAMES[key]} | {a['mean_latency_ms']:.1f} ms | {a['p50_latency_ms']:.1f} ms | "
            f"{a['p95_latency_ms']:.1f} ms | {a['mean_latency_ms'] + a['setup_elapsed_ms'] / n:.1f} ms | {fee} | {a['timeouts']} |"
        )
    lines.extend(
        [
            "",
            "The same frozen Qwen3 1.7B 4-bit encoder and trained decision head read up to 800 BGE source tokens "
            "on every method. Shared document encoding and model loading are charged in full to each method. "
            "Only graph pays for SelfGraph ingestion and HydraDB readback. Local hardware, energy and hosting are unpriced. "
            f"The separate training run took {train['training_seconds']:.1f} seconds.",
            "",
            f"Reproduce with `{command}`. See [the protocol](../../README.md) and [all question timings](questions.csv). "
            "This comparison covers fixed single-document claims. It provides no measure of amendment reconciliation.",
            "",
            f"Run `{data['run_id']}`  ",
            f"Protocol `{reg['protocol_sha256']}`  ",
            f"Checkpoint `{reg['checkpoint_sha256']}`",
            "",
        ]
    )
    return "\n".join(lines)


def verify_public(folder, split):
    """Check export identities, full pairings and aggregate consistency without raw text."""
    folder = Path(folder)
    items = {}
    for name in (*FILES, "checksums.json"):
        path = folder / name
        if not path.is_file() or path.resolve() != path.absolute():
            raise ValueError("Missing or linked evidence artifact: " + name)
        items[name] = path.read_bytes()
    hashes = {name: hashlib.sha256(items[name]).hexdigest() for name in FILES}
    if hashes != json.loads(items["checksums.json"]):
        raise ValueError("Export checksums differ")

    def get(name):
        return json.loads(items[name + ".json"])

    summary, reg, manifest, seal, ctx = (
        get("summary"),
        get("registration"),
        get("manifest"),
        get("predictions.seal"),
        get("context"),
    )
    docs = {"dev": 61, "test": 123}[split]
    n = docs * 17
    if (
        not all(m["split"] == split for m in (summary, manifest, reg))
        or summary["headline_eligible"] != (split == "test")
        or summary["reference_rows"] != n
        or summary["prediction_rows"] != 3 * n
        or not summary["run_id"]
        or not summary["run_id"] == manifest["run_id"] == seal["run_id"]
        or not hashes["manifest.json"]
        == summary["manifest_sha256"]
        == seal["files"]["manifest.json"]
        or not reg["protocol_sha256"] == manifest["engine"]["protocol_sha256"] == check_code()
        or not reg["checkpoint_sha256"]
        == reg["training"]["sha256"]
        == manifest["engine"]["checkpoint_sha256"]
        or not reg["training"]["split"] == "train"
        or reg["training"]["questions"] != 7191
    ):
        raise ValueError("Unregistered or incomplete evidence study")
    final = get("evidence.seal")
    for name in ("registration.json", "predictions.seal.json", "summary.json", "measurements.json"):
        if hashes[name] != final[name]:
            raise ValueError("Run and exported artifact differ")
    csvrows = csv.DictReader(io.StringIO(items["questions.csv"].decode()))
    if tuple(csvrows.fieldnames or ()) != FIELDS:
        raise ValueError("Unexpected export fields")
    cases = {}
    for r in csvrows:
        key = (r["agreement_id"], r["hypothesis_id"])
        arm = r["arm"]
        case = cases.setdefault(key, {})
        if (
            not re.fullmatch("[0-9]+", key[0])
            or not re.fullmatch("nda-[0-9]+", key[1])
            or arm not in ARMS
            or arm in case
            or len(r) != len(FIELDS)
            or any(
                not re.fullmatch(r"[0-9.eE+-]*", r[k]) or (r[k] and not 0 <= float(r[k]) < math.inf)
                for k in FIELDS[3:]
            )
            or r["correct"] not in ("0", "1")
        ):
            raise ValueError("Invalid or duplicate ledger row")
        case[arm] = r
    if (
        len(cases) != n
        or len({d for d, _ in cases}) != docs
        or len({q for _, q in cases}) != 17
        or any(set(c) != set(ARMS) for c in cases.values())
    ):
        raise ValueError("Missing export questions")
    paths = [case["graph"] for case in cases.values()]
    for field, count in (
        ("different_graph_hybrid_context", "changed"),
        ("different_graph_hybrid_answer", "answer_changed"),
        ("expanded_spans", "expanded"),
        ("linked_spans", "graph_augmented"),
    ):
        if sum(int(r[field]) > 0 for r in paths) != ctx[count]:
            raise ValueError("Graph usage differs from the ledger")
    for arm in ARMS:
        a = summary["arms"][arm]
        rows = [case[arm] for case in cases.values()]
        tally = lambda key: sum(int(r[key] or 0) for r in rows)
        if (
            a["questions"] != n
            or tally("correct") != a["correct"]
            or a["accuracy"] != a["correct"] / n
            or tally("correct_with_gold_citation") != ctx["with_matching_citation"][arm]
            or tally("retrieved_count") != ctx["selected_spans"][arm]
            or tally("complete_evidence") != a["complete_evidence_questions"]
            or sum(bool(r["complete_evidence"]) for r in rows) != a["annotated_questions"]
            or not math.isclose(
                math.fsum(float(r["elapsed_ms"]) for r in rows) / n, a["mean_latency_ms"]
            )
            or any(int(r["source_tokens"] or 0) > 800 for r in rows)
            or (
                a["accounting_complete"]
                and any(
                    r["fully_loaded_cost_usd"] == "" or float(r["fully_loaded_cost_usd"]) != 0
                    for r in rows
                )
            )
        ):
            raise ValueError("Ledger failed to reproduce public numbers")
    for other in ("hybrid", "dense"):

        def scores(arm):
            return [
                dict(agreement_id=d, hypothesis_id=q, correct=int(c[arm]["correct"]))
                for (d, q), c in cases.items()
            ]

        if (
            paired(scores("graph"), scores(other), SEED, BOOTSTRAP_DRAWS)
            != summary["comparisons"]["graph-minus-" + other]
        ):
            raise ValueError("Paired comparison mismatch")
    if items["README.md"] != render(summary, ctx, reg).encode():
        raise ValueError("Stale evidence report")
    return items


def verify_pair(folder):
    dev, test = (verify_public(folder / split, split) for split in ("dev", "test"))
    first, second = (json.loads(study["registration.json"]) for study in (dev, test))
    if first["registered"] >= second["registered"] or any(
        first[key] != second[key]
        for key in ("plan", "protocol_sha256", "checkpoint_sha256", "training")
    ):
        raise ValueError("The test study must follow dev and use the identical training receipt")
    return dev, test


def rebuild_rows(run, split):
    """Re-derive the entire scored ledger from sealed predictions and the pinned downloads."""
    from benchmark.prepare import PINS_PATH, majority, parse_dataset, verify_bytes
    from benchmark.score import score_run

    pins = read_json(PINS_PATH)

    def parse(name):
        pin = pins["splits"][name]
        raw = (run / "inputs" / pin["file"]).read_bytes()
        verify_bytes(raw, pin)
        return parse_dataset(json.loads(raw), pin["documents"], pins["hypotheses"])

    docs, questions, gold = parse(split)
    _, training_questions, training_gold = parse("train")
    if questions != training_questions:
        raise ValueError("Question mismatch")
    with tempfile.TemporaryDirectory(dir=run) as temp:
        scratch = Path(temp)
        for name in (
            "manifest.json",
            "predictions.seal.json",
            "predictions.jsonl",
            "setup.json",
            "prepared.json",
        ):
            copyfile(run / name, scratch / name)
        derived = {
            "inference/dataset.json": dict(documents=docs, questions=questions),
            "scoring/gold.json": gold,
            "scoring/majority.json": majority(training_gold, questions),
        }
        for name, value in derived.items():
            if read_json(run / name) != value:
                raise ValueError("Prepared input does not match the registered download")
            dest = scratch / name
            dest.parent.mkdir(exist_ok=True)
            dest.write_bytes(canonical(value) + b"\n")
        score_run(scratch)
        for name in ("scored.jsonl", "summary.json", "reference.jsonl"):
            if file_hash(run / name) != file_hash(scratch / name):
                raise ValueError("Scoring replay mismatch: " + name)
        return read_jsonl(scratch / "scored.jsonl")


def publish(run):
    from benchmark.evidence.run import audit
    from scripts.inspector import build_model, html_bundle

    data = audit(run)
    rows = rebuild_rows(run, data["split"])
    ctx = summarize_paths(rows)
    root = Path(__file__).resolve().parents[1]
    ctx["reporting_files"] = {
        name: file_hash(root / name)
        for name in (
            "Makefile",
            "scripts/evidence_report.py",
            "scripts/inspector.py",
            "scripts/inspector.html",
        )
    }
    reg = read_json(run / "registration.json")
    derived = {
        "README.md": render(data, ctx, reg).encode(),
        "context.json": canonical(ctx) + b"\n",
        "questions.csv": export_rows(rows).encode(),
    }
    target = run / "public"
    with tempfile.TemporaryDirectory(dir=run) as temp:
        stage = Path(temp)
        for name in FILES:
            (stage / name).write_bytes(
                derived[name] if name in derived else (run / name).read_bytes()
            )
        index = {name: file_hash(stage / name) for name in FILES}
        (stage / "checksums.json").write_bytes(canonical(index) + b"\n")
        checked = verify_public(stage, data["split"])
        if target.exists():
            if checked != verify_public(target, data["split"]):
                raise ValueError("Existing export differs. Retain both versions for audit.")
        else:
            target.mkdir()
            for name in checked:
                (stage / name).replace(target / name)
    viewer = html_bundle(
        build_model(read_json(run / "inference/dataset.json"), rows), data["split"], data["run_id"]
    )
    (run / "inspect-local.html").write_text(viewer, encoding="utf-8")
    print(derived["README.md"].decode())
    print("Verified report", target)
    print("Private source viewer with dataset text and gold labels", run / "inspect-local.html")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--verify-pair", action="store_true")
    p.add_argument("run", type=Path)
    args = p.parse_args()
    if args.verify_pair:
        verified = verify_pair(args.run.resolve())
        print(
            "Verified paired development and official reports",
            json.loads(verified[1]["registration.json"])["checkpoint_sha256"],
        )
    else:
        publish(args.run.resolve())
