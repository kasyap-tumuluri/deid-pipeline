# FINDINGS — Local De-Identification Feasibility Test

The running log of recall/precision numbers and failure cases. This file is the deliverable of the week.

Decision thresholds (fixed): Direct recall must be ≥95%. Indirect recall ≥70% → YES; 40–70% → MAYBE; <40% → NO. Recall is judged first (misses are the dangerous error).

---

## Stage 0 — Test set (COMPLETE)
Built 10 synthetic interview transcripts with hand-labelled ground truth.
- **82 direct** + **47 indirect** identifiers across 10 transcripts (domains: rural healthcare,
  language education, refugee resettlement, LGBTQ advocacy, rare disease, veteran transition,
  startup layoff, religious minority, family dairy, DV-survivor relocation).
- All label spans verified as exact substrings; all label JSON valid.
- Conventions: bare years and bare U.S. states NOT counted (HIPAA Safe Harbor); month/season+year
  and named towns/cities ARE. Indirect identifiers labelled as atomic spans grouped into
  re-identifying combinations. See `docs/TEST_DATA.md`.
- Checkpoint: user confirmed indirect identifiers are realistic and genuinely re-identifying.

## Stage 1 — Direct identifier detection (COMPLETE)
Pipeline: spaCy `en_core_web_lg` NER (NAME/ORG/LOCATION/ADDRESS/DATE) + standard regex
(EMAIL/PHONE) + structural regex (ID). Bare years dropped. See `docs/direct_ner.md`.

- **RECALL: 97.6% (80/82)  → PASS** (threshold ≥95%).
- **PRECISION: 84.2% (80/95)** — acceptable for a recall-first, human-in-the-loop assistant.
- Per-type recall: NAME 19/19, PHONE 9/9, EMAIL 3/3, ID 5/5, ADDRESS 6/6, DATE 3/3,
  LOCATION 19/20 (95%), ORG 16/17 (94%).

**Failure cases (2 misses):**
- `t03` LOCATION `"Mae La camp"` — foreign refugee-camp name, not recognized by NER.
- `t09` ORG `"the Vanderveen dairy"` — informal farm/org name, not recognized by NER.
Both are the classic NER weak spots (non-Western place names, informal org names). The
underlying people are still caught by other identifiers in the same transcript.

**False positives (15):** mostly DATE over-flagging (`today`, `Friday`, `fourteen days`,
`years ago`), spurious ORG acronyms (`BSN`, `ER`, `ALS`, `ACP`), the bare state
`Missouri` (not counted as gold by convention), and 2 header-line artifacts
(`Interview 01/06`). Low harm for a reviewer; precision could be lifted with a
stop-list, but recall is the gating metric and it passes.

**Read:** Direct identifiers clear the bar locally. The easy part works. The wedge now
depends entirely on Stage 2 — indirect / quasi-identifiers.
