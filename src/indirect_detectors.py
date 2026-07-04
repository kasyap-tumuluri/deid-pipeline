"""Local indirect / quasi-identifier detection (Stage 2 — the real test).

Simplest-first approach, no LLM (per CLAUDE.md: rules/patterns + demographic /
occupation / location co-occurrence before any local model). Fully offline.

The dominant re-identifying signal in interview text is *rarity framing*: a person
described as "the only X", "one of only two", "the first/last/oldest ...". These
uniqueness markers, combined with a role, place, or attribute, are what actually
re-identify someone without a name. The detector therefore leans on:

  1. RARITY       — superlative / uniqueness clauses ("the only ...", "one of only
                    ...", "the first|last|oldest ...", "sole ...", "<geo> record",
                    "employee number N").
  2. AGE          — age mentions ("I'm 34", "when I was 22", "diagnosed at 41",
                    "N years old").
  3. LOCATION_SIZE— small-population descriptors ("nineteen hundred people",
                    "town of ... people", "population of N").
  4. NORP         — ethnicity / religion / nationality via spaCy NORP entities.
  5. OCCUPATION   — role frames ("work/serve as the ...", "I teach ...") and a
                    conservative military-rank lexicon.
  6. GENERATION   — "Nth generation" lineage markers.

Detected spans only need to *overlap* a gold identifier to count (see scoring.py),
so bounded, slightly-loose clause captures are intentional. Predicted `type` is for
reporting only — recall matching is type-agnostic.
"""
from __future__ import annotations

import re

from detectors import Span, get_nlp

# A clause run that stops at sentence / strong-clause punctuation (incl. em dash),
# so captures stay tight to the re-identifying phrase.
_CLAUSE = r"[^.\n;—]{0,70}"

# --- 1. Rarity / superlative / uniqueness -----------------------------------
RARITY_RES = [
    re.compile(rf"\bthe only\b{_CLAUSE}", re.I),
    re.compile(rf"\bone of (?:only|maybe|about|just|the)\b{_CLAUSE}", re.I),
    re.compile(
        rf"\bthe (?:first|last|oldest|newest|youngest|largest|smallest)\b{_CLAUSE}",
        re.I,
    ),
    re.compile(rf"\bsole\b{_CLAUSE}", re.I),
    re.compile(
        r"\b(?:state|world|national|county|regional|olympic)\s+record\b"
        r"[^.\n;—]{0,40}",
        re.I,
    ),
    re.compile(r"\bemployee number\s+\w+", re.I),
]

# --- 2. Age -----------------------------------------------------------------
# Each pattern captures the bare number in group 1 (the span a reviewer redacts).
AGE_RES = [
    re.compile(r"\bI'?m\s+(\d{1,2})\b"),
    re.compile(r"\bI am\s+(\d{1,2})\b"),
    re.compile(r"\bwhen I was\s+(\d{1,2})\b"),
    re.compile(
        r"\b(?:diagnosed|turned|married|retired|born|widowed)\s+(?:at\s+)?(\d{1,2})\b",
        re.I,
    ),
    re.compile(r"\b(\d{1,2})[\s-]years?[\s-]old\b", re.I),
    re.compile(r"\baged?\s+(\d{1,2})\b", re.I),
]

# --- 3. Small-population / location-size ------------------------------------
LOC_SIZE_RES = [
    re.compile(
        r"\b(?:\w+[\s-]+){0,5}(?:hundred|thousand)[\s\w-]{0,25}?people\b", re.I
    ),
    re.compile(r"\bpopulation of\s+[\d,\w\s-]{0,25}", re.I),
    re.compile(r"\btown of\s+[\w\s-]{0,30}?people\b", re.I),
]

# --- 5. Occupation / role frames --------------------------------------------
OCC_RES = [
    re.compile(
        rf"\b(?:work|works|working|worked|serve|serves|serving|served)\s+as\b{_CLAUSE}",
        re.I,
    ),
    re.compile(rf"\bI teach(?:es)?\b{_CLAUSE}", re.I),
]
# Conservative rank lexicon: only tokens that are unambiguously military ranks,
# omitting common English words ("Major", "General", "Captain", "Private").
RANK_RE = re.compile(
    r"\b(?:Staff Sergeant|Master Sergeant|Gunnery Sergeant|First Sergeant|"
    r"Sergeant First Class|Sergeant|Lance Corporal|Corporal|"
    r"Chief Petty Officer|Petty Officer|Warrant Officer|"
    r"Lieutenant Colonel|Lieutenant|Colonel|Admiral)\b"
)

# --- 6. Generation / lineage ------------------------------------------------
GEN_RE = re.compile(
    r"\b(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|"
    r"\d+(?:st|nd|rd|th))[\s-]generation\b",
    re.I,
)


def _add(spans: list, seen: set, start: int, end: int, text: str, typ: str,
         source: str) -> None:
    """Append a span, de-duplicating on exact (start, end) range."""
    key = (start, end)
    if key in seen:
        return
    seen.add(key)
    spans.append(Span(start, end, text, typ, source))


def detect_indirect(text: str) -> list:
    """Return indirect / quasi-identifier spans found in `text`."""
    spans: list = []
    seen: set = set()

    def run(patterns, typ, source, group=0):
        for rex in patterns:
            for m in rex.finditer(text):
                s, e = m.span(group)
                _add(spans, seen, s, e, m.group(group), typ, source)

    run(RARITY_RES, "RARITY", "regex:RARITY")
    run(AGE_RES, "AGE", "regex:AGE", group=1)
    run(LOC_SIZE_RES, "LOCATION_SIZE", "regex:LOCATION_SIZE")
    run(OCC_RES, "OCCUPATION", "regex:OCCUPATION")
    run([RANK_RE], "OCCUPATION", "regex:RANK")
    run([GEN_RE], "GENERATION", "regex:GENERATION")

    # NORP: nationalities / religious / political groups -> ethnicity or religion.
    for ent in get_nlp()(text).ents:
        if ent.label_ == "NORP":
            _add(spans, seen, ent.start_char, ent.end_char, ent.text,
                 "NORP", "spacy:NORP")

    return spans
