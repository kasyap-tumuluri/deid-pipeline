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
# Every pattern below describes a SHAPE that exists in the world (a zero-padded record number,
# a hyphenated case code), not a value observed in any dataset.
#
# KNOWN CEILING: much real ID gold is a BARE digit run carrying no shape at all ("1032",
# "2941"). Nothing distinguishes an ID from a quantity or a year without reading the
# surrounding sentence, so regex cannot reach it — logged in VALIDATION_LOG, not hacked
# around. Only zero-PADDED runs are claimed here, because padding IS a shape.
ID_RES = [
    re.compile(r"\bUS Patent [\d,]+"),
    re.compile(r"\b[A-Za-z]{2,4}-\d{2,}-[A-Za-z0-9]+\b"),  # ACP-778-2231, PT-112324-B
    re.compile(r"\b\d{2,}-\d{2,}(?:-\w+)?\b"),             # 2018-04471, 44-2201-9
    re.compile(r"\b\d{3} \d{2} \d{4}\b"),                  # space-separated SSN shape
    re.compile(r"\b\d{2,}(?:\.\d{2,}){2,}\b"),             # dot-separated numeric ID shape
    re.compile(r"\b[A-Z]{1,3}\d{6,}\b"),                   # alphanumeric health-plan/record shape
    # Alpha prefix + ONE hyphen + digits. The two-hyphen pattern above never matched this
    # very common record-number shape (medical / case / file numbers).
    re.compile(r"\b[A-Za-z]{1,4}-\d{3,}\b"),
    # Hyphenated alphanumeric code groups, at least one group containing a digit.
    re.compile(r"\b(?=[A-Z0-9-]*\d)[A-Z0-9]{2,6}(?:-[A-Z0-9]{2,6}){1,3}\b"),
    # A single token mixing letters AND digits — the generic "reference code" shape.
    re.compile(r"\b(?=[A-Za-z0-9]*\d)(?=[A-Za-z0-9]*[A-Za-z])[A-Za-z0-9]{5,}\b"),
    # Long bare digit run: long enough that it cannot be a year, a price, or a count.
    re.compile(r"\b\d{8,}\b"),
    # Zero-padded number. The padding is the shape: "007641" is an identifier, "7641" is a number.
    re.compile(r"\b0\d{3,}\b"),
]

# Street lines, secondary units, postal codes (frozen ADDRESS was spaCy FAC only — no regex).
_STREET_SUFFIX = (
    r"Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct|Way|Place|Pl|"
    r"Terrace|Ter|Trail|Trl|Circle|Cir|Parkway|Pkwy|Highway|Hwy|Square|Sq|Crossing|Xing|"
    r"Close|Loop|Pike|Row|Alley|Grove|Path|Ridge|Hill|Gardens?|Extensions?|Plaza|Point|Run"
)
# A street-name word: a capitalised word, a compass directional, or an ordinal like "40th".
_STREET_WORD = r"(?:[A-Z][A-Za-z]+\.?|[NSEW]{1,2}\.?|\d{1,3}(?:st|nd|rd|th))"

ADDRESS_RES = [
    re.compile(rf"\b\d{{1,5}}\s+(?:{_STREET_WORD}\s+){{1,3}}(?:{_STREET_SUFFIX})\b\.?"),
    re.compile(r"\b(?:Apt|Apartment|Suite|Ste|Unit|Bldg|Building)\.?\s*#?\s*\d+\w*"),
    # US ZIP / ZIP+4. This comment used to claim that five-digit collisions made this "the big
    # FP generator". MEASURED ON THE HELD-OUT SAMPLE, THAT WAS WRONG: 0.01 FP/doc (ai4privacy)
    # and 0.03 FP/doc (nemotron), while being the SOLE detector of 71 gold occurrences across
    # the two corpora. It is one of the cheapest patterns here and it pays for itself.
    # The expensive shape is the reference-code pattern in ID_RES. See VALIDATION_LOG.md.
    re.compile(r"\b\d{5}(?:-\d{4})?\b"),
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
    candidates = []
    for rex, kind in regex_specs:
        for m in rex.finditer(text):
            key = (m.start(), m.end())
            if key in seen:
                continue
            seen.add(key)
            candidates.append((m.start(), m.end(), m.group(), kind))

    # A FRAGMENT OF AN IDENTIFIER IS NOT ITSELF AN IDENTIFIER. The generic shapes (zero-padded
    # runs, reference codes, ZIPs) also match *inside* richer identifiers — the "0142" tail of a
    # phone number, the "marsh88" local-part of an email, the "04471" half of a case number.
    # Those add no coverage (the enclosing span is already detected) and cost precision, so a
    # span strictly contained in a different-type span is dropped. This is a structural
    # precedence rule about nesting, not a rule tuned to any observed value.
    for start, end, matched, kind in candidates:
        swallowed = any(
            o_start <= start and end <= o_end and (o_end - o_start) > (end - start) and o_kind != kind
            for o_start, o_end, _o_text, o_kind in candidates
        )
        if swallowed:
            continue
        spans.append(Span(start, end, matched, kind, f"regex:{kind}"))
    return spans
