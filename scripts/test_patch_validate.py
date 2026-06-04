#!/usr/bin/env python3
"""Unit checks for Phase 2 patch schemas."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.patch_validate import validate_patch, validate_patch_for_artifact
from tasks.registry import get_domain


def main() -> int:
    schedule = get_domain("schedule").default_artifact()
    story = get_domain("story").default_artifact()

    good_sched = {
        "assignments": {"M1": {"room": "A", "start_slot": "T0"}},
        "region": "M1",
        "mode": "llm",
    }
    bad_sched = {"region": "M1", "mode": "llm"}

    ok, _ = validate_patch("schedule", good_sched)
    assert ok, "good schedule should pass"
    ok, err = validate_patch("schedule", bad_sched)
    assert not ok and err, "bad schedule should fail"

    good_story = {
        "paragraphs": {"B1": "A long enough paragraph about ants and trails and pressure."},
        "region": "B1",
        "mode": "llm",
    }
    ok, _ = validate_patch_for_artifact("story", story, good_story)
    assert ok, "good story should pass artifact validation"

    code = get_domain("code").default_artifact()
    code_patch = get_domain("code").greedy_patch(code, "F1", 0)
    assert code_patch is not None
    ok, _ = validate_patch_for_artifact("code", code, code_patch)
    assert ok, "good code patch should pass artifact validation"

    print("patch_validate: all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())