# Local-LLM Indirect Detection (Stage 2c)

## What it does
Detects **indirect / quasi-identifiers** using a **fully-local, offline LLM** instead of
hand-written rules. This is the escalation CLAUDE.md reserved for when the simple rules
underperform — which Stage 2b showed they do on obliquely-phrased identifiers (28.8%
recall). It answers the project's core question directly: *can a **local** model catch
the hard part (indirect identifiers) as phrased in real transcripts, with no cloud?*

## How it works
`src/llm_detector.py` → `detect_llm(text)`:
1. Sends the transcript to a local **Ollama** model (`llama3.1:8b`) at
   `http://127.0.0.1:11434` — **localhost only**. No cloud, no hosted inference, no
   transcript text leaving the machine (ABSOLUTE RULE holds; model *weights* were
   downloaded once, transcript *content* never is).
2. Few-shot prompt (one worked example, temperature 0, `format=json`) asks the model to
   return the re-identifying quasi-identifier phrases **copied verbatim** from the text,
   as `{"spans": [...]}`. The example is generic (a school-bus driver), not from the
   test corpus, to avoid contamination.
3. Each returned phrase is **located** in the transcript (exact match, then
   case-insensitive fallback) to produce `Span(start, end, text, "QUASI", "llm:…")`.
   A phrase the model paraphrases (not found verbatim) is **dropped** — a real
   highlighter could not place it either, so this is the fair, gold-blind analog of the
   rules. Errors (model down, transport failure) **raise**, so a broken run fails loudly
   rather than silently reporting zero recall.

Scoring is the unchanged character-overlap scorer (`src/scoring.py`), so the LLM number
is directly comparable to the rules number on the same oblique corpus.

## How to run it
```bash
# one-time: install runtime + pull model (weights only; runs fully offline after)
brew install ollama
ollama serve &                 # localhost daemon
ollama pull llama3.1:8b

.venv/bin/python src/run_stage2c.py   # rules-vs-LLM on oblique corpus → output/stage2c_results.json
```
`run_stage2c.py` scores both `detect_indirect` (rules) and `detect_llm` on
`fixtures/oblique/` (t11–t20), prints them head-to-head with the verdict, and saves raw
per-transcript model output for auditability.

## Known limitations
- **Precision is under-measured.** Measured precision is 55.2%, but every "false
  positive" is a real transcript substring — a plausible quasi-identifier the model
  flagged that ground truth didn't enumerate. The errors are **over-flagging, not
  hallucination** (non-verbatim output is dropped). A real precision number needs a
  fully-labelled corpus.
- **Small, synthetic, single-author corpus.** 10 transcripts / 59 indirect spans,
  written and scored by the same author. Strong signal, not a validated production
  metric. Independent / real-world validation is the next step.
- **One model, one prompt.** `llama3.1:8b`, temperature 0 (deterministic, reproducible).
  No prompt/model bake-off yet; a larger local model or a tuned prompt could move the
  numbers either way.
- **Span granularity affects recall.** A few misses are the model flagging an
  overlapping-but-different phrase for the same fact (e.g. `our exact variant` instead of
  `a few dozen of us on the whole planet`), which scores as a miss under strict overlap.
- **Slower than rules.** ~3 min for 20 local inferences on a 16 GB laptop vs milliseconds
  for rules. Irrelevant for feasibility; a real tool might use rules as a cheap
  high-precision pre-filter and the LLM for recall.

## Accuracy / status
On the oblique corpus (t11–t20, 59 indirect identifiers, no rarity framing):

| Detector | Recall | Precision | Verdict |
|----------|:------:|:---------:|---------|
| rules (Stage 2b) | 28.8% (17/59) | 85.0% | NO |
| **local LLM (Stage 2c)** | **89.8% (53/59)** | 55.2% (understated) | **YES** (≥70%) |

Per-type LLM recall: ETHNICITY 6/6, RELIGION 2/2, LOCATION_SIZE 5/5, HEALTH_CONDITION
4/4, GENERATION 3/3, OCCUPATION 11/12, AGE 11/12, OTHER_QUASI 9/11, LIFE_EVENT 2/4. The
model catches the narrative-carried categories the rules scored 0 on. **The local wedge
holds:** a fully-offline model does the hard part. See `FINDINGS.md` (Stage 2c) for the
full read and caveats.
