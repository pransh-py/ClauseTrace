"""Only local resources are accepted. Public and evaluation deployments use separate homes."""
import os
from pathlib import Path

HOME = Path(os.environ.get("CT_HOME", ".runtime")).resolve()
MODELS = Path(os.environ.get("CT_MODELS", HOME / "models")).resolve()
GRAPH_PORT = int(os.environ.get("CT_GRAPH_PORT", 17687))
GRAPH_IMAGE = "ghcr.io/hydra-db/hydradb:0.5.0@sha256:6edb164cfe06015443bbc67003c68ee5e04e42b2d4f088779867ff1654b9bc0b"
CAP = 800
WINDOW = 200
BGE = "BAAI/bge-small-en-v1.5"
BGE_REV = "5c38ec7c405ec4b44b94cc5a9bb96e735b38267a"
LLM = "mlx-community/Qwen3-1.7B-4bit"
LLM_REV = "3b1b1768f8f8cf8351c712464f906e86c2b8269e"
