"""Scheduling domain plugin (Govcraft harness)."""

from __future__ import annotations

import json
from typing import Any

from coordination import Task
from core.region_view import schedule_region_view
from tasks import schedule as sched


class ScheduleDomain:
    name = "schedule"
    artifact_file = "schedule.json"
    task_kind = "assign_meeting"
    region_key = "meeting"

    def default_artifact(self) -> dict[str, Any]:
        return sched.default_problem()

    def measure_quality(self, artifact: dict[str, Any]) -> dict[str, float]:
        return sched.measure_quality(artifact)

    def is_solved(self, artifact: dict[str, Any]) -> bool:
        return sched.is_solved(artifact)

    def regions_needing_work(self, artifact: dict[str, Any]) -> list[str]:
        q = self.measure_quality(artifact)
        return [
            m["id"]
            for m in artifact["meetings"]
            if m["id"] not in artifact["assignments"] or q[m["id"]] > 0.0
        ]

    def pick_target(
        self,
        artifact: dict[str, Any],
        task: dict[str, Any],
        local_pressure: float,
    ) -> str | None:
        pool = self.regions_needing_work(artifact)
        if not pool:
            return None
        hinted = task.get("payload", {}).get(self.region_key)
        if hinted and hinted in pool:
            return hinted
        q = self.measure_quality(artifact)
        return max(pool, key=lambda rid: q[rid] + local_pressure * 0.01)

    def greedy_patch(
        self,
        artifact: dict[str, Any],
        region_id: str,
        seed: int,
    ) -> dict[str, Any] | None:
        assignments = sched.greedy_patch(artifact, region_id, seed)
        if assignments is None:
            return None
        return {"assignments": assignments, "region": region_id}

    def merge_patch(self, artifact: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
        out = dict(artifact)
        out["assignments"] = patch["assignments"]
        return out

    def patch_improves(self, artifact: dict[str, Any], patch: dict[str, Any]) -> bool:
        before = self.measure_quality(artifact)
        trial = self.merge_patch(artifact, patch)
        after = self.measure_quality(trial)
        return (
            max(after.values()) < max(before.values()) - 1e-9
            or sum(after.values()) < sum(before.values()) - 1e-9
            or len(patch["assignments"]) > len(artifact["assignments"])
        )

    def make_task(self, region_id: str, pressure: float) -> Task:
        return Task(
            id=f"TASK-{region_id}",
            kind=self.task_kind,
            payload={self.region_key: region_id, "pressure": pressure},
        )

    def progress(self, artifact: dict[str, Any]) -> tuple[int, int]:
        return len(artifact.get("assignments", {})), len(artifact.get("meetings", []))

    def region_view(self, artifact: dict[str, Any], region_id: str) -> dict[str, Any]:
        return schedule_region_view(artifact, region_id)

    def region_snippet(self, artifact: dict[str, Any], region_id: str) -> str:
        view = self.region_view(artifact, region_id)
        return json.dumps(view, sort_keys=True)