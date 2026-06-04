"""GUARDIAN — schema-safe review of pending patches."""

from __future__ import annotations

import json

from agents.base import StigmergicAgent
from core.domain import ColonyContext
from core.patch_validate import validate_patch_for_artifact


class GuardianAgent(StigmergicAgent):
    role = "guardian"

    def tick(self, ctx: ColonyContext) -> str:
        git = ctx.git
        domain = ctx.domain
        pending_dir = git.root / "reviews" / "pending"
        approved_dir = git.root / "reviews" / "approved"
        rejected_dir = git.root / "reviews" / "rejected"
        for d in (approved_dir, rejected_dir):
            d.mkdir(parents=True, exist_ok=True)

        files = sorted(pending_dir.glob("*.json"))
        if not files:
            if domain.is_solved(git.load_artifact()):
                git.emit_event(self.id, "REVIEW_APPROVED", {"status": "system_complete"})
                return "approve:system"
            return "idle:no-reviews"

        path = files[0]
        review = json.loads(path.read_text(encoding="utf-8"))
        artifact = git.load_artifact()
        patch = review.get("patch", {})

        ok, err = validate_patch_for_artifact(domain.name, artifact, patch)
        if not ok:
            dest = rejected_dir / path.name
            git.emit_event(
                self.id,
                "REVIEW_REJECTED",
                {"task_id": review["task_id"], "reason": err or "schema"},
            )
            path.replace(dest)
            return f"reject:schema:{review['task_id']}"

        pressures = domain.measure_quality(artifact)
        max_p = max(pressures.values()) if pressures else 0.0

        if domain.is_solved(artifact) or max_p < 0.15:
            dest = approved_dir / path.name
            git.emit_event(self.id, "REVIEW_APPROVED", {"task_id": review["task_id"]})
            path.replace(dest)
            return f"approve:{review['task_id']}"

        dest = rejected_dir / path.name
        git.emit_event(
            self.id,
            "REVIEW_REJECTED",
            {"task_id": review["task_id"], "max_pressure": max_p},
        )
        path.replace(dest)
        return f"reject:{review['task_id']}"