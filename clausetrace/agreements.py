"""Read an ordered bundle of original + amendments. Offsets refer to extracted text."""

from __future__ import annotations

import base64
import re
from bisect import bisect_right
from dataclasses import dataclass
from datetime import date
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from .clause_versions import SELECTOR, Uncertain, Versions, independent_swaps
from .contract_dates import DATE as _DATE
from .contract_dates import calendar_day, change_date, instrument_date


class InputError(ValueError):
    """Only constant, user-safe error messages cross the worker boundary."""


@dataclass
class Source:
    name: str
    text: str
    pages: list[int]
    effective: str | None
    basis: str
    date_quote: str
    ocr: tuple[int, ...] = ()


@dataclass
class Clause:
    id: str
    doc: int
    section: str
    start: int
    end: int
    text: str


@dataclass
class Bundle:
    docs: list[Source]
    clauses: list[Clause]


def _ocr(raw, page):
    import ctypes

    from .config import HOME

    path = HOME / "libClauseOCR.dylib"
    if not path.exists():
        raise InputError("A PDF page has no selectable text. Enable local OCR or use a text export.")
    read = ctypes.CDLL(str(path)).read_pdf_page
    read.argtypes = [
        ctypes.c_char_p,
        ctypes.c_ssize_t,
        ctypes.c_int32,
        ctypes.c_void_p,
        ctypes.c_ssize_t,
    ]
    read.restype = ctypes.c_ssize_t
    buffer = ctypes.create_string_buffer(100000)
    n = read(raw, len(raw), page, buffer, len(buffer))
    if not 0 < n <= len(buffer):
        raise InputError(f"Page {page} could not be read. Supply a text version.")
    return buffer.raw[:n].decode()


def _extract(raw, suffix, scanned):
    if suffix == ".txt":
        return [raw.decode("utf-8-sig")]
    if suffix == ".pdf":
        from pypdf import PdfReader

        with PdfReader(BytesIO(raw)) as pdf:
            if pdf.is_encrypted or len(pdf.pages) > 120:
                raise InputError("Use an unlocked PDF with up to 120 pages.")
            pages = []
            for index, page in enumerate(pdf.pages, 1):
                text = page.extract_text() or ""
                if not text.strip():
                    text = _ocr(raw, index)
                    scanned.append(index)
                pages.append(text)
            return pages
    if suffix == ".docx":
        from defusedxml.ElementTree import fromstring

        with ZipFile(BytesIO(raw)) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > 8_000_000 or len(archive.infolist()) > 2000:
                raise InputError("This Word document is too large.")
            root = fromstring(archive.read(info))
        w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        if any(
            n.tag in (w + "del", w + "ins", w + "moveFrom", w + "moveTo", w + "altChunk")
            for n in root.iter()
        ):
            raise InputError("Resolve tracked changes and embedded content before review.")
        return [
            "\n".join(
                "".join(
                    n.text or "" if n.tag == w + "t" else " " if n.tag in (w + "tab", w + "br") else ""
                    for n in p.iter()
                )
                for p in root.iter(w + "p")
            )
        ]
    raise InputError("Choose a text PDF, DOCX or UTF-8 TXT document.")


def iso(value):
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        raise InputError("Use a valid date in YYYY-MM-DD format.") from None


_NUMBER = r"(?:\d+(?:\.\d+)*[a-z]?(?:\([a-z0-9]+\))*|[ivxlcdm]+|[A-Z])"
_HEADING = re.compile(
    rf"^\s*(?:(?:section\b|clause\b|article\b|paragraph\b|§)\s*({_NUMBER})(?=[.\s:)-]|$)|(\d+(?:\.\d+)*[a-z]?(?:\([a-z0-9]+\))*)(?:[.)]|(?=\s+[A-Z|])|(?-i:(?=[A-Z][a-z])))\s*|\(([a-z0-9]+)\)\s+)",
    re.I,
)
_REFERENCE = re.compile(
    rf"(?<!\w)(?:section\b|clause\b|article\b|paragraph\b|§)\s*({_NUMBER})(?![\w(]|\.\d)", re.I
)


_LINES = re.compile(
    rf"[^\n]+?(?=\n|$|(?<=[.;])\s+(?=(?:section|paragraph|clause|article|§)\s*{_NUMBER}(?:[.\s:]|$)))",
    re.I,
)


_EDIT_START = re.compile(
    r"(?:(?:the )?(?:following|first|last|final|second|third|a new) (?:paragraph|sentence|section|article|clause)|"
    r"(?:sections?|paragraphs?|articles?|clauses?)\s+\w+.{0,90}?(?:delet|replac|amend|renumber|designat|add)|"
    r".{0,90}?(?:by deleting |(?:is hereby|shall be|are hereby|will be) (?:amended|added|deleted|renumbered)))",
    re.I,
)
_BREAK_EDIT = re.compile(
    r"(?<=[.;])\s+(?=(?:(?:in addition|further|also|accordingly),?\s+)?(?:the following |the (?:first|last|final) |(?:pursuant to .{0,50}?, )?(?:section|article|clause|paragraph)s?\s+.{0,64}?(?:hereby|amended|renumbered|deleted|replaced|shall be)|(?:the )?agreement is (?:hereby )?amended))",
    re.I,
)


