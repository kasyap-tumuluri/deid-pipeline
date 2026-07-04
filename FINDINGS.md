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

## Stage 3 — Honest overall read (COMPLETE)
Combined both detectors into one pipeline run (`src/run_stage3.py`) and scored
the whole thing against all 129 gold identifiers. Overall scoring credits a
highlight as correct if it overlaps **any** real identifier — the reviewer's test
of "did it flag something worth looking at?". Per-category numbers use the
unchanged Stage 1/2 scorer, so they reproduce those stages exactly. See
`docs/scoring.md`.

| Scope | Recall | Precision | Threshold | Verdict |
|-------|:------:|:---------:|-----------|---------|
| **Overall** (127/129) | **98.4%** | 88.2% (127/144) | — | — |
| **Direct** (80/82) | 97.6% | 84.2% | ≥95% recall | **PASS** |
| **Indirect** (46/47) | 97.9% | 95.8% | ≥70% recall | **YES** |

**Two residual misses across the whole corpus:**
- `t03` DIRECT LOCATION `"Mae La camp"` — foreign refugee-camp name, unknown to NER.
- `t05` INDIRECT LIFE_EVENT `"a case study about me in a 2021 issue of a neurology
  journal"` — genuinely re-identifying but carries **no rarity/superlative marker**,
  so the rules have nothing to fire on.

Both misses are the same shape seen per-stage: the tool fails on the *unframed* /
*non-Western* long tail, exactly where a reviewer most needs help. (Note: the merge
incidentally **recovered** `t09 "the Vanderveen dairy"` — a Stage-1 direct miss —
because the noisy NORP detector overlapped "Vanderveen". That is why overall recall,
127/129, is one higher than the per-category sum of 126. It is a lucky overlap of a
noisy detector, not a robust catch; do not bank on it.)

**17 overall false positives** = Stage 1's 15 + Stage 2's 2 (date-like phrases,
acronyms, a bare state, a NORP language, one rarity clause on a duration). Low harm
for a human-in-the-loop reviewer; recall is the gating metric and it holds.

### Read this number honestly — the headline is favorable, not settled
- **98.4% overall / 97.9% indirect is real on this corpus but should not be quoted
  as "the tool works."** The single most important fact in this whole test: nearly
  every planted indirect identifier is **explicitly rarity-framed** ("the only",
  "one of only", "the first"), and the rules are built precisely to catch that
  framing. The one unframed indirect identifier (`t05`) was missed. **Real interview
  transcripts phrase quasi-identifiers far more obliquely**, so field recall on
  indirect identifiers will be materially lower than 97.9%. Treat rarity-framing
  dependence as the primary threat to external validity.
- **The rarity rules, not spaCy NER, are the workhorse.** NORP is noisy and blind to
  foreign ethnonyms (`Karenni`, `Dutch Reformed`); those scored as hits only because
  a rarity clause happened to surround them. Strip the framing and they fall out.

### FINAL VERDICT (against the fixed thresholds)
- **Direct: PASS** (97.6% ≥ 95%). The easy part is genuinely viable locally.
- **Indirect: YES on this corpus** (97.9% ≥ 70%) — achieved with **simple local
  rules, no LLM, no cloud, no text leaving the machine**. The local wedge is *not
  killed*; a fully-offline pipeline can catch the hard part **when identifiers are
  explicitly framed**.
