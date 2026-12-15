"""Run the registered evidence reader over a dated, source-backed NDA snapshot."""

from __future__ import annotations

from collections import Counter
from hashlib import sha256
import re

from .agreements import InputError
from .clause_versions import Span


def current_sources(state):
    """Replay the verified fragment splices, then reconcile against every surviving range."""
    clauses = {c["id"]: c for c in state["clauses"]}
    if (
        state["warnings"]
        or any(c["status"] == "review" for c in clauses.values())
        or any(ch["status"] not in {"future", "applied"} for ch in state["changes"])
    ):
        raise InputError("Resolve the date or amendment warnings in the agreement review first.")
    if not any(c["doc"] == 0 and c["status"] in ("active", "superseded") for c in clauses.values()):
        raise InputError("No original agreement is in effect at the requested date.")

    def fragment(p, changes):
        c = clauses[p.id]
        if (
            not c["start"] <= p.start < p.end <= c["end"]
            or p.join.strip()
            or len(p.text(clauses)) != p.end - p.start
        ):
            raise InputError("A version could not be mapped to its source.")
        return (p, changes)

    order = [
        fragment(Span(c["id"], c["start"], c["end"], "\n"), ())
        for c in clauses.values()
        if c["doc"] == 0
    ]
    for ch in state["changes"]:
        if ch["status"] == "future":
            continue
        if ch["kind"] == "renumbers":
            raise InputError("Review section renumbering before checking statements.")
        if ch["kind"] == "supplements":
            for key in ch["passages"]:
                c = clauses[key]
                order.append(fragment(Span(key, c["start"], c["end"], "\n"), (ch["instruction"],)))
            continue
        version = ch.get("version")
        if not version:
            raise InputError("No verified amendment projection available.")
        replaced = set(ch["previous"])
        anchor = next((i for i, (p, _) in enumerate(order) if p.id in replaced), len(order))
        history = tuple(
            dict.fromkeys(
                [k for p, links in order if p.id in replaced for k in links] + [ch["instruction"]]
            )
        )
        patch = [fragment(Span(**entry), history) for entry in version["pieces"]]
        if "".join(p.join + p.text(clauses) for p, _ in patch) != version["text"]:
            raise InputError("The revised text does not match its source offsets.")
        if patch:
            first = patch[0][0]
            patch[0] = (Span(first.id, first.start, first.end, "\n"), history)
        order = order[:anchor] + patch + [x for x in order[anchor:] if x[0].id not in replaced]

    wanted = Counter()
    for c in clauses.values():
        if c["status"] != "active":
            continue
        if c["doc"] and not c.get("supplement") and "live_ranges" not in c:
            continue
        for a, b in c.get("live_ranges", [[c["start"], c["end"]]]):
            wanted[c["id"], a, b] += 1
    if not wanted or wanted != Counter((p.id, p.start, p.end) for p, _ in order):
        raise InputError("Review the unresolved source ranges before checking statements.")

    refs = []
    for p, history in order:
        c = clauses[p.id]
        if not refs or "\n" in p.join:
            refs.append(dict(text="", sources=[], changes=[]))
        row = refs[-1]
        value = p.text(clauses)
        row["text"] += (p.join if row["sources"] else "") + value
        row["sources"].append(
            dict(
                id=p.id,
                file=c["doc"] + 1,
                page=c["page"],
                section=c["section"],
                start=p.start,
                end=p.end,
                text=value,
            )
        )
        row["changes"] = list(dict.fromkeys([*row["changes"], *history]))
    text = "\n".join(r["text"] for r in refs)
    cursor = 0
    spans = []
    for r in refs:
        end = cursor + len(r["text"])
        spans.append([cursor, end])
        cursor = end + 1
    return dict(id=sha256(text.encode()).hexdigest(), text=text, spans=spans), refs


def locate(refs, indices):
    if not all(type(i) is int and 0 <= i < len(refs) for i in indices):
        raise ValueError("Unbound citation")
    return [refs[i] for i in indices]


def check_trace(answer, count):
    from .config import CAP

    ids = answer["retrieved"]
    cited = answer["cited"]
    if (
        answer.get("error")
        or not ids
        or len(ids) != len(set(ids))
        or any(type(i) is not int or not 0 <= i < count for i in ids + cited)
        or not set(cited) <= set(ids)
        or len(cited) != len(set(cited))
        or len(cited) > 3
        or answer["label"] not in ("Entailment", "Contradiction", "NotMentioned")
        or bool(cited) != (answer["label"] != "NotMentioned")
        or not 0 < answer["source_tokens"] <= CAP
        or [p["span"] for p in answer["path"]] != ids
    ):
        raise ValueError("Unverified checklist answer")
    for path in answer["path"]:
        if path["via"] == "rrf" and path["rank"] >= 1:
            continue
        if path["via"] != "HydraDB" or not path.get("edges"):
            raise ValueError("Missing graph path")
        seen = {f"span:{path['span']}"}
        pending = list(path["edges"])
        while pending:
            edge = next((e for e in pending if {e["src"], e["dst"]} & seen), None)
            if edge is None or edge["kind"] not in {
                "QUALIFIES",
                "GOVERNED_BY",
                "DEFINED_BY",
                "REFERS_TO",
                "MENTIONS",
            }:
                raise ValueError("Disconnected source path")
            for node in (edge["src"], edge["dst"]):
                if (
                    node == edge["dst"]
                    and edge["kind"] == "MENTIONS"
                    and re.fullmatch("topic:[a-z]+", node)
                ):
                    continue
                if not re.fullmatch(r"span:[0-9]+", node) or int(node[5:]) >= count:
                    raise ValueError("Unverified source path")
                seen.add(node)
            pending.remove(edge)