def _wrapped_edit(subject, continuation):
    # A PDF line break can split the section reference from its operative
    # verb. Keep the original span, including the newline, for citations.
    return bool(
        re.fullmatch(
            rf"(?:section|clause|article|paragraph|§)\s*{_NUMBER}"
            r"(?:\s+(?:of|in|to)(?:\s+[\w-]+){0,6})?",
            subject.strip(),
            re.I,
        )
        and re.match(
            r"^(?:(?:agreement|contract|letter|instrument|nda|amendment)\s+)?"
            r"(?:is hereby|shall be|are hereby|will be)\s+"
            r"(?:amended|added|deleted|renumbered|replaced)\b",
            continuation,
            re.I,
        )
    )


def _parts(doc, amendment=False):
    # Preserve line offsets even when an amendment uses a colon and a separate quoted block.
    section = previous = ""
    start = 0
    last = 0
    spans = []
    breaks = set()
    for part in _LINES.finditer(doc.text):
        i = part.start()
        if amendment:
            for boundary in _BREAK_EDIT.finditer(doc.text, part.start(), part.end()):
                spans.append((i, boundary.start()))
                i = boundary.end()
                breaks.add(i)
        spans.append((i, part.end()))
    for left, right in spans:
        line = doc.text[left:right].strip()
        if not line:
            continue
        clean = re.sub(r"^(?:【[^】]{1,64}】[\s|]*)+", "", line)
        heading = _HEADING.match(clean.lstrip(' |“"\t'))
        if re.search(
            r"\b(?:agree to|hereby|we)\s+(?:amend|replace|restate|delete)\b", line, re.I
        ) or re.match(
            r"^(?:whereas|now,? therefore|in witness whereof|signature page|by this amendment|"
            r"(?:very )?truly yours|in the event of (?:a |any )?(?:conflict|inconsistency)|\[?signature page|yours sincerely|please confirm your agreement|"
            r"(?:exhibit|annex|schedule)\s+[a-z0-9.-]+\s*$)(?!\w)",
            line,
            re.I,
        ):
            if last:
                yield from _chunks(doc, start, last, previous)
            start = left
            last = 0
            section = ""
        if heading:
            section = (
                heading[1] or heading[2] or section.split("(")[0] + "(" + heading[3] + ")"
            ).lower()
        if (
            not last
            or heading
            or left in breaks
            or (not section and not amendment and last and doc.text[last - 1] in ".!?")
            or (
                amendment
                and (
                    (
                        _EDIT_START.match(line.lstrip(" |"))
                        and not _wrapped_edit(doc.text[start:last], line)
                    )
                    or (last and doc.text[last - 1] in ':”"')
                    or re.match(
                        r"^(?:however|except |notwithstanding|provided[, ]|this (?:provision|restriction|requirement))",
                        line,
                        re.I,
                    )
                )
            )
            or left - last > 1
            or (doc.text[last - 1] in '.;!?”"' and left - start > 170)
            or right - start > 1650
        ):
            if last:
                yield from _chunks(doc, start, last, previous)
            start = left
        last = right
        previous = section
    if last:
        yield from _chunks(doc, start, last, previous)


def _chunks(doc, start, end, section):
    while start < end:
        cut = end
        if end - start > 1800:
            cut = doc.text.rfind(". ", start + 550, start + 1800) + 1
            if cut <= start:
                cut = doc.text.rfind(" ", start + 550, start + 1800)
            if cut <= start:
                cut = start + 1700
        s = doc.text[start:cut]
        if s.strip():
            yield start + len(s) - len(s.lstrip()), start + len(s.rstrip()), section
        start = cut


