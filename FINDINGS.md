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

## Stage 2 — Indirect / quasi-identifier detection (COMPLETE) ← THE REAL TEST
Pipeline: local pattern rules (no LLM) — rarity/superlative clauses ("the only …",
"one of only …", "the first/last/oldest …"), age frames, small-population
descriptors, occupation/rank frames, "Nth generation" — plus spaCy `NORP` for
ethnicity/religion. See `docs/indirect_detection.md`.

- **RECALL: 97.9% (46/47)  → YES** (threshold ≥70% for the wedge to hold).
- **PRECISION: 95.8% (46/48)** — high, aided by the recall-first overlap scoring.
- Per-type recall: AGE 10/10, OCCUPATION 12/12, LIFE_EVENT 10/11 (91%), ETHNICITY
  4/4, LOCATION_SIZE 4/4, HEALTH_CONDITION 2/2, RELIGION 2/2, OTHER_QUASI 2/2.

**The one true miss:**
- `t05` LIFE_EVENT `"a case study about me in a 2021 issue of a neurology journal"`
  — genuinely re-identifying but carries **no lexical rarity/superlative marker**,
  so the rules have nothing to fire on. This is the honest ceiling of the simple
  approach and the archetype of what a rules-only local pipeline will miss.

**False positives (2):** `Chinese` (spaCy NORP, no gold overlap) and `the first
two years` (rarity "the first" firing on a duration, not an identity). Both harmless
for a human-in-the-loop reviewer.

**Honest read — do NOT over-read the 97.9%:**
- The number is real but the corpus is favorable: nearly every planted indirect
  identifier is **explicitly framed** with rarity language ("the only", "one of
  only", "the first"), which the rules are built to catch. **Real interview
  transcripts will phrase quasi-identifiers more obliquely** — the single miss shows
  what that looks like. Treat the rarity-framing dependence as the main threat to
  external validity, not a solved problem.
- **spaCy NER is not the workhorse here — the rarity rules are.** NORP is noisy
  (tagged the surname `Vanderveen` and languages `English`/`Chinese` as NORP) and
  ignorant of foreign ethnonyms (`Karenni` unrecognized; `Dutch Reformed` mislabeled
  ORG). `Karenni` scored as a hit only *incidentally* — its substring sat inside a
  detected rarity clause. A bare "I'm Karenni" with no rarity framing would be
  missed, mirroring Stage 1's foreign-place-name weakness.

**Verdict:** On this test set the local approach clears the indirect bar decisively
(97.9% ≫ 70%), and does it with **simple rules, no LLM** — the wedge holds. The
caveat for Stage 3 / any real deployment: recall depends on explicit rarity framing;
obliquely-phrased quasi-identifiers are the residual privacy risk and the reason the
tool must stay a human-in-the-loop assistant, not an autonomous scrubber.
