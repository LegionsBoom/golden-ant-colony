# Colony tick loop

One **tick** = sync → decay → each agent acts → persist pheromone field.

## Order per tick

```
1. git.pull_latest()          # optional Git sync
2. git.release_stale()        # reclaim timed-out claims
3. field.apply_decay()        # φ⁻¹ on all pressure
4. scalar.global_decay()      # scalar trail evaporation

For each agent (THINKER → BUILDER-* → GUARDIAN):
5. agent.tick(ctx)

6. field.save()               # FAISS / numpy / python index + field.json
```

## Agent responsibilities

| Agent | Reads | Writes |
|-------|-------|--------|
| THINKER | `measure_quality(artifact)`, queue | `shared/queue.json`, pheromone deposits |
| BUILDER | local `sense_local()`, queue | artifact patch, `reviews/pending/`, events |
| GUARDIAN | pending reviews, artifact | `reviews/approved/` or `rejected/`, events |

## Pressure rule

```
P(t+1) = φ⁻¹ · P(t) + β · Q(δ)
```

`Q(δ)` is domain-specific (`tasks/schedule_domain.py`, `tasks/story_domain.py`).

## Files touched

| Path | Role |
|------|------|
| `shared/queue.json` | Task queue |
| `shared/active.json` | Claimed tasks |
| `shared/knowledge.jsonl` | Lessons (append-only) |
| `workspace/artifact/*.json` | Shared artifact (schedule or story) |
| `workspace/pheromone/` | Vector index + pressure metadata |
| `workspace/events/*.jsonl` | Stigmergic event log |
| `workspace/locks/` | Atomic claim locks |
| `workspace/metrics.jsonl` | Run metrics |

## Domain swap

```powershell
python run_colony.py --task schedule --reset
python run_colony.py --task story --reset
```

Same agents; different `DomainPlugin` (artifact + quality function).

## Regression

```powershell
python scripts/regression.py
```