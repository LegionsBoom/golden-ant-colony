"""Export solved code artifact to on-disk fixtures (Phase 8)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import ROOT

CODE_FIXTURES_DIR = ROOT / "fixtures" / "code_project"


def export_code_artifact(artifact: dict[str, Any], dest: Path | None = None) -> Path:
    """Write each module in artifact.contents to fixtures/code_project/."""
    out = dest or CODE_FIXTURES_DIR
    out.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, Any] = {
        "project": artifact.get("project", "colony-utils"),
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "modules": [],
    }
    for spec in artifact.get("files", []):
        fid = spec["id"]
        module = spec.get("module", fid)
        source = artifact.get("contents", {}).get(fid, "")
        path = out / f"{module}.py"
        path.write_text(source, encoding="utf-8")
        manifest["modules"].append({"id": fid, "path": str(path.relative_to(ROOT))})
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return out