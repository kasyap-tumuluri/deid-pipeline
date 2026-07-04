"""Overlap-based scoring of detected spans against ground-truth identifiers.

Recall is judged first (a missed identifier is the dangerous error). Matching is
character-overlap based, so a partial detection (e.g. "Priya Venkataraman" for the
gold "Dr. Priya Venkataraman") still counts as a hit.
"""
from __future__ import annotations

from dataclasses import dataclass, field


def occurrences(text: str, sub: str) -> list:
    """All (start, end) char ranges where `sub` appears in `text`."""
    out, start = [], 0
    while True:
        i = text.find(sub, start)
        if i < 0:
            return out
        out.append((i, i + len(sub)))
        start = i + 1


def overlaps(a: tuple, b: tuple) -> bool:
    return a[0] < b[1] and b[0] < a[1]


@dataclass(frozen=True)
class Miss:
    transcript_id: str
    text: str
    type: str
    category: str = ""


@dataclass(frozen=True)
class FalsePositive:
    transcript_id: str
    text: str
    source: str


@dataclass
class Result:
    tp: int = 0
    fn: int = 0
    fp: int = 0
    by_type_hit: dict = field(default_factory=dict)   # type -> hits
    by_type_total: dict = field(default_factory=dict)  # type -> gold count
    by_cat_hit: dict = field(default_factory=dict)    # category -> hits
    by_cat_total: dict = field(default_factory=dict)  # category -> gold count
    misses: list = field(default_factory=list)
    false_positives: list = field(default_factory=list)

    def cat_recall(self, category: str) -> float:
        d = self.by_cat_total.get(category, 0)
        return self.by_cat_hit.get(category, 0) / d if d else 0.0

    @property
    def recall(self) -> float:
        d = self.tp + self.fn
        return self.tp / d if d else 0.0

    @property
    def precision(self) -> float:
        d = self.tp + self.fp
        return self.tp / d if d else 0.0


def score(transcripts, detect_fn, category: str) -> Result:
    """Score detector output for one identifier category ("direct"/"indirect")."""
    res = Result()
    for t in transcripts:
        gold = [i for i in t.identifiers if i.category == category]
        gold_ranges_any = [r for i in t.identifiers for r in occurrences(t.text, i.text)]
        gold_ranges_cat = [r for i in gold for r in occurrences(t.text, i.text)]
        preds = detect_fn(t.text)

        # Recall: each gold identifier is a hit if any prediction overlaps it.
        for i in gold:
            ranges = occurrences(t.text, i.text)
            hit = any(overlaps((p.start, p.end), r) for p in preds for r in ranges)
            res.by_type_total[i.type] = res.by_type_total.get(i.type, 0) + 1
            if hit:
                res.tp += 1
                res.by_type_hit[i.type] = res.by_type_hit.get(i.type, 0) + 1
            else:
                res.fn += 1
                res.misses.append(Miss(t.id, i.text, i.type))

        # Precision: a prediction overlapping no gold identifier of ANY category is
        # a false positive; one overlapping this category's gold is a true positive.
        for p in preds:
            pr = (p.start, p.end)
            if any(overlaps(pr, r) for r in gold_ranges_cat):
                res.fp += 0  # counted via TP side below
            elif any(overlaps(pr, r) for r in gold_ranges_any):
                continue  # overlaps other-category gold: neither TP nor FP here
            else:
                res.fp += 1
                res.false_positives.append(FalsePositive(t.id, p.text, p.source))
    return res


def score_overall(transcripts, detect_fns) -> Result:
    """Score the whole pipeline: all detectors merged, all gold (both categories).

    This is the Stage 3 "honest overall read". A merged prediction is a true
    positive if it overlaps ANY gold identifier (direct OR indirect) — the way a
    human-in-the-loop reviewer judges a highlight: did it flag something real to
    look at? Recall is tracked per gold identifier and broken out by category and
    type. Scoring conventions match `score()` so the per-category numbers stay
    comparable to Stages 1 and 2.
    """
    res = Result()
    for t in transcripts:
        gold = t.identifiers
        gold_ranges = [r for i in gold for r in occurrences(t.text, i.text)]
        preds = [p for fn in detect_fns for p in fn(t.text)]

        # Recall: each gold identifier is a hit if any merged prediction overlaps it.
        for i in gold:
            ranges = occurrences(t.text, i.text)
            hit = any(overlaps((p.start, p.end), r) for p in preds for r in ranges)
            res.by_type_total[i.type] = res.by_type_total.get(i.type, 0) + 1
            res.by_cat_total[i.category] = res.by_cat_total.get(i.category, 0) + 1
            if hit:
                res.tp += 1
                res.by_type_hit[i.type] = res.by_type_hit.get(i.type, 0) + 1
                res.by_cat_hit[i.category] = res.by_cat_hit.get(i.category, 0) + 1
            else:
                res.fn += 1
                res.misses.append(Miss(t.id, i.text, i.type, i.category))

        # Precision: a merged prediction overlapping no gold of any category is a
        # false positive.
        for p in preds:
            pr = (p.start, p.end)
            if not any(overlaps(pr, r) for r in gold_ranges):
                res.fp += 1
                res.false_positives.append(FalsePositive(t.id, p.text, p.source))
    return res
