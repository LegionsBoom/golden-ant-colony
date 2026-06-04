"""Optional Automerge backend (requires Rust toolchain); falls back to MergeCrdtStore."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from core.merge_crdt import MergeCrdtStore

_AUTOMERGE: Any = None
try:
    import automerge as _am

    _AUTOMERGE = _am
except ImportError:
    pass


class CoordinationCrdt:
    """
    Unified CRDT facade for Phase 6.

    Uses native Automerge when installed; otherwise pure-Python LWW merge CRDT.
    """

    def __init__(self, workspace: Path, enabled: bool = True, prefer_automerge: bool = True) -> None:
        self.workspace = workspace
        self.enabled = enabled
        self.backend = "disabled"
        self._merge = MergeCrdtStore(workspace, enabled=enabled)
        self._am_doc = None
        self._am_path = workspace / "crdt" / "automerge.bin"

        if enabled and prefer_automerge and _AUTOMERGE is not None:
            self.backend = "automerge"
            if self._am_path.exists():
                data = self._am_path.read_bytes()
                self._am_doc = _AUTOMERGE.load(data)
            else:
                self._am_doc = _AUTOMERGE.Doc()
        elif enabled:
            self.backend = "merge_lww"

    @property
    def clock(self) -> int:
        return self._merge.clock

    def save(self) -> None:
        if not self.enabled:
            return
        self._merge.save()
        if self._am_doc is not None and _AUTOMERGE is not None:
            self._am_path.parent.mkdir(parents=True, exist_ok=True)
            self._am_path.write_bytes(_AUTOMERGE.save(self._am_doc))

    def _am_put(self, agent: str, key: str, value: Any) -> None:
        if self._am_doc is None:
            return
        with self._am_doc.transaction(agent):
            self._am_doc.put((), key, value)

    def update_queue(self, agent: str, queue: list[dict[str, Any]]) -> None:
        if not self.enabled:
            return
        self._merge.update_queue(agent, queue)
        if self.backend == "automerge":
            self._am_put(agent, "queue", queue)
        self.save()

    def update_active(self, agent: str, active: list[dict[str, Any]]) -> None:
        if not self.enabled:
            return
        self._merge.update_active(agent, active)
        if self.backend == "automerge":
            self._am_put(agent, "active", active)
        self.save()

    def update_artifact(self, agent: str, artifact: dict[str, Any], domain: str) -> None:
        if not self.enabled:
            return
        self._merge.update_artifact(agent, artifact, domain)
        if self.backend == "automerge":
            with self._am_doc.transaction(agent):
                self._am_doc.put((), "artifact", artifact)
                self._am_doc.put((), "domain", domain)
        self.save()

    def append_event(self, agent: str, event_type: str, payload: dict[str, Any]) -> None:
        if not self.enabled:
            return
        self._merge.append_event(agent, event_type, payload)

    def materialize(self) -> dict[str, Any]:
        if self.backend == "automerge" and self._am_doc is not None:
            try:
                return {
                    "queue": self._am_doc.get((), "queue") or self._merge.materialize()["queue"],
                    "active": self._am_doc.get((), "active") or self._merge.materialize()["active"],
                    "artifact": self._am_doc.get((), "artifact") or self._merge.materialize()["artifact"],
                    "domain": self._am_doc.get((), "domain") or self._merge.materialize()["domain"],
                    "events": self._merge.materialize()["events"],
                }
            except Exception:
                pass
        return self._merge.materialize()

    def merge_file(self, path: Path) -> int:
        return self._merge.merge_file(path)

    def merge_blob(self, remote: dict[str, Any]) -> int:
        return self._merge.merge_blob(remote)

    def hydrate_git(self, git: Any) -> bool:
        return self._merge.hydrate_git(git)

    def sync_from_git(self, agent: str, git: Any) -> None:
        self._merge.sync_from_git(agent, git)
        state = self._merge.materialize()
        if self.backend == "automerge" and self._am_doc is not None:
            self._am_put(agent, "queue", state["queue"])
            self._am_put(agent, "active", state["active"])
            self._am_put(agent, "artifact", state["artifact"])
            with self._am_doc.transaction(agent):
                self._am_doc.put((), "domain", state["domain"])
        self.save()

    def export_blob(self) -> dict[str, Any]:
        return self._merge.export_blob()