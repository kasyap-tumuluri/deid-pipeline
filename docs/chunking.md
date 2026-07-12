# Long-Transcript Chunking (v2)

## What it does
Lets the pipeline **ingest a full-length transcript at all**. Before v2 there was no
ingest architecture: `detect_llm` fed the entire document into one Ollama call at
`num_ctx=4096`. A real 90-minute oral history (~60k chars) does not fit, so the pipeline
did not "degrade" on one — **it died**. On an external 64,177-char document the frozen
pipeline raised `timeout` at the 120 s ceiling and returned **zero spans**. The tool
produced *nothing* on the document type it exists to process.

This was the last thing standing between the validated detectors and a usable tool, so it
was fixed first, ahead of the (cheaper, more comfortable) regex coverage gaps.

## How it works
`src/chunking.py` → `chunk(text, budget=12_000, overlap=1_000)` returns
`[(offset, chunk_text), ...]` where `text[offset:offset+len(chunk_text)] == chunk_text`.

1. **Budget: 12,000 chars.** Keeps prompt + chunk inside the model's `num_ctx=4096`
   window with headroom.
2. **Boundary preference.** A single fixed rule for every document: cut at the last
   **paragraph** break within budget, else **line/turn**, else **sentence**, else
   **space**. A hard split at the budget happens only if a window contains no boundary at
   all. Transcripts are turn-structured, so in practice cuts land on speaker turns.
3. **Overlap: 1,000 chars.** Adjacent chunks share a trailing/leading window, so a
   quasi-identifier and its framing context are not bisected at a seam. This must exceed
   the longest identifier plus its framing clause.
4. **Offset shift + exact-offset de-dup.** Each chunk is inferred independently; returned
   spans are shifted back to document coordinates (`offset + s`), and duplicates produced
   by the overlap region are collapsed on exact `(start, end)`. De-dup is *exact*, not a
   lossy span merge, which is what preserves byte-identical behaviour on short inputs.

`detect_llm(text)` iterates the chunks. **A document that fits the window is a single
chunk at offset 0**, so its output is identical to the frozen single call — the Stage 2c
number (89.8%) reproduces unchanged. That identity is a test, not an aspiration
(`tests/test_llm_detector.py::test_short_text_locates_spans_like_the_frozen_single_call`).

The 120 s per-call ceiling is now `DEID_LLM_TIMEOUT_S`-configurable. It was an
**operational** limit, not a detector property.

## Why chunking — not a bigger context window — was the fix
Raising `num_ctx` trades one wall for another (memory, latency, lost-in-the-middle recall)
and still caps out. Chunking removes the ceiling entirely and, as it turned out, **fixed
the timeout as a side effect**: v2 completes the 64k document at the **default 120 s
timeout**, because it makes ~6 calls of ~39 s each instead of one call that can never
finish. `DEID_LLM_TIMEOUT_S` is defensive headroom, not the fix. The timeout was a
*symptom* of a missing ingest architecture.

## The cross-chunk question (the one that could have sunk this)
The product premise is that quasi-identifiers re-identify **in combination** — "34-year-old
Samoan dialysis nurse in a town of 4,000". The overlap window only protects a combination
whose parts are *adjacent*. It does nothing for one scattered across a 60k transcript (age
on page 1, occupation on page 20). So: **does a quasi-identifier that lands alone in a
chunk, stripped of the context that makes it re-identifying, still get flagged?** If not,
chunking would pass every other test and still quietly gut the differentiator.

Tested directly: plant the four parts of one combination in a long document, each provably
**alone in its own chunk** (asserted by calling the real `chunk()` and checking no two
parts share a chunk), and compare against a control where the model sees all four together.

| Part | Together (control) | Alone (chunked) |
|------|:---:|:---:|
| AGE `thirty-four` | FLAGGED | FLAGGED |
| ETHNICITY `Samoan` | FLAGGED | FLAGGED |
| OCCUPATION `ran the dialysis unit` | FLAGGED | FLAGGED |
| COMMUNITY_SIZE `four thousand people` | FLAGGED | FLAGGED |

**No regression.** But the *reason* matters more than the result, and it corrects how the
differentiator should be described: **the detector never reasoned about combinations in the
first place.** The prompt enumerates categories (age; occupation; ethnicity; a small
community's size…) and the model flags each on its own merits. Even in the control — seeing
the whole combination at once — it returned four *separate* spans, not a joint judgment.
Chunking loses nothing about combination reasoning **because there was nothing to lose.**

The honest framing: the detector flags each quasi-identifier *category*; the **combination
logic lives in the human reviewer's head**, not the model's. Chunking is safe for a
structural reason rather than by luck. Product work that models the output should not
assume the pipeline emits re-identifying *clusters* — it emits independent spans.

## Known limitations
- **Cross-chunk clusters are not represented.** The pipeline emits independent spans, not
  grouped combinations. Grouping is an output-modelling concern deferred to product work;
  nothing in the pipeline knows two spans jointly re-identify someone.
- **Over-flagging on long documents.** In the isolation test the chunked run produced 27
  spans vs the control's 4 — filler chunks generate extra spans. Recall is unaffected;
  this is a **precision** cost that the reviewer UX has to absorb. Unquantified at scale.
- **Overlap is a fixed 1,000 chars.** Not adaptive. A quasi-identifier whose framing clause
  is longer than the overlap could still be split at a seam. Not observed, not disproven.
- **Latency scales linearly with length.** ~6 calls / ~39 s each on the 64k document
  (232 s total on a 16 GB laptop). A 3-hour interview is minutes of local inference.
- **Budget is character-based, not token-based.** A crude but robust proxy; a token-dense
  document could in principle still overflow `num_ctx`. 12,000 chars leaves wide headroom.

## Accuracy / status
Long-document before/after, external text (concatenated TAB documents, stranger-annotated
gold), handed to the pipeline **unchunked**, 64,177 chars:

| Pipeline | Outcome | Wall time | Spans | Spans past the 16k window |
|----------|---------|:---:|:---:|:---:|
| frozen `cdc714a` | **`timeout` — crashed** | 120 s (died) | **0** | **0** |
| **v2** `f5dab81` | **completed** | 232 s | **111** | **103** |

The frozen pipeline scores 0% recall everywhere because it returns nothing at all. v2
finds identifiers throughout the document, including 103 spans in the region the frozen
pipeline is structurally blind to.

**Do not quote the long-doc absolute recall as "v2's indirect recall."** It is measured on
a *composite* document, against QUASI-**all** gold (not the headline scope), LLM-only — and
TAB is already the detector's worst corpus. The only valid comparison is the
within-experiment one, where it is **zero vs. working**. Full numbers, bounds, and the
finding that the Stage 2 harness *could not have caught this* (it pre-chunks to 12,000
chars, silently doing the pipeline's job) are in `VALIDATION_LOG.md` in the
`deid-validation` repo.
