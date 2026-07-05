# Indirect / Quasi-Identifier Detection

## What it does
Detects **indirect / quasi-identifiers** — the combinations that re-identify a
person without a name (occupation + demographic + small-place, rare roles, unique
life events) — in interview-transcript text, fully locally, and scores recall /
precision against the Stage 0 ground truth. This is the make-or-break test: the
local wedge only holds if a local approach catches the hard part.

## How it works
Simplest-first, no LLM (per CLAUDE.md — start with rules/co-occurrence before any
model). The insight from the corpus is that the dominant re-identifying signal is
**rarity framing** — someone described as *the only*, *one of only*, *the
first/last/oldest*. Six local detectors (`src/indirect_detectors.py`):

1. **RARITY** (the workhorse) — superlative / uniqueness clauses: `the only …`,
   `one of (only|maybe|about|the) …`, `the (first|last|oldest|…) …`, `sole …`,
   `<state|world|county|…> record`, `employee number N`. Captures a bounded clause
   (stops at sentence / em-dash punctuation).
2. **AGE** — `I'm 34`, `when I was 22`, `diagnosed at 41`, `N years old`, `aged N`
   (captures the bare number, the span a reviewer redacts).
3. **LOCATION_SIZE** — small-population descriptors: `… thousand/hundred … people`,
   `town of … people`, `population of N`.
4. **NORP** — ethnicity / religion / nationality via spaCy `NORP` entities
   (offline). Catches `Samoan`, `Zoroastrian`, etc.
5. **OCCUPATION** — role frames (`work/serve as the …`, `I teach …`) and a
   conservative military-rank lexicon (`Staff Sergeant`, `Corporal`, …; common
   words like *Major/General/Captain* deliberately omitted).
6. **GENERATION** — `Nth generation` lineage markers.

Scoring (`src/scoring.py`, shared with Stage 1) is character-overlap based and
recall-first: a detected span counts if it overlaps a gold identifier anywhere.
Predicted `type` is for reporting only — recall matching is type-agnostic.

## How to run it
```bash
.venv/bin/python src/run_stage2.py      # rarity-framed corpus  → output/stage2_results.json
.venv/bin/python src/run_stage2b.py     # OBLIQUE corpus (t11-15) → output/stage2b_results.json
.venv/bin/python -m pytest tests/       # unit tests for the pattern rules
```
`run_stage2b.py` reuses the same detectors and scorer against `fixtures/oblique/`
(via `loader.load(transcript_dir, label_dir)`), and asserts every gold span is an
exact substring before scoring so a fixture typo can't be mistaken for a miss.

## Known limitations
- **Rarity-framing dependence (main threat to external validity).** The rules
  exploit explicit uniqueness language, which this synthetic corpus uses for almost
  every indirect identifier. Real transcripts may phrase quasi-identifiers more
  obliquely; those would be missed. The single true miss below is exactly this case.
- **No lexical rarity marker → missed.** `t05` "a case study about me in a 2021
  issue of a neurology journal" re-identifies but contains no superlative/rarity
  cue. This is the honest ceiling of simple rules.
- **Foreign ethnonyms not recognized.** spaCy NORP does not know `Karenni` (nor
  tags `Dutch Reformed` as NORP — it calls it ORG). These score as *hits only
  incidentally*, because the ethnonym substring falls inside a detected rarity
  clause. A bare "I'm Karenni" with no rarity framing would be missed — the same
  weak spot as Stage 1's foreign place names.
- **spaCy NORP is noisy** — tagged the surname `Vanderveen` and the language
  `English`/`Chinese` as NORP. Low harm (recall-first); the rarity rules, not NER,
  are doing the real work here.

## Accuracy / status
**Stage 2 (rarity-framed corpus, t01–t10):** recall **97.9%** (46/47), precision
**95.8%** (46/48) — **YES** (≥70%). Per-type recall: AGE 10/10, OCCUPATION 12/12,
LIFE_EVENT 10/11, ETHNICITY 4/4, LOCATION_SIZE 4/4, HEALTH_CONDITION 2/2, RELIGION
2/2, OTHER_QUASI 2/2.

**Stage 2b (OBLIQUE corpus, t11–t20 — the external-validity test):** recall **28.8%**
(17/59), precision **85.0%** (17/20) — **NO** (below the 40% floor). Same code, realistic
phrasing with no rarity markers. The hits were almost all the cues deliberately built to
be catchable (digit ages in frames, `work as …` role frames, `Nth generation`, NORP
ethnonyms, two soft-rarity phrases); the narrative-carried content (0/5 small-population,
0/4 health conditions, 0/4 life events) was missed.

**The ~69-point Stage 2 → 2b drop is the rarity-framing dependence, quantified.** The
97.9% is the *ceiling* on gift-wrapped phrasing; the 28.8% is the *floor* the rules hit
when phrasing is field-representative. Rules-only local detection is a name-and-keyword
assistant, **not** an indirect-identifier safety net.

**Stage 2c resolves it: a local LLM does clear the bar.** Escalating (per CLAUDE.md)
to a genuinely-offline `llama3.1:8b` on the *same* oblique corpus reaches **89.8%**
recall (53/59) — **YES**, vs the rules' 28.8%. The local wedge holds; the model catches
the narrative-carried categories the rules scored 0 on. See `docs/llm_detection.md` and
`FINDINGS.md` (Stage 2b + 2c).
