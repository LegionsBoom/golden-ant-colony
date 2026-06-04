"""Vector indexes for GoldenPheromoneField — FAISS with numpy/python fallback."""

from __future__ import annotations

import json
import math
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from config import EMBED_DIM

try:
    import numpy as np

    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False
    np = None  # type: ignore

try:
    import faiss  # type: ignore

    HAS_FAISS = True
except ImportError:
    HAS_FAISS = False
    faiss = None  # type: ignore


def normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class VectorIndex(ABC):
    backend: str = "base"

    @abstractmethod
    def clear(self) -> None: ...

    @abstractmethod
    def upsert(self, item_id: str, vector: list[float]) -> None: ...

    @abstractmethod
    def search(self, query: list[float], k: int, min_score: float) -> list[tuple[str, float]]: ...

    @abstractmethod
    def rebuild(self, embeddings: dict[str, list[float]]) -> None: ...

    @abstractmethod
    def save(self, directory: Path) -> None: ...

    @classmethod
    @abstractmethod
    def load(cls, directory: Path) -> VectorIndex: ...


class PythonVectorIndex(VectorIndex):
    """Brute-force cosine search — zero dependencies."""

    backend = "python"

    def __init__(self) -> None:
        self._vectors: dict[str, list[float]] = {}

    def clear(self) -> None:
        self._vectors.clear()

    def upsert(self, item_id: str, vector: list[float]) -> None:
        self._vectors[item_id] = normalize(vector)

    def rebuild(self, embeddings: dict[str, list[float]]) -> None:
        self._vectors = {k: normalize(v) for k, v in embeddings.items()}

    def search(self, query: list[float], k: int, min_score: float) -> list[tuple[str, float]]:
        q = normalize(query)
        scored: list[tuple[str, float]] = []
        for item_id, vec in self._vectors.items():
            sim = sum(a * b for a, b in zip(q, vec))
            if sim >= min_score:
                scored.append((item_id, sim))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:k]

    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "python_vectors.json").write_text(
            json.dumps(self._vectors),
            encoding="utf-8",
        )
        (directory / "backend.txt").write_text("python", encoding="utf-8")

    @classmethod
    def load(cls, directory: Path) -> PythonVectorIndex:
        idx = cls()
        path = directory / "python_vectors.json"
        if path.exists():
            idx._vectors = json.loads(path.read_text(encoding="utf-8"))
        return idx


class NumpyVectorIndex(VectorIndex):
    """numpy matmul search — fast enough for medium colonies."""

    backend = "numpy"

    def __init__(self, dim: int = EMBED_DIM) -> None:
        if not HAS_NUMPY:
            raise RuntimeError("numpy not installed")
        self.dim = dim
        self._ids: list[str] = []
        self._matrix: Any = None

    def clear(self) -> None:
        self._ids = []
        self._matrix = None

    def upsert(self, item_id: str, vector: list[float]) -> None:
        vec = normalize(vector)
        if item_id in self._ids:
            row = self._ids.index(item_id)
            self._matrix[row] = vec
        else:
            self._ids.append(item_id)
            row = np.array([vec], dtype=np.float32)
            self._matrix = row if self._matrix is None else np.vstack([self._matrix, row])

    def rebuild(self, embeddings: dict[str, list[float]]) -> None:
        self._ids = list(embeddings.keys())
        if not self._ids:
            self._matrix = None
            return
        self._matrix = np.array(
            [normalize(embeddings[i]) for i in self._ids],
            dtype=np.float32,
        )

    def search(self, query: list[float], k: int, min_score: float) -> list[tuple[str, float]]:
        if self._matrix is None or not self._ids:
            return []
        q = np.array(normalize(query), dtype=np.float32)
        scores = self._matrix @ q
        pairs = [(self._ids[i], float(scores[i])) for i in range(len(self._ids))]
        pairs = [(i, s) for i, s in pairs if s >= min_score]
        pairs.sort(key=lambda x: x[1], reverse=True)
        return pairs[:k]

    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        np.save(directory / "matrix.npy", self._matrix)
        (directory / "ids.json").write_text(json.dumps(self._ids), encoding="utf-8")
        (directory / "backend.txt").write_text("numpy", encoding="utf-8")

    @classmethod
    def load(cls, directory: Path) -> NumpyVectorIndex:
        idx = cls()
        ids_path = directory / "ids.json"
        matrix_path = directory / "matrix.npy"
        if ids_path.exists():
            idx._ids = json.loads(ids_path.read_text(encoding="utf-8"))
        if matrix_path.exists():
            idx._matrix = np.load(matrix_path)
        return idx


