"""Unit tests for the overlap-based scorer, including the Stage 3 overall read."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from scoring import occurrences, overlaps, score, score_overall  # noqa: E402


# --- Minimal stand-ins so tests don't depend on spaCy or the real corpus ------

@dataclass(frozen=True)
class FakeIdentifier:
    text: str
    type: str
    category: str


@dataclass(frozen=True)
class FakeTranscript:
    id: str
    text: str
    identifiers: tuple


@dataclass(frozen=True)
class FakePred:
    start: int
    end: int
    text: str
    source: str


def span(text: str, sub: str, source: str = "test") -> FakePred:
    i = text.find(sub)
    return FakePred(i, i + len(sub), sub, source)


# --- occurrences / overlaps ---------------------------------------------------

def test_occurrences_finds_all_ranges():
    # Arrange
    text = "ab ab ab"
    # Act
    result = occurrences(text, "ab")
    # Assert
    assert result == [(0, 2), (3, 5), (6, 8)]


def test_overlaps_true_when_ranges_intersect():
    assert overlaps((0, 5), (3, 8)) is True


def test_overlaps_false_when_adjacent_not_intersecting():
    assert overlaps((0, 5), (5, 8)) is False


# --- score (single category) --------------------------------------------------

def test_score_counts_hit_and_miss_per_category():
    # Arrange
    text = "Priya works in Bend."
    t = FakeTranscript("t1", text, (
        FakeIdentifier("Priya", "NAME", "direct"),
        FakeIdentifier("Bend", "LOCATION", "direct"),
    ))
    # detector catches only "Priya"
    detect = lambda s: [span(text, "Priya")]  # noqa: E731
    # Act
    res = score([t], detect, "direct")
    # Assert
    assert res.tp == 1
    assert res.fn == 1
    assert res.recall == 0.5


def test_score_ignores_other_category_gold_for_precision():
    # A prediction overlapping the OTHER category's gold is neither TP nor FP.
    text = "She is Samoan."
    t = FakeTranscript("t1", text, (
        FakeIdentifier("Samoan", "ETHNICITY", "indirect"),
    ))
    detect = lambda s: [span(text, "Samoan")]  # noqa: E731
    res = score([t], detect, "direct")
    assert res.fp == 0  # overlaps indirect gold -> not a false positive
    assert res.tp == 0  # but not a direct hit either


# --- score_overall (Stage 3) --------------------------------------------------

def test_score_overall_merges_detectors_and_counts_any_gold_hit():
    # Arrange: a direct gold caught by the direct detector, an indirect gold
    # caught by the indirect detector — both should be hits in the merged read.
    text = "Priya is Samoan."
    t = FakeTranscript("t1", text, (
        FakeIdentifier("Priya", "NAME", "direct"),
        FakeIdentifier("Samoan", "ETHNICITY", "indirect"),
    ))
    detect_direct = lambda s: [span(text, "Priya")]      # noqa: E731
    detect_indirect = lambda s: [span(text, "Samoan")]   # noqa: E731
    # Act
    res = score_overall([t], [detect_direct, detect_indirect])
    # Assert
    assert res.tp == 2
    assert res.fn == 0
    assert res.recall == 1.0
    assert res.cat_recall("direct") == 1.0
    assert res.cat_recall("indirect") == 1.0


def test_score_overall_recovers_gold_via_other_detector():
    # The "any-gold = correct" rule: an indirect detector's span can rescue a
    # DIRECT gold the direct detector missed (mirrors the real Vanderveen case).
    text = "the Vanderveen dairy closed."
    t = FakeTranscript("t1", text, (
        FakeIdentifier("the Vanderveen dairy", "ORG", "direct"),
    ))
    detect_direct = lambda s: []                              # noqa: E731  (misses it)
    detect_indirect = lambda s: [span(text, "Vanderveen")]   # noqa: E731  (incidental)
    res = score_overall([t], [detect_direct, detect_indirect])
    assert res.tp == 1
    assert res.cat_recall("direct") == 1.0


def test_score_overall_flags_spurious_prediction_as_false_positive():
    text = "Nothing to see here."
    t = FakeTranscript("t1", text, (
        FakeIdentifier("Nothing", "OTHER_QUASI", "indirect"),
    ))
    detect_direct = lambda s: [span(text, "here")]  # overlaps no gold  # noqa: E731
    detect_indirect = lambda s: [span(text, "Nothing")]                # noqa: E731
    res = score_overall([t], [detect_direct, detect_indirect])
    assert res.tp == 1
    assert res.fp == 1
    assert res.false_positives[0].text == "here"
