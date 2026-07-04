"""Stage 1 runner: local direct-identifier detection + recall/precision report."""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from detectors import detect  # noqa: E402
from loader import load  # noqa: E402
from scoring import score  # noqa: E402

THRESHOLD_DIRECT_RECALL = 0.95


def main() -> None:
    transcripts = load()
    res = score(transcripts, detect, "direct")

    print("=" * 60)
    print("STAGE 1 — DIRECT IDENTIFIER DETECTION (spaCy en_core_web_lg + regex)")
    print("=" * 60)
    print(f"Transcripts: {len(transcripts)}")
    print(f"Gold direct identifiers: {res.tp + res.fn}")
    print()
    print(f"  RECALL   : {res.recall:6.1%}  ({res.tp}/{res.tp + res.fn})")
    print(f"  PRECISION: {res.precision:6.1%}  ({res.tp}/{res.tp + res.fp})")
    print(f"  Threshold: direct recall must be >= {THRESHOLD_DIRECT_RECALL:.0%}"
          f"  ->  {'PASS' if res.recall >= THRESHOLD_DIRECT_RECALL else 'FAIL'}")
    print()
    print("Recall by type:")
    for typ in sorted(res.by_type_total):
        hit = res.by_type_hit.get(typ, 0)
        tot = res.by_type_total[typ]
        print(f"  {typ:<10} {hit}/{tot}  ({hit / tot:5.0%})")

    if res.misses:
        print(f"\nMissed direct identifiers ({len(res.misses)}):")
        for m in res.misses:
            print(f"  [{m.transcript_id}] {m.type:<10} {m.text!r}")

    if res.false_positives:
        print(f"\nFalse positives ({len(res.false_positives)}):")
        for fp in res.false_positives:
            print(f"  [{fp.transcript_id}] {fp.source:<12} {fp.text!r}")

    os.makedirs("output", exist_ok=True)
    with open("output/stage1_results.json", "w", encoding="utf-8") as fh:
        json.dump(
            {
                "recall": res.recall,
                "precision": res.precision,
                "tp": res.tp, "fn": res.fn, "fp": res.fp,
                "by_type": {
                    k: {"hit": res.by_type_hit.get(k, 0), "total": v}
                    for k, v in res.by_type_total.items()
                },
                "misses": [vars(m) for m in res.misses],
                "false_positives": [vars(f) for f in res.false_positives],
            },
            fh, indent=2,
        )
    print("\nWrote output/stage1_results.json")


if __name__ == "__main__":
    main()
