"""Micro-story domain plugin — generative paragraph harness."""

from __future__ import annotations

import json
import random
from typing import Any

from coordination import Task
from core.region_view import story_region_view


class StoryDomain:
    name = "story"
    artifact_file = "story.json"
    task_kind = "write_beat"
    region_key = "beat"

    def default_artifact(self) -> dict[str, Any]:
        return {
            "title": "The Golden Trail",
            "min_words": 18,
            "beats": [
                {"id": "B1", "role": "opening", "prompt": "An ant colony senses a new path in the dark."},
                {"id": "B2", "role": "rising", "prompt": "Pressure gradients form; no ant speaks directly."},
                {"id": "B3", "role": "midpoint", "prompt": "Builders deposit traces; guardians audit the trail."},
                {"id": "B4", "role": "climax", "prompt": "Golden decay prevents the hive from freezing."},
                {"id": "B5", "role": "resolution", "prompt": "The colony converges without a central mind."},
            ],
            "paragraphs": {},
        }

    def _word_count(self, text: str) -> int:
        return len(text.split())

    def measure_quality(self, artifact: dict[str, Any]) -> dict[str, float]:
        min_words = artifact.get("min_words", 18)
        paragraphs = artifact.get("paragraphs", {})
        out: dict[str, float] = {}
        for beat in artifact["beats"]:
            bid = beat["id"]
            text = paragraphs.get(bid, "")
            if not text or "[TODO]" in text:
                out[bid] = 1.0
                continue
            words = self._word_count(text)
            if words < min_words:
                out[bid] = 0.6 + (min_words - words) / min_words
            elif "TODO" in text.upper():
                out[bid] = 0.4
            else:
                out[bid] = 0.05  # light pressure to allow polish
        return out

    def is_solved(self, artifact: dict[str, Any]) -> bool:
        q = self.measure_quality(artifact)
        return all(v < 0.15 for v in q.values()) and len(artifact.get("paragraphs", {})) >= len(
            artifact["beats"]
        )

    def regions_needing_work(self, artifact: dict[str, Any]) -> list[str]:
        q = self.measure_quality(artifact)
        return [bid for bid, pressure in q.items() if pressure > 0.15]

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
        rng = random.Random(seed)
        beat = next(b for b in artifact["beats"] if b["id"] == region_id)
        paragraphs = dict(artifact.get("paragraphs", {}))
        current = paragraphs.get(region_id, "")
        min_words = artifact.get("min_words", 18)

        templates = [
            f"In the {beat['role']}, {beat['prompt']} Trails evaporate at rate phi^-1, "
            f"yet the strongest signals persist where quality was proven.",
            f"{beat['prompt']} Each agent reads only local pressure, never the whole hive. "
            f"The {beat['role']} deepens as paragraphs become shared ground.",
            f"The colony writes by stigmergy: {beat['prompt']} No messenger arrives; "
            f"the environment itself remembers what worked.",
        ]
        proposal = rng.choice(templates)
        if self._word_count(proposal) < min_words:
            proposal += " Wind and time test every trace; only useful deposits remain."

        trial = dict(paragraphs)
        trial[region_id] = proposal
        trial_artifact = {**artifact, "paragraphs": trial}
        if self.measure_quality(trial_artifact)[region_id] >= self.measure_quality(artifact).get(
            region_id, 1.0
        ) - 1e-9:
            if current and self._word_count(current) >= min_words:
                return None
        return {"paragraphs": trial, "region": region_id}

    def merge_patch(self, artifact: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
        out = dict(artifact)
        paragraphs = dict(artifact.get("paragraphs", {}))
        paragraphs.update(patch["paragraphs"])
        out["paragraphs"] = paragraphs
        return out

    def patch_improves(self, artifact: dict[str, Any], patch: dict[str, Any]) -> bool:
        before = self.measure_quality(artifact)
        trial = self.merge_patch(artifact, patch)
        after = self.measure_quality(trial)
        return sum(after.values()) < sum(before.values()) - 1e-9 or max(after.values()) < max(
            before.values()
        ) - 1e-9

    def make_task(self, region_id: str, pressure: float) -> Task:
        return Task(
            id=f"TASK-{region_id}",
            kind=self.task_kind,
            payload={self.region_key: region_id, "pressure": pressure},
        )

    def progress(self, artifact: dict[str, Any]) -> tuple[int, int]:
        done = sum(
            1
            for b in artifact["beats"]
            if self._word_count(artifact.get("paragraphs", {}).get(b["id"], ""))
            >= artifact.get("min_words", 18)
        )
        return done, len(artifact["beats"])

    def region_view(self, artifact: dict[str, Any], region_id: str) -> dict[str, Any]:
        return story_region_view(artifact, region_id)

    def region_snippet(self, artifact: dict[str, Any], region_id: str) -> str:
        return json.dumps(self.region_view(artifact, region_id), sort_keys=True)