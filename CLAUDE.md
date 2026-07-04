# CLAUDE.md — Local De-Identification Feasibility Test

## ⚠️ START-OF-SESSION PROTOCOL (do this first, every session)
Before writing or changing any code in a new session, in this order:
1. Read this entire `CLAUDE.md`.
2. Read `FINDINGS.md` (the running log of accuracy results and failure cases).
3. Read every file in `docs/`.
4. Briefly state back to the user: the current stage, the last recorded accuracy numbers (recall/precision), and the next task. Do NOT start coding until you have done this.

This project's core risk is scope drift, not technical difficulty. Referencing these docs at the start of every session is mandatory.

## PURPOSE (read every session)
This is a feasibility test, NOT a product. It answers ONE question: Can a fully-local, offline NLP pipeline detect identifiers in interview-transcript text — especially INDIRECT / quasi-identifiers — accurately enough to be a trustworthy assistant, with NO cloud AI?

The product wedge is "local/offline, so it works for IRB-restricted data that cannot be sent to cloud tools." That wedge only exists if a local model is good enough at the hard part (indirect identifiers). This test proves or kills that. Success = numbers (recall/precision). Not a UI, not a finished tool.

## KEY CONCEPTS
- Direct identifiers: names, exact dates, phones, emails, addresses, org names, IDs. Standard NER catches most. EASY.
- Indirect / quasi-identifiers: combinations that re-identify without a name, e.g. "a 34-year-old Samoan nurse in a town of 4,000." HARD. The test lives or dies here. Missing these is worse than useless (false confidence).
- Human-in-the-loop: no tool is trusted to fully auto-scrub. The bar is "trustworthy ASSISTANT that catches enough — especially indirect identifiers — to speed up and improve manual review," NOT "perfect autonomous scrubber."
- Recall is the critical metric. A MISSED identifier is a privacy failure (dangerous). A FALSE ALARM is annoyance. Judge on recall first, precision second.

## HARD CONSTRAINTS
IN SCOPE: synthetic interview-transcript excerpts with planted identifiers (known ground truth); a fully-LOCAL detection pipeline (local NER + local rules/model for indirect identifiers); measurement of recall and precision, reported separately for DIRECT vs INDIRECT.

OUT OF SCOPE — do NOT build, even if asked mid-session: any cloud API or cloud model call (VOIDS the test); a GUI / web app; a redaction/replacement UX; file-format handling (.docx, PDF); an audit-trail/IRB-report feature; batch processing; using REAL sensitive transcripts (synthetic only); performance/speed optimisation; packaging/distribution.

If the user requests an out-of-scope feature mid-session, respond: "That's out of scope for the feasibility test — I'll note it in `docs/BACKLOG.md` for later," append it to `docs/BACKLOG.md`, and continue. The user has a documented pattern of expanding scope instead of shipping. Enforcing this is part of your job.

ABSOLUTE RULE: No text ever leaves the machine. No cloud model, no API call, no telemetry. If any step would send transcript text to a remote service, STOP and flag it.

## TECH STACK
- Python.
- Local NER: spaCy and/or Microsoft Presidio (both fully offline) for direct identifiers.
- Indirect identifiers: start with the SIMPLEST approach (rules/patterns + demographic/occupation/location co-occurrence) before any local LLM. Any model used must be genuinely offline/local — no hosted inference.
- One repo, run from the command line. No web framework.

## DOCUMENTATION SYSTEM
Documentation is written as each feature is built, never deferred. An undocumented feature is unfinished.
- `docs/` — one markdown file per feature/module (e.g. `docs/direct_ner.md`, `docs/indirect_detection.md`, `docs/scoring.md`).
- `FINDINGS.md` — running log of recall/precision and failure cases. THIS is the deliverable.
- `docs/BACKLOG.md` — parked out-of-scope ideas.
- `docs/TEST_DATA.md` — documents each synthetic transcript: what identifiers were planted (direct and indirect) so ground truth is auditable.

Each feature doc MUST contain:
    # <Feature Name>
    ## What it does
    ## How it works
    ## How to run it
    ## Known limitations
    ## Accuracy / status
Update the relevant doc in the SAME session a feature is built or changed.

## BUILD STAGES (each ends with a STOP-AND-REPORT checkpoint)

### Stage 0 — Build the test set (Day 1)
- Write 8–12 synthetic interview-transcript excerpts (a few paragraphs each), realistic interview style. Each MUST contain a known mix of direct identifiers (names, dates, places, orgs, contact info) AND indirect identifiers (occupation + demographic + small-location combos, rare-role mentions, unique life-event details that re-identify).
- For each, hand-create a ground-truth label listing every identifier and its type. Document in `docs/TEST_DATA.md`.
- Store transcripts in `fixtures/transcripts/`, labels in `fixtures/labels/`.
- CHECKPOINT: show the user 2 sample transcripts + ground-truth labels; confirm the indirect identifiers are realistic and genuinely re-identifying before proceeding.

### Stage 1 — Direct identifier detection (Day 2)
- Run local NER (spaCy / Presidio) for direct identifiers. Score recall + precision on DIRECT only, vs ground truth.
- Write `docs/direct_ner.md`; log numbers to `FINDINGS.md`.
- CHECKPOINT: report direct recall/precision (expect high; if not, early warning).

### Stage 2 — Indirect / quasi-identifier detection (Day 3–5) ← THE REAL TEST
- Detect indirect identifiers locally. Start simple (occupation + demographic + small-place co-occurrence; rare-attribute flags) before any local LLM. Escalate only if simple underperforms.
- Score recall + precision on INDIRECT, vs ground truth.
- Write `docs/indirect_detection.md`; log numbers + failure cases to `FINDINGS.md`.
- CHECKPOINT: report indirect recall/precision — the make-or-break number — including what kinds were missed.

### Stage 3 — Honest overall read (Day 6–7)
- Combine direct + indirect; report overall recall/precision, broken out by type. Record final numbers + failure patterns in `FINDINGS.md`.
- CHECKPOINT: report final numbers and a verdict against the thresholds below.

## DECISION THRESHOLDS (fixed NOW — do not renegotiate mid-build)
Judged as a human-in-the-loop ASSISTANT, recall-first:
- Direct identifiers: must reach ≥95% recall. Below 95% → NO (the easy part failing means local tooling isn't viable).
- Indirect identifiers (the real test):
  - ≥70% recall with tolerable precision → YES: wedge holds, build the tool.
  - 40–70% recall → MAYBE: continue only if a clear improvement path exists.
  - <40% recall → NO: local can't do the hard part, wedge collapses, idea cleanly killed.
Missing indirect identifiers is the dangerous failure. "It caught the names" is NOT success. Hold the line on the indirect number.

## WHY THIS TEST
The cloud incumbent (Skimle) can throw a frontier model at indirect identifiers. The local wedge only wins if a LOCAL approach is good enough on that same hard part. This test isolates exactly that. Everything else (UI, audit trails, file formats, adoption) is downstream and irrelevant if this fails.
