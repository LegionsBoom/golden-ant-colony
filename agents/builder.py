"""BUILDER-* — fractal sense, region views, deposit-on-accept only."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from agents.base import StigmergicAgent
from config import WORKSPACE
from core.domain import ColonyContext
from core.patch_validate import validate_patch_for_artifact

try:
    from llm.ollama import OllamaClient
    from tasks.schedule import apply_assignment
except ImportError:
    OllamaClient = None  # type: ignore
    apply_assignment = None  # type: ignore


class BuilderAgent(StigmergicAgent):
    role = "builder"

    def __init__(
        self,
        agent_id: str,
        seed: int = 0,
        use_llm: bool = False,
        ollama: OllamaClient | None = None,
    ) -> None:
        super().__init__(agent_id, seed=seed)
        self.use_llm = use_llm
        self.ollama = ollama
        self._metrics_path = WORKSPACE / "metrics.jsonl"

    def _log_metrics(self, payload: dict[str, Any]) -> None:
        self._metrics_path.parent.mkdir(parents=True, exist_ok=True)
        entry = {"ts": datetime.now(timezone.utc).isoformat(), "agent": self.id, **payload}
        with self._metrics_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def _llm_schedule_patch(
        self,
        ctx: ColonyContext,
        artifact: dict[str, Any],
        region_id: str,
        local_p: float,
    ) -> dict[str, Any] | None:
        if not self.ollama:
            return None
        result = self.ollama.propose_assignment(artifact, region_id, local_p)
        self._log_llm_result(ctx, region_id, result)
        if not result.assignment or not apply_assignment:
            return None
        assignments = apply_assignment(artifact, region_id, result.assignment)
        if not assignments:
            return None
        patch = {"assignments": assignments, "region": region_id, "mode": "llm"}
        ok, _ = validate_patch_for_artifact(ctx.domain.name, artifact, patch)
        return patch if ok else None

    def _llm_code_patch(
        self,
        ctx: ColonyContext,
        artifact: dict[str, Any],
        region_id: str,
        local_p: float,
    ) -> dict[str, Any] | None:
        if not self.ollama:
            return None
        result = self.ollama.propose_code_module(artifact, region_id, local_p)
        self._log_llm_result(ctx, region_id, result)
        if not result.source_code:
            return None
        contents = dict(artifact.get("contents", {}))
        contents[region_id] = result.source_code
        patch = {"contents": contents, "region": region_id, "mode": "llm"}
        ok, _ = validate_patch_for_artifact(ctx.domain.name, artifact, patch)
        if not ok or not ctx.domain.patch_improves(artifact, patch):
            return None
        return patch

    def _llm_story_patch(
        self,
        ctx: ColonyContext,
        artifact: dict[str, Any],
        region_id: str,
        local_p: float,
    ) -> dict[str, Any] | None:
        if not self.ollama:
            return None
        result = self.ollama.propose_paragraph(artifact, region_id, local_p)
        self._log_llm_result(ctx, region_id, result)
        if not result.paragraph:
            return None
        paragraphs = dict(artifact.get("paragraphs", {}))
        paragraphs[region_id] = result.paragraph
        patch = {"paragraphs": paragraphs, "region": region_id, "mode": "llm"}
        ok, _ = validate_patch_for_artifact(ctx.domain.name, artifact, patch)
        if not ok or not ctx.domain.patch_improves(artifact, patch):
            return None
        return patch

    def _log_llm_result(self, ctx: ColonyContext, region_id: str, result: Any) -> None:
        budget = self.ollama.budget.snapshot() if self.ollama else {}
        self._log_metrics(
            {
                "event": "llm_attempt",
                "domain": ctx.domain.name,
                "region": region_id,
                "prompt_tokens": result.prompt_tokens,
                "completion_tokens": result.completion_tokens,
                "attempts": result.attempts,
                "error": result.error,
                "success": result.payload is not None,
                "budget": budget,
            }
        )

    def generate_patch(
        self,
        ctx: ColonyContext,
        task: dict[str, Any],
        local_p: float,
        region_id: str | None = None,
    ) -> dict[str, Any] | None:
        domain = ctx.domain
        artifact = ctx.git.load_artifact()
        target = region_id or domain.pick_target(artifact, task, local_p)
        if not target:
            return None

        if self.use_llm and self.ollama and self.ollama.available():
            if domain.name == "schedule":
                patch = self._llm_schedule_patch(ctx, artifact, target, local_p)
                if patch:
                    return patch
            elif domain.name == "story":
                patch = self._llm_story_patch(ctx, artifact, target, local_p)
                if patch:
                    return patch
            elif domain.name == "code":
                patch = self._llm_code_patch(ctx, artifact, target, local_p)
                if patch:
                    return patch
            self._log_metrics(
                {"event": "llm_fallback", "domain": domain.name, "region": target}
            )

        patch = domain.greedy_patch(artifact, target, self.rng.randint(0, 2**31 - 1))
        if patch is None:
            return None
        patch["mode"] = "heuristic-fallback" if self.use_llm else "heuristic"
        ok, _ = validate_patch_for_artifact(domain.name, artifact, patch)
        return patch if ok else None

    def tick(self, ctx: ColonyContext) -> str:
        domain = ctx.domain
        git = ctx.git
        field = ctx.field
        scalar = ctx.scalar

        artifact = git.load_artifact()
        if domain.is_solved(artifact):
            return "idle:solved"

        if not domain.regions_needing_work(artifact) or not git.queue:
            return "idle:no-candidates"

        use_field = ctx.use_pressure_field
        task = self.sense_and_claim(
            git, field, git.queue, use_pressure_field=use_field
        )
        if not task:
            return "idle:claim-failed"

        hinted_region = task.get("payload", {}).get(domain.region_key)
        local_p = (
            field.combined_local_pressure(task, hinted_region)
            if use_field
            else float(task.get("payload", {}).get("pressure", 0.5))
        )
        patch = self.generate_patch(ctx, task, local_p, region_id=hinted_region)
        if not patch:
            git.complete_task(self.id, task["id"])
            return f"idle:no-patch:{task['id']}"

        region = patch.get("region") or hinted_region
        if not region:
            git.complete_task(self.id, task["id"])
            return f"idle:no-region:{task['id']}"

        mode = patch.get("mode", "heuristic")
        if git.commit_patch(self.id, task, patch):
            snippet = domain.region_snippet(git.load_artifact(), region)
            q = domain.measure_quality(git.load_artifact())
            q_after = 1.0 - min(q.get(region, 1.0), 1.0)
            if use_field:
                field.deposit_on_accept(task, region, domain.name, q_after, snippet=snippet)
                scalar.update({task["id"]: q_after})
            self._log_metrics(
                {
                    "event": "deposit_on_accept",
                    "domain": domain.name,
                    "region": region,
                    "quality": q_after,
                    "mode": mode,
                }
            )
            return f"patch:{region}:{mode}"
        return f"rejected:{region}"