def read_sources(files):
    if not isinstance(files, list) or not 1 <= len(files) <= 12:
        raise InputError("Select one original and up to eleven amendments.")
    docs = []
    clauses = []
    for i, item in enumerate(files):
        if not isinstance(item, dict) or set(item) - {"data", "name", "effective"}:
            raise InputError("Invalid file details.")
        name = item.get("name")
        if not isinstance(name, str) or not 1 <= len(name) <= 200 or re.search(r"[\x00-\x1f/\\]", name):
            raise InputError("Use a short file name without a path.")
        try:
            raw = base64.b64decode(item["data"], validate=True)
            if not 0 < len(raw) <= 8 * 1024 * 1024:
                raise InputError("Each file must contain data and be at most 8 MiB.")
            scanned = []
            pages = _extract(raw, Path(name).suffix.lower(), scanned)
        except InputError:
            raise
        except Exception:
            raise InputError(f"File {i + 1} is unreadable. Try a text export.") from None
        pages = [p.replace("\r\n", "\n").replace("\r", "\n").strip() for p in pages]
        text = "\n\n".join(pages)
        if len(text) < 20 or re.search(r"[\x00-\x08\x0e-\x1f]", text):
            raise InputError("The file has too little readable text. Try an OCR or text export.")
        if any(d.text == text for d in docs):
            raise InputError("Remove duplicate documents.")
        if sum(len(d.text) for d in docs) + len(text) > 380000:
            raise InputError("The excerpts exceed 380,000 characters. Split the review.")
        positions = [0]
        for p in pages[:-1]:
            positions.append(positions[-1] + len(p) + 2)
        dates = (
            (iso(item["effective"]), "entered", "")
            if item.get("effective")
            else instrument_date(text, bool(i))
        )
        if i and dates[1] == "effective" and dates[0] == docs[0].effective:
            dates = (dates[0], "suggested", dates[2])
        doc = Source(name, text, positions, *dates, tuple(scanned))
        docs.append(doc)
        for start, end, section in _parts(doc, bool(i)):
            clauses.append(Clause(f"C{len(clauses) + 1}", i, section, start, end, text[start:end]))
        if len(clauses) > 650:
            raise InputError("More than 650 passages. Split the review.")
    if any(not any(c.doc == i for c in clauses) for i in range(len(docs))):
        raise InputError("No readable paragraphs were found.")
    return Bundle(docs, clauses)


def _operation(clause):
    text = " ".join(clause.text.lower().split())
    text = re.sub(
        r"\b(section|paragraph|article|clause) (\d+) ([a-z]) (?=(?:shall|is|will|of)\b)",
        r"\1 \2\3 ",
        text,
    )
    # Do not turn an isolated reference or an exception into an entire-section repeal.
    if re.match(r"^(?:whereas|recitals|background)\b", text):
        return None
    if attached := re.search(
        r"\b(?:attach(?:ing|ed)?|add(?:ing)?).*?\bas (?:a new )?((?:annex|schedule|exhibit) [a-z0-9]+)\b",
        text,
    ):
        return "review", attached[1], "Verify the referenced attachment and its contents"
    addition = re.search(
        r"\b(?:adding|add|insert(?:ing)?) (?:the )?(?:following )?(?:language|wording|text|provision)?\s*(?:as |in )?(?:a |the )?(?:new |following )?(?:paragraph|section|clause|article)\s+("
        + _NUMBER
        + r")(?!\w)",
        text,
    )
    if addition and not re.search(
        r"\b(?:may|unless|not|if|upon|subject to)\b", text[: addition.start()]
    ):
        return "adds", addition[1], ""
    if re.search(r"\b(?:amended|restated|replaced|deleted|revised)\b", text) and not re.search(
        r"\b(?:if|unless|subject to|conditional on|may)\b", text.split(":")[0]
    ):
        opening = re.search(
            r"\b(?:(first|second|third) (?:paragraph|recital)|preamble|recitals) (?:of|to) (?:the |this )?(?:(?:[\w-]+ ){0,4})?agreement\b",
            text,
        )
        if opening:
            name = opening[0].split()[0]
            where = {
                "first": "opening.1",
                "second": "opening.2",
                "third": "opening.3",
                "preamble": "preamble",
                "recitals": "recitals",
            }[name]
            return ("modifies" if "sentence" in text[: opening.start()] else "replaces"), where, ""
    refs = list(_REFERENCE.finditer(text))
    if not refs:
        return None
    for ref in refs:
        prefix = text[max(0, ref.start() - 85) : ref.start()]
        tail = text[ref.end() : ref.end() + 170]
        # Conditions inside the new wording qualify the obligation, not the edit.
        tail = re.split(r":|[.] (?=[a-z])", tail, maxsplit=1)[0]
        guard = re.sub(_DATE, "", prefix + ref[0] + tail, flags=re.I)
        conditions = bool(
            re.search(
                r"\b(?:unless|subject to|upon|provided that|if|contingent on|conditional on|may|might|not (?:be |hereby )?(?:added|amended|deleted|removed|replaced|changed|revised))\b",
                guard,
            )
        )
        reason = "Conditional or negated change" if conditions else ""
        if re.search(
            r"(?:insert|add|adding|inserting) (?:a |the )?(?:following )?(?:new )?$", prefix
        ) or re.search(r"\b(?:added|appended|inserted) (?:to|at) (?:the )?(?:end of )?$", prefix):
            return "adds", ref[1], reason
        if re.search(r"\b(?:by )?deleting (?:the entirety of )?$", prefix) and not re.search(
            r"\b(?:replac|substitut)", tail
        ):
            return "removes", ref[1], reason
        if re.search(r"\b(?:new|following) $", prefix) and re.search(r"\b(?:added|inserted)\b", tail):
            return "adds", ref[1], reason
        # Some drafting styles put the operative verb before the referenced section.
        action = re.search(
            r"\b(replace[ds]?|delet(?:e[ds]?|ing)|amend(?:ed|ing|s)?|restated?|supplement(?:ed)?|revis(?:e[ds]?|ing)|modified|added|stricken|removed|repealed|rescinded|substituted|shall (?:now )?read)\b",
            tail,
        )
        before = re.search(
            r"\b(?:replaces?|replacing|deletes?|deleting|amends?|restates?|supplements?) (?:in (?:its|their) entirety )?(?:the )?(?:(?:first|last|final|second|third) (?:sentence|paragraph) of )?$",
            prefix,
        )
        if not (action or before):
            continue
        if before and not action:
            tail = ""
        if action and (action.start() > 78 or _REFERENCE.search(tail[: action.start()])):
            continue
        if action and re.search(r"[.;:]", tail[: action.start()]):
            continue
        if action and re.search(
            r"\b(?:permits?|allows?|may|can|authorized|requires?)\b", tail[: action.start()]
        ):
            continue
        partial = re.search(
            r"\b(?:word|phrase|sentence|(?:first|last|final|second|third) paragraph|proviso|portion|line|reference|subclause|subparagraph|occurrence)s?\b",
            prefix[-55:],
        )
        op = tail if action else prefix
        if (
            partial
            or SELECTOR.search(tail)
            and re.search(r"\b(?:replac\w*|restat\w*|delet\w*|amend\w*)\b", tail)
            or re.search(
                r"\b(?:first|last|final|second|third) (?:sentence|paragraph|line)\b.{0,36}(?:amend|replac|delet|revis)",
                tail,
            )
            or re.search(
                r'(?:replac|delet|insert|substitut)\w* (?:the )?(?:term|words?|phrase|references?|sentence|text|[“"])',
                tail,
            )
        ):
            kind = "modifies"
        elif re.search(
            r"\b(?:add(?:ing|ed)?|append(?:ing|ed)?|supplement\w*|insertion|insert(?:ing|ed)?|include the following)\b",
            op,
        ):
            kind = "adds"
        elif re.search(
            r"\b(?:delet(?:ed?|es)|stricken|removed|repealed|rescinded)\b", op
        ) and not re.search(r"replac|restat|substitut|by (?:deleting|removing)", op):
            kind = "removes"
        elif re.search(
            r"\b(?:restated?|replaced?|replaces|shall (?:now )?read|read (?:in (?:its |their )?entirety )?as follows|(?:revised|amended) to read|in its entirety)\b",
            op,
        ) and not re.search(r"\bby (?:replacing|deleting|substituting)\b", op):
            kind = "replaces"
        elif (
            re.search(r"\b(?:deleted?|deletes|stricken|removed|repealed|rescinded)\b", op)
            and "by " not in op
        ):
            kind = "removes"
        else:
            kind = "modifies"
        if (
            kind == "modifies"
            and re.search(r"\bamended as follows\s*$", op)
            and not partial
            and not SELECTOR.search(op)
        ):
            # Repeated text, without any partial-edit operator, is a restatement.
            if re.search(r"amended as follows:\s*(?:this (?:agreement|section)|[“\"]?\d+[.)])", text):
                kind = "replaces"
        return kind, ref[1], reason
    return None


