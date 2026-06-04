"""Base stigmergic agent — local pressure sense, no direct messaging."""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from typing import Any

from coordination import GitStigmergyLayer
from core.domain import ColonyContext
from pressure_field import GoldenPheromoneField


class StigmergicAgent(ABC):
    role: str = "agent"

    def __init__(self, agent_id: str, seed: int = 0) -> None:
        self.id = agent_id
        self.rng = random.Random(seed)

    @abstractmethod
    def tick(self, ctx: ColonyContext) -> str:
        """One cycle; returns action label for logging."""

    def sense_and_claim(
        self,
        git: GitStigmergyLayer,
        field: GoldenPheromoneField,
        candidates: list[dict[str, Any]],
        *,
        use_pressure_field: bool = True,
    ) -> dict[str, Any] | None:
        if not candidates or not git.queue:
            return None
        if use_pressure_field:
            position = field.task_vector(candidates[0])
            hot = field.highest_pressure_task(candidates, position)
            if hot is None:
                hot = git.queue[0]
        else:
            hot = max(
                git.queue,
                key=lambda t: float(t.get("payload", {}).get("pressure", 0.0)),
            )
        if git.try_claim(self.id, hot["id"]):
            return hot
        return None

    def position_for(self, field: GoldenPheromoneField, task: dict[str, Any]) -> list[float]:
        return field.task_vector(task)