# CLAUDE.md — External Validation (deid-validation)

## ⚠️ START-OF-SESSION PROTOCOL (do this first, every session)
Before writing or changing any code:
1. Read this entire `CLAUDE.md`.
2. Read `VALIDATION_LOG.md` (the running log of external numbers + method decisions).
3. Read `docs/SCHEMA_MAPPING.md` (the frozen label-class mapping).
4. State back to the user: current layer, the last recorded external number, and the
   next task. Do NOT start coding until you have done this.

## PURPOSE
The feasibility test (repo `De-Identification-Tool`, tag `feasibility-v1`) is COMPLETE
and passed: direct recall 97.6%, indirect recall 89.8% (local LLM, oblique corpus).
That number was measured on a small SYNTHETIC corpus written and scored by one person.
This repo exists to KILL THAT CAVEAT — to get external, someone-else-labeled recall
numbers on data the author did not create.

This is still measurement, NOT product. No tool, no UI, no file handling yet. Those
come only after external validation holds.

## THE FROZEN PIPELINE (absolute integrity rule)
The pipeline being validated is `feasibility-v1`, imported UNCHANGED. It is imported as
a dependency / submodule, never copy-pasted. If a detector's code is edited during
validation, the "unchanged pipeline" claim is void and the run is worthless.

**DO NOT TUNE THE PIPELINE TO THE DATA.** A low score is a FINDING, not a bug. You may
NOT add a regex, adjust a rule, or change a threshold to recover a miss on external
data. If you notice a systematic miss, LOG IT in `VALIDATION_LOG.md` as a finding and
STOP — do not fix it. Fixing is a later, separate, post-validation phase.

## ABSOLUTE RULE (never changes)
No transcript/text ever leaves the machine. No cloud API, no hosted inference, no
telemetry. This is not a test constraint; it is the product's reason to exist. Public
datasets are downloaded once (data at rest); their text is never sent anywhere during
scoring.

## LAYER 1 — Ready datasets (direct / general PII) ← CURRENT
Datasets: `ai4privacy/pii-masking-200k`, `nvidia/Nemotron-PII`. These label DIRECT PII
(names, emails, phones, addresses, IDs). They do NOT cover indirect/quasi-identifiers,
so Layer 1 validates the DIRECT detector only — the part that was already strong. This
is deliberate: it kills the authorship caveat for direct PII with external labels. It
does NOT validate the indirect differentiator; that is Layer 2.

Scope for Layer 1:
- Run the DIRECT detector (`detect`, spaCy + regex) only. No LLM this layer.
- Score with the frozen overlap-based scorer, unchanged.

### Method rules (fixed BEFORE looking at any score)
1. **Schema mapping is written first, in `docs/SCHEMA_MAPPING.md`, and committed
   before scoring.** Every source label class maps to one of: a pipeline type, or
   EXCLUDED (with a one-line justification). Classes that cannot occur in interview
   transcripts (e.g. IBAN, credit card, username, job-title-as-PII) may be EXCLUDED,
   but the decision is made and justified in writing BEFORE seeing its effect on recall.
2. **Fixed sample, fixed seed, size chosen before running.** Draw a random sample
   (seed recorded) of a size decided in advance. Do NOT run, peek, then extend the
   sample. One draw.
3. **Boundary handling via overlap, not exact match.** Source spans and pipeline spans
   use different boundary conventions (titles, first/last split). The scorer is
   overlap-based; verify on 10 hand-checked examples that mappings align before the
   full run.
4. **Report the number as-is.** Whatever comes out is the result. Domain shift
   (business/structured PII vs spoken prose) is itself a finding, reported, not
   corrected.

### Layer 1 checkpoint (STOP-AND-REPORT)
Report: external direct recall + precision per dataset, per-type breakdown, the sample
size + seed, the full exclude list, and the systematic miss patterns. No verdict-tuning.

## LAYER 2 — Real oral-history transcripts (indirect) — LATER, not now
Hand-label real public oral histories (Baylor, NPS) to a fixed blind protocol, ideally
a second labeler. Tests the LLM indirect detector on real interview phrasing. This is
the differentiator. Do NOT start Layer 2 until Layer 1 is logged and checkpointed.

## OUT OF SCOPE (still forbidden this phase)
Product work: file handling (.docx/PDF), redaction/replacement UX, IRB audit trail,
packaging, batch tooling. PLANNED for after validation holds — logged, not built.
Editing the frozen pipeline for any reason other than an import shim.

## DOCUMENTATION
- `VALIDATION_LOG.md` — running log of external numbers, method decisions, findings.
  THE DELIVERABLE.
- `docs/SCHEMA_MAPPING.md` — the frozen, justified label-class mapping.
- `docs/DATASETS.md` — dataset provenance, license, sample size, seed, download date.