def _number_changes(text):
    # A schedule can shift several sections at once. Never move a partial list.
    token = r"(?:section|clause|paragraph|article)s?"
    series = rf"{_NUMBER}(?:(?:,\s*(?:and\s+)?|\s+and\s+)(?:{token}\s+)?{_NUMBER})*"
    m = re.search(
        rf"\b{token}(?: currently numbered as)?\s+({series})(?: prior to giving effect to this amendment)?\s+(?:is|are|shall be|will be) (?:hereby )?(?:renumbered|redesignated) (?:as |to )?(?:{token} )?({series})(?=[.,; ]|$)",
        text,
        re.I,
    )
    if not m:
        return []

    def numbers(s):
        return [
            re.sub(rf"^{token}\s+", "", v).lower()
            for v in re.split(r",\s*(?:and\s+)?|\s+and\s+", s.lower())
        ]

    a, b = map(numbers, m.groups())
    if (
        len(a) != len(b)
        or len(set(a)) != len(a)
        or len(set(b)) != len(b)
        or re.search(r"\b(?:if|unless|conditional|upon|subject to)\b", text, re.I)
    ):
        return [("review", "", "Verify numbering and conditions manually")]
    return [("renumbers", key, dest) for key, dest in zip(a, b)]


def _body(units, position, end, kind, target):
    group = units[position : max(position + 1, end)]
    if kind in ("removes", "renumbers") or (kind == "review" and target):
        return group[:1]
    if kind == "review":
        return group
    if kind == "supplements":
        for i, c in enumerate(group[1:], 1):
            if re.match(r"^[\s|[]*(?:signature page|in witness whereof)", c.text, re.I):
                return group[:i]
        return group
    head = group[0].text.strip()
    if (
        kind == "modifies"
        and not head.endswith(":")
        and not re.search(r'(?:following|as follows|read)\s*:\s*[“"]', head, re.I)
    ):
        return group[:1]
    in_quote = False
    for i, c in enumerate(group):
        line = c.text.strip(" \t|")
        # The next numbered amendment instruction may reuse the number just replaced.
        if i and re.match(
            r"^(?:\d+[.)]\s*[ |]*)?(?:\[?signature page|in witness whereof|except as (?:specifically|expressly)|all other (?:terms|provisions)|this amendment (?:may|shall|will)|in the event of (?:a |any )?(?:conflict|inconsistency)|counterparts\b|capitalized terms|ratification\b|[^\w]*date:\s)",
            line,
            re.I,
        ):
            return group[:i]
        if i and not in_quote:
            plain = re.sub(r"^(?:\d+[.)]|\([a-z0-9]+\))\s*[ |]*", "", line, flags=re.I)
            if re.match(
                r"^(?:ratification|severability|counterparts|confirmation of terms|in witness whereof|signature page|accepted and agreed|except (?:as|to)|all other (?:terms|provisions)|capitalized terms|this amendment (?:may|shall|will))\b",
                plain,
                re.I,
            ):
                return group[:i]
            if (
                c.section
                and not _under(c.section, target)
                and c.section != group[0].section
                and re.match(r"^\d+[.)]\s", line.lstrip('“"'))
            ):
                return group[:i]
        part = line if i else line.split(":", 1)[-1].lstrip()
        if (
            not in_quote
            and part.startswith(("“", '"'))
            and not re.match(
                r'^[“"][^”"]{1,90}[”"]\s+(?:shall |will )?(?:mean|include|refer)', part, re.I
            )
        ):
            in_quote = True
        if in_quote and re.search(r'[.!?][”"]\s*(?:\d+\.)?$', part):
            return group[: i + 1]
        if in_quote and part.rstrip(" .;").endswith(("”", '"')) and len(part) > 1:
            return group[: i + 1]
    return group


