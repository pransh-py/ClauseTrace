"""One short-lived process owns a bundle, the graph connection and local inference."""

from __future__ import annotations

import asyncio
import json
import os
import resource
import sys

from .agreements import InputError, iso, read_sources
from .contract_evidence import _terms
from .contract_graph import ContractGraph
from .contract_impact import Register, extend_bundle, request_text
from .contract_reader import ContractReader
from .volatile import destroy
from .web_reader import UploadReader, dated_question


def send(value):
    print(json.dumps(value, ensure_ascii=True, allow_nan=False), flush=True)


async def run():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    line = sys.stdin.buffer.readline()
    setup = json.loads(line)
    bundle = read_sources(setup["documents"])
    connection = setup["connection"]
    graph = ContractGraph(connection, bundle)
    register = Register()
    excluded = []
    source_dates = [(d.effective, d.basis, d.date_quote) for d in bundle.docs]
    dates = setup.get("as_of")
    del setup, line
    try:
        await graph.build()
        state = await graph.snapshot(dates)
        reader = graph.extractor.reader
        qa = None
        send(dict(state, impact=[]))
        for line in sys.stdin.buffer:
            try:
                request = json.loads(line)
                if "extend" in request:
                    # Build against the same disposable node but in a fresh
                    # namespace. Keep the original evidence until validation succeeds.
                    candidate = extend_bundle(bundle, request.pop("extend"))
                    original_dates = source_dates + [
                        (d.effective, d.basis, d.date_quote)
                        for d in candidate.docs[len(bundle.docs) :]
                    ]
                    for prev, doc in zip(bundle.docs, candidate.docs):
                        doc.effective, doc.basis, doc.date_quote = (
                            prev.effective,
                            prev.basis,
                            prev.date_quote,
                        )
                    stage = ContractGraph(connection, candidate, f"review_{len(candidate.docs)}")
                    try:
                        await stage.build()
                        updated = await stage.snapshot(state["as_of"], excluded)
                    except BaseException:
                        await stage.close()
                        raise
                    await graph.close()
                    graph, bundle, state, source_dates = (
                        stage,
                        candidate,
                        updated,
                        original_dates,
                    )
                    reader = graph.extractor.reader
                    qa = None
                elif "track" in request or "forget" in request:
                    if len(request) != 1:
                        raise InputError("Update the timeline and requests separately.")
                    state = await graph.snapshot(state["as_of"], excluded)
                    if "track" in request:
                        data = request["track"]
                        question = request_text(data)
                        if reader is None:
                            reader = ContractReader(bundle)
                        answer = reader.ask(question, state, "request")
                        # Disclosure-only retrieval misses independent term, use
                        # and retention conditions. Also rank the actual facts
                        # without the fixed disclosure question prefix.
                        contextual = []
                        if not data.get("grounds"):
                            focus = " ".join(data[k] for k in ("reason", "recipient", "file"))
                            relevant, _ = reader.rank(focus, state)
                            contextual = [
                                c["id"]
                                for c in relevant[:2]
                                if c["status"] == "active" and _terms(focus) & _terms(c["text"])
                            ]
                        tracked = register.track(state, data, answer, contextual)
                        send(dict(answer, tracked=tracked, impact=register.report(state)))
                        continue
                    register.remove(request["forget"])
                else:
                    as_of = iso(request.get("as_of") or state["as_of"])
                    mode = request.get("mode", "question")
                    if "question" in request and mode == "question":
                        date, question = dated_question(request["question"])
                        if date and request.get("as_of") and date != as_of:
                            raise InputError("Use the same date in the question and the review.")
                        as_of = date or as_of
                    refresh = as_of != state["as_of"] or "exclude" in request or "dates" in request
                    skip = request.get("exclude", excluded)
                    if (
                        not isinstance(skip, list)
                        or any(type(i) is not int or not 1 <= i < len(bundle.docs) for i in skip)
                        or len(set(skip)) != len(skip)
                    ):
                        raise InputError("Choose amendments from this review.")
                    if "dates" in request:
                        values = request["dates"]
                        if not isinstance(values, list) or len(values) != len(source_dates):
                            raise InputError("Check the number of dates.")
                        resolved = [
                            (iso(d), "entered", "") if d else orig
                            for d, orig in zip(values, source_dates)
                        ]
                        for doc, values in zip(bundle.docs, resolved):
                            doc.effective, doc.basis, doc.date_quote = values
                    updated = await graph.snapshot(as_of, skip)
                    if "question" in request:
                        if reader is None:
                            reader = ContractReader(bundle)
                        if mode == "question":
                            if qa is None:
                                qa = UploadReader(reader)
                            answer = qa.ask(question, updated)
                        else:
                            answer = reader.ask(request["question"], updated, mode)
                        state, excluded = updated, skip
                        if refresh:
                            answer["snapshot"] = dict(state, impact=register.report(state))
                        send(answer)
                        continue
                    state, excluded = updated, skip
                send(dict(state, impact=register.report(state)))
            except InputError as e:
                send({"invalid": str(e)})
    finally:
        await graph.close()


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except InputError as exc:
        send({"invalid": str(exc)})
    except Exception as exc:
        send({"failure": type(exc).__name__})
    finally:
        # On parent death the pipe closes. The next launch also reconciles orphan handles.
        if os.getppid() == 1:
            destroy(sys.argv[1])