async def review(bundle, as_of, connection, model):
    from pathlib import Path
    import json
    from benchmark.common import read_json
    from benchmark.evidence.train import check_model
    from benchmark.evidence.protocol import check_code
    from benchmark.prepare import PINS_PATH, verify_bytes
    from .config import HOME, GRAPH_PORT
    from .contract_graph import ContractGraph
    from .scope_engine import ScopeEngine

    # Refuse to send an uploaded agreement to the public or benchmark graph.
    key = HOME / "graph-token"
    if (
        not key.is_symlink()
        or key.resolve().name != "key"
        or not re.fullmatch("ct-nda-[1-9][0-9]*-[0-9a-f]{24}", key.resolve().parent.name)
        or connection != ("bolt://127.0.0.1:" + str(GRAPH_PORT), key.read_text().strip())
    ):
        raise InputError("Expected a temporary review graph.")
    checkpoint = Path(model) / "scope.npz"
    meta = check_model(checkpoint, check_code())
    original = (Path(model) / "train.json").read_bytes()
    verify_bytes(original, read_json(PINS_PATH)["splits"]["train"])
    statements = [m["hypothesis"] for m in json.loads(original)["labels"].values()]
    graph = ContractGraph(connection, bundle)
    try:
        await graph.build()
        state = await graph.snapshot(as_of)
    finally:
        await graph.close()
    doc, refs = current_sources(state)
    engine = ScopeEngine(HOME, checkpoint)
    try:
        await engine.setup()
        await engine.index(doc)
        if any(n > 800 for n in engine.indexed.lengths):
            raise InputError("A clause exceeds the reader budget. Review the source manually.")
        checks = []
        for claim in statements:
            answer = await engine.ask(doc["id"], claim, "graph")
            check_trace(answer, len(refs))
            checks.append(
                dict(
                    statement=claim,
                    label=answer["label"],
                    cited=answer["cited"],
                    path=answer["path"],
                    source_tokens=answer["source_tokens"],
                )
            )
    finally:
        await engine.close()
    cited = {j for answer in checks for j in answer["cited"]}
    # Include exact text only for citations. The full search path still points to source offsets.
    sources = []
    for i, row in enumerate(refs):
        if i in cited:
            sources.append(locate(refs, [i])[0])
        else:
            sources.append(
                dict(
                    changes=row["changes"],
                    sources=[
                        {k: v for k, v in source.items() if k != "text"}
                        for source in row["sources"]
                    ],
                )
            )
    instructions = {c["id"]: c for c in state["clauses"]}
    history = []
    for change in state["changes"]:
        c = instructions[change["instruction"]]
        history.append(
            dict(
                instruction=c["id"],
                file=c["doc"] + 1,
                start=c["start"],
                end=c["end"],
                operation=change["kind"],
                section=change["target"],
                date=change["date"],
                status=change["status"],
                previous=change.get("previous", []),
            )
        )
    return dict(
        as_of=state["as_of"],
        model_sha256=meta["sha256"],
        checks=checks,
        passages=sources,
        amendments=history,
        documents=[
            dict(file=i + 1, name=d.name, effective=d.effective) for i, d in enumerate(bundle.docs)
        ],
        notice="Screening only. Check the source wording and all amendments before relying on a reading.",
    )


def worker():
    import asyncio
    import json
    import resource
    import sys
    from .agreements import read_sources
    from .config import HOME, GRAPH_PORT

    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    request = json.load(sys.stdin)
    bundle = read_sources(request["files"])
    connection = ("bolt://127.0.0.1:" + str(GRAPH_PORT), (HOME / "graph-token").read_text().strip())
    return asyncio.run(review(bundle, request["as_of"], connection, request["model"]))


if __name__ == "__main__":
    import json

    try:
        output = worker()
    except InputError as error:
        output = dict(invalid=str(error))
    except Exception as error:
        output = dict(
            invalid="No checklist was issued. Check the reader and temporary graph. "
            + type(error).__name__
        )
    print(json.dumps(output, allow_nan=False))