def _opening_targets(bundle):
    candidates = []
    introduction = []
    in_intro = True
    for c in bundle.clauses:
        if c.doc or c.section:
            # Without a section or recital boundary the opening may be the
            # entire unnumbered contract. Never retire it as a preamble.
            if c.doc and in_intro:
                introduction = []
            break
        if re.search(
            r"^(?:whereas|recitals?|background|now,? therefore|in consideration|in witness whereof)\b"
            r"|\b(?:agree|agrees|agreed)\s+(?:as follows|to the following(?: terms)?)\b",
            " ".join(c.text.split()),
            re.I,
        ):
            in_intro = False
        if in_intro and introduction:
            introduction.append(c.id)
        if len(c.text.split()) < 5 or re.match(
            r"^(?:now,? therefore|in consideration|the parties agree as follows)", c.text, re.I
        ):
            continue
        if not candidates and not re.search(
            r"\b(?:this|the|mutual|between)\b.{0,85}\bagreement\b", " ".join(c.text.split()), re.I
        ):
            continue
        candidates.append(c.id)
        if in_intro and not introduction:
            introduction.append(c.id)
    result = {f"opening.{i + 1}": [key] for i, key in enumerate(candidates)}
    if candidates:
        result["preamble"] = introduction
        result["recitals"] = candidates
    return result


def _insert_series(text, units, i, bundle):
    m = re.search(
        r"\b(?:added|inserted) as (?:the )?new (?:paragraphs|sections|clauses|articles) ((?:\d+(?:,\s*|\s+and\s+|,\s*and\s+))+\d+)\b",
        text,
        re.I,
    )
    if not m:
        return []
    keys = re.findall(r"\d+", m[1])
    bad = [(i, ("review", "", "Check numbering of the proposed insertions"))]
    if (
        len(keys) > 30
        or len(set(keys)) != len(keys)
        or any(int(k) != int(keys[0]) + j for j, k in enumerate(keys))
        or re.search(r"\b(?:unless|if|upon|may|subject to)\b", text, re.I)
    ):
        return bad
    positions = []
    prev = i
    for key in keys:
        hit = next(
            (
                n
                for n in range(prev + 1, len(units))
                if re.match(r'^[\s|“"]*' + key + r"[.)](?!\d)", units[n].text)
            ),
            None,
        )
        if hit is None:
            return bad
        positions.append(hit)
        prev = hit
    result = []
    if re.search(
        r"\b(?:subsequent|remaining|following)\b.*\brenumbered (?:in sequence|accordingly|consecutively)",
        text,
        re.I,
    ):
        existing = sorted(
            {
                int(c.section)
                for c in bundle.clauses
                if not c.doc and c.section.isdigit() and int(c.section) >= int(keys[0])
            }
        )
        if existing and (
            existing[0] != int(keys[0]) or existing[-1] - existing[0] + 1 != len(existing)
        ):
            return bad
        result.extend((i, ("renumbers", str(key), str(key + len(keys)))) for key in existing)
    result.extend((at, ("adds", key, "")) for at, key in zip(positions, keys))
    return result


