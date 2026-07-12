"""Unit tests for the v2 chunked `detect_llm`.

Guards the wiring that lets the LLM path ingest arbitrarily long transcripts without
changing behaviour on short ones:

  * short text (single chunk) locates spans exactly as the frozen single call did
  * a span found in a later chunk maps back to its DOCUMENT offset
  * the overlap region does not double-count a span (exact-offset de-dup)
  * the per-call timeout is parameterised (env override), not hard-frozen at 120 s

Ollama is never contacted: `_call_ollama` is monkeypatched with a fake that returns
whichever known phrases occur verbatim in the chunk it is handed — the same contract the
real model is prompted for.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import llm_detector  # noqa: E402
from llm_detector import detect_llm  # noqa: E402


def _fake_ollama(phrases):
    """Return verbatim `phrases` that appear in the given chunk, as the model would."""
    def _call(text, timeout=None):
        return json.dumps({"spans": [p for p in phrases if p in text]})
    return _call


def test_short_text_locates_spans_like_the_frozen_single_call(monkeypatch):
    text = "I'm 34, a dialysis nurse in a town of four thousand people."
    phrases = ["34", "a dialysis nurse", "a town of four thousand"]
    monkeypatch.setattr(llm_detector, "_call_ollama", _fake_ollama(phrases))

    spans = detect_llm(text)

    got = {(s.start, s.end, s.text) for s in spans}
    expected = {(text.index(p), text.index(p) + len(p), p) for p in phrases}
    assert got == expected
    assert all(s.type == "QUASI" for s in spans)


def test_span_in_a_later_chunk_maps_to_document_offset(monkeypatch):
    filler = "word " * 200  # 1000 chars, no paragraph breaks
    phrase = "the only Karenni midwife in a camp of two hundred"
    text = filler + phrase + " " + filler
    monkeypatch.setattr(llm_detector, "_call_ollama", _fake_ollama([phrase]))

    spans = detect_llm(text, budget=900, overlap=200)

    idx = text.index(phrase)
    # Exactly one span (overlap de-dup), at the correct document offset (offset shift).
    assert [(s.start, s.end) for s in spans] == [(idx, idx + len(phrase))]
    assert spans[0].text == phrase


def test_timeout_defaults_to_120_and_env_overrides(monkeypatch):
    monkeypatch.delenv("DEID_LLM_TIMEOUT_S", raising=False)
    assert llm_detector._timeout() == 120
    monkeypatch.setenv("DEID_LLM_TIMEOUT_S", "300")
    assert llm_detector._timeout() == 300
