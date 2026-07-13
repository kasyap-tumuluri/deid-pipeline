"""Golden-output pin for the DETERMINISTIC pipeline surface.

WHY THIS EXISTS
Product work (file handling, redaction UX, packaging) is about to churn code around the
detectors. The validated numbers — direct 97.6% / indirect 89.8%, external Layer 1
83.2%/88.8% — are properties of the pipeline's OUTPUT, and nothing currently notices if a
refactor quietly changes that output. The existing unit tests assert PROPERTIES (chunks
stay within budget, offsets increase); they would not notice `detect()` losing a span.
This snapshots the actual spans on the real fixtures so behavioural drift fails loudly.

WHAT IS PINNED (deterministic only)
  * detect()           — spaCy NER + regex, direct identifiers
  * detect_indirect()  — the rule-based indirect detector
  * chunk()            — offsets on a long, deterministic synthetic document

WHAT IS NOT PINNED, AND WHY
detect_llm() is deliberately absent. Its output depends on MODEL WEIGHTS, not just on our
code, so a golden file would pin something this repo does not control and would fail on
every model bump for reasons that are not regressions. The part of the LLM path that IS
ours — chunking, offset-shifting, exact de-dup, the short-text identity path — is already
covered in tests/test_llm_detector.py against a stubbed _call_ollama.

THIS PIN INCLUDES THE STACK. A spaCy or model-version upgrade will fail these tests. That
is the point: the failure is the notification that behaviour moved. Read the diff, decide
whether the change was intended, and only then regenerate.

Regenerate ONLY on a deliberate, reviewed behaviour change:
    python tests/golden_regression.py regen
and commit the diff to tests/golden/pipeline_golden.json as the record of what moved.
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from chunking import chunk  # noqa: E402
from detectors import detect  # noqa: E402
from indirect_detectors import detect_indirect  # noqa: E402

GOLDEN_PATH = os.path.join(HERE, "golden", "pipeline_golden.json")

TRANSCRIPT_DIRS = {
    "core": os.path.join(ROOT, "fixtures", "transcripts"),
    "oblique": os.path.join(ROOT, "fixtures", "oblique", "transcripts"),
}

# A deterministic long document for the chunker. Fixed sentence, fixed repeat count, so the
# golden offsets depend on chunk() alone and never on corpus text.
CHUNK_DOC_SENTENCE = "She described the ward, the drive in, and the winter that year.\n\n"
CHUNK_DOC_REPEATS = 1000  # ~64k chars — the real 90-minute-interview scale


def _chunk_doc() -> str:
    return CHUNK_DOC_SENTENCE * CHUNK_DOC_REPEATS


def _load_transcripts() -> dict:
    """{transcript_id: text} across both fixture corpora. Sorted for stable output."""
    out = {}
    for _label, directory in sorted(TRANSCRIPT_DIRS.items()):
        for filename in sorted(os.listdir(directory)):
            if not filename.endswith(".txt"):
                continue
            with open(os.path.join(directory, filename), encoding="utf-8") as fh:
                out[os.path.splitext(filename)[0]] = fh.read()
    return out


def _spans(detector, text: str) -> list:
    """Spans as plain JSON rows, sorted so the golden does not depend on emission order."""
    rows = [[s.start, s.end, s.text, s.type, s.source] for s in detector(text)]
    return sorted(rows, key=lambda r: (r[0], r[1], r[3]))


def build_golden() -> dict:
    texts = _load_transcripts()
    chunks = chunk(_chunk_doc())
    return {
        "_note": "Deterministic pipeline output. Regenerate ONLY on a reviewed behaviour "
                 "change: python tests/golden_regression.py regen",
        "direct": {tid: _spans(detect, text) for tid, text in texts.items()},
        "indirect_rules": {tid: _spans(detect_indirect, text) for tid, text in texts.items()},
        "chunking": {
            "doc_chars": len(_chunk_doc()),
            "offsets": [off for off, _ in chunks],
            "chunk_lengths": [len(ch) for _, ch in chunks],
        },
    }


def load_golden() -> dict:
    with open(GOLDEN_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def regen() -> None:
    golden = build_golden()
    os.makedirs(os.path.dirname(GOLDEN_PATH), exist_ok=True)
    with open(GOLDEN_PATH, "w", encoding="utf-8") as fh:
        json.dump(golden, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    n_direct = sum(len(v) for v in golden["direct"].values())
    n_indirect = sum(len(v) for v in golden["indirect_rules"].values())
    print(f"WROTE {GOLDEN_PATH}")
    print(f"  transcripts   : {len(golden['direct'])}")
    print(f"  direct spans  : {n_direct}")
    print(f"  indirect spans: {n_indirect}")
    print(f"  chunks        : {len(golden['chunking']['offsets'])} "
          f"over {golden['chunking']['doc_chars']:,} chars")
    print("\nReview the diff before committing — it is the record of what moved.")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "regen"
    if mode != "regen":
        print(f"unknown mode {mode!r}; use 'regen'", file=sys.stderr)
        sys.exit(2)
    regen()
