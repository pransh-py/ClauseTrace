"""Create a source-only distribution from an allowlist. Never walk the runtime."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
PATTERNS=(
    ".gitignore","LICENSE","NOTICE.md","README.md","Makefile","pytest.ini","compose.yaml","requirements.txt",
    "GLOSSARY.md","docs/architecture/ClauseTrace.excalidraw","docs/adr/*.md","docs/PHASES.md",
    "docs/PILOT.md","docs/RUNBOOK.md","docs/VERIFICATION.md","docs/PRIVATE-LAB.md",
    "docs/ClauseTrace-explained.docx","docs/CRASH-LAB.md","docs/LAPTOP.md","docs/READINESS.md",
    "notebooks/README.md","notebooks/ClauseTrace_Judges_Tour.ipynb","notebooks/public-review.json",
    "scripts/LocalOCR.swift","clausetrace/workspace/agreements.*","requirements-agreements.txt","docs/AGREEMENTS.md",
    "tests/fixtures/nda_examples.json","tests/agreements.cjs","tests/impact.cjs","tests/upload-reader.cjs","docs/WEB-READER.md",
    "clausetrace/workspace/desk.html","clausetrace/workspace/brief.js","clausetrace/workspace/brief.css",
    "clausetrace/workspace/review.js","clausetrace/workspace/counsel.js",
    "tests/probe_disposal.py","tests/brief.cjs","tests/product.cjs","tests/product-integrity.cjs","tests/lifetime.cjs","tests/batch.cjs","tests/compat.cjs","scripts/Start-ClauseTraceReader.ps1",
    "benchmark/.gitignore","benchmark/README.md","benchmark/*.py","benchmark/tests/*.py",
    "benchmark/pins.json","benchmark/protocol.lock.json",
    "benchmark/evidence/*.py","benchmark/evidence/README.md","benchmark/evidence/plan.json",
    "benchmark/evidence/protocol.lock.json",
    "benchmark/model_study/*.py","benchmark/model_study/plan.json",
    "benchmark/model_study/study.lock.json","benchmark/model_study/README.md",
    "clausetrace/*.py","clausetrace/models.lock.json","clausetrace/static/*.css",
    "clausetrace/static/index.html","clausetrace/static/*.js","clausetrace/static/*.woff2",
    "clausetrace/static/*.svg","clausetrace/static/share.jpg","clausetrace/static/kit/**/*.css",
    "clausetrace/static/kit/**/*.js","clausetrace/static/*-license.txt",
    "scripts/*.py","scripts/inspector.html","tests/test_*.py","tests/evidence-inspector.cjs","tests/overview.cjs","tests/browser.cjs","tests/terms-browser.cjs","tests/outage.cjs","tests/scorecard.cjs","tests/interrupt-claim.cjs","media/*.cjs","media/studio.html",
)
REPORT_FILES=("README.md","questions.csv","checksums.json","summary.json","manifest.json","predictions.seal.json","workflow.json")
SENSITIVE=re.compile(rb"(/Users/|/Volumes/|BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{24,}|github_pat_[a-zA-Z0-9_]{40,}|ct_session=[A-Za-z0-9_-]{20,})")


def verified_report(report):
    contents={}
    for name in REPORT_FILES:
        file=report/name
        if file.resolve()!=file or not file.is_file():
            raise ValueError("Missing or linked artifact: "+name)
        contents[name]=file.read_bytes()
    checksums=json.loads(contents["checksums.json"])
    if not isinstance(checksums,dict) or set(checksums)!=set(REPORT_FILES)-{"checksums.json"}:
        raise ValueError("Incomplete checksum inventory")
    for name,checksum in checksums.items():
        if hashlib.sha256(contents[name]).hexdigest()!=checksum:
            raise ValueError("Exported report was changed")
    summary=json.loads(contents["summary.json"])
    manifest=json.loads(contents["manifest.json"])
    seal=json.loads(contents["predictions.seal.json"])
    run_id=summary.get("run_id")
    if (not run_id or run_id!=manifest.get("run_id") or run_id!=seal.get("run_id") or
            summary.get("manifest_sha256")!=checksums["manifest.json"] or
            seal.get("files",{}).get("manifest.json")!=checksums["manifest.json"]):
        raise ValueError("Run identity mismatch")
    arms={"dense","hybrid","graph"}
    if (summary.get("split")!="test" or manifest.get("split")!="test" or
            summary.get("headline_eligible") is not True or summary.get("prediction_rows")!=6273 or
            summary.get("reference_rows")!=2091 or
            any(summary.get("arms",{}).get(a,{}).get("questions")!=2091 for a in arms|{"train_majority"})):
        raise ValueError("Invalid official split or denominator")
    keys=set()
    for row in csv.DictReader(io.StringIO(contents["questions.csv"].decode("utf-8"))):
        key=(row.get("agreement_id"),row.get("hypothesis_id"),row.get("arm"))
        if not all(key) or key[2] not in arms:
            raise ValueError("Malformed question key")
        if key in keys:
            raise ValueError("Duplicate question or arm")
        keys.add(key)
    if len(keys)!=6273 or len({d for d,_,_ in keys})!=123 or len({q for _,q,_ in keys})!=17:
        raise ValueError("Incomplete question ledger")
    return contents


def verified_study(folder):
    names = {"results.md", "comparison.json", "questions.csv", "checksums.json"}
    if any(not (folder/k).is_file() or (folder/k).resolve() != folder/k for k in names):
        raise ValueError("Incomplete or linked development study")
    data = {name: (folder/name).read_bytes() for name in names}
    expected = {k: hashlib.sha256(v).hexdigest() for k,v in data.items() if k != "checksums.json"}
    if json.loads(data["checksums.json"]) != expected:
        raise ValueError("Changed study artifact")
    report = json.loads(data["comparison.json"])
    lock = json.loads((folder.parent/"study.lock.json").read_bytes())
    locked = hashlib.sha256(json.dumps(lock,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    if (report.get("split") != "dev" or report.get("headline_eligible") is not False or
            report.get("study_sha256") != locked or report.get("paired_prompts") != 3111 or
            any(report["runs"][s]["prediction_rows"] != 3111 or report["runs"][s]["split"] != "dev"
                for s in ("small","large"))):
        raise ValueError("Unexpected study identity or denominator")
    pairs = list(csv.DictReader(io.StringIO(data["questions.csv"].decode("utf-8"))))
    docs = {row["agreement_id"] for row in pairs}
    questions = {row["hypothesis_id"] for row in pairs}
    keys = {(row["agreement_id"],row["hypothesis_id"],row["arm"]) for row in pairs}
    if (len(pairs) != 3111 or len(docs) != 61 or len(questions) != 17 or
            keys != {(d,q,a) for d in docs for q in questions for a in ("dense","hybrid","graph")}):
        raise ValueError("Incomplete or duplicate study records")
    return data


def entries(include_report=False):
    names={p.relative_to(ROOT).as_posix() for pattern in PATTERNS for p in ROOT.glob(pattern)}
    verified={}
    if include_report:
        verified={"benchmark/official/"+k:v for k,v in verified_report(ROOT/"benchmark/official").items()}
        study=ROOT/"benchmark/model_study/observed"
        if study.exists():
            verified.update({"benchmark/model_study/observed/"+k:v for k,v in verified_study(study).items()})
        evidence=ROOT/"benchmark/evidence/observed"
        if evidence.exists():
            from scripts.evidence_report import verify_pair
            for split,archive in zip(("dev","test"),verify_pair(evidence),strict=True):
                verified.update({"benchmark/evidence/observed/"+split+"/"+k:v for k,v in archive.items()})
        names.update(verified)
    for name in sorted(names):
        path=ROOT/name
        if not path.is_file() or path.resolve()!=path:
            raise ValueError("Missing file or symlink: "+name)
        data=verified[name] if name in verified else path.read_bytes()
        if name!="scripts/package.py" and SENSITIVE.search(data):
            raise ValueError("Potentially private identifier in "+name)
        yield name,data


def build(output,official):
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        staged=Path(folder)/"candidate.zip"
        with zipfile.ZipFile(staged,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
            for name,data in entries(official):
                info=zipfile.ZipInfo("clausetrace/"+name,date_time=(2026,12,13,0,0,0))
                info.external_attr=0o100644<<16
                archive.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
        staged.replace(output)
    print(hashlib.sha256(output.read_bytes()).hexdigest(),output)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=ROOT/"release/ClauseTrace-source.zip")
    parser.add_argument("--official",action="store_true")
    options=parser.parse_args()
    build(options.output,options.official)
