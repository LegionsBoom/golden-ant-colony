#!/usr/bin/env python3
"""Merge a peer colony CRDT document into local workspace (Phase 6)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import ROOT as COLONY_ROOT, SHARED, WORKSPACE
from coordination import GitStigmergyLayer
from core.persistence import Phase4Persistence
from tasks.registry import get_domain


def main() -> int:
    parser = argparse.ArgumentParser(description="Merge peer merge_doc.json into local colony")
    parser.add_argument("peer_doc", type=Path, help="Path to peer crdt/merge_doc.json")
    parser.add_argument("--domain", default="schedule", choices=["schedule", "story", "code"])
    args = parser.parse_args()

    if not args.peer_doc.exists():
        print(f"Missing: {args.peer_doc}")
        return 1

    domain = get_domain(args.domain)
    persistence = Phase4Persistence(COLONY_ROOT, WORKSPACE, SHARED, merge_crdt=True)
    git = GitStigmergyLayer(domain=domain, persistence=persistence)
    persistence.hydrate_git(git)

    updates = persistence.merge_peer(args.peer_doc)
    persistence.hydrate_git(git)
    persistence.sync_materialized("merge_peer", git)

    print(f"Merged {updates} field(s) from {args.peer_doc}")
    print(f"  queue:  {len(git.queue)} tasks")
    print(f"  active: {len(git.active)} tasks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())