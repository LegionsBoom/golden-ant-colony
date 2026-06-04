#!/usr/bin/env python3
"""Phase 5 smoke tests."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.run_session import RunConfig, run_colony_session
from experiments.baselines import run_conversation_schedule
from experiments.metrics import summarize_condition, compare_to_baseline


def test_colony_session() -> None:
    cfg = RunConfig(domain="schedule", max_ticks=25, reset=True, quiet=True)
    r = run_colony_session("stigmergy_full", cfg)
    assert r.solved, r
    assert r.direct_messages == 0
    print("colony session: ok")


def test_conversation_baseline() -> None:
    r = run_conversation_schedule(max_rounds=40, seed=99)
    assert r.direct_messages > 0
    print(f"conversation: solved={r.solved} msgs={r.direct_messages}")


def test_summarize() -> None:
    rows = [
        {"solved": True, "ticks": 3, "direct_messages": 0, "progress_done": 5, "progress_total": 5, "patches": 2},
        {"solved": True, "ticks": 4, "direct_messages": 0, "progress_done": 5, "progress_total": 5, "patches": 2},
    ]
    s = summarize_condition("stigmergy_full", "schedule", rows)
    assert s.solve_rate == 1.0
    assert s.efficiency_index > 0
    conv = summarize_condition(
        "conversation",
        "schedule",
        [{"solved": False, "ticks": 40, "direct_messages": 160, "progress_done": 3, "progress_total": 5, "patches": 10}],
    )
    cmp = compare_to_baseline([s, conv])
    assert "relative_uplift" in cmp
    print("metrics: ok")


def main() -> int:
    test_colony_session()
    test_conversation_baseline()
    test_summarize()
    print("phase5: all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())