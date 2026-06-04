#!/usr/bin/env python3
"""Phase 0 regression — both domains must solve within tick budget."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "run_colony.py"
MAX_TICKS = 25
RUNS_PER_DOMAIN = 3


def run_once(domain: str) -> tuple[bool, str]:
    proc = subprocess.run(
        [
            sys.executable,
            str(RUN),
            "--reset",
            "--task",
            domain,
            "--ticks",
            str(MAX_TICKS),
            "--poll",
            "0",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    out = proc.stdout + proc.stderr
    solved = "solved." in out or "solved=True" in out and "solved=False" not in out.split("solved=True")[0]
    # reliable check
    solved = f"{domain} solved." in out
    return solved, out


def main() -> int:
    failures = []
    for domain in ("schedule", "story", "code"):
        wins = 0
        for i in range(RUNS_PER_DOMAIN):
            ok, out = run_once(domain)
            if ok:
                wins += 1
            else:
                failures.append((domain, i, out[-800:]))
        print(f"{domain}: {wins}/{RUNS_PER_DOMAIN} solved")
        if wins < RUNS_PER_DOMAIN:
            print(f"  FAIL — need {RUNS_PER_DOMAIN}/{RUNS_PER_DOMAIN}")

    if failures:
        print("\n--- failure excerpt ---")
        for domain, run_i, excerpt in failures[:2]:
            print(f"[{domain} run {run_i}]\n{excerpt}")
        return 1
    print("\nAll regression runs passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())