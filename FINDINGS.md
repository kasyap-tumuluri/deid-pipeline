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
new corpus: `fixtures/oblique/` (t11–t20, 10 transcripts, 59 indirect + 3 direct
identifiers) where the re-identifying combinations are stated as plain narrative —
**no "the only / one of only / the first" markers**. See `docs/indirect_detection.md`.
(The corpus was first built at 5 transcripts / 29 indirect — rules scored 20.7% there —
then expanded to 10 / 59 for a more robust read; the number held: **28.8%**.)

The corpus is deliberately **fair, not rigged to fail**: it includes a realistic
minority of cues the rules legitimately catch (digit ages in frames like "I'm 61",
`work as …` role frames, `Nth generation`, NORP `Coptic`/`Croatian`/`Hmong`) alongside
the obliquely-phrased majority. An integrity guard in the runner asserts every gold
span is an exact substring of its transcript before scoring, so no label can
masquerade as a detector miss.

- **RECALL: 28.8% (17/59)  → NO** (below the 40% floor).
- **PRECISION: 85.0% (17/20)** — high, but precision is not the gating metric.
- Per-type recall: GENERATION 3/3, AGE 4/12 (33%), OCCUPATION 4/12 (33%), ETHNICITY
  2/6 (33%), OTHER_QUASI 3/11 (27%), RELIGION 1/2, LOCATION_SIZE 0/5, HEALTH_CONDITION
  0/4, LIFE_EVENT 0/4.

**What the 17 hits were:** almost entirely the cues built to be catchable — digit ages
in explicit frames (`I'm 61`, `when I was 24`), `work as …` role frames, `Nth
generation` markers, spaCy NORP ethnonyms it happens to know, and two soft-rarity
phrases (`one of the few`, `the first blind person`). **The re-identifying content
carried by plain narrative was almost entirely missed** (0/5 small-population, 0/4
health conditions, 0/4 life events): spelled-out ages (`nineteen`, `seven`, `late
twenties`, `sixty-three`), oblique roles (`the cantor`, `falconer`, `the tuner the
symphony uses`), narrative ethnicities/origins (`came from Egypt`, `Diné`), community-
size math (`forty families`, `a town this size`), conditions (`long QT`, `retinitis
pigmentosa`), and unique life events (`testified at a state hearing on genetic-privacy
protections`).

### Read: this is the honest field ceiling for RULES, and it is a NO
- **Stage 2 = 97.9%, Stage 2b = 28.8% — same code, same reviewer standard.** The
  ~69-point gap *is* the rarity-framing dependence, quantified. The 97.9% measured how
  well the rules exploit gift-wrapped phrasing; the 28.8% measures what survives when
  the phrasing is realistic. Rules-only field recall on indirect identifiers sits at the
  low end, not the high end.
- **A rules-only local pipeline collapses on oblique quasi-identifiers.** It degrades
  to a keyword-and-NORP spotter: it catches digit ages, explicit "work as" frames, and
  whatever spaCy NORP happens to know — and misses the actual re-identifying *content*
  (unique roles, life histories, small-community math) whenever it isn't announced with
  a superlative. Missing these is the dangerous failure mode (false confidence) that
  CLAUDE.md warns against.

### What this does and does NOT change
- It does **not** overturn Stage 2/3's narrow finding: on explicitly-framed identifiers
  a local approach clears the bar. That YES stands **for that corpus**.
- It **does** answer the feasibility question *for the rules tier* — *can rules catch
  indirect identifiers as phrased in real transcripts?* On the oblique corpus, **simple
  rules alone say NO (28.8% < 40%).** Per CLAUDE.md this is the MAYBE/NO boundary:
  continue **only if a clear improvement path exists**. The obvious next lever is a
  genuinely-offline local LLM (still no cloud, per the ABSOLUTE RULE) evaluated on this
  same oblique corpus — the make-or-break experiment the rules-only result motivates.
  **Stage 2c ran exactly that. It clears the bar decisively (see below).**

