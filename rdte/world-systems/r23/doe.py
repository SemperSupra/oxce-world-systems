#!/usr/bin/env python3
"""R23 first-slice DOE (README section 7): 68 scenario cells, each executed
by the Go engine and the independent Python oracle (136 parity executions).

Hard gates:
  - Go == Python (parsed-JSON equality) on every cell.
  - Acceptance (README 6.5): the control-reference cell must equal the R18
    ledger for the same scenario (R18 Python oracle, parsed-JSON equality -
    the same operative standard as the R18 DOE harness).
  - Zero-range control settles 0.
Any gate failure aborts with a nonzero exit; nothing is written as PASS.
"""
import argparse, hashlib, importlib.util, itertools, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from oracle import compute as r23_compute

spec = importlib.util.spec_from_file_location("r18_oracle", HERE.parent / "r18" / "oracle.py")
r18 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r18)

def canon(obj):
    """Canonical JSON with integral floats normalised to ints, so the digest
    is stable across Go/Python number formatting."""
    def norm(o):
        if isinstance(o, float) and o.is_integer():
            return int(o)
        if isinstance(o, dict):
            return {k: norm(v) for k, v in o.items()}
        if isinstance(o, list):
            return [norm(v) for v in o]
        return o
    return json.dumps(norm(obj), sort_keys=True, separators=(",", ":"))

def digest(obj):
    return hashlib.sha256(canon(obj).encode()).hexdigest()

def cells(geom):
    common = {"geometry": geom, "branching": True, "maturation_years": 15,
              "start_year": 2400, "end_year": 2470}
    out = []
    def add(cid, **kw):
        sc = dict(common)
        sc.update(kw)
        out.append((cid, sc))
    # Core grid: 3 x 3 x 2 x 2 = 36 (lambda = 0, Ts = null)
    for prop, pay, rng, iv in itertools.product(
            ("legacy-ftl", "fusion-torch", "one-g-flip"),
            ("generation", "seed", "robotic"), (11, 25), (5, 10)):
        kw = {"propulsion_profile": prop, "payload_profile": pay,
              "max_leg_ly": rng, "launch_interval_years": iv,
              "breakthroughs": ["ai-childrearing"] if pay == "seed" else [],
              "failure_rate_per_year": 0}
        if prop == "legacy-ftl":
            kw["speed_c"] = 2
        add(f"core-{prop}-{pay}-r{rng}-i{iv}", **kw)
    # Lifetime/failure overlay: 32 runs - 8 already in core = 24 additional
    for prop, pay, rng, ts, lam in itertools.product(
            ("fusion-torch", "one-g-flip"), ("generation", "seed"), (11, 25),
            (300, None), (0, None)):
        if ts is None and lam == 0:
            continue  # duplicate of a core cell (interval 5)
        kw = {"propulsion_profile": prop, "payload_profile": pay,
              "max_leg_ly": rng, "launch_interval_years": 5,
              "breakthroughs": ["ai-childrearing"] if pay == "seed" else []}
        if ts is not None:
            kw["settlement_lifetime_years"] = ts
        if lam is not None:
            kw["failure_rate_per_year"] = lam
        add(f"overlay-{prop}-{pay}-r{rng}-ts{'300' if ts else 'inf'}-lam{'0' if lam == 0 else 'def'}", **kw)
    # Breakthrough arm: 6 (lambda = payload default, Ts = null; see RESULTS.md)
    for rng in (11, 25):
        for tag, extra in (("base", []), ("panspermia", ["directed-panspermia"])):
            add(f"bt-seed-beam-sail-r{rng}-{tag}", propulsion_profile="beam-sail",
                payload_profile="seed", max_leg_ly=rng, launch_interval_years=5,
                breakthroughs=["ai-childrearing"] + extra)
    for tag, extra in (("base", []), ("ag", ["artificial-gravity"])):
        add(f"bt-generation-fusion-torch-r11-{tag}", propulsion_profile="fusion-torch",
            payload_profile="generation", max_leg_ly=11, launch_interval_years=5,
            breakthroughs=extra)
    # Controls: 2
    add("control-reference", propulsion_profile="legacy-ftl", payload_profile="legacy-unspecified",
        speed_c=2, max_leg_ly=11, launch_interval_years=5, breakthroughs=[], failure_rate_per_year=0)
    add("control-zero-range", propulsion_profile="legacy-ftl", payload_profile="legacy-unspecified",
        speed_c=2, max_leg_ly=0, launch_interval_years=5, breakthroughs=[], failure_rate_per_year=0)
    return out

