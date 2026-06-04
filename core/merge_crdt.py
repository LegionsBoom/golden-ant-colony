"""Pure-Python LWW merge CRDT for queue / active / artifact (Phase 6)."""

from __future__ import annotations

import json
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

Stamp = tuple[int, str]


def _stamp_gt(a: Stamp, b: Stamp) -> bool:
    return a > b


def _next_stamp(clock: int, agent: str) -> Stamp:
    return (clock, agent)


class MergeCrdtStore:
    """
    Multi-writer CRDT document (LWW registers + append-only events).

    Compatible with Automerge-style sync: export/import merged state blobs.
    Materialized JSON files remain the runtime hot path; this doc is authoritative
    on hydrate and after each coordination mutation.
    """

    def __init__(self, workspace: Path, enabled: bool = True) -> None:
        self.root = workspace / "crdt"
        self.path = self.root / "merge_doc.json"
        self.enabled = enabled
        self.root.mkdir(parents=True, exist_ok=True)
        self._doc = self._load()

    def _empty_doc(self) -> dict[str, Any]:
        return {
            "version": 1,
            "clock": 0,
            "queue": {"value": [], "stamp": [0, ""]},
            "active": {"value": [], "stamp": [0, ""]},
            "artifact": {"value": {}, "stamp": [0, ""]},
            "domain": {"value": "", "stamp": [0, ""]},
            "events": [],
            "event_ids": [],
        }

    def _load(self) -> dict[str, Any]:
        if not self.path.exists():
            return self._empty_doc()
        return json.loads(self.path.read_text(encoding="utf-8"))

    def save(self) -> None:
        if not self.enabled:
            return
        self.path.write_text(json.dumps(self._doc, indent=2), encoding="utf-8")

    @property
    def clock(self) -> int:
        return int(self._doc.get("clock", 0))

    def _bump(self, agent: str) -> Stamp:
        self._doc["clock"] = int(self._doc.get("clock", 0)) + 1
        return _next_stamp(self._doc["clock"], agent)

    def _lww_set(self, key: str, value: Any, agent: str) -> None:
        stamp = self._bump(agent)
        self._doc[key] = {"value": value, "stamp": list(stamp)}

    def _lww_get(self, key: str) -> Any:
        return self._doc.get(key, {}).get("value")

    def update_queue(self, agent: str, queue: list[dict[str, Any]]) -> None:
        if not self.enabled:
            return
        self._lww_set("queue", deepcopy(queue), agent)
        self.save()

    def update_active(self, agent: str, active: list[dict[str, Any]]) -> None:
        if not self.enabled:
            return
        self._lww_set("active", deepcopy(active), agent)
        self.save()

    def update_artifact(self, agent: str, artifact: dict[str, Any], domain: str) -> None:
        if not self.enabled:
            return
        self._lww_set("artifact", deepcopy(artifact), agent)
        self._lww_set("domain", domain, agent)
        self.save()

    def append_event(self, agent: str, event_type: str, payload: dict[str, Any]) -> None:
        if not self.enabled:
            return
        stamp = self._bump(agent)
        eid = f"{stamp[0]}:{agent}:{event_type}"
        if eid in self._doc.setdefault("event_ids", []):
            self.save()
            return
        entry = {
            "id": eid,
            "ts": datetime.now(timezone.utc).isoformat(),
            "agent": agent,
            "type": event_type,
            "payload": payload,
            "stamp": list(stamp),
        }
        self._doc["events"].append(entry)
        self._doc["event_ids"].append(eid)
        self.save()

    def materialize(self) -> dict[str, Any]:
        return {
            "queue": self._lww_get("queue") or [],
            "active": self._lww_get("active") or [],
            "artifact": self._lww_get("artifact") or {},
            "domain": self._lww_get("domain") or "",
            "events": list(self._doc.get("events", [])),
        }

    def export_blob(self) -> dict[str, Any]:
        return deepcopy(self._doc)

    def merge_blob(self, remote: dict[str, Any]) -> int:
        """Merge remote document; returns number of winning fields updated."""
        if not self.enabled:
            return 0
        updates = 0
        for key in ("queue", "active", "artifact", "domain"):
            local = self._doc.get(key, {"stamp": [0, ""]})
            other = remote.get(key, {"stamp": [0, ""]})
            ls = tuple(local.get("stamp", [0, ""]))
            os = tuple(other.get("stamp", [0, ""]))
            if _stamp_gt(os, ls):
                self._doc[key] = deepcopy(other)
                updates += 1
        self._doc["clock"] = max(
            int(self._doc.get("clock", 0)),
            int(remote.get("clock", 0)),
        )
        seen = set(self._doc.setdefault("event_ids", []))
        for entry in remote.get("events", []):
            eid = entry.get("id")
            if eid and eid not in seen:
                self._doc["events"].append(deepcopy(entry))
                seen.add(eid)
                self._doc["event_ids"].append(eid)
                updates += 1
        self.save()
        return updates

    def merge_file(self, path: Path) -> int:
        if not path.exists():
            return 0
        remote = json.loads(path.read_text(encoding="utf-8"))
        return self.merge_blob(remote)

    def hydrate_git(self, git: Any) -> bool:
        """Apply CRDT state to materialized JSON if CRDT is newer or files missing."""
        if not self.enabled or not self.path.exists():
            return False
        state = self.materialize()
        if state["queue"] is not None:
            git._write_json(git.queue_path, state["queue"])
        if state["active"] is not None:
            git._write_json(git.active_path, state["active"])
        if state["artifact"]:
            git.save_artifact(state["artifact"])
        return True

    def sync_from_git(self, agent: str, git: Any) -> None:
        if not self.enabled:
            return
        self.update_queue(agent, git.queue)
        self.update_active(agent, git.active)
        self.update_artifact(agent, git.load_artifact(), git.domain.name)