- **The honest qualifier:** this is a YES for the feasibility question ("can local
  do the hard part at all?"), **not** a claim of field-ready recall. The path to a
  trustworthy product runs through the oblique/unframed quasi-identifiers this corpus
  under-represents — that is the next thing to test (harder corpus with obliquely
  phrased indirect identifiers), and the reason the tool must ship as a
  human-in-the-loop assistant, never an autonomous scrubber.

## Stage 2b — Indirect detection on the OBLIQUE corpus (COMPLETE) ← the external-validity test
Stage 2/3 flagged rarity-framing dependence as the primary threat to external
validity and named the follow-up: a harder corpus with obliquely-phrased indirect
identifiers. This is that test. **Same detectors, same scorer** (`src/run_stage2b.py`),
new corpus: `fixtures/oblique/` (t11–t15, 5 transcripts, 29 indirect + 2 direct
identifiers) where the re-identifying combinations are stated as plain narrative —
**no "the only / one of only / the first" markers**. See `docs/indirect_detection.md`.

The corpus is deliberately **fair, not rigged to fail**: it includes a realistic
minority of cues the rules legitimately catch (digit ages `58`/`44`, `work as a
farrier`/`work as a dialysis tech`, `fourth generation`, NORP `Coptic`) alongside
the obliquely-phrased majority. An integrity guard in the runner asserts every gold
span is an exact substring of its transcript before scoring, so no label can
masquerade as a detector miss.

- **RECALL: 20.7% (6/29)  → NO** (below the 40% floor).
- **PRECISION: 85.7% (6/7)** — high, but precision is not the gating metric.
- Per-type recall: GENERATION 1/1, RELIGION 1/1, AGE 2/6 (33%), OCCUPATION 2/7 (29%),
  ETHNICITY 0/3, HEALTH_CONDITION 0/3, LOCATION_SIZE 0/2, OTHER_QUASI 0/5, LIFE_EVENT 0/1.

**What the 6 hits were:** exactly the cues built to be catchable — `58` and `44`
(digit-age frames), `work as a farrier` / `work as a dialysis tech` (role frames),
`fourth generation` (generation rule), `Coptic` (NORP). **Every quasi-identifier
carried by plain narrative was missed:** spelled-out ages (`nineteen`, `seven`, `late
twenties`), oblique roles (`the cantor`, `coach wheelchair rugby`, `lion dance
troupe`, `the person the temple calls`), origin-as-narrative ethnicities (`came over
from Vietnam`, `came from Egypt`), narrative small-populations (`county this small`,
`forty families`), health conditions (`long QT`, `T6, complete`), and unique life
events / rarity-without-keyword (`a few dozen of us on the whole planet`, `a variant
they'd only seen in a couple of other families`, `testified at a state hearing on
genetic-privacy protections`). One FP: NORP `Vietnamese` (correct ethnicity flag, but
not a labelled gold span here).

### Read: this is the honest field ceiling, and it is a NO
- **Stage 2 = 97.9%, Stage 2b = 20.7% — same code, same reviewer standard.** The
  ~77-point gap *is* the rarity-framing dependence, quantified. The 97.9% measured how
  well the rules exploit gift-wrapped phrasing; the 20.7% measures what survives when
  the phrasing is realistic. Field recall on indirect identifiers sits at the low end,
  not the high end.
- **A rules-only local pipeline collapses on oblique quasi-identifiers.** It degrades
  to a keyword-and-NORP spotter: it catches digit ages, explicit "work as" frames, and
  whatever spaCy NORP happens to know — and misses the actual re-identifying *content*
  (unique roles, life histories, small-community math) whenever it isn't announced with
  a superlative. Missing these is the dangerous failure mode (false confidence) that
  CLAUDE.md warns against.

### What this does and does NOT change
- It does **not** overturn Stage 2/3's narrow finding: on explicitly-framed identifiers
  a local approach clears the bar. That YES stands **for that corpus**.
- It **does** answer the feasibility question the project actually exists to settle —
  *can a local approach catch indirect identifiers as phrased in real transcripts?* On
  the oblique corpus, **simple rules alone say NO (20.7% < 40%).** Per CLAUDE.md this is
  the MAYBE/NO boundary: continue **only if a clear improvement path exists**. The
  obvious next lever is a genuinely-offline local LLM (still no cloud, per the ABSOLUTE
  RULE) evaluated on this same oblique corpus — that is the make-or-break experiment the
  rules-only result now motivates. Until that clears ≥70% here, the wedge is not proven
  for field use, and the honest headline is: **rules-only local de-id is a name-and-
  keyword assistant, not an indirect-identifier safety net.**
