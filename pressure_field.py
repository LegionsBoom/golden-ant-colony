"""Golden pressure + vector pheromone field v3 — embeddings, fractal sense, deposit-on-accept."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config import BETA, FRACTAL_LEVELS, PHI, PHI_INV, PHEROMONE_STORE, SENSE_RADIUS
from llm.embeddings import EmbeddingProvider, _hash_embed
from vector_index import create_index, load_index


def _level_prefix(level: int) -> str:
    return f"L{level}:"


def _node_id(level: int, kind: str, base_id: str) -> str:
    return f"{_level_prefix(level)}{kind}:{base_id}"


class GoldenPressureField:
    """Scalar pressure per node with golden decay."""

    def __init__(self) -> None:
        self.pressure: dict[str, float] = {}

    def update(self, patch: dict[str, float], decay: float = PHI_INV) -> None:
        for node_id, quality in patch.items():
            prev = self.pressure.get(node_id, 0.0)
            self.pressure[node_id] = decay * prev + BETA * float(quality)

    def global_decay(self) -> None:
        for key in list(self.pressure):
            self.pressure[key] *= PHI_INV


class GoldenPheromoneField:
    """
    Vector pheromone field with:
    - Ollama/hash embeddings
    - Fractal levels L0 (task) → L1 (region), radius × φ^level
    - deposit_on_accept only (no reinforcement on failed patches)
    """

    def __init__(
        self,
        store: Path | None = None,
        use_faiss: bool = False,
        embedder: EmbeddingProvider | None = None,
    ) -> None:
        self.store = store or PHEROMONE_STORE
        self.store.mkdir(parents=True, exist_ok=True)
        self._meta_path = self.store / "field.json"
        self._index_dir = self.store / "index"
        self.pressure: dict[str, float] = {}
        self.embeddings: dict[str, list[float]] = {}
        self.use_faiss = use_faiss
        self.embedder = embedder or EmbeddingProvider(use_ollama=False)
        if (self._index_dir / "backend.txt").exists():
            self.index = load_index(self._index_dir, prefer_faiss=use_faiss)
        else:
            self.index = create_index(use_faiss)
        self._load_meta()

    @property
    def backend(self) -> str:
        return f"{self.index.backend}+{self.embedder.backend}"

    def _load_meta(self) -> None:
        if not self._meta_path.exists():
            return
        data = json.loads(self._meta_path.read_text(encoding="utf-8"))
        self.pressure = {k: float(v) for k, v in data.get("pressure", {}).items()}
        full = self.store / "embeddings_full.json"
        if full.exists():
            self.embeddings = json.loads(full.read_text(encoding="utf-8"))
        else:
            self.embeddings = data.get("embeddings", {})

    def save(self) -> None:
        self.index.rebuild(self.embeddings)
        self.index.save(self._index_dir)
        (self.store / "embeddings_full.json").write_text(
            json.dumps(self.embeddings),
            encoding="utf-8",
        )
        payload = {
            "pressure": self.pressure,
            "embedding_dim": len(next(iter(self.embeddings.values()), [])),
            "backend": self.backend,
            "node_count": len(self.embeddings),
        }
        tmp = self._meta_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp.replace(self._meta_path)

    def embed_text(self, text: str) -> list[float]:
        return self.embedder.embed(text)

    def index_trace(self, task: dict[str, Any], level: int = 0) -> str:
        """Register task/region in field without quality deposit (index only)."""
        tid = _node_id(level, "task", task["id"])
        text = json.dumps(task, sort_keys=True)
        self.embeddings[tid] = self.embed_text(text)
        if tid not in self.pressure:
            self.pressure[tid] = 0.0
        return tid

    def index_region(self, domain: str, region_id: str, snippet: str, level: int = 1) -> str:
        rid = _node_id(level, "region", region_id)
        text = json.dumps({"domain": domain, "region": region_id, "snippet": snippet[:500]})
        self.embeddings[rid] = self.embed_text(text)
        if rid not in self.pressure:
            self.pressure[rid] = 0.0
        return rid

    def deposit_on_accept(
        self,
        task: dict[str, Any],
        region_id: str,
        domain: str,
        quality: float,
        snippet: str = "",
    ) -> None:
        """Reinforce trail only after guardian/commit accepted a patch."""
        task_node = self.index_trace(task, level=0)
        region_node = self.index_region(domain, region_id, snippet, level=1)
        for node in (task_node, region_node):
            prev = self.pressure.get(node, 0.0)
            self.pressure[node] = PHI_INV * prev + BETA * quality
        self.index.rebuild(self.embeddings)
        self.apply_decay(exclude=region_node)

    def sync_pressures_from_quality(self, qualities: dict[str, float], domain: str) -> None:
        """THINKER refresh — mirror Q(δ) into L1 nodes without deposit."""
        for region_id, q in qualities.items():
            node = self.index_region(domain, region_id, f"pressure:{q:.3f}", level=1)
            self.pressure[node] = q * 0.5

    def apply_decay(self, exclude: str | None = None) -> None:
        for key in list(self.pressure):
            if key != exclude:
                self.pressure[key] *= PHI_INV

    def _min_score_for_level(self, level: int) -> float:
        radius = SENSE_RADIUS * (PHI**level)
        return radius / (radius + 1.0)

    def sense_fractal(
        self,
        query: list[float],
        level: int = 0,
        k: int = 8,
    ) -> dict[str, float]:
        prefix = _level_prefix(level)
        min_score = self._min_score_for_level(level)
        hits = self.index.search(query, k=k * 3, min_score=min_score * 0.85)
        out: dict[str, float] = {}
        for node_id, sim in hits:
            if not node_id.startswith(prefix):
                continue
            out[node_id] = self.pressure.get(node_id, 0.0) * sim
            if len(out) >= k:
                break
        return out

    def sense_local(
        self,
        agent_position: list[float],
        radius: float = SENSE_RADIUS,
        k: int = 8,
    ) -> dict[str, float]:
        return self.sense_fractal(agent_position, level=0, k=k)

    def combined_local_pressure(
        self,
        task: dict[str, Any],
        region_id: str | None = None,
    ) -> float:
        """L0 task sense + optional L1 region zoom (φ-scaled)."""
        qvec = self.embed_text(json.dumps(task, sort_keys=True))
        l0 = self.sense_fractal(qvec, level=0, k=3)
        p = max(l0.values()) if l0 else 0.0
        if region_id:
            rtext = json.dumps({"region": region_id})
            rvec = self.embed_text(rtext)
            l1 = self.sense_fractal(rvec, level=1, k=3)
            p = max(p, max(l1.values()) if l1 else 0.0)
        return p

    def highest_pressure_task(
        self,
        tasks: list[dict[str, Any]],
        agent_position: list[float],
    ) -> dict[str, Any] | None:
        local = self.sense_fractal(agent_position, level=0)
        best: dict[str, Any] | None = None
        best_score = -1.0
        for task in tasks:
            task_node = _node_id(0, "task", task["id"])
            score = local.get(task_node, self.pressure.get(task_node, 0.0))
            if score > best_score:
                best_score = score
                best = task
        return best

    def task_vector(self, task: dict[str, Any]) -> list[float]:
        return self.embed_text(json.dumps(task, sort_keys=True))

    # Legacy alias — prefer deposit_on_accept
    def deposit_trace(self, task: dict[str, Any], quality: float) -> None:
        self.index_trace(task, 0)
        node = _node_id(0, "task", task["id"])
        prev = self.pressure.get(node, 0.0)
        self.pressure[node] = PHI_INV * prev + BETA * quality
        self.index.rebuild(self.embeddings)