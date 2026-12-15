"""Session-only evidence dependencies for the uploaded agreement workspace.

Compare two date projections of the *same* append-only set of sources. A difference
means a person should revisit the evidence. This module never decides permission.
"""

from __future__ import annotations

import re
import secrets
from collections import Counter, deque
from dataclasses import dataclass

from .agreements import InputError, read_sources
from .contract_evidence import _MEASURE, _TIME_QUESTION, _terms


def extend_bundle(previous, documents):
    """Never reassign a saved citation to a different paragraph or instrument."""
    bundle = read_sources(documents)
    n = len(previous.docs)
    if len(bundle.docs) <= n or bundle.clauses[: len(previous.clauses)] != previous.clauses:
        raise InputError("Keep the original files in order and add a new amendment.")
    for old, new in zip(previous.docs, bundle.docs):
        if (old.name, old.text, old.pages) != (new.name, new.text, new.pages):
            raise InputError("The earlier sources changed. Start a separate review.")
    return bundle


def facts(data):
    if not isinstance(data, dict) or set(data) - {
        "recipient",
        "file",
        "reason",
        "grounds",
    }:
        raise InputError("Supply a recipient, file and reason for this request.")
    result = {}
    for field, limit in (("recipient", 100), ("file", 100), ("reason", 160)):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise InputError("Check the recipient, file and reason for this request.")
        result[field] = value.strip()
    return result


def request_text(data):
    f = facts(data)
    return (
        f"What disclosure restrictions, exceptions and consent requirements apply to sharing "
        f"{f['file']} with {f['recipient']} for {f['reason']}?"
    )


def _related(section, target):
    return bool(section and target) and (
        section == target
        or section.startswith((target + ".", target + "("))
        or target.startswith((section + ".", section + "("))
    )


def _short(text, limit=470):
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _difference(old, new):
    # Centre both excerpts on the first differing character, even in long sections.
    at = next((i for i, (a, b) in enumerate(zip(old, new)) if a != b), min(len(old), len(new)))
    start = max(0, at - 120) if max(len(old), len(new)) > 470 else 0
    return tuple(("…" if start else "") + _short(s[start:]) if s else "" for s in (old, new))


def _phrases(text):
    words = re.findall(r"[a-z]+", text.casefold())
    return {
        (a, b)
        for a, b in zip(words, words[1:])
        if len(a) >= 4 and len(b) >= 4 and _terms(a) and _terms(b)
    }


def _key(change):
    return change["instruction"], change["kind"], change["target"]


