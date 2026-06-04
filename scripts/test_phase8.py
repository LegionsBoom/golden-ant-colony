#!/usr/bin/env python3
"""Phase 8 smoke tests — code export, CRDT sync, LLM hook."""

from __future__ import annotations

import json
import sys
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.code_export import export_code_artifact
from core.crdt_sync import fetch_merge_doc, push_merge_doc
from core.merge_crdt import MergeCrdtStore
from core.run_session import RunConfig, run_colony_session
from tasks.registry import get_domain


def test_code_export() -> None:
    domain = get_domain("code")
    art = domain.default_artifact()
    patch = domain.greedy_patch(art, "F1", 1)
    assert patch
    art = domain.merge_patch(art, patch)
    dest = export_code_artifact(art, ROOT / "fixtures" / "code_project_test")
    assert (dest / "math_utils.py").exists()
    print("code export: ok")


def test_crdt_http_sync() -> None:
    import subprocess

    port = 9877
    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "scripts" / "crdt_sync_server.py"), "--port", str(port)],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        time.sleep(0.8)
        base = f"http://127.0.0.1:{port}"
        doc_a = MergeCrdtStore(ROOT / "workspace", enabled=True)
        doc_a.update_queue("a", [{"id": "T1"}])
        push_merge_doc(base, doc_a.export_blob())
        remote = fetch_merge_doc(base)
        assert remote.get("queue", {}).get("value")
        print("crdt http sync: ok")
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def test_code_colony_heuristic() -> None:
    cfg = RunConfig(domain="code", max_ticks=30, reset=True)
    r = run_colony_session("code_p8", cfg)
    assert r.solved
    print("code colony: ok")


def main() -> int:
    test_code_export()
    test_crdt_http_sync()
    test_code_colony_heuristic()
    print("phase8: all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())