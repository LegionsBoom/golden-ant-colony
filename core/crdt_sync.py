"""HTTP transport for merge_doc.json blobs (Phase 8)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


class CrdtSyncError(Exception):
    pass


def fetch_merge_doc(url: str, timeout_s: float = 10.0) -> dict[str, Any]:
    """GET remote merge document."""
    try:
        req = urllib.request.Request(url.rstrip("/") + "/crdt", method="GET")
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if not isinstance(data, dict):
            raise CrdtSyncError("invalid response")
        return data
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise CrdtSyncError(str(exc)) from exc


def push_merge_doc(url: str, blob: dict[str, Any], timeout_s: float = 10.0) -> dict[str, Any]:
    """POST local merge document; server returns merged state."""
    body = json.dumps(blob).encode("utf-8")
    try:
        req = urllib.request.Request(
            url.rstrip("/") + "/crdt",
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if not isinstance(data, dict):
            raise CrdtSyncError("invalid response")
        return data
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        raise CrdtSyncError(str(exc)) from exc


def load_local_merge_doc(workspace: Path) -> dict[str, Any]:
    path = workspace / "crdt" / "merge_doc.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_local_merge_doc(workspace: Path, blob: dict[str, Any]) -> Path:
    path = workspace / "crdt" / "merge_doc.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(blob, indent=2), encoding="utf-8")
    return path