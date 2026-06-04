"""Named benchmark conditions (Phase 5 ablations)."""

from __future__ import annotations

from core.run_session import RunConfig

ABLATIONS: dict[str, RunConfig] = {
    "stigmergy_full": RunConfig(
        use_pressure_field=True,
        git_milestones=True,
        crdt=True,
        event_decay=True,
    ),
    "stigmergy_no_field": RunConfig(
        use_pressure_field=False,
        git_milestones=True,
        crdt=True,
        event_decay=True,
    ),
    "stigmergy_no_crdt": RunConfig(
        use_pressure_field=True,
        git_milestones=True,
        crdt=False,
        event_decay=False,
    ),
    "stigmergy_no_git": RunConfig(
        use_pressure_field=True,
        git_milestones=False,
        crdt=True,
        event_decay=True,
    ),
    "stigmergy_minimal": RunConfig(
        use_pressure_field=False,
        git_milestones=False,
        crdt=False,
        event_decay=False,
        merge_crdt=False,
    ),
    "stigmergy_no_merge": RunConfig(
        merge_crdt=False,
    ),
}

CONVERSATION_CONDITION = "conversation"