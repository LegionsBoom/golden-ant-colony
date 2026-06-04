"""Programmatic colony runs for benchmarks (Phase 5)."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any

from config import MAX_TICKS, PHASE6_MERGE_CRDT
from run_colony import GoldenAntColony, bootstrap


@dataclass
class RunConfig:
    domain: str = "schedule"
    max_ticks: int = MAX_TICKS
    poll_s: float = 0.0
    reset: bool = True
    use_llm: bool = False
    use_faiss: bool = False
    use_embed: bool = False
    git_milestones: bool = True
    crdt: bool = True
    event_decay: bool = True
    merge_crdt: bool = PHASE6_MERGE_CRDT
    use_pressure_field: bool = True
    quiet: bool = True


@dataclass
class RunResult:
    condition: str
    domain: str
    ticks: int
    solved: bool
    progress: tuple[int, int]
    direct_messages: int
    patches: int
    rejects: int
    deposits: int
    git_commits: int
    crdt_seq: int
    vector_backend: str
    elapsed_s: float
    actions: list[tuple[str, str]] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        done, total = self.progress
        return {
            "condition": self.condition,
            "domain": self.domain,
            "ticks": self.ticks,
            "solved": self.solved,
            "progress_done": done,
            "progress_total": total,
            "direct_messages": self.direct_messages,
            "patches": self.patches,
            "rejects": self.rejects,
            "deposits": self.deposits,
            "git_commits": self.git_commits,
            "crdt_seq": self.crdt_seq,
            "vector_backend": self.vector_backend,
            "elapsed_s": round(self.elapsed_s, 4),
            **self.extra,
        }


def run_colony_session(condition: str, cfg: RunConfig) -> RunResult:
    bootstrap(cfg.domain, cfg.reset)
    colony = GoldenAntColony(
        domain_name=cfg.domain,
        use_llm=cfg.use_llm,
        use_faiss=cfg.use_faiss,
        use_embed=cfg.use_embed,
        git_milestones=cfg.git_milestones,
        crdt=cfg.crdt,
        event_decay=cfg.event_decay,
        merge_crdt=cfg.merge_crdt,
    )
    colony.persistence.hydrate_git(colony.git)
    colony.ctx.use_pressure_field = cfg.use_pressure_field

    t0 = time.perf_counter()
    all_actions: list[tuple[str, str]] = []
    solved = False
    ticks_ran = 0
    last_snapshot = None

    for t in range(cfg.max_ticks):
        ticks_ran = t + 1
        results = colony.tick()
        all_actions.extend(results)
        artifact = colony.git.load_artifact()
        progress = colony.domain.progress(artifact)
        solved = colony.domain.is_solved(artifact)
        if not cfg.quiet:
            trail = ", ".join(f"{aid}:{act}" for aid, act in results)
            print(f"tick {t:02d} | {progress[0]}/{progress[1]} | solved={solved} | {trail}")
        snap = colony.maybe_snapshot(t + 1, solved)
        if snap:
            last_snapshot = snap
        if solved:
            colony.persistence.commit_solve(cfg.domain, t + 1)
            colony.persistence.sync_materialized("system", colony.git)
            break
        if cfg.poll_s > 0:
            time.sleep(cfg.poll_s)

    elapsed = time.perf_counter() - t0
    artifact = colony.git.load_artifact()
    progress = colony.domain.progress(artifact)
    patches = sum(1 for _, a in all_actions if a.startswith("patch:"))
    rejects = sum(1 for _, a in all_actions if "reject" in a)

    colony.metrics.log(
        "run_end",
        condition=condition,
        domain=cfg.domain,
        ticks=ticks_ran,
        solved=solved,
        progress=str(progress),
        vector_backend=colony.field.backend,
        use_pressure_field=cfg.use_pressure_field,
        patches=patches,
        phase4_git_commits=colony.persistence.git_commits,
        phase4_crdt_seq=colony.persistence.crdt.seq,
    )

    return RunResult(
        condition=condition,
        domain=cfg.domain,
        ticks=ticks_ran,
        solved=solved,
        progress=progress,
        direct_messages=0,
        patches=patches,
        rejects=rejects,
        deposits=patches,
        git_commits=colony.persistence.git_commits,
        crdt_seq=colony.persistence.crdt.seq,
        vector_backend=colony.field.backend,
        elapsed_s=elapsed,
        actions=all_actions,
        extra={
            "use_pressure_field": cfg.use_pressure_field,
            "crdt": cfg.crdt,
            "event_decay": cfg.event_decay,
            "git_milestones": cfg.git_milestones,
            "last_snapshot": str(last_snapshot) if last_snapshot else None,
        },
    )