# Direct NER

## What it does
Detects **direct identifiers** (names, dates, phones, emails, addresses, place names,
organizations, structured IDs) in interview-transcript text, fully locally, and scores
recall/precision against the Stage 0 ground truth.

## How it works
- **spaCy `en_core_web_lg`** (offline) provides NER. Entity labels are mapped to our
  taxonomy: `PERSON→NAME`, `ORG→ORG`, `GPE/LOC→LOCATION`, `FAC→ADDRESS`, `DATE→DATE`.
- **Regex** covers what NER is weak on: standard patterns for `EMAIL` and `PHONE`, and
  three *structural* (shape-based, not value-specific) patterns for `ID`
  (`US Patent <n>`, `AAA-###-####`, `##-####-#`).
- **HIPAA convention:** bare 4-digit years are dropped from `DATE` (year is retained
  under Safe Harbor); `NORP` (nationality/religion) is intentionally NOT mapped to a
  direct type — those are indirect identifiers handled in Stage 2.
- **Scoring** (`src/scoring.py`) is character-overlap based and recall-first, so a
  partial hit (`Priya Venkataraman` for gold `Dr. Priya Venkataraman`) still counts.

## How to run it
```bash
python -m venv .venv && .venv/bin/pip install -U spacy
.venv/bin/python -m spacy download en_core_web_lg
.venv/bin/python src/run_stage1.py       # prints report, writes output/stage1_results.json
```

## Known limitations
- Misses non-Western place names and informal org names (`Mae La camp`,
  `the Vanderveen dairy`).
- Over-flags date-like phrases (`today`, `Friday`, `fourteen days`) and some acronyms
  (`BSN`, `ER`, `ALS`) — precision cost, low harm for a human-in-the-loop reviewer.
- The `Interview NN —` header line is itself sometimes tagged (an artifact of the
  fixture format, not the transcript body).

## Accuracy / status
Recall **97.6%** (80/82), precision **84.2%** (80/95) — **PASS** (direct recall ≥95%).
Per-type recall: NAME 19/19, PHONE 9/9, EMAIL 3/3, ID 5/5, ADDRESS 6/6, DATE 3/3,
LOCATION 19/20, ORG 16/17. See `FINDINGS.md` for the full read.
