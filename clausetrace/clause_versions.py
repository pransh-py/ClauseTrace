"""Reconstruct a provision as ordered ranges of immutable source text."""

from __future__ import annotations

import re
from dataclasses import dataclass, replace

from .contract_dates import DATE, calendar_day

ORDINAL = {"first": 0, "second": 1, "third": 2, "fourth": 3, "fifth": 4, "last": -1, "final": -1}
SELECTOR = re.compile(r"\b(" + "|".join(ORDINAL) + r")\s+(sentence|paragraph)\b", re.I)
_QUOTE = r'[“"]([^”"\n]{1,500})[”"]'
SWAP = re.compile(
    r"\b(?:replac(?:e|ing)|substitut(?:e|ing))\s+(?:the\s+)?(?:(?:phrase|words?|term|text|reference)\s+)?"
    + _QUOTE
    + r"\s+(?:with|by)\s+(?:the\s+)?(?:(?:phrase|words?|term|text|reference)\s+)?"
    + _QUOTE,
    re.I,
)
INSERT = re.compile(
    r"\b(?:insert|add)(?:ing)?\s+(?:the\s+)?(?:(?:phrase|words?|term|text)\s+)?"
    + _QUOTE
    + r"\s+(?:immediately\s+)?(after|before)\s+(?:the\s+)?(?:(?:words?|phrase|term)\s+)?"
    + _QUOTE,
    re.I,
)
DELETE = re.compile(
    r"\b(?:delete|deleting|remov(?:e|ing))\s+(?:the\s+)?(?:(?:phrase|words?|term|text)\s+)?" + _QUOTE,
    re.I,
)
_HEADING = re.compile(
    r'^[\s“"|]*(?:(?:section|paragraph|clause|article)\s+)?(?:\d+(?:\.\d+)*[a-z]?(?:\(\w+\))*|[ivxlcdm]+|\(\w+\))[.):\s|]+',
    re.I,
)
_CAPTION = re.compile(
    r"^[A-Z][\w/-]*(?:(?:[,;]?\s+)(?:of|the|and|or|to|for|on|&|[A-Z][\w/-]*)){0,8}[.:]\s+"
)
# A short heading can use sentence case, especially on a line of its own.
_LINE_TITLE = re.compile(
    r"^[A-Z][\w/-]*(?:[,;]?[ \t]+(?:and|of|or|to|&|for)[ \t]+[\w/-]+){1,3}[.:]?[ \t]*\n\s*"
)
_BOUNDARY = re.compile(r'(?<=[.!?])["”]?(?=\s+(?:[“"(]?[A-Z0-9]))')
_INTRO = re.compile(
    r"(?:as follows|following(?:\s+(?:sentence|paragraph|text|language|provision))?|to read|entirety|replaced(?:\s+(?:by|with))?)\s*:\s*",
    re.I,
)


class Uncertain(ValueError):
    """The target cannot be resolved uniquely against the version then in effect."""


@dataclass(frozen=True)
class Span:
    id: str
    start: int
    end: int
    join: str = ""

    def text(self, lookup):
        c = lookup[self.id]
        return c["text"][self.start - c["start"] : self.end - c["start"]]

    def export(self):
        return dict(id=self.id, start=self.start, end=self.end, join=self.join)


def _source(c):
    return Span(c["id"], c["start"], c["end"])


def _render(pieces, lookup):
    return "".join(p.join + p.text(lookup) for p in pieces)


def _slice(pieces, start, end):
    out = []
    cursor = 0
    for p in pieces:
        here = cursor + len(p.join)
        after = here + p.end - p.start
        if after > start and here < end:
            left = max(0, start - here)
            right = min(p.end - p.start, end - here)
            if left < right:
                out.append(
                    Span(p.id, p.start + left, p.start + right, p.join[max(0, start - cursor) :])
                )
        cursor = after
    return out


def _trim(pieces, lookup):
    s = _render(pieces, lookup)
    a, b = len(s) - len(s.lstrip(" \t\n|")), len(s.rstrip(" \t\n|"))
    if s[a : a + 1] in ("“", '"') and s[b - 1 : b] in ("”", '"'):
        a += 1
        b -= 1
    return _slice(pieces, a, b)


def _join(first, second, sep=""):
    if not second:
        return first
    return [*first, replace(second[0], join=sep if first else ""), *second[1:]]


def _find(text, phrase):
    pattern = r"\s+".join(re.escape(s) for s in phrase.strip().split())
    if not pattern:
        raise Uncertain("Empty substitution")
    if phrase[0].isalnum():
        pattern = r"(?<!\w)" + pattern
    if phrase[-1].isalnum():
        pattern += r"(?!\w)"
    found = list(re.finditer(pattern, text, re.I))
    if len(found) != 1:
        raise Uncertain("The quoted wording does not have a unique match in the current version")
    return found[0].span()


