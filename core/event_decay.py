"""Temporal decay over event-sourced pressure hints (Phase 4C-lite)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import PHI_INV


class EventDecayEngine:
    """
    Maintains decaying weights from COORDINATION.md-compatible events.

    Complements the vector pheromone field — event log drives slow evaporation.
    """

    def __init__(self, workspace: Path, enabled: bool = True) -> None:
        self.path = workspace / "crdt" / "decay_state.json"
        self.enabled = enabled
        self.weights: dict[str, float] = {}
        self._load()

    def _load(self) -> None:
        if not self.path.exists():
            return
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.weights = {k: float(v) for k, v in data.get("weights", {}).items()}

    def save(self) -> None:
        if not self.enabled:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(
                {
                    "weights": self.weights,
                    "ts": datetime.now(timezone.utc).isoformat(),
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    def apply_global_decay(self) -> None:
        if not self.enabled:
            return
        for key in list(self.weights):
            self.weights[key] *= PHI_INV

    def on_event(self, event_type: str, payload: dict[str, Any]) -> None:
        if not self.enabled:
            return
        key = payload.get("task_id") or payload.get("region") or event_type
        boost = {
            "TASK_CREATED": 0.35,
            "TASK_CLAIMED": 0.45,
            "TASK_SUBMITTED": 0.55,
            "TASK_DONE": 0.25,
            "REVIEW_APPROVED": 0.15,
            "REVIEW_REJECTED": 0.5,
            "PATCH_REJECTED": 0.6,
        }.get(event_type, 0.1)
        prev = self.weights.get(key, 0.0)
        self.weights[key] = PHI_INV * prev + boost * (1.0 - PHI_INV)

    def top_hot(self, n: int = 5) -> list[tuple[str, float]]:
        items = sorted(self.weights.items(), key=lambda x: -x[1])
        return items[:n]