"""Unit tests for the Stage 2 indirect / quasi-identifier pattern rules.

These guard the individual detector patterns against regressions. The corpus-level
recall/precision measurement lives in run_stage2.py (that is the deliverable);
these tests just assert each pattern class fires on representative phrasing and
that the clause captures stay bounded.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from indirect_detectors import detect_indirect  # noqa: E402


def _texts(text):
    return [s.text for s in detect_indirect(text)]


def _covers(text, phrase):
    """True if some detected span overlaps the char range of `phrase` in `text`."""
    i = text.find(phrase)
    assert i >= 0, f"test phrase not in text: {phrase!r}"
    lo, hi = i, i + len(phrase)
    return any(s.start < hi and lo < s.end for s in detect_indirect(text))


def test_the_only_rarity_clause_is_flagged():
    text = "I work as the only dialysis nurse in the county."
    assert _covers(text, "the only dialysis nurse")


def test_one_of_only_rarity_clause_is_flagged():
    text = "He was one of only two medics in a valley of a few hundred people."
    assert _covers(text, "one of only two")


def test_first_last_oldest_superlatives_are_flagged():
    assert _covers("the first openly trans person here", "the first openly trans person")
    assert _covers("the last dairy still operating in the valley", "the last dairy")
    assert _covers("the oldest Persian restaurant in the state", "the oldest Persian restaurant")


def test_age_patterns_capture_the_bare_number():
    assert "34" in _texts("So I'm 34, and I work up north.")
    assert "22" in _texts("They resettled us here when I was 22.")
    assert "41" in _texts("I was diagnosed at 41, in the spring.")


def test_small_population_descriptor_is_flagged():
    assert _covers("a town of maybe four thousand people", "four thousand people")
    assert _covers("which is like nineteen hundred people", "nineteen hundred people")


def test_generation_marker_is_flagged():
    assert _covers("We're fourth generation on this land.", "fourth generation")


def test_employee_number_is_flagged():
    assert _covers("I was employee number seven at a startup.", "employee number seven")


def test_military_rank_is_flagged_but_common_words_are_not():
    assert _covers("I made Staff Sergeant before I got out.", "Staff Sergeant")
    # 'Major' / 'General' / 'Captain' are omitted to avoid common-word false hits.
    assert "Major" not in _texts("It was a major change for the whole general public.")


def test_norp_ethnicity_is_flagged():
    assert _covers("I'm Samoan, and there aren't many of us here.", "Samoan")


def test_plain_sentence_yields_no_indirect_identifiers():
    assert _texts("Thanks for making time today to talk with me.") == []
