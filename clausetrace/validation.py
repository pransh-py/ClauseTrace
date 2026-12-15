"""Validate the public answer and its exact evidence before displaying a result."""
import math
from .answer import LABELS
from .config import CAP


def validate_reading(result, count):
    def span(i):
        return type(i) is int and 0 <= i < count

    def valid_ids(ids):
        return isinstance(ids, list) and all(map(span, ids)) and len(ids) == len(set(ids))

    ids, cited, label = result["retrieved"], result["cited"], result["label"]
    if (result.get("error") is not None or label not in LABELS.values() or
            not valid_ids(ids) or not ids or not valid_ids(cited) or not set(cited) <= set(ids) or
            len(cited) != int(label != "NotMentioned")):
        raise ValueError("Unverified answer or citation")
    budget = result["source_tokens"]
    if type(budget) is not int or not 0 < budget <= CAP:
        raise ValueError("Invalid source budget")
    path = result["path"]
    if (not isinstance(path, list) or len(path) != len(ids) or
            any(not span(p["span"]) or p["span"] != i for i, p in zip(ids, path))):
        raise ValueError("Mismatched evidence path")
    for p in path:
        via = p["via"]
        if via == "HydraDB":
            if not p.get("edges"):
                raise ValueError("Missing evidence links")
            for e in p["edges"]:
                if (e["kind"] not in {"MENTIONS", "DEFINED_BY", "REFERS_TO", "QUALIFIES", "GOVERNED_BY"}
                        or f'span:{p["span"]}' not in (e["src"], e["dst"])):
                    raise ValueError("Unrelated evidence link")
        elif via == "list introduction":
            if not span(p["child"]):
                raise ValueError("Invalid list child")
        elif via not in ("cosine", "rrf") or type(p["rank"]) is not int or p["rank"] < 1:
            raise ValueError("Invalid retrieval trace")
    timing, = result["attempts"]
    for key in ("retrieval_ms", "inference_ms"):
        ms = timing[key]
        if type(ms) not in (int, float) or not math.isfinite(ms) or ms < 0:
            raise ValueError("Invalid timing")
