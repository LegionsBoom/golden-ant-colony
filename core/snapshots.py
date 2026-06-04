"""Periodic workspace snapshots (Phase 3 durability without per-tick Git)."""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import WORKSPACE


def write_snapshot(
    *,
    domain: str,
    artifact: dict[str, Any],
    artifact_file: str,
    pheromone_dir: Path,
    tick: int,
    solved: bool,
) -> Path:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    label = f"t{tick:03d}_{'solved' if solved else 'run'}_{domain}"
    dest = WORKSPACE / "snapshots" / f"{ts}_{label}"
    dest.mkdir(parents=True, exist_ok=True)

    art_path = dest / artifact_file
    art_path.write_text(json.dumps(artifact, indent=2), encoding="utf-8")

    if pheromone_dir.exists():
        shutil.copytree(pheromone_dir, dest / "pheromone", dirs_exist_ok=True)

    meta = {
        "domain": domain,
        "tick": tick,
        "solved": solved,
        "ts": datetime.now(timezone.utc).isoformat(),
    }
    (dest / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return dest