class Projection:
    """A read-only index of one verified snapshot from the local graph."""

    def __init__(self, state):
        self.date = state["as_of"]
        self.rows = {c["id"]: c for c in state["clauses"]}
        self.changes = {_key(ch): ch for ch in state["changes"] if ch["status"] == "applied"}
        self.issues = list(
            dict.fromkeys(
                ch.get("reason") or "Unresolved change"
                for ch in state["changes"]
                if ch["status"] == "review"
            )
        )
        base = state["documents"][0]
        if base["basis"] in ("unknown", "suggested"):
            self.issues.append("Confirm the original effective date.")
        elif base["effective"] > self.date:
            self.issues.append("The original agreement starts after this review date.")
        self.forwards = {}
        for edge in state.get("version_edges", []):
            if edge["kind"] in ("REVISES_TEXT", "FOLLOWS_VERSION"):
                self.forwards.setdefault(edge["dst"], set()).add(edge["src"])
            elif edge["kind"] == "VERSION_SOURCE":
                self.forwards.setdefault(edge["src"], set()).add(edge["dst"])
        self.active = {
            k
            for k, c in self.rows.items()
            if c["status"] == "active" and c.get("live_text", c["text"]).strip()
        }
        self.disclosures = set(state.get("disclosures", []))
        self.freq = Counter(
            t
            for k in self.active
            for t in _terms(self.rows[k].get("live_text", self.rows[k]["text"]))
        )

    def paths(self, root):
        """Follow definitions, cross-references and exceptions, including cycles."""
        paths = {root: [root]}
        queue = deque([root])
        while queue:
            key = queue.popleft()
            c = self.rows[key]
            for target in (
                c.get("references", []) + c.get("qualifiers", []) + c.get("dependencies", [])
            ):
                if target not in paths and (target in self.active or target in self.forwards):
                    paths[target] = paths[key] + [target]
                    queue.append(target)
            # A definition or exception can be expressed by several fragments
            # after a partial replacement. Follow every verified successor.
            for target in sorted(self.forwards.get(key, ())):
                if target not in paths:
                    paths[target] = paths[key] + [target]
                    queue.append(target)
        return paths

    def relevant(self, fields):
        # A model can miss a direct recipient match. Look independently for
        # request language in disclosures and their defined terms.
        intent = " ".join(fields.values())
        topics = _terms(intent)
        scored = {}
        for key in sorted(self.disclosures & self.active):
            nearby = set()
            for node in self.paths(key):
                c = self.rows[node]
                if node in self.active:
                    nearby.update(_terms(c.get("live_text", c["text"])))
            score = len(topics & nearby)
            if score:
                scored[key] = score
        grounds = sorted(scored, key=scored.get, reverse=True)[:3]
        # Time-bound requests may rely on a period several sections away
        # from the disclosure clause. Use duration evidence in this upload.
        if _TIME_QUESTION.search(intent) or re.search(
            r"\b(?:[12]\d{3}|term|surviv\w*)\b", intent, re.I
        ):
            timed = {}
            for key in sorted(self.active):
                row = self.rows[key]
                text = row.get("live_text", row["text"])
                if _MEASURE.search(text):
                    terms = _terms(text)
                    overlap = sum(1 / self.freq[t] for t in topics & terms)
                    if overlap:
                        timed[key] = overlap / len(terms) ** 0.5
            grounds = sorted(timed, key=timed.get, reverse=True)[:2] + grounds
        return grounds

    def wording(self, target, change):
        if target:
            for ch in reversed(self.changes.values()):
                if ch["target"] == target and "version" in ch:
                    return ch["version"]["text"]
        members = set(change["previous"] + change["passages"])
        return "\n".join(
            c.get("live_text", c["text"])
            for k, c in self.rows.items()
            if k in self.active
            and (
                (target and _related(c.get("scope", c["section"]), target))
                or (not target and k in members)
            )
        )

    def signature(self, key):
        ch = self.changes.get(key)
        if ch:
            return (
                ch["date"],
                ch.get("destination"),
                ch.get("version", {}).get("text"),
                ch.get("predecessor"),
                ch.get("previous"),
            )


