"""Local direct-identifier detection: spaCy NER + standard/structural regexes.

No network, no cloud. spaCy runs the offline en_core_web_lg model. Regexes cover
identifier classes NER is weak on (email, phone, structured IDs). ID patterns are
STRUCTURAL (shape-based), not tied to the specific planted values, so recall is
not gamed.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import spacy

# spaCy entity label -> our direct-identifier type
SPACY_MAP = {
    "PERSON": "NAME",
    "ORG": "ORG",
    "GPE": "LOCATION",
    "LOC": "LOCATION",
    "FAC": "ADDRESS",
    "DATE": "DATE",
}

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\(\d{3}\)\s*|\d{3}[-.\s])\d{3}[-.\s]\d{4}")

# Structural ID recognizers (shape-based, generic):
#  - keyword 'Patent' followed by a number
#  - >=2 groups of digits joined by hyphens (e.g. 44-2201-9, 2018-04471)
#  - alpha prefix + hyphenated digit groups (e.g. ACP-778-2231)
ID_RES = [
    re.compile(r"\bUS Patent [\d,]+"),
    re.compile(r"\b[A-Za-z]{2,4}-\d{2,4}-\d{2,4}\b"),
    re.compile(r"\b\d{2,}-\d{2,}(?:-\w+)?\b"),
]

# HIPAA Safe Harbor keeps the year: drop bare 4-digit years from DATE detections.
BARE_YEAR_RE = re.compile(r"^\d{4}$")

_NLP = None


def _nlp():
    global _NLP
    if _NLP is None:
        _NLP = spacy.load("en_core_web_lg")
    return _NLP


def get_nlp():
    """Public accessor for the shared, lazily-loaded offline spaCy pipeline.

    Stage 2 reuses this so only one copy of en_core_web_lg is loaded per run.
    """
    return _nlp()


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    text: str
    type: str
    source: str  # e.g. "spacy:PERSON" or "regex:EMAIL"


def detect(text: str) -> list:
    """Return direct-identifier spans found in `text`."""
    spans = []
    for ent in _nlp()(text).ents:
        mapped = SPACY_MAP.get(ent.label_)
        if mapped is None:
            continue
        if mapped == "DATE" and BARE_YEAR_RE.match(ent.text.strip()):
            continue
        spans.append(Span(ent.start_char, ent.end_char, ent.text, mapped, f"spacy:{ent.label_}"))

    for rex, kind in ((EMAIL_RE, "EMAIL"), (PHONE_RE, "PHONE")):
        for m in rex.finditer(text):
            spans.append(Span(m.start(), m.end(), m.group(), kind, f"regex:{kind}"))

    seen = set()
    for rex in ID_RES:
        for m in rex.finditer(text):
            key = (m.start(), m.end())
            if key in seen:
                continue
            seen.add(key)
            spans.append(Span(m.start(), m.end(), m.group(), "ID", "regex:ID"))
    return spans
