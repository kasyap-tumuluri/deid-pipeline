"""Stage 2c runner: LOCAL-LLM indirect detection on the oblique corpus.

The make-or-break escalation. Stage 2b showed the simple rules collapse on obliquely
phrased quasi-identifiers (28.8% recall). CLAUDE.md permits escalating to a local model
only because simple underperformed — and the wedge's real claim ("a LOCAL approach can
catch the hard part offline") is only tested once a local model is measured on this same
oblique corpus. Same corpus, same scorer, same recall-first thresholds as Stage 2b, so
the LLM number and the rules number are directly comparable.

Fully offline: the model runs on localhost via Ollama; no transcript text leaves the
machine (ABSOLUTE RULE). Raw model outputs are saved per transcript for auditability.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from indirect_detectors import detect_indirect  # noqa: E402
from llm_detector import MODEL, detect_llm  # noqa: E402
from loader import load  # noqa: E402
from run_stage2b import (  # noqa: E402
    OBLIQUE_LABEL_DIR,
    OBLIQUE_TRANSCRIPT_DIR,
    assert_spans_are_substrings,
)
from scoring import score  # noqa: E402

# Fixed decision thresholds (CLAUDE.md — do not renegotiate mid-build).
THRESHOLD_YES = 0.70
THRESHOLD_MAYBE = 0.40


def verdict(recall: float) -> str:
    if recall >= THRESHOLD_YES:
        return "YES — local model clears the bar on oblique phrasing (>=70%)"
    if recall >= THRESHOLD_MAYBE:
        return "MAYBE — a hybrid path may be worth it (40-70%)"
    return "NO — even a local LLM can't do the hard part offline (<40%)"


def main() -> None:
    transcripts = load(OBLIQUE_TRANSCRIPT_DIR, OBLIQUE_LABEL_DIR)
    assert_spans_are_substrings(transcripts)

    rules = score(transcripts, detect_indirect, "indirect")
    llm = score(transcripts, detect_llm, "indirect")

    print("=" * 68)
    print(f"STAGE 2c — LOCAL-LLM INDIRECT DETECTION ON OBLIQUE CORPUS ({MODEL})")
    print("=" * 68)
    print(f"Transcripts: {len(transcripts)}   Gold indirect: {llm.tp + llm.fn}")
    print()
    print("                     RECALL            PRECISION")
    print(f"  rules (Stage 2b)   {rules.recall:6.1%} ({rules.tp}/{rules.tp + rules.fn})"
          f"       {rules.precision:6.1%}")
    print(f"  local LLM          {llm.recall:6.1%} ({llm.tp}/{llm.tp + llm.fn})"
          f"       {llm.precision:6.1%}")
    print()
    print(f"  VERDICT (LLM): {verdict(llm.recall)}")
    print()
    print("LLM recall by type:")
    for typ in sorted(llm.by_type_total):
        hit = llm.by_type_hit.get(typ, 0)
        tot = llm.by_type_total[typ]
        print(f"  {typ:<16} {hit}/{tot}  ({hit / tot:5.0%})")

    if llm.misses:
        print(f"\nMissed by the LLM ({len(llm.misses)}):")
        for m in llm.misses:
            print(f"  [{m.transcript_id}] {m.type:<16} {m.text!r}")

    if llm.false_positives:
        print(f"\nLLM false positives ({len(llm.false_positives)}):")
        for fp in llm.false_positives:
            print(f"  [{fp.transcript_id}] {fp.text!r}")

    # Save raw model outputs per transcript for auditability.
    raw_by_transcript = {
        t.id: [p.text for p in detect_llm(t.text)] for t in transcripts
    }

    os.makedirs("output", exist_ok=True)
    with open("output/stage2c_results.json", "w", encoding="utf-8") as fh:
        json.dump(
            {
                "model": MODEL,
                "corpus": "oblique (t11-t20, no rarity framing)",
                "recall": llm.recall,
                "precision": llm.precision,
                "tp": llm.tp, "fn": llm.fn, "fp": llm.fp,
                "verdict": verdict(llm.recall),
                "rules_recall": rules.recall,
                "by_type": {
                    k: {"hit": llm.by_type_hit.get(k, 0), "total": v}
                    for k, v in llm.by_type_total.items()
                },
                "misses": [vars(m) for m in llm.misses],
                "false_positives": [vars(f) for f in llm.false_positives],
                "raw_by_transcript": raw_by_transcript,
            },
            fh, indent=2,
        )
    print("\nWrote output/stage2c_results.json")


if __name__ == "__main__":
    main()
