"""Load synthetic transcripts and their ground-truth labels (fully local)."""
from __future__ import annotations

import glob
import json
import os
from dataclasses import dataclass

TRANSCRIPT_DIR = "fixtures/transcripts"
LABEL_DIR = "fixtures/labels"


@dataclass(frozen=True)
class Identifier:
    text: str
    type: str
    category: str  # "direct" | "indirect"


@dataclass(frozen=True)
class Transcript:
    id: str
    text: str
    identifiers: tuple  # tuple[Identifier, ...]


def load(transcript_dir: str = TRANSCRIPT_DIR, label_dir: str = LABEL_DIR) -> list:
    """Return the corpus as a list of frozen Transcript records.

    Defaults load the primary Stage 0-3 corpus. Pass alternate dirs to score a
    different fixture set (e.g. the Stage 2b oblique corpus) with the same
    detectors and scorer.
    """
    out = []
    for label_file in sorted(glob.glob(os.path.join(label_dir, "*.json"))):
        with open(label_file, encoding="utf-8") as fh:
            data = json.load(fh)
        path = os.path.join(transcript_dir, data["source_file"])
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        ids = tuple(
            Identifier(i["text"], i["type"], i["category"])
            for i in data["identifiers"]
        )
        out.append(Transcript(data["transcript_id"], text, ids))
    return out
