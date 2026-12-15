"""Opt-in llama.cpp client for the fixed public demo and a separate dev experiment.

Deliberately outside the web and the registered MLX execution paths. No URL,
credential, user input, or model option comes from a web request.
"""
from __future__ import annotations

from hashlib import sha256
from http.client import HTTPConnection, HTTPSConnection, HTTPException
import json
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

from .answer import LABELS, PROMPT

ALIAS = "ct-qwen3-8b"
GGUF = "d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785"
MAX_BYTES = 131072
MAX_TOKENS = 16


class ReaderError(RuntimeError):
    """Sanitized service failure. The caller must not substitute another model."""


def endpoint(url):
    parsed = urlsplit(url)
    if (parsed.path not in ("", "/") or parsed.query or parsed.fragment or
            parsed.username is not None or parsed.password is not None or
            any(c.isspace() for c in url)):
        raise ValueError("Use an origin without user info, path, query or fragment")
    host = parsed.hostname or ""
    if parsed.scheme == "http" and host == "127.0.0.1" and parsed.port:
        return host, parsed.port, False
    name = r"[a-z0-9][a-z0-9-]{0,62}"
    if (parsed.scheme == "https" and parsed.port in (443, None) and
            re.fullmatch(name + r"\." + name + r"\.ts\.net", host)):
        return host, 443, True
    raise ValueError("Expected loopback HTTP with port or the private tailnet HTTPS host")


def render(statement, selected, texts):
    if (not selected or len(set(selected)) != len(selected) or
            any(type(i) is not int or not 0 <= i < len(texts) for i in selected)):
        raise ValueError("Invalid public passage selection")
    body = "\n".join(f"[{n}] {texts[i]}" for n, i in enumerate(selected, 1))
    # Qwen3 non-thinking serialization. The dev harness verifies each prompt
    # against the MLX SHA-256 before making the corresponding server call.
    return (f"<|im_start|>system\n{PROMPT}<|im_end|>\n"
            f"<|im_start|>user\nPassages\n{body}\nStatement\n{statement}\nAnswer:<|im_end|>\n"
            "<|im_start|>assistant\n<think>\n\n</think>\n\n")


def grammar(count):
    slots = " | ".join(f'"{i}"' for i in range(1, count+1))
    return 'root ::= "C" | [AB] "\\n[" (' + slots + ') "]"\n'


def parse(obj, selected):
    if (not isinstance(obj, dict) or obj.get("model") != ALIAS or
            obj.get("stop_type") != "eos" or obj.get("truncated") is not False or
            not isinstance(obj.get("content"), str) or
            any(type(obj.get(k)) is not int or obj[k] <= 0
                for k in ("tokens_evaluated", "tokens_predicted")) or
            obj["tokens_predicted"] > MAX_TOKENS):
        raise ReaderError("Missing, mismatched or incomplete server reading")
    content = obj["content"]
    if content == "C":
        return LABELS["C"], []
    match = re.fullmatch(r"([AB])\n\[([1-9][0-9]{0,4})\]", content)
    if not match or int(match[2]) > len(selected):
        raise ReaderError("Invalid label or cited position")
    return LABELS[match[1]], [selected[int(match[2])-1]]


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ReaderError("Duplicate response fields")
    return dict(pairs)


class Reader:
    def __init__(self, url, key, *, timeout=90):
        self.host, self.port, self.tls = endpoint(url)
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,128}",key):
            raise ValueError("Invalid local API key format")
        self.key = key
        self.timeout = timeout

    @classmethod
    def from_env(cls):
        try:
            keyfile = Path(os.environ["CT_LLAMA_KEY_FILE"])
            if keyfile.is_symlink() or not keyfile.is_file() or keyfile.stat().st_mode & 0o077:
                raise ReaderError("Store the server key in a private regular file with mode 0600")
            return cls(os.environ["CT_LLAMA_URL"], keyfile.read_text().strip())
        except (KeyError, ValueError, OSError):
            raise ReaderError("Check CT_LLAMA_URL and CT_LLAMA_KEY_FILE") from None

    def classify(self, statement, selected, texts):
        prompt = render(statement, selected, texts)
        return self.read_prompt(prompt, selected)

    def read_prompt(self, prompt, selected):
        request = {"prompt": prompt, "model": ALIAS, "grammar": grammar(len(selected)),
                   "n_predict": MAX_TOKENS, "temperature": 0, "seed": 70, "stream": False,
                   "cache_prompt": False, "repeat_penalty": 1.0}
        conn = (HTTPSConnection if self.tls else HTTPConnection)(self.host, self.port, timeout=self.timeout)
        try:
            conn.request("POST", "/completion", body=json.dumps(request).encode(),
                         headers={"Content-Type":"application/json", "Authorization":"Bearer "+self.key})
            response = conn.getresponse()
            if response.status != 200 or response.headers.get_content_type() != "application/json":
                raise ReaderError(f"Local inference unavailable (HTTP {response.status})")
            payload = response.read(MAX_BYTES+1)
            if len(payload) > MAX_BYTES:
                raise ReaderError("Oversize inference response")
            obj = json.loads(payload, object_pairs_hook=unique)
        except (ValueError, OSError, HTTPException, RecursionError):
            raise ReaderError("Local inference timed out or returned invalid data") from None
        finally:
            conn.close()
        label, cited = parse(obj, selected)
        return label, cited, {"input_tokens":obj["tokens_evaluated"],"output_tokens":obj["tokens_predicted"],
                              "prompt_sha256":sha256(prompt.encode()).hexdigest(),
                              "cost_usd":0.0,"billing":"self-hosted, local compute unpriced"}
