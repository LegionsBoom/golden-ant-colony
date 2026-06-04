#!/usr/bin/env python3
"""Export architecture.mmd to SVG/HTML (mermaid-cli optional)."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MMD = ROOT / "docs" / "architecture.mmd"
OUT = ROOT / "docs"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--format", choices=["svg", "png", "html"], default="svg")
    args = parser.parse_args()

    if not MMD.exists():
        print(f"Missing {MMD}", file=sys.stderr)
        sys.exit(1)

    mmdc = shutil.which("mmdc")
    if mmdc:
        out_path = OUT / f"architecture.{args.format}"
        subprocess.run(
            [mmdc, "-i", str(MMD), "-o", str(out_path)],
            check=True,
        )
        print(f"Wrote {out_path}")
        return

    # Fallback: self-contained HTML using Mermaid CDN
    mermaid_src = MMD.read_text(encoding="utf-8")
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"/>
<script src="https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.min.js"></script>
<script>mermaid.initialize({{startOnLoad:true}});</script>
</head><body><pre class="mermaid">
{mermaid_src}
</pre></body></html>"""
    out_html = OUT / "architecture.html"
    out_html.write_text(html, encoding="utf-8")
    print(f"mmdc not found — wrote {out_html}")
    print("Install: npm install -g @mermaid-js/mermaid-cli")


if __name__ == "__main__":
    main()