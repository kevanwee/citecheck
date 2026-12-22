"""Citation regexes, grouped by jurisdiction.

Each pattern yields named groups: year, court (or reporter), number, and optionally volume
and pinpoint. Keep patterns conservative: a false negative is a missed check, a false
positive is noise the reviewer learns to ignore, and ignored reports are useless.

When adding a pattern, add a positive AND a negative test in tests/test_extract.py.
"""

from __future__ import annotations

import re

_PIN = r"(?:\s+at\s+\[?(?P<pinpoint>\d+(?:\]\s*[-–]\s*\[\d+)?)\]?)?"

# -- Singapore ---------------------------------------------------------------------------

SG_NEUTRAL = re.compile(
    r"\[(?P<year>\d{4})\]\s+"
    r"(?P<court>SGCA\(I\)|SGCA|SGHC\(A\)|SGHC\(I\)|SGHCF|SGHCR|SGHC|SGDC|SGMC|SGFC|SGYC|"
    r"SGIPOS|SGPDPC|SGSCR|SGSC)\s+"
    r"(?P<number>\d+)" + _PIN
)

SG_SLR = re.compile(
    r"\[(?P<year>\d{4})\]\s+(?P<volume>\d)\s+(?P<court>SLR\(R\)|SLR)\s+(?P<number>\d+)" + _PIN
)

# "s 12(3) of the Companies Act 1967", "section 2 Interpretation Act 1965", "ss 6 and 24A"
_SECTION = (
    r"\b(?P<prefix>ss?\.?|[Ss]ections?)\s*"
    r"(?P<section>\d+[A-Z]{0,2}(?:\(\d+[A-Za-z]?\))*(?:\([a-z]{1,2}\))?(?:\s*(?:and|to|[-–,])\s*\d+[A-Z]{0,2}(?:\(\d+\))*)*)"
    r"\s+(?:of\s+)?(?:the\s+)?"
)
# Words of an Act's name, including "(Fair Trading)" and "Insolvency, Restructuring and ..."
_WORD = r"\(?[A-Z][A-Za-z0-9'’\-]+\)?,?"
_WORDS = rf"{_WORD}(?:\s+(?:{_WORD}|and|by|for|from|in|of|on|the|to|with))*"
ACT_NAME = rf"{_WORDS}\s+Act"

SG_STATUTE = re.compile(_SECTION + rf"(?P<act>{ACT_NAME}\s+(?P<year>\d{{4}}))")

# "section 157 of the Companies Act": resolved only if the draft gives the year elsewhere
SG_STATUTE_NO_YEAR = re.compile(_SECTION + rf"(?P<name>{ACT_NAME})\b(?!\s+\d{{4}})")

# "s 26D of the PDPA", "s 13 PDPA 2012": resolved from the draft's own definition, or this list
SG_STATUTE_ABBR = re.compile(_SECTION + r"(?P<abbr>[A-Z]{2,8})\b(?:\s+(?P<year>\d{4}))?")
SG_ABBREVIATIONS = {
    "CPFTA": "Consumer Protection (Fair Trading) Act 2003",
    "IRDA": "Insolvency, Restructuring and Dissolution Act 2018",
    "PDPA": "Personal Data Protection Act 2012",
    "SCJA": "Supreme Court of Judicature Act 1969",
    "UCTA": "Unfair Contract Terms Act 1977",
}

# "O 6 r 7 of the Rules of Court 2021", "Order 9, Rule 16(1)(a) ROC 2021",
# "O 22A r 1 of the Rules of Court (Cap 322, R 5, 2014 Rev Ed)". The 2014 and 2021 Rules number
# their Orders differently, so a rule with no year is not a complete citation.
SG_RULE = re.compile(
    r"\bO(?:rder)?\.?\s*(?P<order>\d+[A-Z]?)\s*,?\s*"
    r"(?:rr?|[Rr]ules?)\.?\s*(?P<rule>\d+[A-Z]?(?:\(\w{1,4}\))*)"
    r"(?:\s+(?:of\s+)?(?:the\s+)?(?:Rules\s+of\s+Court|ROC)"
    r"(?:\s+(?P<year>\d{4})|\s*\([^)]*?(?P<rev>\d{4})\s+Rev\s+Ed\))?)?"
)

