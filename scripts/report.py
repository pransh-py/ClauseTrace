"""Render a replay-verified scorecard without publishing agreement text or gold labels."""
import argparse
import csv
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from benchmark.common import canonical, read_json, read_jsonl, file_hash
from benchmark.score import score_run
from .freeze import fingerprint, LOCK

ARMS = ("dense", "hybrid", "graph")


def signed(x):
    return f"{100*x:+.2f}".replace("-", "−")


def comparison_text(name, value):
    lo, hi = value["ci95"]
    warning = " The interval includes zero." if lo <= 0 <= hi else ""
    return (f"Graph minus {name} is **{signed(value['accuracy_difference'])} pp** "
            f"(paired 95% interval {signed(lo)} to {signed(hi)} pp). "
            f"{value['wins']} wins, {value['losses']} losses, {value['ties']} ties.{warning}")


def audit_row(r):
    via_graph = [p for p in r["path"] if p["via"] == "HydraDB"]
    edge_types = sorted({e["kind"] for p in via_graph for e in p["edges"]})
    return {**{k:r[k] for k in ("agreement_id","hypothesis_id","arm","correct","elapsed_ms",
              "cost_usd","fully_loaded_cost_usd","source_tokens","citation_valid")},
            "failed":bool(r["error"]), "graph_spans":len(via_graph), "relations":"|".join(edge_types),
            "retrieved_count":len(r["retrieved"]), "cited_count":len(r["cited"]),
            "complete_evidence":r["evidence_complete"] if r["gold_evidence"] else None}


def verify(run, scratch):
    if fingerprint() != read_json(LOCK):
        raise ValueError("Frozen code differs from the registered protocol")
    manifest = read_json(run/"manifest.json")
    for directory, section in (("benchmark",manifest["code_sha256"]),
                               ("clausetrace",manifest["engine"]["code"])):
        for name, checksum in section.items():
            if read_json(LOCK).get(directory+"/"+name) != checksum:
                raise ValueError("Run did not use this protocol")
    for path in ("manifest.json","prepared.json","inference/dataset.json","setup.json","predictions.jsonl",
                 "predictions.seal.json","scoring/gold.json","scoring/majority.json"):
        (scratch/path).parent.mkdir(parents=True,exist_ok=True)
        copyfile(run/path,scratch/path)
    result = score_run(scratch)
    for f in ("summary.json","scored.jsonl","reference.jsonl"):
        if file_hash(run/f) != file_hash(scratch/f):
            raise ValueError(f"Saved output differs from replay in {f}")
    return result


def render(result, documents, usage):
    is_test = result["headline_eligible"] and result["split"]=="test"
    title = "Official test" if is_test else "Diagnostic only · "+result["split"]
    rows = result["arms"]
    lines = [
        "# ClauseTrace | ContractNLI", "", f"**{title}** · {documents} agreements · "
        f"{rows['graph']['questions']:,} checks per arm. Each failure stays in the denominator.", "",
        "| Retrieval | Correct | Accuracy | Macro F1 | Contradiction recall | Complete evidence | Invalid |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name in (*ARMS,"train_majority"):
        m = rows[name]
        coverage = m.get('complete_evidence_coverage')
        display = "—" if coverage is None else f"{coverage:.2%}"
        lines.append(f"| {name} | {m['correct']} | {m['accuracy']:.2%} | {m['macro_f1']:.4f} | "
                     f"{m['contradiction_recall']:.2%} | {display} | {m.get('invalid_predictions','—')} |")
    lines.extend(["","Complete evidence means every annotated span was retrieved on questions with evidence. "
                  "The majority reference learns one label per hypothesis from training, with no retrieval or LLM.", ""])
    for name in ARMS[:2]:
        lines.extend([comparison_text(name,result["comparisons"]["graph-minus-"+name]),""])
    lines.extend(["The intervals resample whole agreements in 2,000 paired draws. A win means only the graph got that question right. "
                  "Ties include both correct and both incorrect.","",
                  "| Retrieval | API USD / check incl. setup | Mean ms | Median ms | p95 ms | Setup s | Mean ms incl. setup |",
                  "|---|---:|---:|---:|---:|---:|---:|"])
    for name in ARMS:
        m = rows[name]
        usd = m['fully_loaded_cost_per_question_usd']
        money = "unknown" if usd is None else f"{usd:.6f}"
        total = m["mean_latency_ms"]+m["setup_elapsed_ms"]/m["questions"]
        lines.append(f"| {name} | {money} | {m['mean_latency_ms']:.1f} | {m['p50_latency_ms']:.1f} | "
                     f"{m['p95_latency_ms']:.1f} | {m['setup_elapsed_ms']/1000:.2f} | {total:.1f} |")
    lines.extend(["","Metered API usage only. Local compute, electricity, hardware, hosting and initial model downloads "
                  "are unpriced. Query times include retrieval, inference and validation. The final column also allocates "
                  "standalone setup evenly over all checks. Timing varies with hardware and load.","",
                  f"Graph paths added passages on {usage['graph_augmented']:,} checks. Graph and hybrid passed different "
                  f"ordered span lists on {usage['changed']:,} checks. Adding a graph passage need not change the model answer.","",
                  "Each arm used the same source candidates, an 800-token source budget, local Qwen3 1.7B 4-bit model, "
                  "prompt and constrained decoder. The official task measures single-contract inference. The release "
                  "rehearsal is a separate multi-document workflow.","",
                  f"Run `{result['run_id']}`  ",f"Manifest `{result['manifest_sha256']}`  ",
                  f"Protocol `{file_hash(LOCK)}`","",
                  "Run `make eval` for the complete comparison. Run `make report RUN=path/to/run` to recheck the seal "
                  "and regenerate this report. [Question ledger](questions.csv) · [Machine-readable results](summary.json)"])
    return "\n".join(lines)+"\n"


def export(run: Path, dest: Path):
    with TemporaryDirectory(prefix="ct-replay-",dir=run) as tmp:
        result = verify(run, Path(tmp))
        rows = read_jsonl(Path(tmp)/"scored.jsonl")
    index = {}
    for r in rows:
        key = (r["agreement_id"],r["hypothesis_id"])
        index.setdefault(key,{})[r["arm"]] = r
    audit = []
    usage = dict(graph_augmented=0, changed=0)
    for arms in index.values():
        differs = arms["graph"]["retrieved"] != arms["hybrid"]["retrieved"]
        usage["changed"] += differs
        for arm in ARMS:
            row = audit_row(arms[arm])
            if arm=="graph":
                usage["graph_augmented"] += bool(row["graph_spans"])
            audit.append({**row,"different_graph_hybrid_context":differs})
    meta = read_json(run/"prepared.json")
    summary = render(result,meta["documents"],usage)
    dest.mkdir(parents=True,exist_ok=True)
    with (dest/"questions.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(audit[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(audit)
    (dest/"README.md").write_text(summary)
    (dest/"summary.json").write_bytes(canonical({**result,"context_audit":usage})+b"\n")
    for f in ("predictions.seal.json","manifest.json"):
        copyfile(run/f,dest/f)
    checks = {name:file_hash(dest/name) for name in
              ("questions.csv","README.md","summary.json","predictions.seal.json","manifest.json")}
    (dest/"checksums.json").write_bytes(canonical(checks)+b"\n")
    print(summary)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run",type=Path)
    args = parser.parse_args()
    export(args.run,args.run/"report")
