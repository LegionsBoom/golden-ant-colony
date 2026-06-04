#!/usr/bin/env python3
"""Phase 7 smoke tests — code domain."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.patch_validate import validate_patch_for_artifact
from core.run_session import RunConfig, run_colony_session
from tasks.code_domain import CodeDomain, _run_module_tests
from tasks.registry import get_domain


def test_code_tests() -> None:
    domain = CodeDomain()
    art = domain.default_artifact()
    for fid in [f["id"] for f in art["files"]]:
        assert not _run_module_tests(fid, art["contents"][fid])
    patch = domain.greedy_patch(art, "F1", 1)
    assert patch is not None
    merged = domain.merge_patch(art, patch)
    assert _run_module_tests("F1", merged["contents"]["F1"])
    print("code module tests: ok")


def test_code_validation() -> None:
    domain = get_domain("code")
    art = domain.default_artifact()
    patch = domain.greedy_patch(art, "F2", 2)
    assert patch
    ok, err = validate_patch_for_artifact("code", art, patch)
    assert ok, err
    print("code patch validate: ok")


def test_code_colony() -> None:
    cfg = RunConfig(domain="code", max_ticks=30, reset=True)
    r = run_colony_session("code_domain", cfg)
    assert r.solved, (r.ticks, r.progress, r.actions[-10:])
    print("code colony: ok")


def main() -> int:
    test_code_tests()
    test_code_validation()
    test_code_colony()
    print("phase7: all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())