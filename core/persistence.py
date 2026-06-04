"""Phase 4 — milestone Git, CRDT op-log, event decay (unified facade)."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from core.crdt_store import CrdtStore
from core.event_decay import EventDecayEngine
from core.git_milestones import GitMilestoneCommitter, MILESTONE_EVENTS

if TYPE_CHECKING:
    from coordination import GitStigmergyLayer


class Phase4Persistence:
    """
    Durable coordination extensions:
    - 4A: Git commits only on milestone events (not every tick)
    - 4B: Append-only CRDT op-log mirroring queue/active/artifact
    - 4C: Event-sourced decay weights (feeds scalar pressure hints)
    """

    def __init__(
        self,
        git_root: Path,
        workspace: Path,
        shared: Path,
        *,
        git_milestones: bool = True,
        crdt: bool = True,
        event_decay: bool = True,
    ) -> None:
        self.git = GitMilestoneCommitter(
            git_root, shared, workspace, enabled=git_milestones
        )
        self.crdt = CrdtStore(workspace, enabled=crdt)
        self.decay = EventDecayEngine(workspace, enabled=event_decay)
        self.git_milestones = git_milestones
        self.crdt_enabled = crdt
        self.event_decay = event_decay

    def ensure_repo(self) -> bool:
        return self.git.ensure_repo()

    def pull_latest(self) -> bool:
        return self.git.pull_latest()

    def on_event(self, agent: str, event_type: str, payload: dict[str, Any]) -> None:
        if self.crdt_enabled:
            self.crdt.record_event(agent, event_type, payload)
        if self.event_decay:
            self.decay.on_event(event_type, payload)
        if self.git_milestones and event_type in MILESTONE_EVENTS:
            self.git.on_event(agent, event_type, payload)

    def sync_materialized(self, agent: str, git: GitStigmergyLayer) -> None:
        if not self.crdt_enabled:
            return
        self.crdt.set_queue(agent, git.queue)
        self.crdt.set_active(agent, git.active)
        self.crdt.set_artifact(agent, git.load_artifact(), git.domain.name)

    def tick_decay(self, scalar: Any) -> None:
        if not self.event_decay:
            return
        self.decay.apply_global_decay()
        self.decay.save()
        hint = {k: min(1.0, w) for k, w in self.decay.top_hot(8)}
        if hint:
            scalar.update(hint, decay=1.0)

    def commit_solve(self, domain: str, ticks: int) -> bool:
        if self.event_decay:
            self.decay.save()
        if self.crdt_enabled:
            self.crdt.record_event(
                "system",
                "SYSTEM_COMPLETE",
                {"domain": domain, "ticks": ticks},
            )
        return self.git.commit_solve(domain, ticks)

    @property
    def git_commits(self) -> int:
        return self.git.commits