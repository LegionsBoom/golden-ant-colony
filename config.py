"""Golden Ant Colony — central configuration."""

import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SHARED = ROOT / "shared"
WORKSPACE = ROOT / "workspace"
PHEROMONE_STORE = ROOT / "workspace" / "pheromone"

PHI = (1.0 + math.sqrt(5.0)) / 2.0
PHI_INV = 1.0 / PHI  # ≈ 0.618 golden decay

BETA = 0.42  # deposit strength in P ← φ⁻¹·P + β·Q
SENSE_RADIUS = PHI  # fractal local query radius (similarity threshold)
EMBED_DIM = 32
POLL_SECONDS = 0.5
MAX_TICKS = 40
LOCK_STALE_MS = 2 * 60 * 60 * 1000
TASK_TIMEOUT_MS = 4 * 60 * 60 * 1000

# Ollama (set OLLAMA_HOST / OLLAMA_MODEL env vars)
OLLAMA_HOST = "http://localhost:11434"
OLLAMA_MODEL = "qwen2.5:0.5b"
OLLAMA_TIMEOUT_S = 60.0

# Phase 2 — LLM production
LLM_MAX_RETRIES = 2
LLM_TOKEN_BUDGET_PER_TICK = 12_000
LLM_MAX_TOKENS_PER_CALL = 4_000

# Phase 3 — pheromone field v2
OLLAMA_EMBED_MODEL = "nomic-embed-text"
FRACTAL_LEVELS = 3
SNAPSHOT_INTERVAL = 5

# Phase 4 — durable coordination (on by default)
PHASE4_GIT_MILESTONES = True
PHASE4_CRDT = True
PHASE4_EVENT_DECAY = True

# Phase 6 — merge CRDT (LWW; native Automerge if `pip install automerge` + Rust)
PHASE6_MERGE_CRDT = True