#!/usr/bin/env python3
"""Serve merge_doc.json for multi-colony CRDT sync (Phase 8)."""

from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from config import WORKSPACE
from core.merge_crdt import MergeCrdtStore


class CrdtHandler(BaseHTTPRequestHandler):
    store: MergeCrdtStore

    def log_message(self, format: str, *args: object) -> None:
        print(f"[crdt-sync] {self.address_string()} {format % args}")

    def do_GET(self) -> None:
        if self.path != "/crdt":
            self.send_error(404)
            return
        blob = self.store.export_blob()
        body = json.dumps(blob).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        if self.path != "/crdt":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length)
        try:
            remote = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError:
            self.send_error(400, "invalid json")
            return
        updates = self.store.merge_blob(remote)
        blob = self.store.export_blob()
        body = json.dumps({"merged_fields": updates, "document": blob}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> int:
    parser = argparse.ArgumentParser(description="CRDT merge_doc sync server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    store = MergeCrdtStore(WORKSPACE, enabled=True)
    CrdtHandler.store = store
    server = HTTPServer((args.host, args.port), CrdtHandler)
    print(f"CRDT sync listening on http://{args.host}:{args.port}/crdt")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())