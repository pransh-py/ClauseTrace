"""Reconstruct a counsel note from a session and a newly verified public ledger."""
from .exhibits import BY_KEY
from .review import Evidence, rehearse


def _scope(evidence):
    return dict(closing=evidence.closing, purpose=sorted(evidence.purpose),
                consent=sorted(evidence.consent))


def _delta(row):
    if not row["changed"]:
        return "unchanged"
    if row["history"]:
        return "historical"
    before, after = row["before"], row["after"]
    if before["ready"] != after["ready"]:
        return "newly_ready" if after["ready"] else "lost"
    if before["route"] != after["route"]:
        return "basis"
    return "evidence"


def counsel_note(review, trial, edges, roles):
    """Pin the preview or most recent saved evidence transition to this revision.

    A new request or notice advances the revision independently. Never project the
    previous evidence comparison over a population that did not exist at the time.
    """
    preview = review.base != trial
    baseline = review.base
    compared_to = review.version if preview else None
    if not preview and review.history:
        last = review.history[-1]
        if last["version"] + 1 == review.version:
            baseline = Evidence.model_validate(last["before"])
            compared_to = last["version"]
    result = rehearse(review.rows, baseline, trial, edges, roles)
    citations, index = [], {}

    def reference(edge):
        if edge is None:
            return None
        key, part = edge["source"], edge["part"]
        identity = (key, part, edge["version"])
        if identity not in index:
            source = BY_KEY[key]
            citations.append(dict(key=key, part=part, version=edge["version"],
                                  range=[edge["start"],edge["end"]], digest=edge["digest"],
                                  section=source.section, title=source.title, url=source.url,
                                  text=source.fragments[part]))
            index[identity] = len(citations)
        return index[identity]

    def branches(path):
        primary, alternate = [], []
        for step in path["steps"]:
            edge = step["citation"]
            # The unverified-category warning may also cite the consent clause.
            # It does not establish that written consent was supplied.
            consent = edge and edge["src"] == "route:consent" and step["state"] == "match"
            target = alternate if path["route"] == "Prior written consent" and not consent else primary
            target.append(step)
        return primary, alternate

    def trace(steps):
        return [dict(title=s["title"], state=s["state"], detail=s["detail"],
                     ref=reference(s["citation"])) for s in steps]

    requests = []
    for row in result["rows"]:
        old, current = row["before"], row["after"]
        fields = {k:row[k] for k in ("id","recipient","file","role","date_on","purpose")}
        group = "history" if row["history"] else "ready" if current["ready"] else "missing"
        primary, independent = branches(current)
        steps, other = trace(primary), trace(independent)
        prior = [reference(s["citation"]) for s in branches(old)[0] if s["citation"]]
        assumptions = [k for k in ("purpose","consent") if row["id"] in getattr(trial,k)]
        requests.append(dict(**fields, group=group, change=_delta(row), label=current["label"],
                             route=current["route"], missing=current["missing"], steps=steps,
                             alternative_steps=other, assumptions=assumptions, previous_label=old["label"],
                             previous_route=old["route"], previous_refs=prior))
    return dict(version=review.version, preview=preview, compared_to=compared_to,
                saved=_scope(baseline), trial=_scope(trial), requests=requests, citations=citations,
                active=sum(r["group"] != "history" for r in requests),
                ready=sum(r["group"] == "ready" for r in requests),
                newly_ready=result["newly_ready"], lost=result["lost"])
