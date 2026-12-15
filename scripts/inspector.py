"""Make a fully local comparison viewer. The HTML includes dataset text and gold labels."""
import argparse
import json
import tempfile
from pathlib import Path

from benchmark.common import read_json, read_jsonl
from scripts.report import ARMS, verify


def build_model(dataset, rows):
    docs = {
        d["id"]: [[a, b, d["text"][a:b]] for a,b in d["spans"]]
        for d in dataset["documents"]
    }
    questions = dataset["questions"]
    cases = {}
    fields = ("label","correct","cited","path","source_tokens","elapsed_ms","fully_loaded_cost_usd")
    for row in rows:
        doc, question, arm = row["agreement_id"], row["hypothesis_id"], row["arm"]
        if doc not in docs or question not in questions or arm not in ARMS:
            raise ValueError("Unknown document, question or arm")
        item = cases.setdefault((doc,question),dict(doc=doc,q=question,arms={},gold=row["gold"],
                                                    evidence=row["gold_evidence"]))
        if arm in item["arms"] or item["gold"] != row["gold"] or item["evidence"] != row["gold_evidence"]:
            raise ValueError("Duplicate arm or inconsistent question")
        item["arms"][arm] = {**{k:row[k] for k in fields}, "failed":bool(row["error"])}
    if len(cases) != len(docs)*len(questions) or any(set(x["arms"])!=set(ARMS) for x in cases.values()):
        raise ValueError("Incomplete comparison")
    return {"questions":questions,"docs":docs,"cases":list(cases.values())}


def html_bundle(model,split,run):
    data = json.dumps(dict(**model,split=split,run=run), separators=(",",":"),ensure_ascii=False)
    # The closing script tag must never be recognized inside a contract.
    return Path(__file__).with_name("inspector.html").read_text().replace("@@DATA@@",data.replace("<",r"\u003c"))


def export(run):
    with tempfile.TemporaryDirectory(prefix="inspect-",dir=run) as temp:
        folder = Path(temp)
        summary = verify(run,folder)
        data = build_model(read_json(folder/"inference/dataset.json"),read_jsonl(folder/"scored.jsonl"))
        target = run/"inspect-local.html"
        target.write_text(html_bundle(data,summary["split"],summary["run_id"]),encoding="utf-8")
    print("Local evidence viewer includes original contract text and scoring labels. Keep the file private.")
    print(target.resolve())


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run",type=Path)
    export(parser.parse_args().run)