def run(go_binary, fixture, profiles_path, out_path):
    geom = json.loads(Path(fixture).read_text())
    profs = json.loads(Path(profiles_path).read_text())
    rows = []
    with tempfile.TemporaryDirectory() as temp:
        p = Path(temp) / "case.json"
        for cid, sc in cells(geom):
            p.write_text(json.dumps(sc, sort_keys=True))
            got = json.loads(subprocess.check_output(
                [go_binary, str(p), str(profiles_path)], text=True, timeout=60))
            expected = r23_compute(sc, profs)
            if got != expected:
                raise AssertionError(f"Go/Python parity failure in cell {cid}")
            counts = {}
            for e in got["events"]:
                t = e.get("type", "SETTLE")
                counts[t] = counts.get(t, 0) + 1
            rows.append({"cell": cid,
                         "propulsion": sc.get("propulsion_profile"),
                         "payload": sc.get("payload_profile"),
                         "max_leg_ly": sc["max_leg_ly"],
                         "launch_interval_years": sc["launch_interval_years"],
                         "breakthroughs": sc.get("breakthroughs", []),
                         "Ts": sc.get("settlement_lifetime_years"),
                         "lambda": sc.get("failure_rate_per_year", "payload-default"),
                         "settled": got["settled"], "matured": got["matured"],
                         "events": counts, "ledger_sha256": digest(got)})
    by_id = {r["cell"]: r for r in rows}
    # Acceptance gate (README 6.5): R23 control-reference == R18 ledger
    ref_sc = {"geometry": geom, "branching": True, "max_leg_ly": 11, "speed_c": 2,
              "maturation_years": 15, "launch_interval_years": 5, "start_year": 2400, "end_year": 2470}
    r18_ref = r18.compute(ref_sc)
    ref_row = by_id["control-reference"]
    if ref_row["ledger_sha256"] != digest(r18_ref):
        raise AssertionError("ACCEPTANCE FAILURE: R23 reference cell != R18 ledger")
    if r18_ref["settled"] != 6:
        raise AssertionError("R18 reference itself does not settle 6")
    g_arr = next(c["arrived"] for c in r18_ref["colonies"] if c["id"] == "G")
    if g_arr != 2445.5:
        raise AssertionError("R18 reference target G arrival != 2445.5")
    if by_id["control-zero-range"]["settled"] != 0:
        raise AssertionError("zero-range control settled > 0")
    # Paired deltas (design section 10.6 protocol applied to this DOE's arms)
    deltas = {"overlay": [], "breakthrough": [], "core_propulsion": []}
    for prop, pay, rng in itertools.product(("fusion-torch", "one-g-flip"), ("generation", "seed"), (11, 25)):
        def row(ts, lam):
            return by_id[f"overlay-{prop}-{pay}-r{rng}-ts{ts}-lam{lam}"] if not (ts == "inf" and lam == "0") else \
                by_id[f"core-{prop}-{pay}-r{rng}-i5"]
        for lam in ("0", "def"):
            a, b = row("inf", lam), row("300", lam)
            deltas["overlay"].append({"pair": f"{prop}/{pay}/r{rng} Ts 300 vs inf (lambda={lam})",
                                      "settled_delta": b["settled"] - a["settled"],
                                      "matured_delta": b["matured"] - a["matured"]})
        for ts in ("inf", "300"):
            a, b = row(ts, "0"), row(ts, "def")
            deltas["overlay"].append({"pair": f"{prop}/{pay}/r{rng} lambda default vs 0 (Ts={ts})",
                                      "settled_delta": b["settled"] - a["settled"],
                                      "matured_delta": b["matured"] - a["matured"]})
    for rng in (11, 25):
        a = by_id[f"bt-seed-beam-sail-r{rng}-base"]
        b = by_id[f"bt-seed-beam-sail-r{rng}-panspermia"]
        deltas["breakthrough"].append({"pair": f"seed x beam-sail r{rng}: +directed-panspermia",
                                       "settled_delta": b["settled"] - a["settled"],
                                       "matured_delta": b["matured"] - a["matured"]})
    a = by_id["bt-generation-fusion-torch-r11-base"]
    b = by_id["bt-generation-fusion-torch-r11-ag"]
    deltas["breakthrough"].append({"pair": "generation x fusion-torch r11: +artificial-gravity",
                                   "settled_delta": b["settled"] - a["settled"],
                                   "matured_delta": b["matured"] - a["matured"]})
    for pay, rng, iv in itertools.product(("generation", "seed", "robotic"), (11, 25), (5, 10)):
        base = by_id[f"core-legacy-ftl-{pay}-r{rng}-i{iv}"]
        for prop in ("fusion-torch", "one-g-flip"):
            r = by_id[f"core-{prop}-{pay}-r{rng}-i{iv}"]
            deltas["core_propulsion"].append(
                {"pair": f"{pay}/r{rng}/i{iv}: {prop} vs legacy-ftl control",
                 "settled_delta": r["settled"] - base["settled"],
                 "matured_delta": r["matured"] - base["matured"]})
    result = {"schema": "public.world-systems.r23-doe.v1",
              "status": "R23_DOE_PASS",
              "cells": len(rows), "parity_executions": 2 * len(rows),
              "acceptance": {"reference_cell": "control-reference == R18 ledger (canonical digest)",
                             "settled": 6, "target_G_arrival": 2445.5,
                             "ledger_sha256": ref_row["ledger_sha256"]},
              "rows": rows, "deltas": deltas}
    Path(out_path).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R23_DOE_PASS", "cells": len(rows),
                      "acceptance_settled": 6, "target_G_arrival": 2445.5}, sort_keys=True))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--fixture", required=True)
    ap.add_argument("--profiles", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.go, a.fixture, a.profiles, a.out)
