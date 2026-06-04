#!/usr/bin/env python3
"""Phase 6 smoke tests — LWW merge CRDT."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.merge_crdt import MergeCrdtStore
from core.automerge_store import CoordinationCrdt
from core.run_session import RunConfig, run_colony_session


def test_lww_merge() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "workspace"
        ws.mkdir()
        a = MergeCrdtStore(ws, enabled=True)
        b = MergeCrdtStore(ws / "peer", enabled=True)
        b.root.mkdir(parents=True, exist_ok=True)
        b.path = b.root / "merge_doc.json"

        a.update_queue("agent-a", [{"id": "T1", "status": "queued"}])
        a.update_artifact("agent-a", {"n": 1}, "schedule")

        b.update_queue("agent-b", [{"id": "T1", "status": "active"}, {"id": "T2"}])
        b.update_artifact("agent-b", {"n": 2}, "schedule")

        updates = a.merge_blob(b.export_blob())
        assert updates >= 1
        state = a.materialize()
        assert len(state["queue"]) == 2
        assert state["artifact"]["n"] == 2
    print("lww merge: ok")


def test_coordination_crdt_backend() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        ws = Path(tmp) / "workspace"
        ws.mkdir()
        c = CoordinationCrdt(ws, enabled=True)
        assert c.backend in ("merge_lww", "automerge")
        c.update_queue("t", [])
        assert c.clock >= 1
    print(f"coordination backend: ok")


def test_colony_with_merge() -> None:
    cfg = RunConfig(domain="schedule", max_ticks=25, reset=True, merge_crdt=True)
    r = run_colony_session("stigmergy_merge", cfg)
    assert r.solved
    print("colony merge_crdt: ok")


def main() -> int:
    test_lww_merge()
    test_coordination_crdt_backend()
    test_colony_with_merge()
    print("phase6: all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())