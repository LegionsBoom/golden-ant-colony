"""Colony run metrics (Phase 0 baseline)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import WORKSPACE


class ColonyMetrics:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or WORKSPACE / "metrics.jsonl"
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, event: str, **fields: Any) -> None:
        entry = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "event": event,
            **fields,
        }
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    def log_run_end(
        self,
        *,
        domain: str,
        ticks: int,
        solved: bool,
        progress: str,
        vector_backend: str,
        use_llm: bool,
        actions: list[tuple[str, str]],
    ) -> None:
        patches = sum(1 for _, a in actions if a.startswith("patch:"))
        rejects = sum(1 for _, a in actions if "rejected" in a)
        self.log(
            "run_end",
            domain=domain,
            ticks=ticks,
            solved=solved,
            progress=progress,
            vector_backend=vector_backend,
            use_llm=use_llm,
            patches=patches,
            rejects=rejects,
        )