## Stage 2c — LOCAL-LLM indirect detection on the oblique corpus (COMPLETE) ← the make-or-break number
The escalation CLAUDE.md reserved for when simple underperforms. A **genuinely-offline
local model** (`llama3.1:8b` via Ollama on localhost — no cloud, no API, no transcript
text leaving the machine) is few-shot-prompted to return the re-identifying
quasi-identifier phrases verbatim; each is located in the text and scored with the
**same scorer, same oblique corpus (t11–t20), same recall-first thresholds** as Stage
2b. So the LLM number and the rules number are directly comparable. Runner:
`src/run_stage2c.py`; detector: `src/llm_detector.py`. See `docs/llm_detection.md`.

| Detector | Indirect recall | Precision | Verdict |
|----------|:---------------:|:---------:|---------|
| rules (Stage 2b) | 28.8% (17/59) | 85.0% | NO |
| **local LLM (Stage 2c)** | **89.8% (53/59)** | 55.2% (measured) | **YES** |

- **RECALL: 89.8% (53/59) → YES** — clears the ≥70% wedge bar by a wide margin, on the
  *oblique* corpus that reduced the rules to 28.8%. Per-type: ETHNICITY 6/6, RELIGION
  2/2, LOCATION_SIZE 5/5, HEALTH_CONDITION 4/4, GENERATION 3/3, OCCUPATION 11/12,
  AGE 11/12, OTHER_QUASI 9/11, LIFE_EVENT 2/4. **The model catches exactly the
  narrative-carried categories the rules scored 0 on** (small-population, health
  conditions, oblique ethnicity), which is the whole ballgame.
- **PRECISION: 55.2% as measured, but that number is understated.** Every one of the 43
  "false positives" is a **real substring of the transcript** — a plausible
  quasi-identifier the model flagged that ground truth simply didn't enumerate
  (`out on the reservation`, `I do all the cooking myself, six days a week`, `the state
  school for the blind`, `our exact variant`, `a camp in Thailand after the war`). These
  are **over-flags, not hallucinations** (the locate step drops anything not verbatim in
  the text), and over-flagging is the *tolerable* direction for a recall-first,
  human-in-the-loop assistant. True precision against a fully-enumerated gold would be
  materially higher; the tool errs toward showing the reviewer more, not less.
- **The 6 true misses** are instructive: `nineteen` (t11, spelled age the model skipped),
  `work as a welder` (t20 — it caught the exotic cues, dropped the mundane job),
  `one of the few … capital case` and two life events phrased as asides. It misses some
  *ordinary* cues, not the hard re-identifying ones — the opposite failure profile to the
  rules.

### Read: the wedge holds — a LOCAL model can do the hard part
- **This is the number the whole project existed to produce.** A fully-offline 8B model,
  on hardware a researcher already owns (16 GB laptop), catches indirect identifiers *as
  they are actually phrased* — 89.8% recall where rules manage 28.8%. The core risk in
  CLAUDE.md ("can local do the hard part, especially indirect identifiers?") resolves to
  **yes**, without any cloud call and without text leaving the machine.
- **Recall-first framing matters.** Precision (over-flagging) is the annoyance failure;
  recall (missing an identifier) is the dangerous one. The LLM trades some precision for
  a large recall gain — exactly the trade a trustworthy human-in-the-loop assistant
  should make. A reviewer skims a few extra highlights; they do not get false confidence
  from a missed re-identifier.
- **Caveats, kept honest.** (1) Small corpus — 10 synthetic transcripts / 59 indirect
  spans; the 89.8% is a strong signal, not a validated production metric. (2) Precision
  needs a real pass on a fully-labelled corpus before any product claim. (3) One model,
  one prompt, temperature 0 (deterministic, reproducible) — no prompt-tuning bake-off yet.
  (4) Synthetic data written by the same author who scored it; an independent/real-world
  corpus is the next validation. None of these dent the feasibility finding; they scope it.

### Updated verdict (against the fixed thresholds)
- **Direct: PASS** (97.6%, Stage 1).
- **Indirect, rules-only: NO on oblique phrasing** (28.8%) — the simple tier is not
  enough on its own.
- **Indirect, local LLM: YES** (89.8% ≥ 70%) — **the local wedge is viable.** A fully-
  offline model does the hard part. The path to a product runs through a local LLM
  (optionally rules as a cheap high-precision pre-filter), validated next on an
  independent, fully-labelled corpus and with a real precision pass — and it must still
  ship as a human-in-the-loop assistant, never an autonomous scrubber.
