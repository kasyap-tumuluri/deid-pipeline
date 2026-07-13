"""Behavioural regression: the pipeline's output on the real fixtures must not drift.

These tests fail whenever detect(), detect_indirect(), or chunk() changes what it emits on
the committed fixtures. A failure is NOT automatically a bug — it is a notification that
behaviour moved. Read the reported diff, decide whether the change was intended, and if it
was, regenerate the golden and commit the diff as the record:

    python tests/golden_regression.py regen

See tests/golden_regression.py for what is pinned and why the LLM path is excluded.
"""
from __future__ import annotations

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

from golden_regression import GOLDEN_PATH, build_golden, load_golden  # noqa: E402

pytestmark = pytest.mark.skipif(
    not os.path.exists(GOLDEN_PATH),
    reason="no golden file; run: python tests/golden_regression.py regen",
)

REGEN_HINT = "\n\nIf this change was intended: python tests/golden_regression.py regen"


def _diff(expected: list, actual: list) -> str:
    """Human-readable span diff — 'not equal' is useless when you are mid-refactor."""
    exp = {tuple(row) for row in expected}
    act = {tuple(row) for row in actual}
    lines = [f"    LOST  (in golden, gone now): {row}" for row in sorted(exp - act)]
    lines += [f"    NEW   (not in golden):      {row}" for row in sorted(act - exp)]
    return "\n".join(lines)


def _drift_report(golden: dict, fresh: dict, key: str) -> list:
    problems = []
    for tid, expected in sorted(golden[key].items()):
        actual = fresh[key].get(tid)
        if actual is None:
            problems.append(f"  {tid}: transcript disappeared from the fixtures")
        elif actual != expected:
            problems.append(
                f"  {tid}: {len(expected)} golden spans -> {len(actual)} now\n"
                + _diff(expected, actual)
            )
    return problems


@pytest.fixture(scope="module")
def golden():
    return load_golden()


@pytest.fixture(scope="module")
def fresh():
    return build_golden()


def test_direct_detector_output_has_not_drifted(golden, fresh):
    problems = _drift_report(golden, fresh, "direct")
    assert not problems, (
        "direct detector output drifted on the fixtures:\n" + "\n".join(problems) + REGEN_HINT
    )


def test_indirect_rule_detector_output_has_not_drifted(golden, fresh):
    problems = _drift_report(golden, fresh, "indirect_rules")
    assert not problems, (
        "indirect rule output drifted on the fixtures:\n" + "\n".join(problems) + REGEN_HINT
    )


def test_chunk_boundaries_have_not_drifted(golden, fresh):
    assert fresh["chunking"] == golden["chunking"], (
        "chunk() boundaries moved on the pinned 64k document.\n"
        f"  golden offsets: {golden['chunking']['offsets']}\n"
        f"  actual offsets: {fresh['chunking']['offsets']}\n"
        "Long-document ingest is the v2 fix; boundary drift changes what the LLM sees."
        + REGEN_HINT
    )


def test_every_fixture_is_covered_by_the_golden(golden, fresh):
    """A newly added fixture must not silently escape the pin."""
    missing = sorted(set(fresh["direct"]) - set(golden["direct"]))
    assert not missing, f"fixtures not covered by the golden: {missing}" + REGEN_HINT
