# Golden Ant Colony LLM v0.1

Hybrid stigmergic multi-agent system — no central controller, no direct messaging.

## Architecture

```mermaid
graph TD
    A[Shared Environment<br/>Vector Pheromone + File/Git Persistence] --> B[Persistent Layer<br/>COORDINATION.md style]
    A --> C[Dynamic Layer<br/>Pressure-Field Kernel]
    B --> D[shared/queue.json<br/>active.json<br/>knowledge.jsonl<br/>events/*.jsonl]
    C --> E[Pressure P with golden decay phi^-1]
    D & E --> F[THINKER / BUILDER-* / GUARDIAN]
    F --> G[Greedy Patch Proposals]
    G --> A
```

## Layout

```
golden-ant-colony/
├── run_colony.py           # Main loop
├── coordination.py         # GitStigmergyLayer
├── pressure_field.py       # GoldenPheromoneField + GoldenPressureField
├── config.py               # phi, beta, radii
├── agents/
│   ├── thinker.py
│   ├── builder.py
│   └── guardian.py
├── tasks/schedule.py       # Meeting-room demo
├── shared/                 # Durable queue + knowledge
└── workspace/              # Runtime artifact, events, pheromone (git-optional)
```

## Run

```powershell
cd "C:\Users\k-nolan2\Desktop\Fun\Ant Colony\golden-ant-colony"

# Scheduling harness (Govcraft)
python run_colony.py --reset --task schedule

# Story harness (generative)
python run_colony.py --reset --task story

# Regression (3 runs each domain)
python scripts/regression.py

# Phase 2 — LLM (schedule + story, schema-validated; see docs/PHASE2.md)
$env:OLLAMA_HOST = "http://localhost:11434"
ollama pull qwen2.5:0.5b
python run_colony.py --reset --task schedule --llm
python run_colony.py --reset --task story --llm
python scripts/test_patch_validate.py

pip install -r requirements.txt
python run_colony.py --reset --faiss

# Phase 3 — embeddings, fractal sense, snapshots (see docs/PHASE3.md)
python run_colony.py --reset --task schedule --embed --faiss
python scripts/test_phase3.py

# Phase 4 — milestone Git, CRDT op-log, event decay (see docs/PHASE4.md)
python run_colony.py --reset --task schedule
python scripts/test_phase4.py

# Phase 5 — benchmarks & ablations (see docs/PHASE5.md)
python experiments/run_benchmark.py --quick
python scripts/test_phase5.py

# Phase 6 — merge CRDT (see docs/PHASE6.md)
python run_colony.py --reset --task schedule
python scripts/test_phase6.py
python scripts/merge_peer_crdt.py path\to\peer\merge_doc.json

# Phase 7 — code domain + CI (see docs/PHASE7.md)
python run_colony.py --reset --task code
python scripts/test_phase7.py

# Phase 8 — LLM code, CRDT HTTP sync, fixture export (see docs/PHASE8.md)
python scripts/test_phase8.py
python scripts/crdt_sync_server.py --port 8765
python run_colony.py --reset --task code --llm

# Architecture diagram
python scripts/export_diagram.py
```

Phase 4 auto-initializes Git at project root on first milestone. Manual bootstrap:

```powershell
git init
git add shared workspace/artifact workspace/crdt
git commit -m "colony bootstrap"
```

## Upgrade path (from your brief)

| Stage | Environment |
|-------|-------------|
| Now | Vector pheromone + JSON + milestone Git + CRDT op-log |
| Now | Phase 7 `code` domain + GitHub Actions CI |
| Later | LLM code patches, network CRDT sync, distributed colonies |
| Vision | Fractal hierarchical phi-scaled fields |

## Pressure rule

```
P(t+1) = phi^-1 * P(t) + beta * Q(delta)
```

Agents query only local embedding neighborhoods (radius ~ phi), not full-repo pulls.