"""Identify the date of the instrument independently of the dates it cites."""

from __future__ import annotations

import re
from datetime import date, datetime

MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
DAY = r"\d{1,2}(?:\^?\{?(?:st|nd|rd|th)\}?)?"
DATE = rf"\b(?:\d{{4}}-\d{{2}}-\d{{2}}|\d{{1,2}}/\d{{1,2}}/\d{{4}}|{MONTH}\s+{DAY},?\s+\d{{4}}|{DAY}(?:\s+day\s+of)?[\s-]+{MONTH}[,\s-]+\d{{4}})\b"
UNKNOWN = (None, "unknown", "")


def calendar_day(raw):
    value = re.sub(r"(?<=\d)\^?\{?(?:st|nd|rd|th)\}?|[.,]", "", raw, flags=re.I)
    value = re.sub(r"\s+day\s+of\s+", " ", value, flags=re.I)
    value = re.sub(r"\bSept\b", "Sep", " ".join(value.split()), flags=re.I)
    if "/" in value:
        m, d, y = map(int, value.split("/"))
        if m != d and max(m, d) <= 12:
            return None
        if m > 12:
            m, d = d, m
        try:
            return date(y, m, d).isoformat()
        except ValueError:
            return None
    for fmt in ("%Y-%m-%d", "%B %d %Y", "%b %d %Y", "%d %b %Y", "%d %B %Y", "%d-%b-%Y", "%d-%B-%Y"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            pass
    return None


def _signed(text):
    start = max(
        (
            m.start()
            for m in re.finditer(
                r"(?im)^(?:in witness whereof|accepted and agreed|\[?signature page|.*?/s/)", text
            )
        ),
        default=-1,
    )
    # Date columns may precede or follow their labels and use several formats.
    lines = text.splitlines()
    tail = lines[-50:]
    signatures = []
    for i, line in enumerate(tail):
        for match in re.finditer(DATE, line, re.I):
            pre = line[: match.start()].rstrip()
            post = line[match.end() :].strip()
            nearby = " ".join(tail[max(0, i - 2) : i] + tail[i + 1 : i + 3])
            labeled = re.search(r"\bdate[\s:|]*$", pre, re.I)
            column = not re.sub(DATE, "", line, flags=re.I).strip(" |\t\xa0") and re.search(
                r"\bdate\b", nearby, re.I
            )
            if labeled or column or (start >= 0 and not pre and not post and match[0] in text[start:]):
                if re.search(r"effective date\s*:?$", pre, re.I):
                    continue
                signatures.append((calendar_day(match[0]), line.strip()))
    if len(signatures) >= 2 and all(day for day, _ in signatures):
        day, quote = max(signatures)
        return day, "effective", quote
    return UNKNOWN


def instrument_date(text, amendment=False):
    compact = " ".join(text.split())
    opening = re.split(r"\b(?:whereas|recitals|background)\b", text, maxsplit=1, flags=re.I)[0][:1800]
    if amendment:
        opening = re.split(
            r"(?im)^\s*(?:[|0-9.()]+\s*)?(?:(?:the )?(?:first|last|following) (?:paragraph|sentence) of )?(?:section|paragraph|article|clause)\s+\d+.{0,100}?(?:amend|replac|delet|restat|revis|insert|add)",
            opening,
            maxsplit=1,
        )[0]
    accepted = bool(
        re.search(
            r"\b(?:agreed|accepted|signed|executed)\b[^.]{0,115}\bas of the (?:date|day) (?:first (?:written |set (?:forth |out ))?|set forth |first above written )above\b",
            compact,
            re.I,
        )
    )
    last = re.search(
        r"\b(?:effective|take[s]? effect|dated|made|entered into|commences?)\b[^.;]{0,52}\b(?:(?:last|latest|later) (?:date (?:of )?(?:signature|signed|executed|execution)|signature date)|date of (?:the )?last signature)\b",
        compact,
        re.I,
    )
    if last:
        signed = _signed(text)
        if signed[0]:
            return signed
        fixed = re.findall(r"(?im)^\s*effective date\s*:\s*(" + DATE + r")", text)
        if len(fixed) == 1 and (day := calendar_day(fixed[0])):
            return day, "effective", "Effective Date: " + fixed[0]
        return UNKNOWN
    signed_day = re.search(
        r"\b(?:accepted|agreed|executed|signed)[\w\s]{0,40}?as of (?:the )?(" + DATE + ")",
        opening,
        re.I,
    )
    if not signed_day:
        signed_day = re.search(
            r"\b(?:agreed and accepted|accepted and agreed|agreed to and accepted)\s*(?:as of|on) (?:the )?("
            + DATE
            + ")",
            compact,
            re.I,
        )
    choices = []
    if signed_day and (day := calendar_day(signed_day[1])):
        choices.append((5, day, signed_day[0]))
    for m in re.finditer(DATE, opening, re.I):
        prefix = " ".join(opening[max(0, m.start() - 220) : m.start()].split())
        suffix = " ".join(opening[m.end() : m.end() + 115].split())
        line = opening[: m.start()].rsplit("\n", 1)[-1].strip()
        standalone = m.start() < 550 and not line and not opening[m.end() :].split("\n", 1)[0].strip()
        if amendment and re.search(
            r"\b(?:amendment|addendum|supplement)(?:\s+(?:no\.?|number)\s*\d+)?\s+(?:effective\s+)?date[:\s|]*$",
            prefix,
            re.I,
        ):
            if value := calendar_day(m[0]):
                choices.append((6, value, text[max(0, m.start() - 55) : m.end()]))
            continue
        # A quoted definition naming the underlying instrument can occur
        # immediately before the amendment's own independent verb phrase.
        if (
            amendment
            and (
                predicate := re.search(
                    r"\b(?:is|are|shall be|will be)\s+(?:hereby\s+)?(?:made\s+)?effective(?: as of| on| from)?$",
                    prefix,
                    re.I,
                )
            )
            and re.search(r"\b(?:amendment|addendum|supplement)\b", opening[: m.start()], re.I)
            and re.search(DATE, prefix[: predicate.start()], re.I)
            and re.search(r'[)”"]\s*$', prefix[: predicate.start()])
        ):
            prefix = prefix[predicate.start() :]
        if amendment and re.search(
            r"\b(?:original|underlying|that certain|previous|existing|that (?:mutual|certain))\b[^;]{0,120}(?:dated|entered into|effective)(?: as of| on)?$",
            prefix,
            re.I,
        ):
            continue
        # A prior contract date or a new term's starting date is not the date of this instrument.
        prior = amendment and re.search(
            r"\b(?:agreement|nda|cda|contract|letter)\s*,?\s*(?:dated|effective|entered into)(?:\s+(?:as of|on))?$",
            prefix,
            re.I,
        )
        if (
            amendment
            and re.search(
                r"\b(?:to|the|original|under) [^.;]{0,55}\b(?:agreement|letter|nda|contract|cda)(?: with [^.;]{1,60})?[,]? (?:dated|effective|entered into)(?: as of| on)?$",
                prefix,
                re.I,
            )
            and not re.search(
                r"\bamendment\b.{0,90}\bis (?:dated|effective|entered into)", prefix, re.I
            )
        ):
            continue
        if prior and not re.search(
            r"\bthis (?:letter )?agreement\s*,?\s*(?:dated|effective)(?: as of)?$", prefix, re.I
        ):
            continue
        defined = re.match(
            r'^[, ]*\(?\s*(?:the\s+)?[“"](?:[\w. ]{0,30})?(?:effective date|amendment date)[”"]',
            suffix,
            re.I,
        )
        marked = re.search(
            r"\b(?:effective(?: date)?|takes? effect|in force)(?: (?:as of|from|on|is|the|as at))?[: ]*$",
            prefix,
            re.I,
        )
        stated = re.search(
            r"\b(?:dated|entered into|made|executed|signed)(?: (?:as of|on|this|on this))?[: ]*$",
            prefix,
            re.I,
        )
        asof = re.search(r"\bas of(?: the)?$", prefix, re.I)
        if not (marked or stated or defined or standalone or asof):
            continue
        if re.search(r"\b(?:previously|pursuant to|as amended (?:by|on))\b[^.;]{0,95}$", prefix, re.I):
            continue
        value = calendar_day(m[0])
        if not value:
            continue
        rank = 4 if defined else 3 if marked else 2 if stated else 1
        if stated and re.search(
            r"\b(?:this |the )?(?:amendment|supplement|addendum)\b.{0,154}(?:is |is being )?(?:entered into|made|executed) (?:as of|on)$",
            prefix,
            re.I,
        ):
            rank = 5
        if re.search(r"deemed (?:to be )?effective(?: as of| on| from)?$", prefix, re.I):
            continue
        if marked and re.search(
            r"(?:\b(?:become|be|amendment (?:is|shall be))|,)\s+effective(?: as of| on| from)?$",
            prefix,
            re.I,
        ):
            rank = 7
        if (
            marked
            and re.search(
                r"\b(?:contract|agreement|nda|letter)\b[^.;]{0,90}\b(?:parties|between|pursuant)\b[^.;]{0,35}effective(?: as of)?$",
                prefix,
                re.I,
            )
            and choices
        ):
            continue
        if (
            standalone
            and amendment
            and re.search(
                r"\b(?:effective immediately|effective as of the date hereof)\b", compact, re.I
            )
            and re.search(r"\baccepted\b", compact, re.I)
        ):
            rank = 3
        if (
            stated
            and not re.search(r"\b(?:as of|entered into|made|executed|signed)\b", stated[0], re.I)
            and not defined
            and not marked
        ):
            rank = 1
        choices.append((rank, value, text[max(0, m.start() - 85) : m.end()].strip()))
    if not choices:
        return UNKNOWN
    top = max(r for r, _, _ in choices)
    best = [(d, q) for r, d, q in choices if r == top]
    if len({d for d, _ in best}) > 1:
        return UNKNOWN
    day, quote = best[0]
    return day, "effective" if top >= 2 or accepted else "suggested", quote


def change_date(text):
    match = re.search(
        r"\b(?:deemed (?:to be )?effective|with (?:retroactive )?effect|effective retroactively|retroactive)\s+(?:as (?:of|from)|on|to|from)\s+("
        + DATE
        + ")",
        text,
        re.I,
    )
    return (calendar_day(match[1]), match[0]) if match else (None, "")
