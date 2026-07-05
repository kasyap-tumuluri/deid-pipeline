# BACKLOG — Out-of-scope ideas parked for later

Anything requested mid-build that is out of scope for the feasibility test gets logged here instead of derailing the test.

## Fine-tuning / training the local model (product work, not feasibility)
Parked 2026-07-04. Considered mid-Stage-2c: should we fine-tune or lightly train the
local LLM? **No — out of scope for the feasibility test, and premature.**
- The test is already a YES with an **off-the-shelf** model (llama3.1:8b, zero fine-tune):
  89.8% indirect recall on the oblique corpus. Fine-tuning can only raise an
  already-passing number; it cannot change the YES/NO the test exists to decide.
- Fine-tuning on our synthetic, single-author corpus (train == test authorship) would
  **overfit and inflate** the number, damaging the honesty of the read. A trustworthy
  fine-tune needs a real, independently-labelled corpus with a clean train/test split —
  i.e. real IRB data, explicitly out of scope.
- **Where it belongs (the real app):** lift precision (fewer over-flags), catch
  domain-specific misses (e.g. `work as a welder`), or shrink to a smaller/faster local
  model at equal accuracy — via full fine-tune or a LoRA adapter, trained on real data.
- **Do these first, before any weights work:** (1) a precision pass on a fully-labelled
  corpus; (2) external-validity check on independent / real transcripts; (3) cheap
  precision levers (prompt constraints, rules pre-filter, confidence threshold).
