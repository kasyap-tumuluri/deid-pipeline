# Local De-Identification Feasibility Test

**Can a fully-local, offline NLP pipeline detect identifiers in interview-transcript
text — especially the hard INDIRECT / quasi-identifiers — accurately enough to be a
trustworthy assistant, with no cloud AI?**

This repository is a **feasibility test, not a product.** It exists to answer that one
question with numbers (recall/precision), so the answer can be trusted before anyone
builds a tool on top of it. The product wedge is *"local/offline, so it works for
IRB-restricted data that cannot be sent to cloud tools."* That wedge only exists if a
local model is good enough at the hard part. This test proves it or kills it.

> **Absolute rule:** no transcript text ever leaves the machine. No cloud model, no API
> call, no telemetry. Every detector here runs fully offline (spaCy locally; the LLM via
> a localhost Ollama daemon). All data is **synthetic** — every name, phone (`555…`),
> and email (`example.com`) is fabricated.

---

## The finding (TL;DR)

Judged as a recall-first, human-in-the-loop **assistant** — a missed identifier is the
dangerous error; a false alarm is a mere annoyance.

| Test | Detector | Recall | Threshold | Verdict |
|------|----------|:------:|-----------|---------|
| **Direct** identifiers (names, dates, phones, orgs…) | spaCy NER + regex | 97.6% (80/82) | ≥95% | **PASS** |
| **Indirect**, rarity-framed corpus | local rules + NORP | 97.9% (46/47) | ≥70% | YES* |
| **Indirect**, *oblique* corpus (realistic phrasing) | local rules + NORP | 28.8% (17/59) | ≥70% | **NO** |
| **Indirect**, *oblique* corpus | **local LLM** (llama3.1:8b) | **89.8% (53/59)** | ≥70% | **YES** |

**\*The critical result is the last two rows.** Hand-written rules score 97.9% only
because the first corpus *announces* uniqueness ("the only…", "one of only…"). Rephrase
the same quasi-identifiers as plain narrative and the rules collapse to 28.8% — that gap
is the rarity-framing dependence, quantified. A **fully-offline local LLM**, however,
catches indirect identifiers *as they are actually phrased* (89.8%), including the
categories the rules score **zero** on (small-population math, health conditions, oblique
ethnicity).

**Bottom line: the local wedge holds.** A local pipeline can do the hard part offline —
but only via a local model, not rules alone, and only as a human-in-the-loop assistant.
See [`FINDINGS.md`](FINDINGS.md) for the full read, per-type breakdowns, and honest caveats.

---

## Direct vs. indirect identifiers (why this is the real test)

- **Direct identifiers** — names, exact dates, phones, emails, addresses, orgs, IDs.
  Standard NER catches most. *Easy.*
- **Indirect / quasi-identifiers** — combinations that re-identify without a name, e.g.
  *"a 34-year-old Samoan nurse in a town of 4,000."* *Hard.* Missing these is worse than
  useless (false confidence). **The test lives or dies here.**

## Honest caveats

- **Small, synthetic, single-author corpus** (10 oblique transcripts / 59 indirect
  spans, written and scored by the same author). Strong signal, not a validated
  production metric.
- **LLM precision is under-measured** (55% as scored): every "false positive" is a real
  transcript substring the ground truth simply didn't enumerate — over-flagging, not
  hallucination, which is the *tolerable* direction for a recall-first assistant.
- One model, one prompt, temperature 0 (deterministic). No prompt/model bake-off yet.
- Next validation steps (out of scope for this test): a precision pass on a fully-labelled
  corpus, and external-validity on independent / real transcripts.

---

## Repository layout

```
src/
  detectors.py            # direct identifiers: spaCy NER + regex
  indirect_detectors.py   # indirect: local rules (rarity, age, occupation…) + spaCy NORP
  llm_detector.py         # indirect: local LLM (Ollama, localhost only)
  loader.py  scoring.py   # corpus loading + overlap-based recall/precision scorer
  run_stage1.py           # direct detection score
  run_stage2.py           # indirect, rarity-framed corpus
  run_stage2b.py          # indirect rules, OBLIQUE corpus (external validity)
  run_stage2c.py          # indirect LLM vs rules, OBLIQUE corpus
  run_stage3.py           # combined honest overall read
fixtures/
  transcripts/ labels/    # rarity-framed corpus (t01–t10), synthetic + ground truth
  oblique/                # oblique corpus (t11–t20), synthetic + ground truth
tests/                    # pytest unit tests for rules + scorer
docs/                     # one markdown file per module + TEST_DATA + BACKLOG
FINDINGS.md               # THE DELIVERABLE — running log of numbers + failure cases
CLAUDE.md                 # project charter, scope guardrails, decision thresholds
```

## Running it

```bash
# 1. Environment
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m spacy download en_core_web_lg

# 2. Rule- and NER-based stages (fully offline, no extra setup)
python src/run_stage1.py     # direct
python src/run_stage2.py     # indirect (rarity-framed)
python src/run_stage2b.py    # indirect rules (oblique)
python src/run_stage3.py     # combined
pytest -q                    # unit tests

# 3. Local-LLM stage (offline; downloads model weights once, never transcript text)
brew install ollama          # or see ollama.com
ollama serve &               # localhost daemon
ollama pull llama3.1:8b
python src/run_stage2c.py    # indirect LLM vs rules (oblique)
```

Run results are written to `output/` (git-ignored — they echo transcript text back, so
they stay on your machine).

---

## Scope (what this is deliberately **not**)

This is a measurement, not a tool. **Out of scope** (see [`docs/BACKLOG.md`](docs/BACKLOG.md)):
any cloud API/model call (voids the test), a GUI/web app, a redaction/replacement UX,
file-format handling (.docx/PDF), audit-trail/IRB reporting, batch processing, real
sensitive transcripts, model fine-tuning, and packaging. Those are downstream and
irrelevant if the core question fails. It didn't — but they remain the *next* project,
not this one.
