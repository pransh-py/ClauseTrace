"""Prepare the small, public release report without copying any private run files."""
from pathlib import Path
import argparse
import json
import tempfile
from benchmark.common import canonical, file_hash, read_json
from scripts.package import REPORT_FILES, verified_report, ROOT
from scripts.report import export


def stage(run, target):
    if not (run/"predictions.seal.json").is_file():
        raise ValueError("Unsealed run")
    if read_json(run/"summary.json").get("split")!="test":
        raise ValueError("Only a complete test run can be staged")
    workflow = read_json(run/"workflow.json")
    if workflow.get("benchmark") is not False or not workflow.get("request_checks"):
        raise ValueError("Missing separate fixture audit")
    allowed=("benchmark","comparisons","request_checks","changed","missed","rechecked",
             "unaffected_rechecked","roles","unrelated_roles","edges","scope","fixture","interpretation")
    if set(workflow)!=set(allowed):
        raise ValueError("Unexpected workflow fields")
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        candidate=Path(tmp).resolve()/"verified"
        export(run,candidate)
        (candidate/"workflow.json").write_text(json.dumps(workflow,sort_keys=True,indent=2)+"\n")
        digests={name:file_hash(candidate/name) for name in REPORT_FILES if name!="checksums.json"}
        (candidate/"checksums.json").write_bytes(canonical(digests)+b"\n")
        expected=verified_report(candidate)
        if target.exists():
            if verified_report(target.resolve())!=expected:
                raise ValueError("Another release is already staged. Use a separate checkout.")
        else:
            candidate.rename(target)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("run",type=Path)
    args=parser.parse_args()
    stage(args.run,ROOT/"benchmark/official")
