# Phase 8 — LLM code, CRDT sync, fixture export

## 8A — LLM code patches

Builders call `OllamaClient.propose_code_module()` when `--llm` and `--task code`:

- Prompt includes stub source + per-file test spec
- Parser rejects `NotImplementedError` and runs `exec` tests before accept
- Falls back to heuristic `greedy_patch` if Ollama offline or parse fails

```powershell
ollama pull qwen2.5:0.5b
python run_colony.py --reset --task code --llm
```

## 8B — CRDT network sync

Stdlib HTTP transport for `merge_doc.json`:

```powershell
# Terminal A — colony A
python scripts/crdt_sync_server.py --port 8765

# Terminal B — pull remote into local workspace
python scripts/crdt_sync_client.py http://127.0.0.1:8765 pull

# Or push local state to remote
python scripts/crdt_sync_client.py http://127.0.0.1:8765 push
```

Endpoints: `GET/POST /crdt` — POST merges via LWW `merge_blob`.

## 8C — Export solved code

On `code` domain solve, modules are written to:

```
fixtures/code_project/{module}.py
fixtures/code_project/manifest.json
```

## Run

```powershell
python scripts/test_phase8.py
python run_colony.py --reset --task code
```

## Next (Phase 9)

- Web UI / dashboard for pressure field + queue
- Authenticated CRDT sync (tokens)
- Multi-colony benchmark with networked merge