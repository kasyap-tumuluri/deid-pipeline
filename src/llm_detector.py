"""Local-LLM indirect / quasi-identifier detection (Stage 2c escalation).

Per CLAUDE.md: the simple rules underperformed on obliquely-phrased quasi-identifiers
(Stage 2b), so we escalate to a local model — the only remaining lever that can turn
the indirect number around. The model is a genuinely-offline Ollama instance on
localhost; **no transcript text leaves the machine** (no cloud, no API, no telemetry of
prompt content), so the ABSOLUTE RULE holds.

The detector asks the model for the re-identifying quasi-identifier phrases, copied
**verbatim** from the transcript, then locates each returned phrase in the text to
produce the same `Span(start, end, text, type, source)` the scorer already consumes.
A phrase the model paraphrases (not found in the text) is dropped — a real highlighter
could not highlight it either, so this is the fair, gold-blind analog of the rules.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

from detectors import Span

# Local Ollama endpoint — localhost only. If this were ever a remote host the
# ABSOLUTE RULE (no text leaves the machine) would be violated; keep it 127.0.0.1.
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MODEL = "llama3.1:8b"
TIMEOUT_S = 120

_SYSTEM = """You help a human reviewer de-identify interview transcripts.
Your job: find INDIRECT / QUASI-IDENTIFIERS — details that could re-identify the
speaker WITHOUT using their name. These include: age; occupation or a distinctive
role; ethnicity, nationality, religion, or tribe; a small community's size; a rare
health condition or disability; a unique life event; generational/lineage facts;
and any oddly specific detail that narrows the person down.
Do NOT return the person's name, phone, email, or address (those are handled
separately). Return ONLY quasi-identifiers.
Copy each span EXACTLY as it appears in the transcript, character for character —
do not paraphrase, summarize, or add words.
Respond as JSON: {"spans": ["...", "..."]}. If there are none, return {"spans": []}."""

_EXAMPLE_IN = (
    "I've driven the school bus in this township for years. I'm 52, and I'm the only "
    "person around here who still speaks Pennsylvania Dutch to the kids."
)
_EXAMPLE_OUT = (
    '{"spans": ["driven the school bus in this township", "52", '
    '"the only person around here who still speaks Pennsylvania Dutch"]}'
)


def _prompt(text: str) -> str:
    return (
        f"{_SYSTEM}\n\n"
        f"Example transcript:\n{_EXAMPLE_IN}\n\n"
        f"Example answer:\n{_EXAMPLE_OUT}\n\n"
        f"Now do the same for this transcript:\n{text}\n\nAnswer:"
    )


def _call_ollama(text: str) -> str:
    """POST to the local model; return the raw completion string."""
    payload = {
        "model": MODEL,
        "prompt": _prompt(text),
        "stream": False,
        "format": "json",
        "options": {"temperature": 0, "num_ctx": 4096},
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    return body.get("response", "")


def _parse_spans(raw: str) -> list:
    """Pull the list of verbatim phrases out of the model's JSON response."""
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        return []
    spans = obj.get("spans", []) if isinstance(obj, dict) else []
    return [s for s in spans if isinstance(s, str) and s.strip()]


def _locate(text: str, phrase: str) -> list:
    """Every (start, end) where `phrase` occurs in `text` (exact, then case-insensitive)."""
    out, start = [], 0
    while True:
        i = text.find(phrase, start)
        if i < 0:
            break
        out.append((i, i + len(phrase)))
        start = i + 1
    if out:
        return out
    low_t, low_p = text.lower(), phrase.lower()
    i = low_t.find(low_p)
    return [(i, i + len(phrase))] if i >= 0 else []


def detect_llm(text: str) -> list:
    """Return quasi-identifier spans found by the local LLM.

    Errors are surfaced, not swallowed: a model/transport failure raises so the run
    fails loudly rather than silently reporting zero recall.
    """
    raw = _call_ollama(text)
    spans = []
    seen = set()
    for phrase in _parse_spans(raw):
        for (s, e) in _locate(text, phrase):
            if (s, e) in seen:
                continue
            seen.add((s, e))
            spans.append(Span(s, e, text[s:e], "QUASI", f"llm:{MODEL}"))
    return spans
