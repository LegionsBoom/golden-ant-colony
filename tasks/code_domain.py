"""Code domain plugin — implement stub modules via stigmergic patches (Phase 7)."""

from __future__ import annotations

import json
from typing import Any, Callable

from coordination import Task

FileTest = Callable[[dict[str, Any]], bool]

_FILE_SPECS: list[dict[str, str]] = [
    {
        "id": "F1",
        "module": "math_utils",
        "stub": (
            "def add(a, b):\n"
            "    raise NotImplementedError\n\n"
            "def mul(a, b):\n"
            "    raise NotImplementedError\n"
        ),
    },
    {
        "id": "F2",
        "module": "text_utils",
        "stub": (
            "def reverse_text(s):\n"
            "    raise NotImplementedError\n\n"
            "def count_vowels(s):\n"
            "    raise NotImplementedError\n"
        ),
    },
    {
        "id": "F3",
        "module": "list_utils",
        "stub": (
            "def unique_sorted(items):\n"
            "    raise NotImplementedError\n"
        ),
    },
    {
        "id": "F4",
        "module": "dict_utils",
        "stub": (
            "def merge_counts(a, b):\n"
            "    raise NotImplementedError\n"
        ),
    },
    {
        "id": "F5",
        "module": "pressure_utils",
        "stub": (
            "PHI_INV = 0.6180339887498949\n\n"
            "def golden_step(prev, quality, beta=0.42):\n"
            "    raise NotImplementedError\n"
        ),
    },
]

_IMPLEMENTATIONS: dict[str, str] = {
    "F1": (
        "def add(a, b):\n"
        "    return a + b\n\n"
        "def mul(a, b):\n"
        "    return a * b\n"
    ),
    "F2": (
        "def reverse_text(s):\n"
        "    return s[::-1]\n\n"
        "def count_vowels(s):\n"
        "    return sum(1 for c in s.lower() if c in 'aeiou')\n"
    ),
    "F3": "def unique_sorted(items):\n    return sorted(set(items))\n",
    "F4": (
        "def merge_counts(a, b):\n"
        "    out = dict(a)\n"
        "    for k, v in b.items():\n"
        "        out[k] = out.get(k, 0) + v\n"
        "    return out\n"
    ),
    "F5": (
        "PHI_INV = 0.6180339887498949\n\n"
        "def golden_step(prev, quality, beta=0.42):\n"
        "    return PHI_INV * prev + beta * quality\n"
    ),
}


def _run_module_tests(file_id: str, source: str) -> bool:
    if "NotImplementedError" in source or "TODO" in source:
        return False
    ns: dict[str, Any] = {}
    try:
        exec(source, ns)
    except Exception:
        return False
    tests: dict[str, FileTest] = {
        "F1": lambda n: n["add"](2, 3) == 5 and n["mul"](4, 5) == 20,
        "F2": lambda n: n["reverse_text"]("abc") == "cba" and n["count_vowels"]("hello") == 2,
        "F3": lambda n: n["unique_sorted"]([3, 1, 2, 2]) == [1, 2, 3],
        "F4": lambda n: n["merge_counts"]({"a": 1}, {"a": 2, "b": 1}) == {"a": 3, "b": 1},
        "F5": lambda n: abs(n["golden_step"](1.0, 1.0) - (0.6180339887498949 + 0.42)) < 1e-6,
    }
    fn = tests.get(file_id)
    if not fn:
        return False
    try:
        return bool(fn(ns))
    except Exception:
        return False


