"""Domain-agnostic artifact + pressure sensor interfaces."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from coordination import GitStigmergyLayer, Task


class DomainPlugin(Protocol):
    """Swap artifact + Q(delta) without changing agents."""

    name: str
    artifact_file: str
    task_kind: str
    region_key: str

    def default_artifact(self) -> dict[str, Any]: ...

    def measure_quality(self, artifact: dict[str, Any]) -> dict[str, float]: ...

    def is_solved(self, artifact: dict[str, Any]) -> bool: ...

    def regions_needing_work(self, artifact: dict[str, Any]) -> list[str]: ...

    def pick_target(
        self,
        artifact: dict[str, Any],
        task: dict[str, Any],
        local_pressure: float,
    ) -> str | None: ...

    def greedy_patch(
        self,
        artifact: dict[str, Any],
        region_id: str,
        seed: int,
    ) -> dict[str, Any] | None: ...

    def merge_patch(self, artifact: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]: ...

    def patch_improves(self, artifact: dict[str, Any], patch: dict[str, Any]) -> bool: ...

    def make_task(self, region_id: str, pressure: float) -> Task: ...

    def progress(self, artifact: dict[str, Any]) -> tuple[int, int]: ...

    def region_snippet(self, artifact: dict[str, Any], region_id: str) -> str: ...


@dataclass
class ColonyContext:
    git: GitStigmergyLayer
    field: Any  # GoldenPheromoneField
    scalar: Any  # GoldenPressureField
    domain: DomainPlugin
    use_pressure_field: bool = True