def _unit(text, which, unit):
    heading = _HEADING.match(text)
    start = heading.end() if heading else 0
    # Select the operative unit after its number and caption. The offsets still
    # include these prefixes when a new paragraph supplies its own heading.
    if heading:
        caption = _CAPTION.match(text[start:]) or _LINE_TITLE.match(text[start:])
        if caption and caption.end() < len(text) - start:
            start += caption.end()
    if unit == "sentence":
        ends = [
            m.end()
            for m in _BOUNDARY.finditer(text, start)
            if not re.search(r"\b(?:Mr|Ms|Dr|Ltd|Corp|Inc|No|[A-Z])\.$", text[: m.end()])
        ]
    else:
        # Preserve the old section number when the replacement has no heading.
        ends = [
            m.start()
            for m in re.finditer(r'\n\s*\n|(?<=[.!?])\n(?=\s*(?:[“"(]?[A-Z0-9]))', text)
            if m.start() > start
        ]
    cuts = [start, *ends, len(text)]
    ranges = []
    for a, b in zip(cuts, cuts[1:]):
        if text[a:b].strip():
            ranges.append((a + len(text[a:b]) - len(text[a:b].lstrip()), a + len(text[a:b].rstrip())))
    if not ranges or ORDINAL[which] >= len(ranges):
        raise Uncertain("The specified " + unit + " is missing in the current version")
    return ranges[ORDINAL[which]]


def _body(group, lookup):
    chunks = [_source(c) for c in group]
    head = group[0]["text"]
    intro = _INTRO.search(head)
    if intro:
        chunks[0] = replace(chunks[0], start=chunks[0].start + intro.end())
    elif head.rstrip().endswith(":") and len(group) > 1:
        chunks = chunks[1:]
    elif ":" in head and re.search(
        r"\b(?:added|inserted|append\w*|replace\w*|amended)\b", head[: head.index(":")], re.I
    ):
        chunks[0] = replace(chunks[0], start=chunks[0].start + head.index(":") + 1)
    chunks = [replace(p, join="\n" if i else "") for i, p in enumerate(chunks) if p.start < p.end]
    return _trim(chunks, lookup)


def _patch(old, lookup, group, ch):
    head = group[0]["text"]
    text = _render(old, lookup)
    raw = _source(group[0])
    body = _body(group, lookup)
    kind = ch["kind"]
    if kind == "removes":
        return [], "section"
    if not body:
        raise Uncertain("Replacement text is missing")
    if kind == "adds":
        if ch.get("directive") and old:
            raise Uncertain("Numbered insertion collides with existing text")
        return _join(old, body, "\n\n"), "addition"
    if kind == "replaces":
        return body, "section"
    swap = SWAP.search(head)
    insertion = INSERT.search(head)
    deletion = DELETE.search(head)
    selector = SELECTOR.search(head.split(":", 1)[0])
    if sum(bool(x) for x in (swap, insertion, deletion)) > 1:
        raise Uncertain("Multiple edits within one instruction require review")
    if swap:
        if len(SWAP.findall(head)) != 1:
            raise Uncertain("Multiple substitutions require review")
        ch["substitution"] = dict(before=swap[1], after=swap[2])
        a, b = _find(text, swap[1])
        body = [replace(raw, start=raw.start + swap.start(2), end=raw.start + swap.end(2))]
        label = "wording"
    elif insertion:
        left, right = _find(text, insertion[3])
        a = b = right if insertion[2].lower() == "after" else left
        body = [replace(raw, start=raw.start + insertion.start(1), end=raw.start + insertion.end(1))]
        label = "insertion"
    elif deletion:
        a, b = _find(text, deletion[1])
        body = []
        label = "deletion"
    elif selector:
        which, unit = (s.lower() for s in selector.groups())
        a, b = _unit(text, which, unit)
        label = which + " " + unit
        if re.search(r"\b(?:deleted|removed|stricken)\b", head, re.I) and not re.search(
            r"\b(?:replac\w*|restat\w*|substitut\w*)\b", head, re.I
        ):
            body = []
        elif body == [raw]:
            raise Uncertain("Cannot separate the replacement from its instruction")
        if unit == "paragraph" and a and _HEADING.match(_render(body, lookup)):
            if not text[:a].strip() or (which == "first" and _HEADING.match(text)):
                a = 0
        if unit == "paragraph" and re.search(r"in its entirety.{0,30}replacement of the", head, re.I):
            ch["caution"] = (
                "Both whole-section and paragraph wording appear. Check the narrower edit and retained exceptions."
            )
    else:
        # A fixed endpoint can be linked to a unique term without inventing
        # consolidated wording. An unanchored relative duration needs review.
        endpoint = re.search(r"\b(?:through|until)\s+(" + DATE + r")", head, re.I)
        absolute_term = (
            endpoint
            and calendar_day(endpoint[1])
            and re.search(r"\b(?:extend|renew|prolong)\w* (?:the )?term\b", head, re.I)
        )
        if not absolute_term and re.search(
            r"\b(?:extend(?:s|ed|ing)?|extension|shorten\w*|reduc\w*|increas\w*|decreas\w*|"
            r"replac\w*|substitut\w*|delet\w*|restat\w*|in lieu of|instead of)\b",
            head.split(":", 1)[0],
            re.I,
        ):
            raise Uncertain("The exact wording to change is unclear. Compare both versions.")
        return _join(old, body, "\n\n"), "related instruction"
    first = _slice(old, 0, a)
    last = _slice(old, b, len(text))
    between = _render(body, lookup)
    lead = " " if insertion and insertion[2].lower() == "after" and between[:1].isalnum() else ""
    tail = " " if insertion and insertion[2].lower() == "before" else ""
    if (
        last
        and b < len(text)
        and text[b].isspace()
        and not last[0].text(lookup).startswith((" ", "\n", "\t"))
    ):
        tail = "\n\n" if "\n" in text[b : b + 2] else " "
    left_end = len(_render(first, lookup))
    if first and left_end < a:
        lead = text[left_end:a] if text[left_end:a].isspace() else lead
    joined = _join(_join(first, body, lead), last, tail)
    return joined, label


