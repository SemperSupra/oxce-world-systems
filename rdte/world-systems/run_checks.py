#!/usr/bin/env python3
"""Unified developer & reviewer check runner for oxce-world-systems.

Provides a single root-level CLI entrypoint to list workcells and run
hygiene, synthetic-control, Go/Python oracle, and design-validation checks
without manually entering each workcell directory.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

WS_DIR = Path(__file__).resolve().parent
REPO_ROOT = WS_DIR.parent.parent


def build_suites():
    """Return ordered suite definitions relative to REPO_ROOT."""
    py = sys.executable
    return {
        "hygiene": [
            {
                "name": "public_hygiene",
                "cwd": REPO_ROOT,
                "cmd": [py, "rdte/world-systems/check_public_hygiene.py", "--self-test", "--repo-root", "."],
                "kind": "python",
            },
        ],
        "root": [
            {
                "name": "abstraction",
                "cwd": WS_DIR,
                "cmd": [py, "abstraction.py"],
                "kind": "python",
            },
            {
                "name": "policy_mix",
                "cwd": WS_DIR,
                "cmd": [py, "policy_mix.py"],
                "kind": "python",
            },
        ],
        "r23": [
            {
                "name": "r23_go_test",
                "cwd": WS_DIR / "r23",
                "cmd": ["go", "test", "./..."],
                "kind": "go",
            },
            {
                "name": "r23_python_oracle",
                "cwd": WS_DIR / "r23",
                "cmd": [py, "test_oracle.py"],
                "kind": "python",
            },
        ],
        "r24": [
            {
                "name": "r24_go_test",
                "cwd": WS_DIR / "r24",
                "cmd": ["go", "test", "./..."],
                "kind": "go",
            },
            {
                "name": "r24_python_oracle",
                "cwd": WS_DIR / "r24",
                "cmd": [py, "test_oracle.py"],
                "kind": "python",
            },
        ],
        "r26": [
            {
                "name": "r26_validate_carriers",
                "cwd": WS_DIR / "r26",
                "cmd": [py, "validate_carriers.py"],
                "kind": "python",
            },
        ],
        "r27": [
            {
                "name": "r27_validate_polities",
                "cwd": WS_DIR / "r27",
                "cmd": [py, "validate_polities.py"],
                "kind": "python",
            },
        ],
        "r28": [
            {
                "name": "r28_validate_regression",
                "cwd": WS_DIR / "r28",
                "cmd": [py, "validate_regression.py"],
                "kind": "python",
            },
        ],
        "r29": [
            {
                "name": "r29_validate_feasibility",
                "cwd": WS_DIR / "r29",
                "cmd": [py, "validate_feasibility.py"],
                "kind": "python",
            },
            {
                "name": "r29_test_feasibility",
                "cwd": WS_DIR / "r29",
                "cmd": [py, "-m", "unittest", "-v", "test_feasibility.py"],
                "kind": "python",
            },
            {
                "name": "r29_test_rotations",
                "cwd": WS_DIR / "r29",
                "cmd": [py, "-m", "unittest", "-v", "test_rotations.py"],
                "kind": "python",
            },
        ],
        "r30": [
            {
                "name": "r30_validate_composition",
                "cwd": WS_DIR / "r30",
                "cmd": [py, "validate_composition.py"],
                "kind": "python",
            },
            {
                "name": "r30_test_composition",
                "cwd": WS_DIR / "r30",
                "cmd": [py, "-m", "unittest", "-v", "test_composition.py"],
                "kind": "python",
            },
        ],
        "r31": [
            {
                "name": "r31_validate_knowledge",
                "cwd": WS_DIR / "r31",
                "cmd": [py, "validate_knowledge.py"],
                "kind": "python",
            },
            {
                "name": "r31_test_knowledge",
                "cwd": WS_DIR / "r31",
                "cmd": [py, "-m", "unittest", "-v", "test_knowledge.py"],
                "kind": "python",
            },
        ],
        "r32": [
            {
                "name": "r32_validate_adaptation",
                "cwd": WS_DIR / "r32",
                "cmd": [py, "validate_adaptation.py"],
                "kind": "python",
            },
            {
                "name": "r32_test_adaptation",
                "cwd": WS_DIR / "r32",
                "cmd": [py, "-m", "unittest", "-v", "test_adaptation.py"],
                "kind": "python",
            },
        ],
        "viewer": [
            {
                "name": "report_viewer_self_test",
                "cwd": WS_DIR,
                "cmd": [py, "report_viewer.py", "--self-test"],
                "kind": "python",
            },
        ],
        "cabin": [
            {
                "name": "cabin_build_self_test",
                "cwd": WS_DIR / "cabin",
                "cmd": [py, "build_cabin.py", "--self-test"],
                "kind": "python",
            },
        ],
    }


def discover_workcells():
    """Return sorted workcell directory names (r4..rN)."""
    items = [
        p.name
        for p in WS_DIR.iterdir()
        if p.is_dir() and re.fullmatch(r"r\d+", p.name)
    ]
    return sorted(items, key=lambda s: int(s[1:]))


def main(argv=None):
    suites = build_suites()
    parser = argparse.ArgumentParser(
        description="Unified DX/reviewer check runner for oxce-world-systems."
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List discovered workcells and available check suites, then exit.",
    )
    parser.add_argument(
        "--suite",
        action="append",
        choices=list(suites.keys()),
        help="Run a specific suite (repeatable). Defaults to all suites.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned commands without executing them.",
    )
    parser.add_argument(
        "--require-go",
        action="store_true",
        help="Fail instead of skipping if `go` is not on PATH.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit structured JSON summary to stdout.",
    )
    args = parser.parse_args(argv)

    if args.list:
        payload = {
            "workcells": discover_workcells(),
            "suites": {
                k: [{"name": s["name"], "cmd": s["cmd"]} for s in v]
                for k, v in suites.items()
            },
        }
        if args.json:
            print(json.dumps(payload, indent=2))
        else:
            print("Workcells:", ", ".join(payload["workcells"]))
            print("Suites:", ", ".join(payload["suites"].keys()))
        return 0

    selected = args.suite if args.suite else list(suites.keys())
    has_go = shutil.which("go") is not None
    results = []
    failed = False

    for suite_name in selected:
        for step in suites[suite_name]:
            if step["kind"] == "go" and not has_go:
                if args.require_go:
                    results.append({"suite": suite_name, "name": step["name"], "status": "FAIL", "reason": "go not found on PATH"})
                    failed = True
                else:
                    results.append({"suite": suite_name, "name": step["name"], "status": "SKIP", "reason": "go not found on PATH"})
                continue

            if args.dry_run:
                results.append({"suite": suite_name, "name": step["name"], "status": "DRY_RUN", "cmd": step["cmd"]})
                continue

            proc = subprocess.run(
                step["cmd"],
                cwd=step["cwd"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
            status = "PASS" if proc.returncode == 0 else "FAIL"
            if proc.returncode != 0:
                failed = True
            results.append({
                "suite": suite_name,
                "name": step["name"],
                "status": status,
                "returncode": proc.returncode,
            })
            if not args.json:
                print(f"[{status}] {suite_name}/{step['name']}")
                if proc.returncode != 0:
                    print(proc.stdout)

    if args.json:
        print(json.dumps({"results": results, "ok": not failed}, indent=2))
    elif not args.dry_run:
        passed = sum(1 for r in results if r["status"] == "PASS")
        skipped = sum(1 for r in results if r["status"] == "SKIP")
        print(f"Summary: {passed} passed, {skipped} skipped, {len(results) - passed - skipped} failed")
    else:
        for r in results:
            print(f"[DRY_RUN] {r['suite']}/{r['name']}: {' '.join(r['cmd'])}")

    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
