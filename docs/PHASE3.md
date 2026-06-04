# Phase 3 — Pheromone field v2

## Features

### Real embeddings
- `llm/embeddings.py` — Ollama `/api/embeddings` (default `nomic-embed-text`)
- Fallback: deterministic hash vectors
- Run: `python run_colony.py --embed`

### Fractal φ-scaled sensing
- **L0** `L0:task:{id}` — task-level (local radius)
- **L1** `L1:region:{id}` — region zoom (radius × φ)
- `field.combined_local_pressure(task, region_id)` merges L0+L1
- `field.sense_fractal(query, level=0|1)`

### Deposit on accept only
- Removed pre-commit `deposit_trace` from builders
- `field.deposit_on_accept(...)` runs **after** `commit_patch` succeeds
- THINKER uses `index_trace` + `sync_pressures_from_quality` (no false reinforcement)

### Snapshots
- `workspace/snapshots/{timestamp}_tNNN_{domain}/`
- Every `SNAPSHOT_INTERVAL` ticks (default 5) and on solve
- Contains artifact, pheromone index, meta.json

## Run

```powershell
python run_colony.py --reset --task schedule --faiss --embed
python run_colony.py --reset --task story --embed
```

## Read path vs write path

| Operation | Reads |
|-----------|--------|
| Sense pressure | Vector field only (fractal local) |
| Pick target | Domain Q(δ) on artifact (builders still load artifact to patch) |
| Apply patch | Full artifact write via GitStigmergyLayer |
| Audit | snapshots + events + optional Git |