# -- United Kingdom ----------------------------------------------------------------------

UK_NEUTRAL = re.compile(
    r"\[(?P<year>\d{4})\]\s+"
    r"(?P<court>UKSC|UKHL|UKPC|EWCA\s+Civ|EWCA\s+Crim|EWHC|EWCOP|EWFC|UKUT|UKEAT)\s+"
    r"(?P<number>\d+)"
    r"(?:\s*\((?P<division>Ch|QB|KB|Comm|TCC|Admin|Fam|Pat|IPEC|Admlty|Mercantile)\))?" + _PIN
)

UK_REPORT = re.compile(
    r"\[(?P<year>\d{4})\]\s+(?:(?P<volume>\d)\s+)?"
    r"(?P<court>AC|WLR|All\s+ER|QB|KB|Ch|Lloyd's\s+Rep|BCLC|BCC|FSR|RPC|EMLR)\s+"
    r"(?P<number>\d+)" + _PIN
)

# -- Australia ---------------------------------------------------------------------------

AU_NEUTRAL = re.compile(
    r"\[(?P<year>\d{4})\]\s+"
    r"(?P<court>HCA|FCAFC|FCA|NSWCA|NSWSC|VSCA|VSC|QCA|QSC|WASCA|WASC|SASCA|SASC)\s+"
    r"(?P<number>\d+)" + _PIN
)

AU_REPORT = re.compile(
    r"\((?P<year>\d{4})\)\s+(?P<volume>\d{1,3})\s+(?P<court>CLR|FCR|ALR|NSWLR|VR)\s+"
    r"(?P<number>\d+)" + _PIN
)

CASE_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    # (jurisdiction, kind, pattern) -- order matters where patterns could overlap
    ("SG", "neutral", SG_NEUTRAL),
    ("SG", "report", SG_SLR),
    ("UK", "neutral", UK_NEUTRAL),
    ("UK", "report", UK_REPORT),
    ("AU", "neutral", AU_NEUTRAL),
    ("AU", "report", AU_REPORT),
]

STATUTE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("SG", SG_STATUTE),
]

# Deliberately loose: text that looks like a citation. Whatever these find and the patterns above
# do not is listed in the report as not recognised, so that a gap here is never silent.
LOOKS_LIKE_CITATION: list[re.Pattern[str]] = [
    re.compile(r"(?:\[\d{4}\]\s+(?:\d+\s+)?|\(\d{4}\)\s+\d+\s+)"
               r"[A-Z][A-Za-z()&.'’]*(?:\s+[A-Z][A-Za-z().'’]*){0,3}\s+\d+"),
    SG_STATUTE_ABBR,
    re.compile(r"\b(?:ss?\.?|[Ss]ections?|[Rr]eg(?:ulation)?s?\.?|[Aa]rt(?:icle)?s?\.?|[Rr]ules?|rr?\.?)"
               r"\s*\d+[A-Z]{0,2}(?:\(\w{1,4}\))*\s+(?:of\s+)?(?:the\s+)?"
               rf"(?:{_WORDS}\s+)?"
               r"(?:Act|Code|Ordinance|Regulations|Rules|Constitution)\b(?:\s+\d{4})?"),
    # "Companies Act 1967, s 157": the provision after the Act
    re.compile(ACT_NAME + r"\s+\d{4},?\s+(?:ss?\.?|[Ss]ections?)\s*\d+[A-Z]{0,2}(?:\(\w{1,4}\))*"),
    SG_RULE,
]
# Agreements are cited by section too; those are not legal authorities.
NOT_AN_ACT = {"MSA", "NDA", "SHA", "SLA", "SOW", "SPA", "SSA"}

SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+(?=[A-Z\[(])")
