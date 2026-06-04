"""Persistent stigmergy layer (KeepALifeUS / COORDINATION.md patterns)."""

from __future__ import annotations

import json
import os
import subprocess
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import LOCK_STALE_MS, SHARED, TASK_TIMEOUT_MS, WORKSPACE

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.domain import DomainPlugin
    from core.persistence import Phase4Persistence


@dataclass
class Task:
    id: str
    kind: str
    payload: dict[str, Any]
    status: str = "queued"
    claimed_by: str | None = None
    claimed_at_ms: int | None = None


class GitStigmergyLayer:
    """
    COORDINATION.md-style file environment.

    Uses shared/ for queue + knowledge; workspace/ for artifact, events, locks.
    Optional git pull/push when workspace is a git repo.
    """

    def __init__(
        self,
        root: Path | None = None,
        domain: DomainPlugin | None = None,
        persistence: Phase4Persistence | None = None,
    ) -> None:
        from tasks.registry import get_domain

        self.root = root or WORKSPACE
        self.shared = SHARED
        self.domain = domain or get_domain("schedule")
        self.persistence = persistence
        for d in (self.root, self.shared):
            d.mkdir(parents=True, exist_ok=True)
        for sub in ("tasks", "events", "locks", "artifact", "reviews/pending", "state"):
            (self.root / sub).mkdir(parents=True, exist_ok=True)

        self.queue_path = self.shared / "queue.json"
        self.active_path = self.shared / "active.json"
        self.knowledge_path = self.shared / "knowledge.jsonl"
        self.artifact_path = self.root / "artifact" / self.domain.artifact_file

        if not self.queue_path.exists():
            self._write_json(self.queue_path, [])
        if not self.active_path.exists():
            self._write_json(self.active_path, [])
        if not self.knowledge_path.exists():
            self.knowledge_path.touch()

    @property
    def queue(self) -> list[dict[str, Any]]:
        return self._read_json(self.queue_path, [])

    @property
    def active(self) -> list[dict[str, Any]]:
        return self._read_json(self.active_path, [])

    def _read_json(self, path: Path, default: Any) -> Any:
        if not path.exists():
            return default
        return json.loads(path.read_text(encoding="utf-8"))

    def _write_json(self, path: Path, data: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(data, indent=2)
        tmp = path.with_suffix(".tmp")
        for attempt in range(5):
            try:
                tmp.write_text(payload, encoding="utf-8")
                os.replace(tmp, path)
                return
            except PermissionError:
                if attempt == 4:
                    path.write_text(payload, encoding="utf-8")
                    return
                time.sleep(0.05 * (attempt + 1))

    def now_ms(self) -> int:
        return int(time.time() * 1000)

    def pull_latest(self) -> bool:
        if self.persistence:
            return self.persistence.pull_latest()
        git_dir = self.root / ".git"
        if not git_dir.exists():
            return False
        try:
            subprocess.run(
                ["git", "pull", "--rebase", "origin", "main"],
                cwd=self.root,
                check=False,
                capture_output=True,
                text=True,
            )
            return True
        except OSError:
            return False

    def _after_mutate(self, agent: str) -> None:
        if self.persistence:
            self.persistence.sync_materialized(agent, self)

    def emit_event(self, agent: str, event_type: str, payload: dict[str, Any]) -> None:
        day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        log_path = self.root / "events" / f"{day}.jsonl"
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "agent": agent,
            "type": event_type,
            "payload": payload,
        }
        with log_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        if self.persistence:
            self.persistence.on_event(agent, event_type, payload)

    def append_knowledge(self, agent: str, lesson: str, task_id: str) -> None:
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "agent": agent,
            "task_id": task_id,
            "lesson": lesson,
        }
        with self.knowledge_path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def seed_queue(self, tasks: list[Task]) -> None:
        self._write_json(self.queue_path, [asdict(t) for t in tasks])
        self._write_json(self.active_path, [])
        self._after_mutate("bootstrap")

    def enqueue(self, task: Task) -> None:
        q = self.queue
        q.append(asdict(task))
        self._write_json(self.queue_path, q)
        self._after_mutate("thinker")
        self.emit_event("thinker", "TASK_CREATED", {"task_id": task.id})

    def load_artifact(self) -> dict[str, Any]:
        return self._read_json(self.artifact_path, self.domain.default_artifact())

    def save_artifact(self, artifact: dict[str, Any]) -> None:
        self._write_json(self.artifact_path, artifact)
        self._after_mutate("artifact")

    def load_schedule(self) -> dict[str, Any]:
        """Backward-compatible alias."""
        return self.load_artifact()

    def save_schedule(self, artifact: dict[str, Any]) -> None:
        self.save_artifact(artifact)

    def try_claim(self, agent_id: str, task_id: str) -> bool:
        lock_path = self.root / "locks" / f"claim-{task_id}.lock"
        now = self.now_ms()
        if lock_path.exists():
            meta = json.loads(lock_path.read_text(encoding="utf-8"))
            if now - int(meta.get("started", 0)) < LOCK_STALE_MS:
                return False
        try:
            fd = os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump({"agent": agent_id, "task": task_id, "started": now}, f)
        except FileExistsError:
            return False

        queue = self.queue
        active = self.active
        claimed = None
        remaining = []
        for raw in queue:
            if raw["id"] == task_id and raw.get("status", "queued") == "queued":
                raw["status"] = "active"
                raw["claimed_by"] = agent_id
                raw["claimed_at_ms"] = now
                claimed = raw
            else:
                remaining.append(raw)
        if claimed is None:
            lock_path.unlink(missing_ok=True)
            return False
        active.append(claimed)
        self._write_json(self.queue_path, remaining)
        self._write_json(self.active_path, active)
        self._after_mutate(agent_id)
        self.emit_event(agent_id, "TASK_CLAIMED", {"task_id": task_id})
        return True

    def complete_task(self, agent_id: str, task_id: str) -> None:
        active = self.active
        still = [t for t in active if not (t["id"] == task_id and t.get("claimed_by") == agent_id)]
        self._write_json(self.active_path, still)
        self._after_mutate(agent_id)
        self.emit_event(agent_id, "TASK_DONE", {"task_id": task_id})
        (self.root / "locks" / f"claim-{task_id}.lock").unlink(missing_ok=True)

    def commit_patch(
        self,
        agent_id: str,
        task: dict[str, Any],
        patch: dict[str, Any],
    ) -> bool:
        from core.patch_validate import validate_patch_for_artifact

        artifact = self.load_artifact()
        ok, err = validate_patch_for_artifact(self.domain.name, artifact, patch)
        if not ok:
            self.emit_event(
                agent_id,
                "PATCH_REJECTED",
                {"task_id": task["id"], "reason": err or "schema"},
            )
            self.complete_task(agent_id, task["id"])
            return False
        if not self.domain.patch_improves(artifact, patch):
            self.complete_task(agent_id, task["id"])
            return False
        artifact = self.domain.merge_patch(artifact, patch)
        self.save_artifact(artifact)
        review = {
            "agent": agent_id,
            "task_id": task["id"],
            "patch": patch,
            "ts": datetime.now(timezone.utc).isoformat(),
        }
        pending = self.root / "reviews" / "pending"
        pending.mkdir(parents=True, exist_ok=True)
        (pending / f"{task['id']}-{self.now_ms()}.json").write_text(
            json.dumps(review, indent=2),
            encoding="utf-8",
        )
        self.emit_event(agent_id, "TASK_SUBMITTED", {"task_id": task["id"]})
        self.complete_task(agent_id, task["id"])
        return True

    def release_stale(self) -> int:
        now = self.now_ms()
        active = self.active
        queue = self.queue
        released = 0
        still = []
        for raw in active:
            if now - int(raw.get("claimed_at_ms") or 0) > TASK_TIMEOUT_MS:
                raw["status"] = "queued"
                raw["claimed_by"] = None
                raw["claimed_at_ms"] = None
                queue.append(raw)
                released += 1
                (self.root / "locks" / f"claim-{raw['id']}.lock").unlink(missing_ok=True)
            else:
                still.append(raw)
        self._write_json(self.active_path, still)
        self._write_json(self.queue_path, queue)
        if released:
            self._after_mutate("system")
        return released