def instructions(bundle):
    result = []
    for idx, doc in enumerate(bundle.docs[1:], 1):
        units = [c for c in bundle.clauses if c.doc == idx]
        found = []
        series = {}
        for i, c in enumerate(units):
            if i in series:
                continue
            expansion = _insert_series(" ".join(c.text.split()), units, i, bundle)
            if expansion:
                found.extend(expansion)
                series.update((at, c.id) for at, (kind, _, _) in expansion if kind == "adds")
                continue
            moves = _number_changes(" ".join(c.text.split()))
            if moves:
                found.extend((i, move) for move in moves)
                continue
            if op := _operation(c):
                found.append((i, op))
                continue
            text = " ".join(c.text.split())
            named = re.search(
                r'(?:definition of\s+)?[“"]([^”"]{2,75})[”"]\s+(?:of the agreement\s+)?(?:is|shall be)\s+(?:hereby )?(?:revised|replaced|amended|restated)\s+to read',
                text,
                re.I,
            )
            if named and not re.search(r"\b(?:if|unless|may|upon)\b", text[: named.start()], re.I):
                term = r'[“"]' + re.escape(named[1]) + r'[”"]\s+(?:shall )?(?:means?|includes?)\b'
                candidates = [
                    b
                    for b in bundle.clauses
                    if not b.doc and b.section and re.search(term, " ".join(b.text.split()), re.I)
                ]
                if len(candidates) == 1:
                    hit = candidates[0]
                    same = [b for b in bundle.clauses if not b.doc and b.section == hit.section]
                    if (
                        len(same) == 1
                        and len(re.findall(r'[”"]\s+(?:shall )?means?\b', hit.text, re.I)) == 1
                    ):
                        found.append((i, ("replaces", hit.section, "")))
                    else:
                        found.append(
                            (
                                i,
                                (
                                    "modifies",
                                    hit.section,
                                    "Check the exact boundaries of the definition",
                                ),
                            )
                        )
                else:
                    found.append((i, ("review", "", "Cannot uniquely locate the original definition")))
                continue
            intents = []
            for name in re.findall(
                r'(?:amend\w*|chang\w*|revis\w*|replac\w*) (?:the )?definition of [“"]([^”"]{2,80})[”"]',
                text,
                re.I,
            ):
                intents.append(r'[“"]' + re.escape(name) + r'[”"]')
            if re.search(
                r"\b(?:extend|renew|prolong)\w* (?:the )?term (?:of|through|until|by|for)\b", text, re.I
            ):
                intents.append(r"\bterm (?:of (?:this|the) agreement|shall|will|expires)|\bterm[.:]")
            for pattern in intents:
                candidates = {
                    b.section
                    for b in bundle.clauses
                    if not b.doc and b.section and re.search(pattern, " ".join(b.text.split()), re.I)
                }
                found.append(
                    (i, ("modifies", next(iter(candidates)), ""))
                    if len(candidates) == 1
                    else (i, ("review", "", "Check the scope of the unnumbered change"))
                )
        found.sort(key=lambda row: row[0])
        if not found and re.search(
            r"\bthis (?:letter |amending )?(?:amendment|agreement|supplement)\s+(?:hereby )?supplements?\b.{0,105}\b(?:does not supersede|in addition to|does not replace)\b",
            " ".join(doc.text[:2400].split()),
            re.I,
        ):
            found = [(0, ("supplements", "", ""))]
        if not found:
            found = [(0, ("review", "", "No unique section instruction. Compare the texts manually."))]
        retro, quote = change_date(doc.text[: units[found[0][0]].start])
        for j, (pos, (kind, target, reason)) in enumerate(found):
            end = found[j + 1][0] if j + 1 < len(found) else len(units)
            group = _body(units, pos, end, kind, target)
            if (
                kind == "modifies"
                and len(group) >= 2
                and re.search(r"amended as follows:\s*$", units[pos].text, re.I)
                and not SELECTOR.search(units[pos].text)
            ):
                old = next((b for b in bundle.clauses if b.doc == 0 and b.section == target), None)
                words = re.findall(r"\w+", group[1].text.lower())[:8]
                if (
                    old
                    and len(words) >= 6
                    and " ".join(words) in " ".join(re.findall(r"\w+", old.text.lower())[:22])
                ):
                    kind = "replaces"
            destination = reason if kind == "renumbers" else None
            if destination:
                reason = ""
            specific, explicit = change_date(units[pos].text)
            if (
                kind == "replaces"
                and len(group) == 1
                and re.search(r"(?:following|as follows|entirety|replaced)[:. ]*$", group[0].text, re.I)
            ):
                reason = "Replacement text is missing"
            result.append(
                dict(
                    doc=idx,
                    kind=kind,
                    target=target,
                    date=doc.effective,
                    destination=destination,
                    directive=series.get(pos),
                    operative_date=specific or retro,
                    date_quote=explicit or quote,
                    instruction=units[pos].id,
                    passages=[c.id for c in group],
                    reason=reason,
                )
            )
    return result


