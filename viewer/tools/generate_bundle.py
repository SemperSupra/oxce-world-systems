#!/usr/bin/env python3
"""Generate the stellar map viewer data bundle from the R18 workcell.

Runs the R18 Go expansion engine across its full 48-cell factorial
(topology x max leg range x speed x maturation x launch interval) against
the R16 fictional 3D coordinate fixture, and verifies EVERY cell against
R18's independent Python oracle (oracle.compute): the Go and Python
ledgers must be exactly equal, as rdte/world-systems/r18/README.md
states. Any mismatch aborts generation; no data is fabricated.

Usage:
  go build -o /tmp/expansion ./cmd/expansion        # from rdte/world-systems/r18
  python3 viewer/tools/generate_bundle.py \
      --go /tmp/expansion \
      --r18 rdte/world-systems/r18 \
      --fixture rdte/world-systems/r16/fixtures/geometry.json \
      --out viewer/data/bundle.json
"""
import argparse, hashlib, itertools, json, math, subprocess, sys, tempfile
from pathlib import Path


def xyz(site):
    ra = math.radians(site["ra_deg"])
    dec = math.radians(site["dec_deg"])
    d = site["distance_ly"]
    return [
        round(d * math.cos(dec) * math.cos(ra), 6),
        round(d * math.cos(dec) * math.sin(ra), 6),
        round(d * math.sin(dec), 6),
    ]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--go", required=True, help="path to the built R18 Go expansion binary")
    p.add_argument("--r18", required=True, help="path to rdte/world-systems/r18")
    p.add_argument("--fixture", required=True, help="path to the R16 geometry.json fixture")
    p.add_argument("--out", required=True, help="output bundle path")
    p.add_argument("--engine-commit", default="unknown", help="git commit the engine was built from")
    p.add_argument("--fixture-label", default="R18 (rdte/world-systems/r18) with the R16 fictional 3D coordinate fixture",
                   help="source.workcell text for the bundle")
    p.add_argument("--fixture-caveat", default="Coordinates are an original fictional fixture (SOL + sites A-G), "
                   "not real stars and not the NASA Exoplanet Archive catalog.",
                   help="source.fixture_caveat text for the bundle")
    a = p.parse_args()

    sys.path.insert(0, str(Path(a.r18).resolve()))
    from oracle import compute  # R18's independent Python oracle

    geom = json.loads(Path(a.fixture).read_text())
    stars = []
    for s in geom["objects"]:
        star = {"id": s["id"], "ra_deg": s["ra_deg"], "dec_deg": s["dec_deg"],
                "distance_ly": s["distance_ly"], "xyz": xyz(s)}
        for key in ("name", "hostname", "spectral", "planets", "note"):
            if key in s:
                star[key] = s[key]
        stars.append(star)

    cells = []
    with tempfile.TemporaryDirectory() as temp:
        case = Path(temp) / "case.json"
        for mode, limit, speed, lag, interval in itertools.product(
            (False, True), (0, 11, 25), (1, 2), (0, 15), (5, 10)
        ):
            scenario = {
                "geometry": geom, "branching": mode, "max_leg_ly": limit,
                "speed_c": speed, "maturation_years": lag,
                "launch_interval_years": interval,
                "start_year": 2400, "end_year": 2470,
            }
            case.write_text(json.dumps(scenario, sort_keys=True))
            got = json.loads(subprocess.check_output([a.go, str(case)], text=True, timeout=10))
            expected = compute(scenario)
            if got != expected:
                raise AssertionError(
                    "Go/Python ledger mismatch in cell "
                    + repr((mode, limit, speed, lag, interval))
                )
            if limit == 0 and got["settled"] != 0:
                raise AssertionError("zero-range negative control failed")
            cells.append({
                "id": "b{}-r{}-s{}-m{}-i{}".format(
                    1 if mode else 0, limit, speed, lag, interval),
                "params": {
                    "branching": mode, "max_leg_ly": limit, "speed_c": speed,
                    "maturation_years": lag, "launch_interval_years": interval,
                    "start_year": 2400, "end_year": 2470,
                },
                "settled": got["settled"],
                "matured": got["matured"],
                "events": got["events"],
                "colonies": got["colonies"],
                "event_sha256": hashlib.sha256(
                    json.dumps(got, sort_keys=True, separators=(",", ":")).encode()
                ).hexdigest(),
                "verified": "go==python-oracle exact",
            })

    bundle = {
        "schema": "public.world-systems.stellar-viewer-bundle.v1",
        "source": {
            "workcell": a.fixture_label,
            "fixture_caveat": a.fixture_caveat,
            "engine_commit": a.engine_commit,
            "generator": "viewer/tools/generate_bundle.py",
            "commands": [
                "go build -o expansion ./cmd/expansion  # in rdte/world-systems/r18",
                "python3 doe.py --go expansion --fixture ../r16/fixtures/geometry.json --out doe-receipt.json  # R18's own DOE: PASS, 48 cells",
                "python3 viewer/tools/generate_bundle.py --go expansion --r18 rdte/world-systems/r18 "
                f"--fixture {a.fixture} --out {a.out}",
            ],
            "verification": "Every cell's Go ledger compared exactly to R18's independent Python "
                            "oracle (oracle.compute) during generation; mismatch aborts. "
                            "Zero-range cells are negative controls and must settle 0.",
        },
        "origin": geom["origin"],
        "stars": stars,
        "factors": {
            "branching": [False, True],
            "max_leg_ly": [0, 11, 25],
            "speed_c": [1, 2],
            "maturation_years": [0, 15],
            "launch_interval_years": [5, 10],
        },
        "cells": cells,
    }
    Path(a.out).write_text(json.dumps(bundle, indent=1, sort_keys=True) + "\n")
    print(json.dumps({
        "status": "BUNDLE_OK", "cells": len(cells), "stars": len(stars),
        "all_cells_verified": True,
        "central_mean_settled": sum(c["settled"] for c in cells if not c["params"]["branching"]) / 24,
        "branching_mean_settled": sum(c["settled"] for c in cells if c["params"]["branching"]) / 24,
    }, sort_keys=True))


if __name__ == "__main__":
    main()
