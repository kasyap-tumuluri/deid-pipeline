"""Stage 2b runner: indirect detection on the OBLIQUE corpus (external-validity test).

The Stage 2 corpus (t01-t10) phrases quasi-identifiers with explicit rarity markers
("the only", "one of only", "the first") — exactly what the rules key on. Real
interview transcripts rarely announce uniqueness that way. This runner scores the
SAME detectors + scorer against fixtures/oblique/ (t11-t15), where the re-identifying
combinations are stated as plain narrative. The gap between Stage 2 and Stage 2b is
the honest ceiling: how much indirect recall survives when the phrasing isn't gift-
wrapped. Recall is judged first, against the same fixed thresholds.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from indirect_detectors import detect_indirect  # noqa: E402
from loader import load  # noqa: E402
from scoring import score  # noqa: E402

OBLIQUE_TRANSCRIPT_DIR = "fixtures/oblique/transcripts"
OBLIQUE_LABEL_DIR = "fixtures/oblique/labels"

# Fixed decision thresholds (CLAUDE.md — do not renegotiate mid-build).
THRESHOLD_YES = 0.70
THRESHOLD_MAYBE = 0.40


def verdict(recall: float) -> str:
    if recall >= THRESHOLD_YES:
        return "YES — wedge holds (>=70% recall)"
    if recall >= THRESHOLD_MAYBE:
        return "MAYBE — continue only if a clear improvement path exists (40-70%)"
    return "NO — local can't do the hard part, wedge collapses (<40%)"


def assert_spans_are_substrings(transcripts) -> None:
    """Integrity guard: every gold span must be an exact substring of its transcript.

    The scorer silently ignores a gold `text` that isn't found in the transcript
    (occurrences() returns []), which would understate recall by making a label
    unmatchable. Fail loudly instead so a typo in a fixture can never masquerade
    as a detector miss.
    """
    problems = []
    for t in transcripts:
        for i in t.identifiers:
            if i.text not in t.text:
                problems.append(f"  [{t.id}] {i.type:<16} {i.text!r} not found in transcript")
    if problems:
        raise SystemExit(
            "Stage 2b integrity check FAILED — gold spans not present verbatim:\n"
            + "\n".join(problems)
        )


def main() -> None:
    transcripts = load(OBLIQUE_TRANSCRIPT_DIR, OBLIQUE_LABEL_DIR)
    assert_spans_are_substrings(transcripts)
    res = score(transcripts, detect_indirect, "indirect")

    print("=" * 68)
    print("STAGE 2b — INDIRECT DETECTION ON OBLIQUE CORPUS (no rarity framing)")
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
    with open("output/stage2b_results.json", "w", encoding="utf-8") as fh:
        json.dump(
            {
                "corpus": "oblique (t11-t15, no rarity framing)",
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
    print("\nWrote output/stage2b_results.json")


if __name__ == "__main__":
    main()
