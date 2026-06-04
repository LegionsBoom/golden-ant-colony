#!/usr/bin/env python3
"""
Golden Ant Colony LLM — unified hybrid prototype.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from agents import create_agents  # noqa: E402
from config import (  # noqa: E402
    MAX_TICKS,
    OLLAMA_MODEL,
    PHASE4_CRDT,
    PHASE4_EVENT_DECAY,
    PHASE4_GIT_MILESTONES,
    PHASE6_MERGE_CRDT,
    PHI,
    PHI_INV,
    POLL_SECONDS,
    PHEROMONE_STORE,
    ROOT,
    SHARED,
    SNAPSHOT_INTERVAL,
    WORKSPACE,
)
from coordination import GitStigmergyLayer, Task  # noqa: E402
from core.domain import ColonyContext  # noqa: E402
from core.metrics import ColonyMetrics  # noqa: E402
from core.persistence import Phase4Persistence  # noqa: E402
from core.code_export import export_code_artifact  # noqa: E402
from core.snapshots import write_snapshot  # noqa: E402
from core.token_budget import TokenBudget  # noqa: E402
from llm.embeddings import EmbeddingProvider  # noqa: E402
from llm.ollama import OllamaClient, OllamaConfig  # noqa: E402
from pressure_field import GoldenPheromoneField, GoldenPressureField  # noqa: E402
from tasks.registry import DEFAULT_DOMAIN, get_domain  # noqa: E402


class GoldenAntColony:
    def __init__(
        self,
        domain_name: str = DEFAULT_DOMAIN,
        use_llm: bool = False,
        use_faiss: bool = False,
        use_embed: bool = False,
        *,
        git_milestones: bool = PHASE4_GIT_MILESTONES,
        crdt: bool = PHASE4_CRDT,
        event_decay: bool = PHASE4_EVENT_DECAY,
        merge_crdt: bool = PHASE6_MERGE_CRDT,
    ) -> None:
        self.domain = get_domain(domain_name)
        self.persistence = Phase4Persistence(
            ROOT,
            WORKSPACE,
            SHARED,
            git_milestones=git_milestones,
            crdt=crdt,
            event_decay=event_decay,
            merge_crdt=merge_crdt,
        )
        self.persistence.ensure_repo()
        self.git = GitStigmergyLayer(domain=self.domain, persistence=self.persistence)
        self.persistence.hydrate_git(self.git)
        embedder = EmbeddingProvider(use_ollama=use_embed)
        self.field = GoldenPheromoneField(
            use_faiss=use_faiss,
            embedder=embedder,
        )
        self.scalar = GoldenPressureField()
        self.use_llm = use_llm
        self.token_budget = TokenBudget()
        self.ollama = (
            OllamaClient(OllamaConfig.from_env(), budget=self.token_budget) if use_llm else None
        )
        self.agents = create_agents(use_llm=use_llm, ollama=self.ollama)
        self.ctx = ColonyContext(
            git=self.git,
            field=self.field,
            scalar=self.scalar,
            domain=self.domain,
        )
        self.metrics = ColonyMetrics()

    def tick(self) -> list[tuple[str, str]]:
        if self.ollama:
            self.token_budget.reset_tick()
        self.git.pull_latest()
        self.git.release_stale()
        self.field.apply_decay()
        self.scalar.global_decay()
        self.persistence.tick_decay(self.scalar)

        results: list[tuple[str, str]] = []
        for agent in self.agents:
            action = agent.tick(self.ctx)
            results.append((agent.id, action))
        self.field.save()
        return results

    def maybe_snapshot(self, tick: int, solved: bool) -> Path | None:
        if not solved and tick % SNAPSHOT_INTERVAL != 0:
            return None
        return write_snapshot(
            domain=self.domain.name,
            artifact=self.git.load_artifact(),
            artifact_file=self.domain.artifact_file,
            pheromone_dir=PHEROMONE_STORE,
            tick=tick,
            solved=solved,
        )


def bootstrap(domain_name: str, reset: bool) -> None:
    domain = get_domain(domain_name)
    if reset:
        if WORKSPACE.exists():
            shutil.rmtree(WORKSPACE, ignore_errors=True)
        for name in ("queue.json", "active.json"):
            f = SHARED / name
            f.unlink(missing_ok=True)
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    git = GitStigmergyLayer(domain=domain)
    artifact_path = git.artifact_path
    if not artifact_path.exists():
        git.save_artifact(domain.default_artifact())
    if not git.queue:
        artifact = git.load_artifact()
        pressures = domain.measure_quality(artifact)
        tasks = [
            domain.make_task(rid, pressures[rid])
            for rid in domain.regions_needing_work(artifact)
        ] or [
            domain.make_task(rid, 0.5)
            for rid, _ in sorted(pressures.items(), key=lambda x: -x[1])[:5]
        ]
        git.seed_queue(tasks)


def main() -> None:
    parser = argparse.ArgumentParser(description="Golden Ant Colony LLM")
    parser.add_argument("--reset", action="store_true", help="Clear workspace")
    parser.add_argument("--task", default=DEFAULT_DOMAIN, choices=["schedule", "story", "code"])
    parser.add_argument("--ticks", type=int, default=MAX_TICKS)
    parser.add_argument("--poll", type=float, default=POLL_SECONDS)
    parser.add_argument("--once", action="store_true", help="Single tick then exit")
    parser.add_argument("--llm", action="store_true", help="Use Ollama for builders")
    parser.add_argument("--model", default=OLLAMA_MODEL, help="Ollama model name")
    parser.add_argument("--faiss", action="store_true", help="Use FAISS vector index")
    parser.add_argument("--embed", action="store_true", help="Use Ollama embeddings API")
    parser.add_argument(
        "--no-git-milestones",
        action="store_true",
        help="Disable Phase 4 milestone Git commits in workspace/",
    )
    parser.add_argument("--no-crdt", action="store_true", help="Disable Phase 4 CRDT op-log")
    parser.add_argument(
        "--no-event-decay",
        action="store_true",
        help="Disable Phase 4 event-sourced decay hints",
    )
    parser.add_argument(
        "--no-merge-crdt",
        action="store_true",
        help="Disable Phase 6 LWW merge CRDT document",
    )
    parser.add_argument(
        "--merge-peer",
        type=str,
        default=None,
        help="Path to peer workspace/crdt/merge_doc.json to merge before run",
    )
    args = parser.parse_args()

    bootstrap(args.task, args.reset)
    colony = GoldenAntColony(
        domain_name=args.task,
        use_llm=args.llm,
        use_faiss=args.faiss,
        use_embed=args.embed,
        git_milestones=not args.no_git_milestones,
        crdt=not args.no_crdt,
        event_decay=not args.no_event_decay,
        merge_crdt=not args.no_merge_crdt,
    )
    if args.merge_peer:
        colony.persistence.merge_peer(Path(args.merge_peer))
        colony.persistence.hydrate_git(colony.git)
    if args.llm and colony.ollama:
        colony.ollama.config.model = args.model

    print("Golden Ant Colony LLM (hybrid stigmergy + pressure fields)")
    print(f"  domain:    {args.task}")
    print(f"  phi^-1:    {PHI_INV:.6f}  phi: {PHI:.6f}")
    print(f"  workspace: {WORKSPACE}")
    print(
        f"  phase4:    git={not args.no_git_milestones} crdt={not args.no_crdt} "
        f"decay={not args.no_event_decay} merge={not args.no_merge_crdt} "
        f"({colony.persistence.merge.backend})"
    )
    print(f"  vector:    {colony.field.backend}")
    if args.embed:
        print(f"  embed:     {colony.field.embedder.backend}")
    if args.llm and colony.ollama:
        status = "online" if colony.ollama.available() else "offline (heuristic fallback)"
        print(f"  ollama:    {colony.ollama.config.host} [{status}]")
    print()

    all_actions: list[tuple[str, str]] = []
    solved = False
    ticks_ran = 0
    last_snapshot: Path | None = None
    for t in range(args.ticks):
        ticks_ran = t + 1
        results = colony.tick()
        all_actions.extend(results)
        artifact = colony.git.load_artifact()
        done, total = colony.domain.progress(artifact)
        solved = colony.domain.is_solved(artifact)
        trail = ", ".join(f"{aid}:{act}" for aid, act in results)
        print(f"tick {t:02d} | {done}/{total} | solved={solved} | {trail}")
        snap = colony.maybe_snapshot(t + 1, solved)
        if snap:
            last_snapshot = snap
            print(f"  snapshot → {snap.name}")
        if solved:
            colony.persistence.commit_solve(args.task, t + 1)
            colony.persistence.sync_materialized("system", colony.git)
            if args.task == "code":
                exported = export_code_artifact(artifact)
                print(f"  exported → {exported}")
            print(f"\n{args.task} solved.")
            break
        if args.once:
            break
        time.sleep(args.poll)
    else:
        if not solved:
            print("\nStopped before solve — increase --ticks or run again.")

    llm_stats = colony.ollama.stats if colony.ollama else {}
    budget_snap = colony.token_budget.snapshot() if args.llm else {}
    colony.metrics.log(
        "run_end",
        domain=args.task,
        ticks=ticks_ran,
        solved=solved,
        progress=str(colony.domain.progress(colony.git.load_artifact())),
        vector_backend=colony.field.backend,
        use_llm=args.llm,
        use_embed=args.embed,
        llm_stats=llm_stats,
        embed_stats=colony.field.embedder.stats,
        token_budget=budget_snap,
        patches=sum(1 for _, a in all_actions if a.startswith("patch:")),
        deposits=sum(1 for _, a in all_actions if "patch:" in a),
        last_snapshot=str(last_snapshot) if last_snapshot else None,
        phase4_git_commits=colony.persistence.git_commits,
        phase4_crdt_seq=colony.persistence.crdt.seq,
        phase6_merge_clock=colony.persistence.merge.clock,
        phase6_merge_backend=colony.persistence.merge.backend,
    )

    print(f"\nArtifact: {colony.git.artifact_path}")
    print(f"Pheromone: {PHEROMONE_STORE}")
    print(f"Events:    {WORKSPACE / 'events'}")
    print(f"CRDT ops:  {WORKSPACE / 'crdt' / 'ops.jsonl'}")
    print(f"Git:       {ROOT / '.git'} ({colony.persistence.git_commits} milestone commits)")
    print(f"Metrics:   {WORKSPACE / 'metrics.jsonl'}")
    if last_snapshot:
        print(f"Snapshot:  {last_snapshot}")


if __name__ == "__main__":
    main()