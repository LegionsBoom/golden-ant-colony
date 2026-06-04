# Phase 2 — LLM production path

## Features

- **Structured patches** — `schemas/*.schema.json` + `core/patch_validate.py`
- **Story LLM** — `OllamaClient.propose_paragraph()`
- **Retries** — `LLM_MAX_RETRIES` (default 2) per patch attempt
- **Token budget** — `LLM_TOKEN_BUDGET_PER_TICK` (default 12000), reset each tick
- **Guardian gate** — invalid schema → reject before approve
- **Metrics** — `llm_attempt`, `llm_fallback`, `run_end` with token stats

## Run

```powershell
$env:OLLAMA_HOST = "http://localhost:11434"
ollama pull qwen2.5:0.5b

python run_colony.py --reset --task schedule --llm
python run_colony.py --reset --task story --llm
```

Without Ollama, builders fall back to heuristic (`heuristic-fallback` when `--llm` set).

## Validation chain

```
LLM output → parser → validate_patch → validate_patch_for_artifact
  → domain.patch_improves → commit_patch → guardian schema check
```

Invalid output never mutates `workspace/artifact/*.json`.