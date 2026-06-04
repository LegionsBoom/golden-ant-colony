"""Git commits on coordination milestones only (Phase 4A)."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

MILESTONE_EVENTS = frozenset(
    {
        "TASK_CREATED",
        "TASK_CLAIMED",
        "TASK_DONE",
        "TASK_SUBMITTED",
        "REVIEW_APPROVED",
        "REVIEW_REJECTED",
        "PATCH_REJECTED",
        "SYSTEM_COMPLETE",
    }
)


class GitMilestoneCommitter:
    """Commit durable state at stigmergic milestones — not every tick."""

    def __init__(
        self,
        git_root: Path,
        shared: Path,
        workspace: Path,
        enabled: bool = True,
    ) -> None:
        self.git_root = git_root
        self.shared = shared
        self.workspace = workspace
        self.enabled = enabled
        self.commits = 0

    def ensure_repo(self) -> bool:
        git_dir = self.git_root / ".git"
        if git_dir.exists():
            return True
        if not self.enabled:
            return False
        try:
            subprocess.run(
                ["git", "init"],
                cwd=self.git_root,
                check=True,
                capture_output=True,
                text=True,
            )
            ignore = self.git_root / ".gitignore"
            if not ignore.exists():
                ignore.write_text(
                    "workspace/locks/\nworkspace/reviews/pending/\n**/*.tmp\n",
                    encoding="utf-8",
                )
            return True
        except (OSError, subprocess.CalledProcessError):
            return False

    def pull_latest(self) -> bool:
        if not (self.git_root / ".git").exists():
            return False
        try:
            subprocess.run(
                ["git", "pull", "--rebase", "origin", "main"],
                cwd=self.git_root,
                check=False,
                capture_output=True,
                text=True,
            )
            return True
        except OSError:
            return False

    def on_event(self, agent: str, event_type: str, payload: dict[str, Any]) -> bool:
        if not self.enabled or event_type not in MILESTONE_EVENTS:
            return False
        if not self.ensure_repo():
            return False
        task_id = payload.get("task_id") or payload.get("status", "")
        msg = f"{agent}: {event_type}"
        if task_id:
            msg += f" - {task_id}"
        return self._commit(msg)

    def commit_solve(self, domain: str, ticks: int) -> bool:
        if not self.enabled:
            return False
        if not self.ensure_repo():
            return False
        return self._commit(f"colony: SYSTEM_COMPLETE {domain} tick={ticks}")

    def _commit(self, message: str) -> bool:
        try:
            paths = [
                self.shared,
                self.workspace / "artifact",
                self.workspace / "events",
                self.workspace / "crdt",
            ]
            merge_doc = self.workspace / "crdt" / "merge_doc.json"
            if merge_doc.exists():
                paths.append(merge_doc)
            existing = [str(p.relative_to(self.git_root)) for p in paths if p.exists()]
            if existing:
                subprocess.run(
                    ["git", "add", "-A", *existing],
                    cwd=self.git_root,
                    check=False,
                    capture_output=True,
                )
            result = subprocess.run(
                ["git", "commit", "-m", message, "--allow-empty"],
                cwd=self.git_root,
                check=False,
                capture_output=True,
                text=True,
            )
            if result.returncode == 0:
                self.commits += 1
                return True
        except OSError:
            return False
        return False