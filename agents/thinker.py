"""THINKER — seeds from pressure field; indexes without deposit."""

from __future__ import annotations

from agents.base import StigmergicAgent
from core.domain import ColonyContext


class ThinkerAgent(StigmergicAgent):
    role = "thinker"

    def tick(self, ctx: ColonyContext) -> str:
        git = ctx.git
        field = ctx.field
        domain = ctx.domain

        artifact = git.load_artifact()
        empty = (
            (domain.name == "schedule" and not artifact.get("meetings"))
            or (domain.name == "story" and not artifact.get("beats"))
            or (domain.name == "code" and not artifact.get("files"))
        )
        if empty:
            git.save_artifact(domain.default_artifact())
            artifact = git.load_artifact()

        if domain.is_solved(artifact):
            return "monitor:solved"

        git.release_stale()
        pressures = domain.measure_quality(artifact)
        field.sync_pressures_from_quality(pressures, domain.name)

        hot = [(rid, p) for rid, p in pressures.items() if p > 0.15]
        if not git.queue and hot:
            hot.sort(key=lambda x: x[1], reverse=True)
            for region_id, pressure in hot[:8]:
                task = domain.make_task(region_id, pressure)
                git.enqueue(task)
                field.index_trace(
                    {"id": task.id, "kind": task.kind, "payload": task.payload},
                    level=0,
                )
                field.index_region(
                    domain.name,
                    region_id,
                    domain.region_snippet(artifact, region_id),
                    level=1,
                )
            return f"seeded:{len(hot)}"

        return "monitor:ok"