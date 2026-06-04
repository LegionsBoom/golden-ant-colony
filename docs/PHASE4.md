# Phase 4 — Durable coordination

Git is the **audit backbone**; the pressure field remains the **dynamic brain**. Phase 4 adds milestone-only Git, an append-only CRDT op-log, and event-sourced decay hints — without committing every tick.

## 4A — Milestone Git (`core/git_milestones.py`)

Commits run only on coordination milestones:

| Event | When |
|-------|------|
| `TASK_CREATED` | THINKER enqueues work |
| `TASK_CLAIMED` | BUILDER atomic claim |
| `TASK_SUBMITTED` | Patch accepted to pending review |
| `TASK_DONE` | Task leaves active set |
| `REVIEW_APPROVED` / `REVIEW_REJECTED` | GUARDIAN decision |
| `PATCH_REJECTED` | Schema / monotonic reject |
| `SYSTEM_COMPLETE` | Domain solved (+ explicit solve commit) |

Repo root: **project root** (`golden-ant-colony/`), so `shared/queue.json` and `workspace/artifact/` are versioned together.

Runtime locks and pending reviews stay gitignored.

## 4B — CRDT op-log (`core/crdt_store.py`)

Append-only `workspace/crdt/ops.jsonl` records materialized-view updates:

- `set_queue`, `set_active`, `set_artifact`
- `event` — mirrors COORDINATION.md event types

`replay()` rebuilds last-known queue/active/artifact for audit. JSON files remain the hot path; the log is the upgrade path toward multi-writer merge (Automerge / Yjs later).

## 4C — Event decay (`core/event_decay.py`)

`workspace/crdt/decay_state.json` holds φ-decayed weights per task/region key. Each tick:

1. Global φ decay on weights
2. Top-hot keys feed **scalar** pressure hints (`GoldenPressureField.update`)

Complements vector pheromone decay — slow evaporation from the event stream.

## Facade (`core/persistence.py`)

`Phase4Persistence` wires 4A+4B+4C into `GitStigmergyLayer` via `emit_event` and `_after_mutate`.

## Run

```powershell
python run_colony.py --reset --task schedule
python run_colony.py --reset --task story

# Disable slices
python run_colony.py --reset --no-git-milestones
python run_colony.py --reset --no-crdt --no-event-decay

python scripts/test_phase4.py
python scripts/regression.py
```

## Outputs

| Path | Role |
|------|------|
| `.git/` (project root) | Milestone commits only |
| `workspace/crdt/ops.jsonl` | Op-log |
| `workspace/crdt/head.json` | Last seq |
| `workspace/crdt/decay_state.json` | Event decay weights |
| `workspace/events/*.jsonl` | Human-readable audit (unchanged) |

## Next

See `docs/PHASE5.md` for benchmarks and ablations.