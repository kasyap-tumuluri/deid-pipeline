"""Overlap chunker for long-transcript ingestion (v2).

Frozen feasibility-v1 fed a whole transcript into one LLM call at num_ctx=4096, so a
real oral history (~60k chars) was silently truncated — the tool could not process the
document type it exists for. v2 splits the transcript into budget-sized chunks and runs
inference per chunk.

The one non-obvious decision is OVERLAP. Chunks share a trailing/leading window so a
quasi-identifier and its framing context are never split across a boundary — otherwise a
context-dependent identifier (one the model only flags because of surrounding words) could
be lost at the seam. Duplicate spans produced by the overlap are collapsed downstream by
exact-offset de-dup, which keeps short-input behaviour byte-identical to the frozen pipeline.

A single fixed rule for every document: prefer a paragraph break, then a line/turn break,
then a sentence, then a space; hard-split only if a chunk has no boundary at all.
"""
from __future__ import annotations

# Budget that keeps prompt + chunk text inside the model's num_ctx=4096 window. Matches the
# value the Layer 2 validation harness used, now promoted into the pipeline itself.
CHUNK_BUDGET_CHARS = 12000
# Trailing/leading window shared by adjacent chunks. Must exceed the longest identifier +
# its framing clause so nothing re-identifying is bisected at a boundary.
CHUNK_OVERLAP_CHARS = 1000

_SEPARATORS = ("\n\n", "\n", ". ", " ")


def _cut_point(window: str, budget: int) -> int:
    """Index (relative to the window) at which to end a chunk.

    Prefer the last paragraph break within budget, then line, sentence, space. Fall back to
    a hard split at the budget only when the window contains no boundary at all.
    """
    for sep in _SEPARATORS:
        cut = window.rfind(sep)
        if cut > 0:
            return cut + len(sep)
    return budget


def chunk(
    text: str,
    budget: int = CHUNK_BUDGET_CHARS,
    overlap: int = CHUNK_OVERLAP_CHARS,
) -> list:
    """Split `text` into `[(offset, chunk_text), ...]`, each `<= budget` chars, with overlap.

    `text[offset:offset + len(chunk_text)] == chunk_text` for every entry, so predicted
    spans map back to document offsets by adding `offset`. Adjacent chunks overlap by up to
    `overlap` chars. Short text returns a single `(0, text)` chunk, so a document that fits
    the context window is processed exactly as the frozen pipeline processed it.
    """
    if len(text) <= budget:
        return [(0, text)]

    out, pos = [], 0
    while pos < len(text):
        if len(text) - pos <= budget:
            out.append((pos, text[pos:]))
            break

        cut = _cut_point(text[pos:pos + budget], budget)
        out.append((pos, text[pos:pos + cut]))

        # Advance, backing up by `overlap` so the seam context is shared with the next chunk.
        # Guard against a small cut (early boundary) that would otherwise stall or reverse.
        next_pos = pos + cut - overlap
        pos = next_pos if next_pos > pos else pos + cut
    return out
