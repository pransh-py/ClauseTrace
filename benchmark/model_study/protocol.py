"""Pin the candidate and verify that the unchanged constrained decoder is valid."""
from __future__ import annotations

import hashlib
from pathlib import Path
import subprocess

from benchmark.common import digest, file_hash, read_json
from clausetrace.config import MODELS
from clausetrace.prepare import LOCK, verify_models
from scripts.freeze import LOCK as OFFICIAL, fingerprint

HERE = Path(__file__).parent
PLAN = read_json(HERE / "plan.json")
SIZES = ("small", "large")
TOKENIZER = ("merges.txt", "added_tokens.json", "special_tokens_map.json", "vocab.json",
             "tokenizer.json", "tokenizer_config.json")


def check_prepared(meta):
    if meta.get("split") != "dev" or any(k not in meta or meta[k] != v
                                          for k, v in PLAN["input"].items()):
        raise ValueError("Only the entire pinned development split is allowed")


def check_config(cfg):
    if (cfg["model_type"] != "qwen3" or cfg["tie_word_embeddings"] is not True or
            cfg["quantization"] != {"group_size": 64, "bits": 4}):
        raise ValueError("The frozen projection requires the pinned tied Qwen3 models")


def check_code():
    if file_hash(OFFICIAL) != PLAN["frozen_comparison"] or fingerprint() != read_json(OFFICIAL):
        raise ValueError("Original benchmark drift")
    files = {p.name: file_hash(p) for p in sorted(HERE.glob("*.py"))}
    files["plan.json"] = file_hash(HERE / "plan.json")
    if files != read_json(HERE / "study.lock.json"):
        raise ValueError("Study drift")
    return digest(files)


def weights(size, download=False):
    if size not in SIZES:
        raise ValueError("Unknown model")
    verify_models()
    for name in TOKENIZER:
        if PLAN["large_files"][name] != LOCK["qwen/" + name]:
            raise ValueError("Unmatched tokenizers")
    folder = MODELS / ("qwen" if size == "small" else "qwen4")
    if size == "large":
        folder.mkdir(parents=True, exist_ok=True)
        repo, revision = PLAN[size]["model"], PLAN[size]["model_revision"]
        for name, expected in PLAN["large_files"].items():
            path = folder / name
            source = path
            if download and not path.exists():
                source = folder / (name + ".download")
                subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", str(source),
                                f"https://huggingface.co/{repo}/resolve/{revision}/{name}"],
                               check=True)
            with source.open("rb") as fp:
                if hashlib.file_digest(fp, "sha256").hexdigest() != expected:
                    raise ValueError("Unverified model input " + name)
            if source != path:
                source.replace(path)
        if {p.name for p in folder.iterdir() if p.is_file()} != set(PLAN["large_files"]):
            raise ValueError("Unexpected candidate model input")
    check_config(read_json(folder / "config.json"))
    return folder


def load_answerer(folder):
    import mlx.core as mx
    from mlx_lm import load
    from clausetrace.answer import Answerer

    class LocalAnswerer(Answerer):
        def __init__(self):
            mx.set_cache_limit(96 * 1024**2)
            self.model, self.tokenizer = load(str(folder))

    return LocalAnswerer()


def probe(answerer):
    """Compare native and projected logits with separate caches on synthetic data."""
    import mlx.core as mx
    from mlx_lm.models.cache import make_prompt_cache
    from clausetrace.answer import PROMPT
    model, tok = answerer.model, answerer.tokenizer
    if not model.args.tie_word_embeddings or hasattr(model, "lm_head"):
        raise ValueError("Unexpected output head")
    symbols = [tok.encode(c, add_special_tokens=False) for c in "ABC0123456789]"]
    if any(len(ids) != 1 for ids in symbols):
        raise ValueError("Invalid constrained token")
    tokens = mx.array([ids[0] for ids in symbols])
    prompt = tok.apply_chat_template([
        {"role": "system", "content": PROMPT},
        {"role": "user", "content": "Passages\n[1] Return all copies.\nStatement\nReturn copies.\nAnswer:"}],
        tokenize=False, add_generation_prompt=True, enable_thinking=False)
    if "<think>\n\n</think>" not in prompt:
        raise ValueError("Reasoning mode differs")
    native, projected = make_prompt_cache(model), make_prompt_cache(model)
    errors = []
    for part in [tok.encode(prompt)] + [tok.encode(c, add_special_tokens=False)
                                        for c in ("A\n[", "1", "0")]:
        x = mx.array([part])
        expected = model(x, cache=native)[0, -1, tokens]
        hidden = model.model(x, cache=projected)[:, -1:, :]
        observed = model.model.embed_tokens.as_linear(hidden)[0, 0, tokens]
        mx.eval(expected, observed, [c.state for c in native], [c.state for c in projected])
        errors.append(mx.max(mx.abs(expected - observed)).item())
        if not mx.allclose(expected, observed, atol=0.125, rtol=0).item():
            raise ValueError("Projection disagrees with native model")
        for sl in (slice(0, 3), slice(3, None)):
            if mx.argmax(expected[sl]).item() != mx.argmax(observed[sl]).item():
                raise ValueError("Native and constrained top choices differ")
    return {"token_ids": [v[0] for v in symbols], "prompt": digest(prompt),
            "max_absolute_logits_errors": errors}
