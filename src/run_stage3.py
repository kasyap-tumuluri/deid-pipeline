"""Stage 3 runner: honest overall read — direct + indirect combined.

Combines the Stage 1 (direct) and Stage 2 (indirect) detectors into a single
pipeline run and reports one overall recall/precision, broken out by category
(DIRECT vs INDIRECT) and by type, plus the verdict against the fixed thresholds.

The per-category numbers come from the unchanged `score()` used in Stages 1-2, so
they reproduce those stages to the digit. The overall number comes from
`score_overall()`: a merged prediction counts as correct if it overlaps ANY gold
identifier — the human-in-the-loop reviewer's test of "did it flag something real?"
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from detectors import detect  # noqa: E402
from indirect_detectors import detect_indirect  # noqa: E402
from loader import load  # noqa: E402
from scoring import score, score_overall  # noqa: E402

# Fixed decision thresholds (CLAUDE.md — do not renegotiate mid-build).
THRESHOLD_DIRECT_RECALL = 0.95
THRESHOLD_YES = 0.70
THRESHOLD_MAYBE = 0.40


def indirect_verdict(recall: float) -> str:
    if recall >= THRESHOLD_YES:
        return "YES — wedge holds (>=70% recall)"
    if recall >= THRESHOLD_MAYBE:
        return "MAYBE — continue only if a clear improvement path exists (40-70%)"
    return "NO — local can't do the hard part, wedge collapses (<40%)"


def direct_verdict(recall: float) -> str:
    return "PASS" if recall >= THRESHOLD_DIRECT_RECALL else "FAIL"


def _print_by_type(res) -> None:
    for typ in sorted(res.by_type_total):
        hit = res.by_type_hit.get(typ, 0)
        tot = res.by_type_total[typ]
        print(f"  {typ:<16} {hit}/{tot}  ({hit / tot:5.0%})")


def main() -> None:
    transcripts = load()
    direct = score(transcripts, detect, "direct")
    indirect = score(transcripts, detect_indirect, "indirect")
    overall = score_overall(transcripts, [detect, detect_indirect])

    print("=" * 68)
    print("STAGE 3 — HONEST OVERALL READ (direct + indirect combined, fully local)")
    print("=" * 68)
    print(f"Transcripts: {len(transcripts)}")
    print(f"Gold identifiers: {overall.tp + overall.fn}  "
          f"({direct.tp + direct.fn} direct + {indirect.tp + indirect.fn} indirect)")
    print()

    print("OVERALL (merged pipeline; a highlight is correct if it hits any real identifier)")
    print(f"  RECALL   : {overall.recall:6.1%}  ({overall.tp}/{overall.tp + overall.fn})")
    print(f"  PRECISION: {overall.precision:6.1%}  ({overall.tp}/{overall.tp + overall.fp})")
    print()

    print("BY CATEGORY (scored exactly as in Stages 1 & 2)")
    print(f"  DIRECT   recall {direct.recall:6.1%}  ({direct.tp}/{direct.tp + direct.fn})"
          f"   precision {direct.precision:5.1%}"
          f"   threshold >= {THRESHOLD_DIRECT_RECALL:.0%}  ->  {direct_verdict(direct.recall)}")
    print(f"  INDIRECT recall {indirect.recall:6.1%}  ({indirect.tp}/{indirect.tp + indirect.fn})"
          f"   precision {indirect.precision:5.1%}")
    print(f"           VERDICT: {indirect_verdict(indirect.recall)}")
    print()

    print("Direct recall by type:")
    _print_by_type(direct)
    print("Indirect recall by type:")
    _print_by_type(indirect)

    if overall.misses:
        print(f"\nMissed identifiers overall ({len(overall.misses)}):")
        for m in overall.misses:
            print(f"  [{m.transcript_id}] {m.category:<8} {m.type:<16} {m.text!r}")

    if overall.false_positives:
        print(f"\nFalse positives overall ({len(overall.false_positives)}):")
        for fp in overall.false_positives:
            print(f"  [{fp.transcript_id}] {fp.source:<18} {fp.text!r}")

    os.makedirs("output", exist_ok=True)
    with open("output/stage3_results.json", "w", encoding="utf-8") as fh:
        json.dump(
            {
                "overall": {
                    "recall": overall.recall, "precision": overall.precision,
                    "tp": overall.tp, "fn": overall.fn, "fp": overall.fp,
                },
                "direct": {
                    "recall": direct.recall, "precision": direct.precision,
                    "tp": direct.tp, "fn": direct.fn, "fp": direct.fp,
                    "verdict": direct_verdict(direct.recall),
                    "by_type": {
                        k: {"hit": direct.by_type_hit.get(k, 0), "total": v}
                        for k, v in direct.by_type_total.items()
                    },
                },
                "indirect": {
                    "recall": indirect.recall, "precision": indirect.precision,
                    "tp": indirect.tp, "fn": indirect.fn, "fp": indirect.fp,
                    "verdict": indirect_verdict(indirect.recall),
                    "by_type": {
                        k: {"hit": indirect.by_type_hit.get(k, 0), "total": v}
                        for k, v in indirect.by_type_total.items()
                    },
                },
                "misses": [vars(m) for m in overall.misses],
                "false_positives": [vars(f) for f in overall.false_positives],
            },
            fh, indent=2,
        )
    print("\nWrote output/stage3_results.json")


if __name__ == "__main__":
    main()
