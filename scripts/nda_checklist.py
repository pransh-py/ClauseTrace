"""Check the 17 ContractNLI statements on a redacted NDA and its dated amendments."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from clausetrace import volatile
from clausetrace.config import MODELS, HOME
from scripts.review_agreements import payload


def execute(files, as_of, model):
    if not (model / "scope.npz").is_file() or not (model / "train.json").is_file():
        raise ValueError("Run make evidence-train before running the checklist.")
    name = volatile.handle()
    try:
        uri, _ = volatile.allocate(name)
        with TemporaryDirectory(prefix="checklist-") as tmp:
            home = Path(tmp)
            (home / "graph-token").symlink_to(volatile.folder(name) / "key")
            if (HOME / "libClauseOCR.dylib").is_file():
                (home / "libClauseOCR.dylib").symlink_to(HOME / "libClauseOCR.dylib")
            env = dict(
                os.environ,
                CT_MODELS=str(MODELS),
                CT_HOME=str(home),
                CT_GRAPH_PORT=uri.rsplit(":", 1)[1],
                HF_HUB_OFFLINE="1",
                TRANSFORMERS_OFFLINE="1",
                TOKENIZERS_PARALLELISM="false",
            )
            proc = subprocess.run(
                [sys.executable, "-B", "-m", "clausetrace.checklist"],
                env=env,
                input=json.dumps(dict(files=files, as_of=as_of, model=str(model))),
                text=True,
                capture_output=True,
                timeout=240,
                check=True,
            )
            result = json.loads(proc.stdout)
    finally:
        volatile.destroy(name)
    if "invalid" in result:
        raise ValueError(result["invalid"])
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("files", type=Path, nargs="+", help="Original first, amendments next")
    ap.add_argument("--as-of", help="YYYY-MM-DD, defaults to today")
    ap.add_argument(
        "--effective",
        action="append",
        default=[],
        metavar="INDEX=YYYY-MM-DD",
        help="Confirm a file's effective date, numbering from 1",
    )
    ap.add_argument("--model-dir", type=Path, default=MODELS / "scope-v2")
    ap.add_argument(
        "--json", action="store_true", help="Include retrieval paths and exact cited text on stdout"
    )
    opt = ap.parse_args()
    if len(opt.files) > 12 or any(
        not p.is_file() or p.stat().st_size > 8 * 1024**2 for p in opt.files
    ):
        ap.error("Supply up to twelve files of at most 8 MiB each.")
    files = payload(opt.files)
    for entry in opt.effective:
        key, _, date = entry.partition("=")
        if not key.isdecimal() or not 1 <= int(key) <= len(files) or not date:
            ap.error("Use --effective 1=YYYY-MM-DD for a listed file.")
        files[int(key) - 1]["effective"] = date
    try:
        result = execute(files, opt.as_of, opt.model_dir.resolve())
    except ValueError as error:
        ap.error(str(error))
    if opt.json:
        print(json.dumps(result, indent=2, allow_nan=False))
        return
    print(result["as_of"], result["notice"])
    print(
        "Each citation gives a file number and extracted text offsets. Use --json for source paths."
    )
    for row in result["checks"]:
        print("\n" + row["statement"])
        print(row["label"])
        for idx in row["cited"]:
            ref = result["passages"][idx]
            print(
                " ",
                ", ".join(f"File {p['file']} [{p['start']},{p['end']})" for p in ref["sources"]),
                json.dumps(ref["text"], ensure_ascii=True),
            )
    print("\nModel", result["model_sha256"])


if __name__ == "__main__":
    main()
