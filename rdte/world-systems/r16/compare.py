#!/usr/bin/env python3
"""Strict complete-result comparison: reject missing route/edge/coverage fields."""
import hashlib
import json
import sys
from pathlib import Path


def main():
    if len(sys.argv) != 4:
        raise SystemExit("usage: compare.py fixture go.json oracle.json")
    raw = Path(sys.argv[1]).read_bytes()
    go, oracle = (json.loads(Path(p).read_text(encoding="utf-8")) for p in sys.argv[2:])
    required = {"schema", "points", "pairs", "edges", "reachable", "path"}
    if set(go) != required or set(oracle) != required or go != oracle:
        raise SystemExit("FAIL: independent implementations disagree or result contract changed")
    if go != {"schema": "synthetic.stellar-route.receipt.v1", "points": 8, "pairs": 28, "edges": 6,
              "reachable": ["A", "B", "C", "D", "F", "G", "SOL"], "path": ["SOL", "A", "B", "G"]}:
        raise SystemExit("FAIL: known 3D control incorrect")
    print(json.dumps({"status": "PASS_SYNTHETIC_3D_GEOMETRY_ONLY", "fixture_sha256": hashlib.sha256(raw).hexdigest(),
                      "points": go["points"], "pairs": go["pairs"], "edges": go["edges"],
                      "reachable": go["reachable"], "route": go["path"],
                      "implementation_checks": ["Go Cartesian", "Python spherical"]}, sort_keys=True))


if __name__ == "__main__":
    main()
