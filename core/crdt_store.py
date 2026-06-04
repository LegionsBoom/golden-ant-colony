"""Append-only op-log CRDT slice for queue + artifact (Phase 4B spike)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class CrdtStore:
    """
    Event-sourced op log compatible with COORDINATION.md event types.

    Materialized view remains JSON files in shared/ + workspace/artifact/.
    Op log enables audit, replay, and future multi-writer merge.
    """

    def __init__(self, root: Path, enabled: bool = True) -> None:
        self.root = root / "crdt"
        self.enabled = enabled
        self.ops_path = self.root / "ops.jsonl"
        self.head_path = self.root / "head.json"
        self.root.mkdir(parents=True, exist_ok=True)
        self._seq = self._load_seq()

    def _load_seq(self) -> int:
        if not self.head_path.exists():
            return 0
        return int(json.loads(self.head_path.read_text(encoding="utf-8")).get("seq", 0))

    def _append(self, agent: str, op: str, data: dict[str, Any]) -> int:
        if not self.enabled:
            return self._seq
        self._seq += 1
        entry = {
            "seq": self._seq,
            "ts": datetime.now(timezone.utc).isoformat(),
            "agent": agent,
            "op": op,
            "data": data,
        }
        with self.ops_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        self.head_path.write_text(
            json.dumps({"seq": self._seq, "last_op": op, "ts": entry["ts"]}, indent=2),
            encoding="utf-8",
        )
        return self._seq

    def set_queue(self, agent: str, queue: list[dict[str, Any]]) -> None:
        self._append(agent, "set_queue", {"queue": queue})

    def set_active(self, agent: str, active: list[dict[str, Any]]) -> None:
        self._append(agent, "set_active", {"active": active})

    def set_artifact(self, agent: str, artifact: dict[str, Any], domain: str) -> None:
        self._append(agent, "set_artifact", {"domain": domain, "artifact": artifact})

    def record_event(self, agent: str, event_type: str, payload: dict[str, Any]) -> None:
        self._append(agent, "event", {"type": event_type, "payload": payload})

    def replay(self) -> dict[str, Any]:
        state: dict[str, Any] = {"queue": [], "active": [], "artifact": {}}
        if not self.ops_path.exists():
            return state
        for line in self.ops_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            entry = json.loads(line)
            op = entry["op"]
            data = entry["data"]
            if op == "set_queue":
                state["queue"] = data["queue"]
            elif op == "set_active":
                state["active"] = data["active"]
            elif op == "set_artifact":
                state["artifact"] = data["artifact"]
                state["domain"] = data.get("domain")
        return state

    @property
    def seq(self) -> int:
        return self._seq

    def export_audit(self, dest: Path) -> Path:
        dest.mkdir(parents=True, exist_ok=True)
        replayed = self.replay()
        (dest / "replayed_state.json").write_text(
            json.dumps(replayed, indent=2),
            encoding="utf-8",
        )
        if self.ops_path.exists():
            (dest / "ops.jsonl").write_text(
                self.ops_path.read_text(encoding="utf-8"),
                encoding="utf-8",
            )
        return dest