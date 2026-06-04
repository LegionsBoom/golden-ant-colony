"""Govcraft-style aggregate metrics (Phase 5)."""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from typing import Any


@dataclass
class ConditionSummary:
    condition: str
    domain: str
    runs: int
    solve_rate: float
    mean_ticks: float
    median_ticks: float
    mean_messages: float
    mean_patches: float
    coordination_efficiency: float
    efficiency_index: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "condition": self.condition,
            "domain": self.domain,
            "runs": self.runs,
            "solve_rate": round(self.solve_rate, 4),
            "mean_ticks": round(self.mean_ticks, 2),
            "median_ticks": round(self.median_ticks, 2),
            "mean_messages": round(self.mean_messages, 2),
            "mean_patches": round(self.mean_patches, 2),
            "coordination_efficiency": round(self.coordination_efficiency, 4),
            "efficiency_index": round(self.efficiency_index, 2),
        }


def _ticks_of(row: dict[str, Any]) -> float:
    return float(row.get("ticks", row.get("rounds", 0)))


def summarize_condition(
    condition: str,
    domain: str,
    rows: list[dict[str, Any]],
) -> ConditionSummary:
    """Aggregate per-condition run rows."""
    n = len(rows) or 1
    solved_rows = [r for r in rows if r.get("solved")]
    solve_rate = len(solved_rows) / n
    ticks = [_ticks_of(r) for r in rows]
    messages = [float(r.get("direct_messages", 0)) for r in rows]

    solved_ticks = [_ticks_of(r) for r in solved_rows] or ticks
    mean_ticks = statistics.mean(solved_ticks) if solved_ticks else 0.0
    median_ticks = statistics.median(solved_ticks) if solved_ticks else 0.0

    progress_rates = []
    for r in rows:
        total = max(int(r.get("progress_total", 1)), 1)
        done = int(r.get("progress_done", 0))
        progress_rates.append(done / total)

    mean_progress = statistics.mean(progress_rates) if progress_rates else 0.0
    mean_messages = statistics.mean(messages) if messages else 0.0
    mean_patches = statistics.mean(float(r.get("patches", 0)) for r in rows)

    # Govcraft-style: quality per unit coordination cost (messages + 1)
    coordination_cost = mean_messages + 1.0
    coordination_efficiency = (mean_progress * solve_rate) / coordination_cost

    # Index 0–100 comparable across modes (higher = better)
    tick_penalty = 1.0 / max(mean_ticks, 1.0)
    efficiency_index = 100.0 * solve_rate * mean_progress * tick_penalty / coordination_cost

    return ConditionSummary(
        condition=condition,
        domain=domain,
        runs=n,
        solve_rate=solve_rate,
        mean_ticks=mean_ticks,
        median_ticks=median_ticks,
        mean_messages=mean_messages,
        mean_patches=mean_patches,
        coordination_efficiency=coordination_efficiency,
        efficiency_index=efficiency_index,
    )


def compare_to_baseline(
    summaries: list[ConditionSummary],
    baseline: str = "conversation",
    target: str = "stigmergy_full",
) -> dict[str, Any]:
    by_name = {s.condition: s for s in summaries}
    base = by_name.get(baseline)
    tgt = by_name.get(target)
    if not base or not tgt:
        return {}
    uplift = 0.0
    if base.efficiency_index > 0:
        uplift = (tgt.efficiency_index - base.efficiency_index) / base.efficiency_index
    return {
        "baseline": baseline,
        "target": target,
        "baseline_efficiency_index": round(base.efficiency_index, 2),
        "target_efficiency_index": round(tgt.efficiency_index, 2),
        "relative_uplift": round(uplift, 4),
        "solve_rate_delta": round(tgt.solve_rate - base.solve_rate, 4),
        "message_reduction": round(base.mean_messages - tgt.mean_messages, 2),
    }