def _under(section, target):
    return bool(target and (section == target or section.startswith((target + ".", target + "("))))


def _move_group(ch, changes, data):
    # Rename the original references simultaneously so 4→5, 5→6 does not merge them.
    batch = [
        v
        for v in changes
        if v["doc"] == ch["doc"] and v["kind"] == "renumbers" and v["date"] == ch["date"]
    ]
    mapping = {x["target"]: x["destination"] for x in batch}
    active = [v for v in data if v["status"] == "active"]
    assigned = {v["id"]: v.get("scope", v["section"]) for v in active}
    faults = []
    if any(x.get("status") == "review" or x.get("reason") for x in batch) or any(
        v["doc"] != ch["doc"]
        and v["date"] == ch["date"]
        and (_under(v["target"], key) or _under(key, v["target"]))
        for v in changes
        for key in (*mapping, *mapping.values())
    ):
        faults.append("Conflicting changes to section numbering")
    if len(set(mapping.values())) != len(batch) or any(
        a != b and _under(a, b) for a in mapping for b in mapping
    ):
        faults.append("Ambiguous numbering")
    for x in batch:
        old, new = x["target"], x["destination"]
        x["previous"] = [k for k, section in assigned.items() if _under(section, old)]
        if not x["previous"] or old == new:
            faults.append("Cannot uniquely identify section to renumber")
        if any(_under(s, new) and not any(_under(s, t) for t in mapping) for s in assigned.values()):
            faults.append("Renumbering would overwrite another section")
    for x in batch:
        if faults:
            x.update(status="review", reason=faults[0])
            continue
        for v in active:
            if v["id"] in x["previous"]:
                s = assigned[v["id"]]
                v.setdefault("source_section", v["section"])
                v["scope"] = v["section"] = x["destination"] + s[len(x["target"]) :]
        x["status"] = "applied"
    return batch


