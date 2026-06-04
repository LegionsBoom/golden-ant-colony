#!/usr/bin/env python3
"""Phase 3 smoke tests."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pressure_field import GoldenPheromoneField
from llm.embeddings import EmbeddingProvider


def test_fractal_levels() -> None:
    field = GoldenPheromoneField(embedder=EmbeddingProvider(use_ollama=False))
    task = {"id": "TASK-B1", "kind": "write", "payload": {"beat": "B1"}}
    field.index_trace(task, 0)
    field.index_region("story", "B1", "opening beat", 1)
    field.deposit_on_accept(task, "B1", "story", 0.9, snippet="test")
    vec = field.task_vector(task)
    l0 = field.sense_fractal(vec, level=0)
    l1 = field.sense_fractal(vec, level=1)
    assert any(k.startswith("L0:") for k in l0), l0
    assert any(k.startswith("L1:") for k in l1), l1
    print("fractal levels: ok")


def test_deposit_on_accept_only() -> None:
    field = GoldenPheromoneField(embedder=EmbeddingProvider(use_ollama=False))
    task = {"id": "TASK-X", "kind": "t", "payload": {}}
    field.index_trace(task, 0)
    before = field.pressure.get("L0:task:TASK-X", 0.0)
    field.deposit_on_accept(task, "R1", "story", 0.8, snippet="done")
    after = field.pressure.get("L0:task:TASK-X", 0.0)
    assert after > before, (before, after)
    print("deposit_on_accept: ok")


def main() -> int:
    test_fractal_levels()
    test_deposit_on_accept_only()
    print("phase3: all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())