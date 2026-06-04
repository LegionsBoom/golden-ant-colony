#!/usr/bin/env python3
"""Phase 4 smoke tests — CRDT replay, decay, milestone filter."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.crdt_store import CrdtStore
from core.event_decay import EventDecayEngine
from core.git_milestones import MILESTONE_EVENTS
from core.persistence import Phase4Persistence


def test_crdt_replay() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "workspace"
        ws.mkdir()
        store = CrdtStore(ws, enabled=True)
        store.set_queue("thinker", [{"id": "T1", "status": "queued"}])
        store.set_active("builder-1", [{"id": "T1", "status": "active"}])
        store.set_artifact("builder-1", {"beats": {}}, "story")
        state = store.replay()
        assert state["queue"][0]["id"] == "T1"
        assert state["active"][0]["status"] == "active"
        assert state["domain"] == "story"
    print("crdt replay: ok")


def test_decay_phi() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "workspace"
        ws.mkdir()
        decay = EventDecayEngine(ws, enabled=True)
        decay.on_event("TASK_CLAIMED", {"task_id": "M1"})
        w1 = decay.weights.get("M1", 0.0)
        decay.apply_global_decay()
        w2 = decay.weights.get("M1", 0.0)
        assert w2 < w1, (w1, w2)
    print("event decay: ok")


def test_milestone_set() -> None:
    assert "TASK_CLAIMED" in MILESTONE_EVENTS
    assert "PATCH_REJECTED" in MILESTONE_EVENTS
    print("milestones: ok")


def test_persistence_sync() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shared = root / "shared"
        ws = root / "workspace"
        shared.mkdir()
        ws.mkdir()
        (shared / "queue.json").write_text("[]", encoding="utf-8")
        (shared / "active.json").write_text("[]", encoding="utf-8")
        (ws / "artifact").mkdir(parents=True)
        (ws / "events").mkdir(parents=True)
        from coordination import GitStigmergyLayer
        from tasks.registry import get_domain

        domain = get_domain("schedule")
        p4 = Phase4Persistence(root, ws, shared, git_milestones=False)
        git = GitStigmergyLayer(root=ws, domain=domain, persistence=p4)
        git.save_artifact(domain.default_artifact())
        p4.sync_materialized("test", git)
        assert p4.crdt.seq >= 1
        replayed = p4.crdt.replay()
        assert "meetings" in replayed.get("artifact", {}) or replayed.get("artifact")
    print("persistence sync: ok")


def main() -> int:
    test_crdt_replay()
    test_decay_phi()
    test_milestone_set()
    test_persistence_sync()
    print("phase4: all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())