"""Fetch the pinned open weights and verify every input before loading."""
import json
import hashlib
from pathlib import Path
import secrets
import subprocess
import argparse
from .config import MODELS, HOME, BGE, BGE_REV, LLM, LLM_REV

LOCK = json.loads(Path(__file__).with_name("models.lock.json").read_text())


def verify_models(download=False):
    for rel, expected in LOCK.items():
        path = MODELS / rel
        if not path.exists() and download:
            path.parent.mkdir(parents=True, exist_ok=True)
            repo, rev = (BGE, BGE_REV) if rel.startswith("bge/") else (LLM, LLM_REV)
            leaf = "onnx/model.onnx" if rel.endswith(".onnx") else path.name
            tmp = path.with_suffix(".download")
            subprocess.run(["curl", "--fail", "--location", "--retry", "3", "--silent", "--show-error",
                            f"https://huggingface.co/{repo}/resolve/{rev}/{leaf}", "-o", str(tmp)], check=True)
            with tmp.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError(f"Download integrity check failed for {rel}")
            tmp.replace(path)
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"Model integrity check failed for {rel}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--token-only", action="store_true")
    args = parser.parse_args()
    HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    key = HOME / "graph-token"
    if not key.exists():
        key.touch(mode=0o600, exist_ok=False)
        key.write_text(secrets.token_hex(32) + "\n")
    if not args.token_only:
        verify_models(download=True)
        print("All model files verified")