@dataclass
class Tracked:
    id: str
    fields: dict
    saved: Projection
    roots: list
    source: str

    def compare(self, now):
        old = self.saved
        reasons = list(dict.fromkeys(old.issues + now.issues))
        if not self.roots:
            reasons.append(
                "No active supporting passage was identified. Choose the sources to track."
            )
        grounds = []
        for key in self.roots:
            c = old.rows[key]
            grounds.append(
                dict(
                    id=key,
                    section=c["section"],
                    changed=False,
                    excerpt=_short(c.get("live_text", c["text"]), 230),
                )
            )
        # Each tracked ground keeps its own path. An unchanged second ground is
        # useful evidence to inspect, never an override of the first one.
        dependencies = [old.paths(k) for k in self.roots]
        affected = []
        possible = []
        terms = _terms(" ".join(self.fields.values()))
        phrases = set().union(*(_phrases(value) for value in self.fields.values()))
        for key in dict.fromkeys([*old.changes, *now.changes]):
            if old.signature(key) == now.signature(key):
                continue
            forward = key in now.changes
            ch = (now if forward else old).changes[key]
            target = ch["target"]
            members = set(ch["previous"] + ch["passages"])
            if ch.get("directive"):
                members.add(ch["directive"])
            hits = []
            for i, paths in enumerate(dependencies):
                for cid, path in paths.items():
                    section = old.rows[cid].get("scope", old.rows[cid]["section"])
                    if (
                        cid in members
                        or _related(section, target)
                        or (ch["kind"] == "renumbers" and _related(section, ch.get("destination")))
                    ):
                        hits.append(path)
                        grounds[i]["changed"] = True
                        break
            if not hits:
                compared = now if forward else old
                text = ch.get("version", {}).get("text") or " ".join(
                    compared.rows[k]["text"] for k in ch["passages"]
                )
                if ch["kind"] == "modifies":
                    # An edit instruction contains the removed and inserted
                    # words. The reconstructed section also contains retained
                    # text, which must not create a new topical connection.
                    text = " ".join(compared.rows[k]["text"] for k in ch["passages"])
                # New independent restrictions have no predecessor. A topical
                # match is a review cue only, never evidence of a resolved link.
                shared = terms & _terms(text)
                # Check the new language even where the earlier section was blank.
                # Distinctive request terms carry more weight than boilerplate.
                distinct = {
                    t
                    for t in shared
                    if len(t) >= 4 and compared.freq[t] <= max(1, len(compared.active) // 18)
                }
                if (
                    len(distinct) >= 2
                    or (phrases and len(shared) >= 2 and phrases & _phrases(text))
                    or any(len(t) >= 5 and compared.freq[t] <= 1 for t in distinct)
                    or (
                        distinct
                        and ch["kind"] in ("adds", "supplements")
                        and members & compared.disclosures
                    )
                ):
                    possible.append(ch["instruction"])
                continue
            before, after = _difference(old.wording(target, ch), now.wording(target, ch))
            affected.append(
                dict(
                    instruction=ch["instruction"],
                    target=target,
                    kind=ch["kind"],
                    date=ch["date"],
                    direction="included" if forward else "excluded",
                    path=min(hits, key=len),
                    sources=list(
                        dict.fromkeys(
                            p["id"]
                            for p in ch.get("version", {}).get("pieces", [])
                            if p["id"] in ch["passages"]
                        )
                    )[:6],
                    before=before,
                    after=after,
                )
            )
        if possible:
            reasons.append(
                "Additional wording may apply outside the saved sources. Check its scope."
            )
        if not affected and any(k not in now.active for k in self.roots):
            reasons.append("A saved source is no longer active. Inspect the timeline.")
        return dict(
            **self.fields,
            id=self.id,
            baseline=old.date,
            current=now.date,
            source=self.source,
            status="review" if reasons else "changed" if affected else "unchanged",
            grounds=grounds,
            events=affected[:15],
            total=len(affected),
            issues=reasons,
            possible=possible,
        )


class Register:
    """One instance per isolated worker. Never persist requests outside its review."""

    def __init__(self):
        self.items = {}

    def track(self, state, data, answer, contextual=()):
        fields = facts(data)
        chosen = data.get("grounds", [])
        if (
            not isinstance(chosen, list)
            or len(chosen) > 8
            or not all(isinstance(k, str) for k in chosen)
            or len(set(chosen)) != len(chosen)
        ):
            raise InputError("Choose up to eight distinct supporting passages.")
        saved = Projection(state)
        if any(k not in saved.active for k in chosen):
            raise InputError("Only active passages can support a request. Check the review date.")
        roots = chosen or list(
            dict.fromkeys(
                k
                for k in [
                    answer.get("selected"),
                    *answer.get("support", []),
                    *contextual,
                    *saved.relevant(fields),
                ]
                if k in saved.active
            )
        )
        roots = roots[:8]
        if len(self.items) >= 24:
            raise InputError(
                "Remove a tracked request before adding another. This review holds 24."
            )
        key = secrets.token_hex(8)
        self.items[key] = Tracked(key, fields, saved, roots, "reviewer" if chosen else "suggested")
        return key

    def remove(self, key):
        if not isinstance(key, str) or key not in self.items:
            raise InputError("This request is no longer tracked.")
        del self.items[key]

    def report(self, state):
        if not self.items:
            return []
        now = Projection(state)
        return [item.compare(now) for item in self.items.values()]
