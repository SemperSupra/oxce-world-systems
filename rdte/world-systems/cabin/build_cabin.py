#!/usr/bin/env python3
"""Deterministic Cloudflare Pages / CAPE-compatible static Cabin builder.

Builds a read-only static distribution (index.html, summary.json, and
cabin-manifest.json with SHA-256 digests) from the committed R24/R26/R27
DOE artifacts via report_viewer.py.
"""
import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

CABIN_DIR = Path(__file__).resolve().parent
WS_DIR = CABIN_DIR.parent
if str(WS_DIR) not in sys.path:
    sys.path.insert(0, str(WS_DIR))

import report_viewer  # noqa: E402


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_cabin(out_dir: Path) -> dict:
    """Emit deterministic static assets and SHA-256 manifest into out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    loaded = report_viewer.load_artifacts()
    summary = report_viewer.build_summary(loaded)
    html_text = report_viewer.render_html(loaded)
    summary_text = json.dumps(summary, indent=2, sort_keys=True) + "\n"

    files = {
        "index.html": html_text.encode("utf-8"),
        "summary.json": summary_text.encode("utf-8"),
    }
    manifest_files = {}
    for name, raw in sorted(files.items()):
        (out_dir / name).write_bytes(raw)
        manifest_files[name] = {
            "bytes": len(raw),
            "sha256": sha256_bytes(raw),
        }

    manifest = {
        "schema": "public.world-systems.cabin-manifest.v1",
        "audience_scope": "read-only DOE & history explorer (research/reviewer/preview)",
        "artifacts": summary["artifacts"],
        "total_cells": summary["total_cells"],
        "total_parity_executions": summary["total_parity_executions"],
        "files": manifest_files,
    }
    manifest_bytes = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
    (out_dir / "cabin-manifest.json").write_bytes(manifest_bytes)
    return manifest


def run_self_test() -> None:
    """Verify deterministic byte-identical builds across two temporary dirs."""
    with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
        m1 = build_cabin(Path(d1))
        m2 = build_cabin(Path(d2))
        if m1 != m2:
            raise AssertionError("Cabin manifest is not deterministic across clean builds")
        for fname in ("index.html", "summary.json", "cabin-manifest.json"):
            if (Path(d1) / fname).read_bytes() != (Path(d2) / fname).read_bytes():
                raise AssertionError(f"Non-deterministic bytes for {fname}")
        idx = m1["files"]["index.html"]
        print(
            f"PASS: cabin build self-test ({m1['artifacts']} artifacts, "
            f"{m1['total_cells']} cells, index.html={idx['bytes']}B, "
            f"sha256={idx['sha256'][:12]}...)"
        )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Build deterministic static Cloudflare Pages Cabin bundle."
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=CABIN_DIR / "dist",
        help="Output directory for static assets (default: rdte/world-systems/cabin/dist).",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run deterministic two-pass self-test in temporary directories and exit.",
    )
    args = parser.parse_args(argv)

    if args.self_test:
        run_self_test()
        return 0

    manifest = build_cabin(args.out_dir)
    print(json.dumps(manifest, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
