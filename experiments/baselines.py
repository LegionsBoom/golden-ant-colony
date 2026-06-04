"""Conversation-style baseline — direct proposals, no stigmergy (Phase 5)."""

from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Any

from tasks import schedule as sched
from tasks.registry import get_domain


@dataclass
class ConversationResult:
    domain: str
    rounds: int
    solved: bool
    progress: tuple[int, int]
    direct_messages: int
    patches: int
    elapsed_s: float

    def to_dict(self) -> dict[str, Any]:
        done, total = self.progress
        return {
            "condition": "conversation",
            "domain": self.domain,
            "ticks": self.rounds,
            "solved": self.solved,
            "progress_done": done,
            "progress_total": total,
            "direct_messages": self.direct_messages,
            "patches": self.patches,
            "rejects": 0,
            "deposits": 0,
            "git_commits": 0,
            "crdt_seq": 0,
            "vector_backend": "none",
            "elapsed_s": round(self.elapsed_s, 4),
            "use_pressure_field": False,
        }


def run_conversation_schedule(
    *,
    num_agents: int = 4,
    max_rounds: int = 40,
    seed: int = 42,
) -> ConversationResult:
    """
    Simulates multi-agent chat coordination: each round every agent broadcasts
    one assignment proposal (counts as 1 direct message each).
    No shared pressure field, no atomic claims — last-write style merge.
    """
    rng = random.Random(seed)
    artifact = sched.default_problem()
    messages = 0
    patches = 0
    t0 = time.perf_counter()

    for round_i in range(max_rounds):
        for agent_i in range(num_agents):
            messages += 1
            meeting = rng.choice(artifact["meetings"])
            mid = meeting["id"]
            patch = sched.greedy_patch(artifact, mid, seed + round_i * num_agents + agent_i)
            if not patch:
                continue
            trial = {**artifact, "assignments": patch}
            before = max(sched.conflict_score(artifact).values(), default=99.0)
            after = max(sched.conflict_score(trial).values(), default=99.0)
            if after <= before or mid not in artifact["assignments"]:
                artifact["assignments"] = patch
                patches += 1

        done = len(artifact["assignments"])
        total = len(artifact["meetings"])
        if sched.is_solved(artifact):
            elapsed = time.perf_counter() - t0
            return ConversationResult(
                domain="schedule",
                rounds=round_i + 1,
                solved=True,
                progress=(done, total),
                direct_messages=messages,
                patches=patches,
                elapsed_s=elapsed,
            )

    elapsed = time.perf_counter() - t0
    done = len(artifact["assignments"])
    total = len(artifact["meetings"])
    return ConversationResult(
        domain="schedule",
        rounds=max_rounds,
        solved=sched.is_solved(artifact),
        progress=(done, total),
        direct_messages=messages,
        patches=patches,
        elapsed_s=elapsed,
    )


def run_conversation_story(
    *,
    num_agents: int = 4,
    max_rounds: int = 40,
    seed: int = 42,
) -> ConversationResult:
    """Story baseline: agents broadcast paragraph drafts until all beats filled."""
    rng = random.Random(seed)
    domain = get_domain("story")
    artifact = domain.default_artifact()
    messages = 0
    patches = 0
    t0 = time.perf_counter()

    for round_i in range(max_rounds):
        for agent_i in range(num_agents):
            messages += 1
            need = domain.regions_needing_work(artifact)
            if not need:
                break
            beat = rng.choice(need)
            patch = domain.greedy_patch(artifact, beat, seed + round_i * num_agents + agent_i)
            if patch and domain.patch_improves(artifact, patch):
                artifact = domain.merge_patch(artifact, patch)
                patches += 1

        progress = domain.progress(artifact)
        if domain.is_solved(artifact):
            elapsed = time.perf_counter() - t0
            return ConversationResult(
                domain="story",
                rounds=round_i + 1,
                solved=True,
                progress=progress,
                direct_messages=messages,
                patches=patches,
                elapsed_s=elapsed,
            )

    elapsed = time.perf_counter() - t0
    return ConversationResult(
        domain="story",
        rounds=max_rounds,
        solved=domain.is_solved(artifact),
        progress=domain.progress(artifact),
        direct_messages=messages,
        patches=patches,
        elapsed_s=elapsed,
    )