"""Citation extraction. Pure regex; deterministic; no network; no model."""

from __future__ import annotations

import re
from enum import StrEnum

from pydantic import BaseModel

from .patterns import (
    ACT_NAME,
    CASE_PATTERNS,
    LOOKS_LIKE_CITATION,
    NOT_AN_ACT,
    SENTENCE_BOUNDARY,
    SG_ABBREVIATIONS,
    SG_RULE,
    SG_STATUTE_ABBR,
    SG_STATUTE_NO_YEAR,
    STATUTE_PATTERNS,
)


class CitationKind(StrEnum):
    CASE_NEUTRAL = "case_neutral"
    CASE_REPORT = "case_report"
    STATUTE = "statute"
    RULE = "rule"


class Citation(BaseModel):
    kind: CitationKind
    jurisdiction: str
    raw: str
    key: str  # normalised identity used for dedupe and manifest lookup
    year: int | None = None
    court: str | None = None  # court abbreviation or report series or Act name
    number: str | None = None
    volume: str | None = None
    division: str | None = None
    pinpoint: str | None = None
    start: int
    end: int
    context: str  # the sentence the citation sits in; the proposition it is cited for
    occurrences: int = 1

    @property
    def url_hint(self) -> str | None:
        """Best-effort canonical source URL, for the reviewer. Not used for resolution."""
        if self.kind is CitationKind.CASE_NEUTRAL and self.jurisdiction == "SG":
            return f"https://www.elitigation.sg/gd/s/{self.year}_{self.court}_{self.number}"
        if self.kind is CitationKind.CASE_NEUTRAL and self.jurisdiction == "UK":
            court = (self.court or "").lower().replace(" ", "/")
            div = f"/{self.division.lower()}" if self.division else ""
            return f"https://caselaw.nationalarchives.gov.uk/{court}{div}/{self.year}/{self.number}"
        if self.kind is CitationKind.STATUTE and self.jurisdiction == "SG":
            # SSO slugs are the initials of the capitalised words incl. "Act": "Companies
            # Act 1967" -> CA1967, "Supreme Court of Judicature Act 1969" -> SCJA1969.
            initials = "".join(w[0] for w in (self.court or "").split() if w[0].isupper())
            return f"https://sso.agc.gov.sg/Act/{initials}{self.year}"
        return None


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def _sentence_around(text: str, start: int, end: int) -> str:
    # Find the sentence containing [start, end). Cheap: split on boundaries, pick the span.
    pos = 0
    for sent in SENTENCE_BOUNDARY.split(text):
        seg_end = pos + len(sent)
        if pos <= start < seg_end + 1:
            return _norm_ws(sent)
        pos = seg_end + 1  # +1 for the whitespace consumed by the split
        # SENTENCE_BOUNDARY consumes variable whitespace; recompute precisely
        pos = text.find(sent, pos - 1) if pos - 1 >= 0 else pos
        pos = pos + len(sent) if pos >= 0 else seg_end + 1
    return _norm_ws(text[max(0, start - 160): end + 160])


def _case_key(raw: str, court: str, year: str, number: str, volume: str | None) -> str:
    # Round-bracket years (e.g. "(1992) 175 CLR 1") mean the year is descriptive, not part of
    # the identifier; preserve the style so keys match how practitioners write them.
    open_, close = ("(", ")") if raw.lstrip().startswith("(") else ("[", "]")
    court = _norm_ws(court)
    if volume:
        return f"{open_}{year}{close} {volume} {court} {number}"
    return f"{open_}{year}{close} {court} {number}"


def _the_year(name: str, text: str) -> str | None:
    """The year the draft gives for `name` ("Companies Act", "Rules of Court"), if only one."""
    pattern = r"\s+".join(map(re.escape, name.split())) + r"\s+(\d{4})\b"
    years = set(re.findall(pattern, text))
    return years.pop() if len(years) == 1 else None


def _act_for(abbr: str, year: str | None, text: str) -> str | None:
    """What an abbreviation stands for: the draft's own definition first, then the short list."""
    quotes = "[\"'\u2018\u2019\u201c\u201d]*"
    defined = re.search(
        rf"({ACT_NAME})\s+(\d{{4}})\s*\(\s*(?:the\s+)?{quotes}{abbr}{quotes}\s*\)", text)
    if defined:
        # "Under the Personal Data Protection Act": drop what comes before the name itself
        name = re.sub(r"^(?:The\s+|.*\sthe\s+)", "", _norm_ws(defined[1]))
        act = f"{name} {defined[2]}"
    else:
        act = SG_ABBREVIATIONS.get(abbr)
    return act if act and (year is None or act.endswith(year)) else None


