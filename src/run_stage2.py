"""Stage 2 runner: local indirect / quasi-identifier detection + recall/precision.

This is the make-or-break measurement. Recall is judged first: a missed indirect
identifier is a privacy failure (false confidence), so the verdict keys off recall
against the fixed thresholds below.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from indirect_detectors import detect_indirect  # noqa: E402
from loader import load  # noqa: E402
from scoring import score  # noqa: E402

# Fixed decision thresholds (CLAUDE.md — do not renegotiate mid-build).
THRESHOLD_YES = 0.70
THRESHOLD_MAYBE = 0.40


def verdict(recall: float) -> str:
    if recall >= THRESHOLD_YES:
        return "YES — wedge holds (>=70% recall)"
    if recall >= THRESHOLD_MAYBE:
        return "MAYBE — continue only if a clear improvement path exists (40-70%)"
    return "NO — local can't do the hard part, wedge collapses (<40%)"


def main() -> None:
    transcripts = load()
    res = score(transcripts, detect_indirect, "indirect")

    print("=" * 68)
    print("STAGE 2 — INDIRECT / QUASI-IDENTIFIER DETECTION (local rules + NORP)")
    print("=" * 68)
    print(f"Transcripts: {len(transcripts)}")
    print(f"Gold indirect identifiers: {res.tp + res.fn}")
    print()
    print(f"  RECALL   : {res.recall:6.1%}  ({res.tp}/{res.tp + res.fn})")
    print(f"  PRECISION: {res.precision:6.1%}  ({res.tp}/{res.tp + res.fp})")
    print(f"  VERDICT  : {verdict(res.recall)}")
    print()
    print("Recall by type:")
    for typ in sorted(res.by_type_total):
        hit = res.by_type_hit.get(typ, 0)
        tot = res.by_type_total[typ]
        print(f"  {typ:<16} {hit}/{tot}  ({hit / tot:5.0%})")

    if res.misses:
        print(f"\nMissed indirect identifiers ({len(res.misses)}):")
        for m in res.misses:
            print(f"  [{m.transcript_id}] {m.type:<16} {m.text!r}")

    if res.false_positives:
        print(f"\nFalse positives ({len(res.false_positives)}):")
        for fp in res.false_positives:
            print(f"  [{fp.transcript_id}] {fp.source:<18} {fp.text!r}")

    os.makedirs("output", exist_ok=True)
    with open("output/stage2_results.json", "w", encoding="utf-8") as fh:
        json.dump(
            {
                "recall": res.recall,
                "precision": res.precision,
                "tp": res.tp, "fn": res.fn, "fp": res.fp,
                "verdict": verdict(res.recall),
                "by_type": {
                    k: {"hit": res.by_type_hit.get(k, 0), "total": v}
                    for k, v in res.by_type_total.items()
                },
                "misses": [vars(m) for m in res.misses],
                "false_positives": [vars(f) for f in res.false_positives],
            },
            fh, indent=2,
        )
    print("\nWrote output/stage2_results.json")


if __name__ == "__main__":
    main()
