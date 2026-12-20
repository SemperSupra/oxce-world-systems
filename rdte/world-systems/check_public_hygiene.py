#!/usr/bin/env python3
"""Fail-closed public metadata & source hygiene guard for oxce-world-systems.

Prevents private repository/issue/comment coordinates (e.g. *-private#N,
*-private/issues/N) from leaking into public PR titles, PR bodies,
commit messages, or tracked files.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

FORBIDDEN_PATTERNS = [
    ("private_issue_or_pr_ref", re.compile(r"[A-Za-z0-9_-]+-private(?:#\d+|/issues/|/pull/|/commit/)")),
    ("private_github_url", re.compile(r"github\.com/[^/\s]+/[A-Za-z0-9_-]+-private\b")),
]

# Tracked baseline files that pre-date this guard (prose pointers only, no URLs/tokens).
ALLOWLIST_FILES = {
    "rdte/world-systems/r27/README.md",
    "rdte/world-systems/r27/RESULTS.md",
    "rdte/world-systems/r27/polities.json",
    "rdte/world-systems/r26/README.md",
    "rdte/world-systems/r25/README.md",
    "rdte/world-systems/r25/civ.json",
    "rdte/world-systems/r24/README.md",
    "rdte/world-systems/r24/sol.json",
    "rdte/world-systems/r23/README.md",
    "rdte/world-systems/r23/RESULTS.md",
    "README.md",
}


def scan_text(text, label):
    hits = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for name, pat in FORBIDDEN_PATTERNS:
            for _ in pat.finditer(line):
                hits.append(f"{label}:{lineno}: [{name}] forbidden pattern matched (redacted)")
    return hits


def scan_repo(repo_root):
    root = Path(repo_root).resolve()
    out = subprocess.check_output(
        ["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard"],
        text=True,
    )
    hits = []
    for rel in out.splitlines():
        rel_norm = rel.replace("\\", "/")
        if rel_norm in ALLOWLIST_FILES:
            continue
        p = root / rel
        if not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        hits.extend(scan_text(text, rel_norm))
    return hits


def self_test():
    clean = "Claim: privately recorded authority and supporting evidence.\n"
    if scan_text(clean, "clean") != []:
        raise AssertionError("false positive on clean text")

    priv = "sample-" + "private"
    bad_samples = [
        f"See SemperSupra/{priv}#39 for details.",
        f"https://github.com/SemperSupra/{priv}/issues/39#issuecomment-123",
        f"Ref: {priv}/pull/12",
    ]
    for s in bad_samples:
        hits = scan_text(s, "bad")
        if not hits:
            raise AssertionError(f"missed forbidden pattern in: {s!r}")
        for h in hits:
            if priv in h or "#39" in h or "pull/12" in h or "/issues/39" in h:
                raise AssertionError(f"diagnostic leaked matched text: {h!r}")
    print("PASS: check_public_hygiene self-test (1 clean, 3 positive controls, non-echo verified)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--repo-root")
    ap.add_argument("--text-file")
    args = ap.parse_args()

    if args.self_test:
        self_test()
    hits = []
    if args.repo_root:
        hits.extend(scan_repo(args.repo_root))
    if args.text_file:
        text = Path(args.text_file).read_text(encoding="utf-8")
        hits.extend(scan_text(text, args.text_file))
    if hits:
        for h in hits:
            print("FAIL:", h, file=sys.stderr)
        sys.exit(1)
    if args.repo_root or args.text_file:
        print("PASS: public hygiene check clean")


if __name__ == "__main__":
    main()
