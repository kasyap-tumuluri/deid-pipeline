"""Unit tests for the v2 overlap chunker.

The frozen feasibility-v1 pipeline fed a whole transcript into a single LLM call at
num_ctx=4096, so anything longer than the context window was silently truncated — the
product could not ingest a real (90-minute, ~60k-char) oral history at all. v2 adds a
chunker with OVERLAP windows so no quasi-identifier (or its framing context) is split
across a boundary. These tests guard the chunker's contract:

  * short text -> one chunk, offset 0 (backward-compatible with the frozen single call)
  * long text -> multiple chunks, each within budget
  * every chunk reconstructs exactly from its recorded offset
  * consecutive chunks share an overlap region
  * a phrase straddling the budget boundary appears WHOLE in at least one chunk
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from chunking import chunk  # noqa: E402


def test_short_text_is_a_single_chunk_at_offset_zero():
    text = "I'm 34, a dialysis nurse in a town of four thousand."
    assert chunk(text, budget=12000, overlap=1000) == [(0, text)]


def test_long_text_splits_into_multiple_chunks_within_budget():
    text = ("Sentence about the speaker. " * 200)  # ~5600 chars
    out = chunk(text, budget=500, overlap=100)
    assert len(out) > 1
    assert all(len(ch) <= 500 for _, ch in out)


def test_every_chunk_reconstructs_from_its_offset():
    text = ("Para one.\n\n" * 80) + ("Para two is a bit longer here.\n\n" * 40)
    for offset, ch in chunk(text, budget=300, overlap=80):
        assert text[offset:offset + len(ch)] == ch


def test_consecutive_chunks_share_an_overlap_region():
    text = "word " * 400  # 2000 chars, no paragraph breaks
    out = chunk(text, budget=500, overlap=100)
    assert len(out) >= 2
    # The tail of chunk i must reappear at the head of chunk i+1.
    for (off_a, ch_a), (off_b, _) in zip(out, out[1:]):
        end_a = off_a + len(ch_a)
        assert off_b < end_a, "next chunk must start before the previous one ends"
        assert end_a - off_b >= 80, "overlap region is materially smaller than requested"


def test_offsets_are_strictly_increasing_so_chunking_terminates():
    text = "x" * 5000  # pathological: no boundaries at all
    offsets = [off for off, _ in chunk(text, budget=400, overlap=100)]
    assert offsets == sorted(offsets)
    assert len(set(offsets)) == len(offsets)


def test_split_prefers_a_paragraph_boundary():
    # Budget lands mid second paragraph; the cut should fall back to the "\n\n".
    text = "A" * 40 + "\n\n" + "B" * 40 + "\n\n" + "C" * 40
    out = chunk(text, budget=60, overlap=10)
    assert out[0][1].endswith("\n\n"), "first chunk should end at a paragraph boundary"


def test_phrase_straddling_the_boundary_survives_whole_in_some_chunk():
    # A re-identifying phrase planted exactly across the budget cut. Without overlap it
    # would be split; with overlap it must appear intact in at least one chunk.
    filler = "word " * 100  # 500 chars
    phrase = "the only Karenni midwife in a camp of two hundred"
    text = filler + phrase + " " + filler
    out = chunk(text, budget=520, overlap=200)
    assert any(phrase in ch for _, ch in out), "overlap must keep the phrase intact somewhere"
