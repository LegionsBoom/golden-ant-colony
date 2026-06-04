"""Embedding provider — Ollama API with deterministic hash fallback."""

from __future__ import annotations

import json
import math
import os
import urllib.error
import urllib.request
from typing import Any

from config import EMBED_DIM, OLLAMA_EMBED_MODEL, OLLAMA_HOST


def _hash_embed(text: str, dim: int = EMBED_DIM) -> list[float]:
    vec = [0.0] * dim
    for i, ch in enumerate(text.encode("utf-8")):
        vec[i % dim] += float(ch) / 255.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class EmbeddingProvider:
    def __init__(
        self,
        host: str = OLLAMA_HOST,
        model: str = OLLAMA_EMBED_MODEL,
        use_ollama: bool = True,
    ) -> None:
        self.host = host.rstrip("/")
        self.model = model
        self.use_ollama = use_ollama
        self._available: bool | None = None
        self.backend = "hash"
        self.stats = {"ollama": 0, "hash": 0, "errors": 0}

    def available(self) -> bool:
        if not self.use_ollama:
            return False
        if self._available is not None:
            return self._available
        try:
            req = urllib.request.Request(f"{self.host}/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=3) as resp:
                self._available = resp.status == 200
        except (urllib.error.URLError, TimeoutError, OSError):
            self._available = False
        if self._available:
            self.backend = "ollama"
        return self._available

    def embed(self, text: str) -> list[float]:
        if self.use_ollama and self.available():
            vec = self._ollama_embed(text)
            if vec:
                self.stats["ollama"] += 1
                return vec
            self.stats["errors"] += 1
        self.stats["hash"] += 1
        return _hash_embed(text)

    def _ollama_embed(self, text: str) -> list[float] | None:
        try:
            body = json.dumps({"model": self.model, "prompt": text}).encode("utf-8")
            req = urllib.request.Request(
                f"{self.host}/api/embeddings",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            emb = data.get("embedding")
            if isinstance(emb, list) and emb:
                return _normalize_list(emb)
        except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError, KeyError):
            return None
        return None


def _normalize_list(vec: list[Any]) -> list[float]:
    floats = [float(x) for x in vec]
    norm = math.sqrt(sum(v * v for v in floats)) or 1.0
    return [v / norm for v in floats]