class CodeDomain:
    name = "code"
    artifact_file = "code.json"
    task_kind = "implement_file"
    region_key = "file"

    def default_artifact(self) -> dict[str, Any]:
        contents = {spec["id"]: spec["stub"] for spec in _FILE_SPECS}
        return {
            "project": "colony-utils",
            "files": [
                {"id": s["id"], "module": s["module"]} for s in _FILE_SPECS
            ],
            "contents": contents,
        }

    def _file_ids(self, artifact: dict[str, Any]) -> list[str]:
        return [f["id"] for f in artifact.get("files", [])]

    def measure_quality(self, artifact: dict[str, Any]) -> dict[str, float]:
        contents = artifact.get("contents", {})
        out: dict[str, float] = {}
        for fid in self._file_ids(artifact):
            src = contents.get(fid, "")
            if _run_module_tests(fid, src):
                out[fid] = 0.05
            elif "NotImplementedError" in src:
                out[fid] = 1.0
            else:
                out[fid] = 0.7
        return out

    def is_solved(self, artifact: dict[str, Any]) -> bool:
        q = self.measure_quality(artifact)
        return bool(q) and all(v < 0.15 for v in q.values())

    def regions_needing_work(self, artifact: dict[str, Any]) -> list[str]:
        q = self.measure_quality(artifact)
        return [fid for fid, p in q.items() if p > 0.15]

    def pick_target(
        self,
        artifact: dict[str, Any],
        task: dict[str, Any],
        local_pressure: float,
    ) -> str | None:
        pool = self.regions_needing_work(artifact)
        if not pool:
            return None
        hinted = task.get("payload", {}).get(self.region_key)
        if hinted and hinted in pool:
            return hinted
        q = self.measure_quality(artifact)
        return max(pool, key=lambda rid: q[rid] + local_pressure * 0.01)

    def greedy_patch(
        self,
        artifact: dict[str, Any],
        region_id: str,
        seed: int,
    ) -> dict[str, Any] | None:
        impl = _IMPLEMENTATIONS.get(region_id)
        if not impl:
            return None
        contents = dict(artifact.get("contents", {}))
        trial_contents = {**contents, region_id: impl}
        trial = {**artifact, "contents": trial_contents}
        if not _run_module_tests(region_id, impl):
            return None
        before = self.measure_quality(artifact).get(region_id, 1.0)
        after = self.measure_quality(trial).get(region_id, 1.0)
        if after >= before - 1e-9 and before < 0.15:
            return None
        return {"contents": trial_contents, "region": region_id}

    def merge_patch(self, artifact: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
        out = dict(artifact)
        contents = dict(artifact.get("contents", {}))
        contents.update(patch["contents"])
        out["contents"] = contents
        return out

    def patch_improves(self, artifact: dict[str, Any], patch: dict[str, Any]) -> bool:
        before = self.measure_quality(artifact)
        trial = self.merge_patch(artifact, patch)
        after = self.measure_quality(trial)
        return sum(after.values()) < sum(before.values()) - 1e-9

    def make_task(self, region_id: str, pressure: float) -> Task:
        return Task(
            id=f"TASK-{region_id}",
            kind=self.task_kind,
            payload={self.region_key: region_id, "pressure": pressure},
        )

    def progress(self, artifact: dict[str, Any]) -> tuple[int, int]:
        q = self.measure_quality(artifact)
        done = sum(1 for v in q.values() if v < 0.15)
        return done, len(q)

    def region_view(self, artifact: dict[str, Any], region_id: str) -> dict[str, Any]:
        meta = next((f for f in artifact.get("files", []) if f["id"] == region_id), None)
        src = artifact.get("contents", {}).get(region_id, "")
        return {
            "domain": "code",
            "region": region_id,
            "module": meta.get("module") if meta else region_id,
            "source_lines": len(src.splitlines()),
            "passes_tests": _run_module_tests(region_id, src),
            "has_stub": "NotImplementedError" in src,
        }

    def region_snippet(self, artifact: dict[str, Any], region_id: str) -> str:
        return json.dumps(self.region_view(artifact, region_id), sort_keys=True)

    def llm_test_spec(self, region_id: str) -> str:
        specs = {
            "F1": "add(2,3)==5 and mul(4,5)==20",
            "F2": "reverse_text('abc')=='cba' and count_vowels('hello')==2",
            "F3": "unique_sorted([3,1,2,2])==[1,2,3]",
            "F4": "merge_counts({'a':1},{'a':2,'b':1})=={'a':3,'b':1}",
            "F5": "golden_step(1.0,1.0) ≈ 0.618 + 0.42",
        }
        return specs.get(region_id, "all functions must pass when executed")