class Versions:
    """Piece table in document order. A change only commits after its anchor resolves."""

    def __init__(self, lookup):
        self.lookup = lookup
        self.order = [_source(c) for c in lookup.values() if c["doc"] == 0]
        self.heads = {}
        self.total = 0

    def move(self, moves):
        old = dict(self.heads)
        for m in moves:
            if m["status"] == "applied":
                self.heads.pop(m["target"], None)
        for m in moves:
            if m["status"] == "applied" and m["target"] in old:
                self.heads[m["destination"]] = old[m["target"]]

    def apply(self, ch, matches, group):
        ids = {c["id"] for c in matches}
        existing = [p for p in self.order if p.id in ids]
        old = []
        for p in existing:
            if (
                old
                and not p.join
                and p.start == self.lookup[p.id]["start"]
                and self.lookup[p.id]["doc"] == 0
                and p.id != old[-1].id
            ):
                prior = self.lookup[old[-1].id]
                p = replace(
                    p, join="\n\n" if prior["doc"] == 0 and p.start - prior["end"] >= 2 else "\n"
                )
            old.append(p)
        if old:
            old[0] = replace(old[0], join="")
        new, scope = _patch(old, self.lookup, group, ch)
        if self.total + sum(p.end - p.start for p in new) > 1500000 or len(new) > 900:
            raise Uncertain("Version history exceeds the review limit")
        self.total += sum(p.end - p.start for p in new)
        target = ch["target"]
        last = self.heads.get(target)
        if last:
            last["valid_until"] = ch["date"]
            ch["predecessor"] = last["instruction"]
        self.heads[target] = ch
        self.order = self._splice(new, ids)
        current = {p.id for p in new}
        changed = {p.id for p in old if p not in new}
        ch["version"] = dict(
            text=_render(new, self.lookup),
            pieces=[p.export() for p in new],
            scope=scope,
            changed=sorted(changed),
            retained=sorted(current & ids),
        )
        for c in matches:
            if c["id"] not in current and ch["kind"] == "modifies" and c["id"] in changed:
                c.update(status="superseded", changed_by=ch["instruction"])
        for c in matches + group:
            portions = [p for p in new if p.id == c["id"]]
            if portions:
                if c["id"] in ids and c["id"] in changed:
                    c["changed_fragments"] = True
                c["live_ranges"] = [[p.start, p.end] for p in portions]
                c["live_text"] = " … ".join(p.text(self.lookup) for p in portions)
            elif c["id"] not in current and c["id"] in changed:
                c["live_text"] = ""
                c["live_ranges"] = []
        return scope

    def _splice(self, new, ids):
        at = next((i for i, p in enumerate(self.order) if p.id in ids), len(self.order))
        return self.order[:at] + new + [p for p in self.order[at:] if p.id not in ids]


def independent_swaps(left, right, lookup):
    if left["doc"] != right["doc"] or left["kind"] != "modifies" or right["kind"] != "modifies":
        return False
    a, b = (SWAP.search(lookup[x["instruction"]]["text"]) for x in (left, right))
    if not a or not b:
        return False
    return all(
        x.casefold() not in y.casefold() and y.casefold() not in x.casefold()
        for x in a.groups()
        for y in b.groups()
    )


def version_edges(changes):
    for ch in changes:
        if ch.get("status") != "applied" or not ch.get("version"):
            continue
        head = ch["instruction"]
        if ch.get("predecessor") and ch["predecessor"] != head:
            yield head, "FOLLOWS_VERSION", ch["predecessor"]
        for key in ch["version"]["retained"]:
            if key != head:
                yield head, "RETAINS_TEXT", key
        for key in ch["version"]["changed"]:
            if key != head:
                yield head, "REVISES_TEXT", key
        for part in ch["version"]["pieces"]:
            if part["id"] != head and part["id"] in ch["passages"]:
                yield head, "VERSION_SOURCE", part["id"]
