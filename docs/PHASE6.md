# Phase 6 — Merge CRDT coordination

Multi-writer merge for `queue`, `active`, and `artifact` — the upgrade path from Phase 4’s append-only op-log.

## Backends

| Backend | When |
|---------|------|
| `merge_lww` | Default — pure Python LWW registers + event union (no Rust) |
| `automerge` | If `pip install automerge` succeeds (requires Rust/Cargo) |
| `disabled` | `--no-merge-crdt` |

Both backends persist `workspace/crdt/merge_doc.json`. Native Automerge also writes `automerge.bin`.

## Semantics

- **queue / active / artifact**: last-writer-wins by `(lamport_clock, agent_id)`
- **events**: append-only union by event id (no agent-to-agent channel)
- **Materialized JSON** (`shared/`, `workspace/artifact/`) — hot path at runtime
- **merge_doc.json** — authoritative on hydrate and after each `_after_mutate`

## Multi-colony merge

```powershell
# Colony A ran and wrote workspace/crdt/merge_doc.json
python scripts/merge_peer_crdt.py path\to\colonyB\workspace\crdt\merge_doc.json

# Or inline before a run
python run_colony.py --merge-peer path\to\peer\merge_doc.json --reset --task schedule
```

## Run

```powershell
python run_colony.py --reset --task schedule
python scripts/test_phase6.py
python scripts/regression.py
```

## Optional native Automerge

```powershell
# Requires Rust: https://rustup.rs/
pip install automerge
```

## Flags

- `--no-merge-crdt` — op-log only (Phase 4 behavior)
- `--merge-peer PATH` — merge remote document before tick loop

## Next (Phase 7)

- Third domain: `code` (repo patches as artifact)
- CI on GitHub Actions
- Network sync transport for `merge_doc.json` blobs