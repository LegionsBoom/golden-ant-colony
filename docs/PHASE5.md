# Phase 5 — Benchmarks & ablations

Govcraft-style comparison: **stigmergy + pressure field** vs **conversation baseline** (broadcast proposals, no shared field, no atomic claims).

## Metrics

| Metric | Meaning |
|--------|---------|
| `solve_rate` | Fraction of runs that reach `is_solved` within tick budget |
| `mean_ticks` | Mean ticks/rounds among solved runs |
| `direct_messages` | 0 for colony (no agent-to-agent channel); N×agents×rounds for conversation |
| `coordination_efficiency` | `(progress × solve_rate) / (messages + 1)` |
| `efficiency_index` | 0–100 composite for cross-mode comparison |
| `relative_uplift` | `(stigmergy_idx − conversation_idx) / conversation_idx` |

## Conditions

| ID | Description |
|----|-------------|
| `stigmergy_full` | Pressure field + CRDT + event decay + milestone Git |
| `stigmergy_no_field` | Domain Q only (no vector/scalar sensing) |
| `stigmergy_no_crdt` | No CRDT op-log or event decay |
| `stigmergy_no_git` | No milestone commits |
| `stigmergy_minimal` | Files only, no field/CRDT/Git |
| `conversation` | Multi-agent broadcast baseline |

## Run

```powershell
cd "C:\Users\k-nolan2\Desktop\Fun\Ant Colony\golden-ant-colony"

# Quick smoke (~30s)
python experiments/run_benchmark.py --quick

# Full schedule benchmark (5 runs × 6 conditions)
python experiments/run_benchmark.py --domain schedule --runs 5 --ticks 25

# Both domains
python experiments/run_benchmark.py --domain both --runs 3

python scripts/test_phase5.py
```

## Outputs

`results/{timestamp}/`

- `benchmark.json` — full payload + comparison
- `runs.csv` — per-trial rows
- `summary.csv` — per-condition aggregates

## API

```python
from core.run_session import RunConfig, run_colony_session
from experiments.baselines import run_conversation_schedule

run_colony_session("stigmergy_full", RunConfig(domain="schedule", max_ticks=25))
run_conversation_schedule(max_rounds=25)
```

## Next

See `docs/PHASE6.md` for merge CRDT coordination.