class FaissVectorIndex(VectorIndex):
    """FAISS IndexFlatIP — L2-normalized cosine similarity."""

    backend = "faiss"

    def __init__(self, dim: int = EMBED_DIM) -> None:
        if not HAS_FAISS or not HAS_NUMPY:
            raise RuntimeError("faiss and numpy required")
        self.dim = dim
        self._ids: list[str] = []
        self._index = faiss.IndexFlatIP(dim)

    def clear(self) -> None:
        self._ids = []
        self._index = faiss.IndexFlatIP(self.dim)

    def upsert(self, item_id: str, vector: list[float]) -> None:
        embeddings = {i: self._get_vector(i) for i in self._ids}
        embeddings[item_id] = vector
        self.rebuild(embeddings)

    def _get_vector(self, item_id: str) -> list[float]:
        if item_id not in self._ids:
            return [0.0] * self.dim
        row = self._ids.index(item_id)
        return self._index.reconstruct(row).tolist()

    def rebuild(self, embeddings: dict[str, list[float]]) -> None:
        self.clear()
        if not embeddings:
            return
        self._ids = list(embeddings.keys())
        matrix = np.array(
            [normalize(embeddings[i]) for i in self._ids],
            dtype=np.float32,
        )
        faiss.normalize_L2(matrix)
        self._index.add(matrix)

    def search(self, query: list[float], k: int, min_score: float) -> list[tuple[str, float]]:
        if not self._ids:
            return []
        q = np.array([normalize(query)], dtype=np.float32)
        faiss.normalize_L2(q)
        scores, indices = self._index.search(q, min(k, len(self._ids)))
        out: list[tuple[str, float]] = []
        for idx, score in zip(indices[0], scores[0]):
            if idx < 0:
                continue
            sim = float(score)
            if sim >= min_score:
                out.append((self._ids[idx], sim))
        return out

    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self._index, str(directory / "index.faiss"))
        (directory / "ids.json").write_text(json.dumps(self._ids), encoding="utf-8")
        (directory / "backend.txt").write_text("faiss", encoding="utf-8")

    @classmethod
    def load(cls, directory: Path) -> FaissVectorIndex:
        idx = cls()
        index_path = directory / "index.faiss"
        ids_path = directory / "ids.json"
        if index_path.exists():
            idx._index = faiss.read_index(str(index_path))
        if ids_path.exists():
            idx._ids = json.loads(ids_path.read_text(encoding="utf-8"))
        return idx


def create_index(prefer_faiss: bool = False) -> VectorIndex:
    if prefer_faiss and HAS_FAISS and HAS_NUMPY:
        return FaissVectorIndex()
    if HAS_NUMPY:
        return NumpyVectorIndex()
    return PythonVectorIndex()


def load_index(directory: Path, prefer_faiss: bool = False) -> VectorIndex:
    backend_path = directory / "backend.txt"
    if backend_path.exists():
        backend = backend_path.read_text(encoding="utf-8").strip()
        if backend == "faiss" and HAS_FAISS:
            return FaissVectorIndex.load(directory)
        if backend == "numpy" and HAS_NUMPY:
            return NumpyVectorIndex.load(directory)
        return PythonVectorIndex.load(directory)
    return create_index(prefer_faiss=prefer_faiss)