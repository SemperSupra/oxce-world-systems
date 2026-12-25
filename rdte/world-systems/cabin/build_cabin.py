#!/usr/bin/env python3
"""Deterministic Cloudflare Pages / CAPE-compatible static Cabin builder.

Builds a read-only static distribution from the committed R24/R26/R27 DOE
artifacts via report_viewer.py: a compact front door at index.html (the
static front-door.html in this directory), the DOE explorer under
explorer/, summary.json, the Stellar Map Viewer under viewer/, the Real
Neighborhood viewer under viewer-neighborhood/, and cabin-manifest.json
with SHA-256 digests. The viewer files are packaged verbatim from the
repo-root viewer trees; only the explorer page gains a cross-link block,
injected here at build time so report_viewer.py output stays untouched.
"""
import argparse
import hashlib
import json
import sys
import tempfile
from pathlib import Path

CABIN_DIR = Path(__file__).resolve().parent
WS_DIR = CABIN_DIR.parent
REPO_ROOT = WS_DIR.parent.parent
VIEWER_DIR = REPO_ROOT / "viewer"
NEIGHBORHOOD_DIR = REPO_ROOT / "viewer-neighborhood"
if str(WS_DIR) not in sys.path:
    sys.path.insert(0, str(WS_DIR))

import report_viewer  # noqa: E402

# Viewer runtime files packaged under viewer/ in the bundle, verbatim.
VIEWER_FILES = ("index.html", "style.css", "app.js", "data/bundle.json")

# Real-neighborhood viewer runtime files (R34), packaged the same way.
NEIGHBORHOOD_FILES = ("index.html", "style.css", "app.js", "data/bundle.json")

# Front-door page emitted as the bundle root index.html. The explorer
# moved under explorer/, so the root is a compact set of destination
# cards instead of the data-dense explorer itself.
FRONT_DOOR = CABIN_DIR / "front-door.html"

# Cross-link block injected into the generated explorer page (WP-13 / S-1):
# the hosted pages must not be dead ends. The explorer now lives one level
# down (explorer/), so its relative links carry the ../ prefix; outbound
# links are absolute.
CABIN_NAV = (
    '\n<nav class="cabin-nav" aria-label="Related pages">\n'
    "  <p>More from this project: "
    '<a href="../">Cabin home</a> &middot; '
    '<a href="../viewer/">Stellar Map Viewer</a> &middot; '
    '<a href="../viewer-neighborhood/">Real Neighborhood Viewer</a> &middot; '
    '<a href="https://github.com/SemperSupra/oxce-world-systems">oxce-world-systems repository</a> &middot; '
    '<a href="https://sempersupra.github.io/oxce-mod-studio/">Signal Frontier preview</a> &middot; '
    '<a href="../summary.json">summary.json</a> &middot; '
    '<a href="../cabin-manifest.json">cabin-manifest.json</a></p>\n'
    "</nav>\n"
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def inject_nav(html_text: str) -> str:
    """Insert the cross-link block just before </body> (or append)."""
    if "</body>" in html_text:
        return html_text.replace("</body>", CABIN_NAV + "</body>", 1)
    return html_text + CABIN_NAV


def build_cabin(out_dir: Path) -> dict:
    """Emit deterministic static assets and SHA-256 manifest into out_dir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    loaded = report_viewer.load_artifacts()
    summary = report_viewer.build_summary(loaded)
    html_text = inject_nav(report_viewer.render_html(loaded))
    summary_text = json.dumps(summary, indent=2, sort_keys=True) + "\n"

    files = {
        "index.html": FRONT_DOOR.read_bytes(),
        "explorer/index.html": html_text.encode("utf-8"),
        "summary.json": summary_text.encode("utf-8"),
    }
    for rel in VIEWER_FILES:
        files[f"viewer/{rel}"] = (VIEWER_DIR / rel).read_bytes()
    for rel in NEIGHBORHOOD_FILES:
        files[f"viewer-neighborhood/{rel}"] = (NEIGHBORHOOD_DIR / rel).read_bytes()

    manifest_files = {}
    for name, raw in sorted(files.items()):
        dest = out_dir / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        manifest_files[name] = {
            "bytes": len(raw),
            "sha256": sha256_bytes(raw),
        }

    manifest = {
        "schema": "public.world-systems.cabin-manifest.v1",
        "audience_scope": "read-only DOE & history explorer + Stellar Map Viewer (research/reviewer/preview)",
        "artifacts": summary["artifacts"],
        "total_cells": summary["total_cells"],
        "total_parity_executions": summary["total_parity_executions"],
        "files": manifest_files,
    }
    manifest_bytes = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")
    (out_dir / "cabin-manifest.json").write_bytes(manifest_bytes)
    return manifest


def verify_bundle(out_dir: Path, manifest: dict) -> None:
    """Fail if any manifest file is missing from out_dir or digest-mismatched."""
    for name, meta in manifest["files"].items():
        target = out_dir / name
        if not target.is_file():
            raise AssertionError(f"Manifest file missing from bundle: {name}")
        raw = target.read_bytes()
        if len(raw) != meta["bytes"] or sha256_bytes(raw) != meta["sha256"]:
            raise AssertionError(f"Bundle file does not match manifest digest: {name}")
    if not (out_dir / "cabin-manifest.json").is_file():
        raise AssertionError("Manifest file missing from bundle: cabin-manifest.json")


def run_self_test() -> None:
    """Verify deterministic byte-identical builds across two temporary dirs.

    Also verifies every manifest entry (viewer files included) is present
    with a matching digest, and that verify_bundle fails when a manifest
    file is removed.
    """
    with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
        m1 = build_cabin(Path(d1))
        m2 = build_cabin(Path(d2))
        if m1 != m2:
            raise AssertionError("Cabin manifest is not deterministic across clean builds")
        verify_bundle(Path(d1), m1)
        verify_bundle(Path(d2), m2)
        for fname in list(m1["files"]) + ["cabin-manifest.json"]:
            if (Path(d1) / fname).read_bytes() != (Path(d2) / fname).read_bytes():
                raise AssertionError(f"Non-deterministic bytes for {fname}")
        front_door = (Path(d1) / "index.html").read_text(encoding="utf-8")
        for target in ('href="./viewer/"', 'href="./viewer-neighborhood/"', 'href="./explorer/"'):
            if target not in front_door:
                raise AssertionError(f"Front door is missing the {target} destination card")
        explorer = (Path(d1) / "explorer" / "index.html").read_text(encoding="utf-8")
        if 'href="../viewer/"' not in explorer:
            raise AssertionError("Explorer page is missing the cross-link block")
        # Negative check: removing a manifest file must fail verification.
        with tempfile.TemporaryDirectory() as d3:
            build_cabin(Path(d3))
            (Path(d3) / "viewer" / "app.js").unlink()
            try:
                verify_bundle(Path(d3), m1)
            except AssertionError:
                pass
            else:
                raise AssertionError("verify_bundle did not fail on a missing manifest file")
        idx = m1["files"]["index.html"]
        print(
            f"PASS: cabin build self-test ({m1['artifacts']} artifacts, "
            f"{m1['total_cells']} cells, {len(m1['files'])} files, "
            f"index.html={idx['bytes']}B, sha256={idx['sha256'][:12]}...)"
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
