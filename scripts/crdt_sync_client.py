#!/usr/bin/env python3
"""Pull or push merge_doc.json against a CRDT sync server (Phase 8)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import ROOT as COLONY_ROOT, SHARED, WORKSPACE
from coordination import GitStigmergyLayer
from core.crdt_sync import CrdtSyncError, fetch_merge_doc, load_local_merge_doc, push_merge_doc
from core.persistence import Phase4Persistence
from tasks.registry import get_domain


def main() -> int:
    parser = argparse.ArgumentParser(description="CRDT sync client")
    parser.add_argument("url", help="Base URL e.g. http://127.0.0.1:8765")
    parser.add_argument(
        "action",
        choices=["pull", "push"],
        help="pull merges remote into local; push sends local to remote",
    )
    parser.add_argument("--domain", default="schedule", choices=["schedule", "story", "code"])
    args = parser.parse_args()

    persistence = Phase4Persistence(COLONY_ROOT, WORKSPACE, SHARED, merge_crdt=True)
    git = GitStigmergyLayer(domain=get_domain(args.domain), persistence=persistence)
    persistence.hydrate_git(git)

    try:
        if args.action == "pull":
            remote = fetch_merge_doc(args.url)
            updates = persistence.merge.merge_blob(remote)
            persistence.hydrate_git(git)
            persistence.sync_materialized("crdt_sync", git)
            print(f"Pulled and merged {updates} field(s) from {args.url}")
        else:
            local = load_local_merge_doc(WORKSPACE) or persistence.merge.export_blob()
            result = push_merge_doc(args.url, local)
            merged = result.get("document", result)
            updates = persistence.merge.merge_blob(merged)
            persistence.hydrate_git(git)
            persistence.sync_materialized("crdt_sync", git)
            print(f"Pushed; remote merged {result.get('merged_fields', updates)} field(s)")
    except CrdtSyncError as exc:
        print(f"Sync failed: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())