def describe(bundle, as_of=None, links=None):
    cutoff = iso(as_of) if as_of else date.today().isoformat()
    docs = bundle.docs
    warnings = [
        f"File {i + 1} · Verify OCR against the PDF on pages {', '.join(map(str, doc.ocr))}."
        for i, doc in enumerate(docs)
        if doc.ocr
    ]
    data = [
        dict(
            id=c.id,
            doc=c.doc,
            section=c.section,
            start=c.start,
            end=c.end,
            page=bisect_right(docs[c.doc].pages, c.start),
            text=c.text,
            status="active",
        )
        for c in bundle.clauses
    ]
    lookup = {c["id"]: c for c in data}
    ops = instructions(bundle) if links is None else links
    changes = sorted(
        (dict(op, date=op.get("operative_date") or docs[op["doc"]].effective) for op in ops),
        key=lambda x: (x["date"] or "9999-12-31", x["doc"], x["kind"] != "renumbers"),
    )
    base = docs[0]
    if base.basis in ("suggested", "unknown"):
        warnings.append("Confirm the original effective date to establish historical coverage.")
    for c in data:
        doc = docs[c["doc"]]
        if doc.basis in ("effective", "entered") and doc.effective > cutoff:
            c["status"] = "future"
        elif c["doc"]:
            c["status"] = "context"
    for c in data:
        if not c["doc"] or c["status"] == "future":
            continue
        if re.match(r"\s*whereas\b", c["text"], re.I) and re.search(
            r"\bamend(?:ed|ment)?\b", c["text"], re.I
        ):
            for ref in _REFERENCE.finditer(c["text"]):
                original = [b for b in data if not b["doc"] and b["section"] == ref[1].lower()]
                if original and not any(
                    re.search(r"\b(?:amend|modif|chang)\w*\b", b["text"], re.I) for b in original
                ):
                    warnings.append(
                        f"Check citation {c['id']} → {original[0]['id']}. The referenced section may not address amendments."
                    )
    opening = _opening_targets(bundle)
    versions = Versions(lookup)
    blocked = set()
    for ch in changes:
        if "status" in ch:
            continue
        target = ch["target"]
        when = ch["date"]
        doc = docs[ch["doc"]]
        group = [lookup[k] for k in ch["passages"]]
        matches = [
            c for c in data if c["status"] == "active" and _under(c.get("scope", c["section"]), target)
        ]
        if target in opening:
            # A preamble can wrap across source chunks. A later amendment must
            # see both surviving original fragments and the last insertion.
            keys = set(opening[target]) | {c["id"] for c in matches}
            matches = [c for c in data if c["status"] == "active" and c["id"] in keys]
        why = ch["reason"]
        if ch.get("operative_date") and when != doc.effective:
            warnings.append(
                f"File {ch['doc'] + 1} · Change applies from {when}. Document date {doc.effective or 'unconfirmed'}."
            )
        if doc.basis in ("unknown", "suggested") and not ch.get("operative_date"):
            why = "Confirm the amendment effective date"
        elif when > cutoff:
            ch.update(status="future", previous=[])
            for c in group:
                c["status"] = "future"
            continue
        elif base.basis in ("entered", "effective") and when < base.effective:
            why = "Amendment predates the original"
        elif any(
            other is not ch
            and other["date"] == when
            and target
            and not (ch["doc"] == other["doc"] and "renumbers" in (ch["kind"], other["kind"]))
            and (
                _under(other["target"], target)
                or _under(target, other["target"])
                or other.get("destination") == target
            )
            and other["instruction"] != ch["instruction"]
            and not independent_swaps(ch, other, lookup)
            and (ch["kind"] != "adds" or other["kind"] != "adds")
            for other in changes
        ):
            why = "Overlapping changes on the same date"
        elif (
            base.effective
            and (
                prior := re.search(
                    r"\b(?:agreement|nda)\s*,?\s*(?:dated|effective)(?:\s+as of)?\s+(" + _DATE + r")",
                    doc.text[:2000],
                    re.I,
                )
            )
            and calendar_day(prior[1]) not in (base.effective, when)
        ):
            why = "The agreement date cited in the amendment differs from the original"
        elif any(_under(target, key) or _under(key, target) for key in blocked) or target in blocked:
            why = "Earlier change requires review"
        elif (
            ch["kind"] == "adds"
            and matches
            and (
                ch.get("directive")
                or re.search(
                    r"\bnew\s+(?:section|article|paragraph|clause)\s+" + re.escape(target) + r"\b",
                    group[0]["text"],
                    re.I,
                )
            )
        ):
            why = "A new section would reuse an existing number"
        elif not matches and ch["kind"] not in ("adds", "supplements") and not why:
            why = "Cannot find the referenced section"
        elif (
            ch["kind"] == "adds"
            and not matches
            and not ch.get("directive")
            and not re.search(
                r"\b(?:(?:new|following)\s+(?:section|article|paragraph|clause)|(?:section|article|paragraph|clause)\s+\S+\s+(?:shall be|is) (?:hereby )?added)",
                group[0]["text"],
                re.I,
            )
        ):
            why = "Cannot find the section being extended"
        elif (
            ch["kind"] == "replaces"
            and len(
                [
                    m
                    for m in matches
                    if m["doc"] == 0
                    and m["section"] == target
                    and _HEADING.match(m["text"].lstrip(' |“"'))
                ]
            )
            > 1
        ):
            why = "Section number is repeated"
        if ch["kind"] == "renumbers" and not why:
            batch = _move_group(ch, changes, data)
            versions.move(batch)
            for move in batch:
                if move["status"] == "review":
                    warnings.append(move["reason"])
                    blocked.add(move["target"])
                lookup[move["instruction"]]["status"] = (
                    "review" if move["status"] == "review" else "context"
                )
            continue
        if not why and ch["kind"] in ("modifies", "adds", "removes", "replaces"):
            try:
                versions.apply(ch, matches, group)
            except Uncertain as exc:
                why = str(exc)
            if ch.get("caution"):
                warnings.append(ch["caution"])
        ch.update(previous=[c["id"] for c in matches], reason=why)
        if why:
            warnings.append(f"File {ch['doc'] + 1} · {why}")
            ch["status"] = "review"
            blocked.add(target)
            for c in group:
                c["status"] = "review"
            continue
        ch["status"] = "applied"
        if ch["kind"] == "supplements":
            for c in group:
                c.update(scope=f"document-{ch['doc']}.{c['section']}", status="active", supplement=True)
            continue
        if ch["kind"] in ("replaces", "removes"):
            for c in matches:
                c["status"] = "superseded"
                c["changed_by"] = ch["instruction"]
        if any(
            re.search(r"\b(?:from|after) the date of this agreement\b", c["text"], re.I) for c in group
        ):
            warnings.append(
                f"Check which agreement date starts the period in change {ch['instruction']}."
            )
        if ch["kind"] == "modifies" and ch.get("version", {}).get("scope") == "related instruction":
            warnings.append(
                f"Section {target} has a partial edit. Read the original and change together."
            )
        for k, c in enumerate(group):
            c["scope"] = c["section"] if k and _under(c["section"], target) else target
            c["status"] = "active" if ch["kind"] != "removes" else "removed"
    for c in data:
        if (
            c["status"] == "active"
            and not c.get("supplement")
            and c.get("scope")
            and c["doc"]
            and c["section"] != c["scope"]
        ):
            c["section"] = c["scope"]
    return dict(
        as_of=cutoff,
        documents=[
            dict(
                name=d.name,
                effective=d.effective,
                basis=d.basis,
                date_quote=d.date_quote,
                ocr_pages=list(d.ocr),
            )
            for d in docs
        ],
        changes=changes,
        clauses=data,
        warnings=list(dict.fromkeys(warnings)),
    )
