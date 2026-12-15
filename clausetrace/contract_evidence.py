"""Rank evidence for the requested fact, then attach independently inspectable context."""

from __future__ import annotations

import re

_SKIP = frozenset(
    """
a an are at as any and be between both by can could does do did during for from given has have had how i in
information confidential confidentiality agreement amendment is it its may must my no of on or our party
parties recipient receiver receiving discloser disclosing shall should that the their them they this to under
us we what when where which who why will with would after before about whether need there these those all
terms contract document also apply applicable please tell me
""".split()
)

_TIME_QUESTION = re.compile(
    r"\b(when|how (?:long|soon|quickly|many (?:days|months|years)|much (?:written )?notice)|deadlines?|expir\w*|duration|term of|period|time limit|termination date|timeframe)\b",
    re.I,
)
_MEASURE = re.compile(
    r"\b(?:days?|months?|hours?|minutes?|years?|weeks?|immediately|promptly|indefinitely|perpetu\w+|forever|until|upon|[12]\d{3})\b",
    re.I,
)
_QUALIFIER = re.compile(
    r"\b(?:unless|except\w*|however|provided|notwithstanding|but|without|other than|subject to|shall not apply|does not apply|need not|for the avoidance of doubt)\b",
    re.I,
)
_ACTION = re.compile(
    r"\b(?:shall|will|agrees?|obligat\w*|must|require\w*|entitled|permi\w*|not|may|prohibit\w*|authoriz\w*|consent|allow\w*)\b",
    re.I,
)


def _terms(text):
    terms = set()
    for word in re.findall(r"[a-z0-9]+", text.casefold()):
        if word in _SKIP or len(word) < 2:
            continue
        root = re.sub(r"(?:ies|ing|ed|es|s)$", "", word) if len(word) > 5 else word
        terms.add(root[:6])
    return terms


def shortlist(question, rows):
    # Numeric deadlines, dates and defined terms have different evidentiary needs.
    terms = _terms(question)
    temporal = bool(_TIME_QUESTION.search(question))
    scores = []
    for pos, c in enumerate(rows):
        text = c.get("text", "")
        shared = terms & _terms(text)
        measured = bool(_MEASURE.search(text))
        merit = 1 / (1 + pos) + len(shared) / max(1, len(terms))
        if temporal:
            merit += 0.65 if measured else -0.4
        if shared and c.get("revised"):
            merit += 0.35
        if _ACTION.search(text):
            merit += 0.12
        if "status" in c and c["status"] == "removed":
            merit += 0.25
        scores.append((merit, pos, shared, measured))
    scores.sort(key=lambda x: (-x[0], x[1]))
    if temporal and any(shared and measured for _, _, shared, measured in scores):
        scores = [entry for entry in scores if entry[3]]
    return [rows[pos] for _, pos, _, _ in scores[:5]]


def support_for(question, winner, rows, state, links):
    if not winner or not state.get("clauses"):
        return []
    clauses = [dict(c, text=c.get("live_text", c["text"])) for c in state["clauses"]]
    pos = {c["id"]: i for i, c in enumerate(clauses)}
    if winner not in pos:
        return []
    lead = clauses[pos[winner]]
    terms = _terms(question)
    covered = _terms(lead["text"])
    scored = {}

    def add(k, reason, weight):
        if k == winner or k not in pos:
            return
        c = clauses[pos[k]]
        if not c["text"].strip():
            return
        if c.get("status") not in ("active", "removed", "review"):
            return
        if c["status"] == "review" and lead["status"] != "review":
            return
        if k not in scored or scored[k][0] < weight:
            scored[k] = (weight, reason)

    # Include both halves of a partial obligation, even across documents.
    trail = {}
    for ch in links.get(winner, []):
        if ch.get("status") != "applied" or ch.get("valid_until") or "version" not in ch:
            continue
        if ch["kind"] != "modifies":
            continue
        head = ch["instruction"]
        for part in ch["version"]["pieces"]:
            key = part["id"]
            if key == winner or key not in pos:
                continue
            c = clauses[pos[key]]
            if (
                len(ch["version"]["pieces"]) <= 4
                or terms & _terms(c["text"])
                or _QUALIFIER.search(c["text"][:130])
            ):
                add(key, "current version", 7)
                trail[key] = list(dict.fromkeys((winner, head, key)))
    for k in lead.get("qualifiers", []):
        add(k, "qualification", 6)
    for k in lead.get("references", []):
        if k in pos and terms & _terms(clauses[pos[k]]["text"]):
            add(k, "reference", 3)
    # A shared edit can span page breaks. Keep old text with partial changes,
    # but never serve superseded text as a second live rule.
    for ch in links.get(winner, []):
        if ch["status"] == "future":
            continue
        if ch["kind"] in ("modifies", "adds"):
            for k in ch["previous"] + ch["passages"]:
                if k in pos and terms & _terms(clauses[pos[k]]["text"]):
                    add(k, "amendment", 4)
    for c in clauses[max(0, pos[winner] - 2) : pos[winner] + 3]:
        if c["doc"] != lead["doc"] or c.get("section") != lead.get("section"):
            continue
        termset = _terms(c["text"])
        if (_QUALIFIER.search(c["text"][:125]) or _QUALIFIER.search(lead["text"][:125])) and abs(
            pos[c["id"]] - pos[winner]
        ) == 1:
            add(c["id"], "adjacent qualification", 5)
        elif terms & (termset - covered):
            add(c["id"], "same provision", 3)
    for row in rows:
        if row["id"] not in pos:
            continue
        c = clauses[pos[row["id"]]]
        if terms & (_terms(c["text"]) - covered) and (
            c.get("section")
            and c["doc"] == lead["doc"]
            and c.get("section") == lead.get("section")
            or any(ch in links.get(winner, []) for ch in links.get(c["id"], []))
        ):
            add(c["id"], "related wording", 2)
    return [
        dict(id=k, via=trail.get(k, [winner, k]), relation=scored[k][1])
        for k in sorted(scored, key=lambda k: (-scored[k][0], abs(pos[k] - pos[winner]), pos[k]))[:3]
    ]


def needs_check(question, candidate, picked):
    """Recheck only on a grounded topic match and a significant evidence gap."""
    if picked == candidate:
        return False
    text = candidate.get("text", "")
    terms = _terms(question)
    common = terms & _terms(text)
    if not common or len(common) < min(2, len(terms)) and len(terms) > 3:
        return False
    timed = _TIME_QUESTION.search(question)
    if timed and not _MEASURE.search(text):
        return False
    if not picked:
        return bool(timed or len(common) > 1 or _ACTION.search(text))
    other = picked.get("text", "")
    return bool(
        (timed and not _MEASURE.search(other))
        or (
            len(common) > len(terms & _terms(other))
            and _ACTION.search(text)
            and not _ACTION.search(other)
        )
    )
