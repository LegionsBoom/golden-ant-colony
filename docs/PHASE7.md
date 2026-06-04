# Phase 7 — Code domain + CI

Third **DomainPlugin** harness: implement stub Python modules in a shared artifact (`workspace/artifact/code.json`) — same THINKER / BUILDER / GUARDIAN loop, no direct messaging.

## Artifact

```json
{
  "project": "colony-utils",
  "files": [{"id": "F1", "module": "math_utils"}, ...],
  "contents": {"F1": "def add(...): raise NotImplementedError\n..."}
}
```

## Quality Q(δ)

Per file `F1`–`F5`: `exec` source in a sandbox namespace and run unit checks. Pressure stays high until tests pass.

## Patches

```json
{
  "region": "F1",
  "contents": {"F1": "def add(a,b): return a+b\n..."},
  "mode": "heuristic"
}
```

Validated by `core/patch_validate.py` and `schemas/code_patch.schema.json`.

## Run

```powershell
python run_colony.py --reset --task code
python scripts/test_phase7.py
python scripts/regression.py
```

## CI

GitHub Actions workflow `.github/workflows/ci.yml` runs phase tests + regression on push/PR.

## Next (Phase 8)

- LLM code patches via Ollama (structured output)
- Network transport for `merge_doc.json` sync
- Export solved `contents` to `fixtures/code_project/` on disk