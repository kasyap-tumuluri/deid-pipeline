# Scoring & Stage 3 Overall Read

## What it does
Scores detector output against the Stage 0 ground truth and produces the Stage 3
**honest overall read**: one combined recall/precision for the whole local
pipeline (direct + indirect detectors merged), broken out by category and type,
with a verdict against the fixed decision thresholds.

## How it works
Shared scorer in `src/scoring.py`, used by all three stage runners.

- **Matching is character-overlap based and recall-first.** A gold identifier
  counts as found if *any* prediction span overlaps it, so a partial hit
  (`Priya Venkataraman` for gold `Dr. Priya Venkataraman`) still counts. Predicted
  `type` is for reporting only — recall matching is type-agnostic.
- **`score(transcripts, detect_fn, category)`** — single category (Stages 1 & 2).
  A prediction overlapping the *other* category's gold is neither a hit nor a
  false positive (it's off-topic for that run, not wrong). This is why the
  per-category numbers are what they are.
- **`score_overall(transcripts, detect_fns)`** — the Stage 3 read. It **merges**
  the predictions of every detector and scores them against **all** gold (both
  categories). A merged prediction is a **true positive if it overlaps any real
  identifier** (direct OR indirect) — the human-in-the-loop reviewer's test:
  *"did the highlight flag something a person should look at?"* Recall is tracked
  per gold identifier and broken out by category (`cat_recall`) and type.
- **Precision convention** (identical across `score` and `score_overall`, so the
  numbers are comparable): the denominator is `tp + fp`, where `tp` counts gold
  identifiers hit and `fp` counts predictions overlapping no gold at all. It is a
  span-level "how much of what I flagged was real" figure, recall-first by design.

### Why "any-gold = correct" for the overall number
The two per-category runs deliberately treat cross-category overlaps as neutral.
For the *whole pipeline*, that would undercount: a direct-detector span that lands
on an indirect identifier is a genuinely useful catch, not noise. `score_overall`
credits it. One real consequence on this corpus: the merged run **recovers**
`t09 "the Vanderveen dairy"` (a Stage 1 direct miss) because the noisy `NORP`
detector incidentally fired on "Vanderveen" — so overall recall (127/129) is one
higher than summing the categories (126/129). Honest, but incidental: it is a
side effect of a noisy detector overlapping, not a robust org-name capture.

## How to run it
```bash
.venv/bin/python src/run_stage3.py     # overall + per-category + verdict; writes output/stage3_results.json
.venv/bin/python -m pytest tests/      # includes tests/test_scoring.py
```

## Known limitations
- **Overlap matching is lenient.** A prediction that clips one character of a gold
  span counts as a full hit. Chosen deliberately (recall-first, no offset
  bookkeeping) but it flatters precision slightly and does not measure span
  tightness.
- **Precision is span-level, not token-level**, and uses the `tp+fp` convention
  above rather than counting every predicted span independently. Fine for a
  feasibility read; not a substitute for a formal PR-curve evaluation.
- **The overall number inherits the corpus's external-validity caveat** — see
  `FINDINGS.md` and `docs/indirect_detection.md`. It is high because the indirect
  identifiers are mostly explicitly rarity-framed, not because oblique
  quasi-identifiers are solved.

## Accuracy / status
Stage 3 overall: recall **98.4%** (127/129), precision **88.2%** (127/144).
Per category: DIRECT 97.6% recall (PASS, ≥95%), INDIRECT 97.9% recall
(YES, ≥70%). Two residual misses: `t03` `Mae La camp` (foreign place name),
`t05` case-study life event (no rarity marker). See `FINDINGS.md` for the read.
