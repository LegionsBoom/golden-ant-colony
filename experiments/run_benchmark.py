#!/usr/bin/env python3
"""
Phase 5 benchmark harness — Govcraft-style scheduling comparison.

Runs stigmergy ablations vs conversation baseline, writes results/ summaries.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments.ablations import ABLATIONS, CONVERSATION_CONDITION
from experiments.baselines import run_conversation_schedule, run_conversation_story
from experiments.metrics import compare_to_baseline, summarize_condition
from core.run_session import RunConfig, run_colony_session

RESULTS_DIR = ROOT / "results"


def run_one(condition: str, domain: str, cfg: RunConfig, seed: int) -> dict:
    cfg = RunConfig(
        domain=domain,
        max_ticks=cfg.max_ticks,
        poll_s=cfg.poll_s,
        reset=True,
        use_llm=cfg.use_llm,
        use_faiss=cfg.use_faiss,
        use_embed=cfg.use_embed,
        git_milestones=cfg.git_milestones,
        crdt=cfg.crdt,
        event_decay=cfg.event_decay,
        use_pressure_field=cfg.use_pressure_field,
        quiet=True,
    )
    if condition == CONVERSATION_CONDITION:
        if domain == "schedule":
            return run_conversation_schedule(max_rounds=cfg.max_ticks, seed=seed).to_dict()
        return run_conversation_story(max_rounds=cfg.max_ticks, seed=seed).to_dict()

    result = run_colony_session(condition, cfg)
    row = result.to_dict()
    row["seed"] = seed
    return row


def write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    keys = sorted({k for r in rows for k in r.keys()})
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Golden Ant Colony benchmark")
    parser.add_argument(
        "--domain",
        default="schedule",
        choices=["schedule", "story", "code", "both"],
    )
    parser.add_argument("--runs", type=int, default=5, help="Trials per condition")
    parser.add_argument("--ticks", type=int, default=25, help="Max ticks / conversation rounds")
    parser.add_argument(
        "--conditions",
        nargs="*",
        default=None,
        help="Subset of conditions (default: all ablations + conversation)",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Fast smoke: 2 runs, schedule only, 3 conditions",
    )
    args = parser.parse_args()

    if args.quick:
        args.runs = 2
        args.domain = "schedule"
        args.conditions = ["stigmergy_full", "stigmergy_no_field", "conversation"]

    if args.domain == "both":
        domains = ["schedule", "story", "code"]
    else:
        domains = [args.domain]
    conditions = args.conditions or list(ABLATIONS.keys()) + [CONVERSATION_CONDITION]

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    out_dir = RESULTS_DIR / stamp
    out_dir.mkdir(parents=True, exist_ok=True)

    all_rows: list[dict] = []
    summaries = []

    for domain in domains:
        for cond in conditions:
            base_cfg = ABLATIONS.get(cond, RunConfig(domain=domain, max_ticks=args.ticks))
            cfg = RunConfig(
                domain=domain,
                max_ticks=args.ticks,
                poll_s=0.0,
                reset=True,
                use_pressure_field=base_cfg.use_pressure_field,
                git_milestones=base_cfg.git_milestones,
                crdt=base_cfg.crdt,
                event_decay=base_cfg.event_decay,
                quiet=True,
            )
            cond_rows = []
            for i in range(args.runs):
                row = run_one(cond, domain, cfg, seed=42 + i)
                cond_rows.append(row)
                all_rows.append(row)
            summary = summarize_condition(cond, domain, cond_rows)
            summaries.append(summary.to_dict())
            print(
                f"{domain:8} {cond:22} "
                f"solve={summary.solve_rate:.0%} "
                f"ticks={summary.mean_ticks:.1f} "
                f"msgs={summary.mean_messages:.0f} "
                f"idx={summary.efficiency_index:.1f}"
            )

    from experiments.metrics import ConditionSummary

    compare = {}
    for domain in domains:
        domain_summaries = [
            ConditionSummary(**{k: s[k] for k in ConditionSummary.__dataclass_fields__})
            for s in summaries
            if s["domain"] == domain
        ]
        cmp = compare_to_baseline(domain_summaries)
        if cmp:
            compare[domain] = cmp

    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "domains": domains,
        "conditions": conditions,
        "runs_per_condition": args.runs,
        "max_ticks": args.ticks,
        "runs": all_rows,
        "summaries": summaries,
        "comparison": compare,
    }

    (out_dir / "benchmark.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    write_csv(out_dir / "runs.csv", all_rows)
    write_csv(out_dir / "summary.csv", summaries)

    print(f"\nWrote {out_dir}")
    for dom, cmp in compare.items():
        print(
            f"  {dom}: stigmergy vs conversation uplift="
            f"{cmp.get('relative_uplift', 0):.1%} "
            f"(idx {cmp.get('target_efficiency_index')} vs {cmp.get('baseline_efficiency_index')})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())