def extract_citations(text: str) -> list[Citation]:
    """Return deduplicated citations in order of first appearance."""
    found: dict[str, Citation] = {}
    for c in sorted(_all_citations(text), key=lambda c: c.start):
        if c.key in found:
            found[c.key].occurrences += 1
            # Keep the first pinpoint seen; record that others exist via occurrences.
        else:
            found[c.key] = c
    return list(found.values())


def unrecognised(text: str) -> list[str]:
    """Text that looks like a citation but was not extracted, in order. These were NOT checked."""
    known = [(c.start, c.end) for c in _all_citations(text)]
    hits: dict[int, tuple[int, str]] = {}
    for pattern in LOOKS_LIKE_CITATION:
        for m in pattern.finditer(text):
            if m.groupdict().get("abbr") in NOT_AN_ACT:
                continue
            if any(m.start() < end and start < m.end() for start, end in known):
                continue
            if m.end() > hits.get(m.start(), (0, ""))[0]:
                hits[m.start()] = (m.end(), _norm_ws(m.group(0)))
    out, reached = [], 0
    for start, (end, raw) in sorted(hits.items()):
        if start >= reached:
            reached = end
            out.append(raw)
    return list(dict.fromkeys(out))


def _all_citations(text: str) -> list[Citation]:
    """Every recognised citation, repeats included."""
    out: list[Citation] = []
    add = out.append

    for jurisdiction, kind, pattern in CASE_PATTERNS:
        for m in pattern.finditer(text):
            gd = m.groupdict()
            key = _case_key(m.group(0), gd["court"], gd["year"], gd["number"], gd.get("volume"))
            add(Citation(
                kind=CitationKind.CASE_NEUTRAL if kind == "neutral" else CitationKind.CASE_REPORT,
                jurisdiction=jurisdiction,
                raw=_norm_ws(m.group(0)),
                key=key,
                year=int(gd["year"]),
                court=_norm_ws(gd["court"]),
                number=gd["number"],
                volume=gd.get("volume"),
                division=gd.get("division"),
                pinpoint=gd.get("pinpoint"),
                start=m.start(),
                end=m.end(),
                context=_sentence_around(text, m.start(), m.end()),
            ))

    for jurisdiction, pattern in STATUTE_PATTERNS:
        for m in pattern.finditer(text):
            gd = m.groupdict()
            act = _norm_ws(gd["act"])
            section = _norm_ws(gd["section"])
            add(Citation(
                kind=CitationKind.STATUTE,
                jurisdiction=jurisdiction,
                raw=_norm_ws(m.group(0)),
                key=f"{act} s {section}",
                year=int(gd["year"]),
                court=act,
                number=section,
                start=m.start(),
                end=m.end(),
                context=_sentence_around(text, m.start(), m.end()),
            ))

    def add_provision(m: re.Match[str], kind: CitationKind, act: str, key: str, number: str):
        add(Citation(kind=kind, jurisdiction="SG", raw=_norm_ws(m.group(0)), key=key,
                     year=int(act[-4:]), court=act, number=number, start=m.start(), end=m.end(),
                     context=_sentence_around(text, m.start(), m.end())))

    for m in SG_STATUTE_NO_YEAR.finditer(text):
        if year := _the_year(_norm_ws(m["name"]), text):
            act, section = f"{_norm_ws(m['name'])} {year}", _norm_ws(m["section"])
            add_provision(m, CitationKind.STATUTE, act, f"{act} s {section}", section)
    for m in SG_STATUTE_ABBR.finditer(text):
        if act := _act_for(m["abbr"], m["year"], text):
            section = _norm_ws(m["section"])
            add_provision(m, CitationKind.STATUTE, act, f"{act} s {section}", section)
    for m in SG_RULE.finditer(text):
        if year := m["year"] or m["rev"] or _the_year("Rules of Court", text):
            act, number = f"Rules of Court {year}", f"O {m['order']} r {m['rule']}"
            add_provision(m, CitationKind.RULE, act, f"{act} {number}", number)
    return out
