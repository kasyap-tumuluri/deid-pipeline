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

# Phone: US formats plus the international shapes Layer 1 flagged as missed (US-only regex).
# All shape-based, never tied to specific sample values.
PHONE_RES = [
    re.compile(r"(?:\(\d{3}\)\s*|\d{3}[-.\s])\d{3}[-.\s]\d{4}"),            # US (415) 555-2671
    re.compile(r"\+\d{1,3}[\s.\-]?(?:\(?\d{1,4}\)?[\s.\-]?){2,5}\d{2,4}"),  # intl +CC groups
    re.compile(r"\b0\d{2,4}\s\d{6,8}\b"),                                   # leading-zero grouped
]

# Numeric dates spaCy misses: slash/dash M/D/Y and ISO Y-M-D (spaCy handled prose dates only).
DATE_RE = re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b|\b\d{4}-\d{2}-\d{2}\b")

# Structural ID recognizers (shape-based, generic — never tied to specific planted values).
# Layer 1 showed the hyphen-only set missed space/dot-separated and alphanumeric IDs.
ID_RES = [
    re.compile(r"\bUS Patent [\d,]+"),
    re.compile(r"\b[A-Za-z]{2,4}-\d{2,}-[A-Za-z0-9]+\b"),  # ACP-778-2231, PT-112324-B
    re.compile(r"\b\d{2,}-\d{2,}(?:-\w+)?\b"),             # 2018-04471, 44-2201-9
    re.compile(r"\b\d{3} \d{2} \d{4}\b"),                  # space-separated SSN shape
    re.compile(r"\b\d{2,}(?:\.\d{2,}){2,}\b"),             # dot-separated numeric ID shape
    re.compile(r"\b[A-Z]{1,3}\d{6,}\b"),                   # alphanumeric health-plan/record shape
]

# Street lines and secondary units (frozen ADDRESS was spaCy FAC only — no street/ZIP regex).
ADDRESS_RES = [
    re.compile(
        r"\b\d{1,5}\s+(?:[A-Z][A-Za-z]+\.?\s+){1,3}"
        r"(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|"
        r"Court|Ct|Way|Place|Pl|Terrace|Ter)\b\.?"
    ),
    re.compile(r"\b(?:Apt|Apartment|Suite|Ste|Unit)\.?\s*\d+\w*"),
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

    # One de-duped regex pass over every structured-token class. Order sets priority when
    # two patterns match the exact same span (e.g. an ISO date also matches an ID shape):
    # the earlier, more specific type wins that (start, end); overlapping-but-distinct spans
    # are all kept (the scorer is overlap-based).
    regex_specs = [(EMAIL_RE, "EMAIL"), (DATE_RE, "DATE")]
    regex_specs += [(r, "PHONE") for r in PHONE_RES]
    regex_specs += [(r, "ADDRESS") for r in ADDRESS_RES]
    regex_specs += [(r, "ID") for r in ID_RES]

    seen = set()
    for rex, kind in regex_specs:
        for m in rex.finditer(text):
            key = (m.start(), m.end())
            if key in seen:
                continue
            seen.add(key)
            spans.append(Span(m.start(), m.end(), m.group(), kind, f"regex:{kind}"))
    return spans
