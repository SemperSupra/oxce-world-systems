#!/usr/bin/env python3
"""R23 slice-3 DOE: meme payload (README section 3.6) + ship-borne
carriage (owner scope addition, 2026-12-18).

11 scenario cells, each executed by the Go engine and the independent
Python oracle (22 parity executions). Fixture: R18 fictional geometry;
maturation 15 yr; interval 5 yr; start 2400.

Arms:
  meme-only (payload meme, legacy-ftl named but ignored per section 3.6):
    range {11, 25} x end {2470, 2900} at receiver_capability default/1,
    capability variation f in {0, 0.5} at range 25 / end 2900, and a
    central-only control (branching off) at f = 1.
  paired physical comparison: robotic x legacy-ftl 2c, lambda = 0,
    range 25, end {2470, 2900}; the 2470 cell must digest-match the
    slice-1 core row for the identical scenario.
  two-carrier arms (robotic x legacy-ftl, range 25, end 2900, package
    "meme" declared): carriage-only / transmission-only / both, reporting
    systems holding the meme by horizon and time-to-full-spread.

Hard gates (any failure aborts nonzero; nothing is written as PASS):
  Go == Python on every cell; f = 0 settles 0 with REJECTED only;
  f = 0.5 produces both ADOPT and REJECTED; branching f = 1 settles all
  7 with at least one second-generation ADOPT (transmitter != origin);
  central-only settles fewer than branching; the physical 2470 cell
  digest-matches slice 1; carrier arms settle identically to the
  physical comparison cell.
"""
import argparse, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from oracle import compute as r23_compute
from doe import canon, digest

ORIGIN = "SOL"

def cells(geom):
    common = {"geometry": geom, "branching": True, "maturation_years": 15,
              "launch_interval_years": 5, "start_year": 2400}
    out = []
    def add(cid, **kw):
        sc = dict(common)
        sc.update(kw)
        out.append((cid, sc))
    meme = {"propulsion_profile": "legacy-ftl", "speed_c": 2, "payload_profile": "meme"}
    add("meme-r11-e2470-fdefault", max_leg_ly=11, end_year=2470, **meme)
    add("meme-r25-e2470-f1", max_leg_ly=25, end_year=2470, receiver_capability=1, **meme)
    add("meme-r25-e2900-f1", max_leg_ly=25, end_year=2900, receiver_capability=1, **meme)
    add("meme-r25-e2900-f0", max_leg_ly=25, end_year=2900, receiver_capability=0, **meme)
    add("meme-r25-e2900-f05", max_leg_ly=25, end_year=2900, receiver_capability=0.5, **meme)
    add("meme-r25-e2900-central-f1", max_leg_ly=25, end_year=2900, receiver_capability=1,
        branching=False, **meme)
    phys = {"propulsion_profile": "legacy-ftl", "speed_c": 2, "payload_profile": "robotic",
            "failure_rate_per_year": 0, "max_leg_ly": 25}
    add("phys-legacy-robotic-r25-e2470", end_year=2470, **phys)
    add("phys-legacy-robotic-r25-e2900", end_year=2900, **phys)
    for tag, carriers in (("carriage", ["carriage"]),
                          ("transmission", ["transmission"]),
                          ("both", ["transmission", "carriage"])):
        add(f"carrier-{tag}-only" if tag != "both" else "carrier-both",
            end_year=2900, meme_package="meme", meme_carriers=carriers, **phys)
    return out

def holding_metrics(got, sc):
    """Systems holding the meme, from the ledger: the origin holds from
    start_year; a carriage founding gains at its SETTLE arrival; a
    transmission adoption gains at its ADOPT time. Full spread = every
    settled system holds; time-to-full-spread = the last gain year."""
    gains = {ORIGIN: sc["start_year"]}
    settled_sys = {c["id"] for c in got["colonies"]}
    for e in got["events"]:
        if e["type"] == "SETTLE" and "meme_package" in e:
            gains[e["to"]] = e["arrive"]
        elif e["type"] == "ADOPT":
            gains[e["to"]] = e["at"]
    holding = sorted(gains)
    expansion = settled_sys - {ORIGIN}
    full = len(expansion) > 0 and expansion <= set(gains)
    return {"holding_systems": holding, "holding_count": len(holding),
            "settled_systems": sorted(settled_sys),
            "time_to_full_spread": max(gains[s] for s in expansion) if full else None}

def run(go_binary, fixture, profiles_path, out_path):
    geom = json.loads(Path(fixture).read_text())
    profs = json.loads(Path(profiles_path).read_text())
    slice1 = {r["cell"]: r for r in json.loads((HERE / "results.json").read_text())["rows"]}
    rows = []
    ledgers = {}
    with tempfile.TemporaryDirectory() as temp:
        p = Path(temp) / "case.json"
        for cid, sc in cells(geom):
            p.write_text(json.dumps(sc, sort_keys=True))
            got = json.loads(subprocess.check_output(
                [go_binary, str(p), str(profiles_path)], text=True, timeout=300))
            expected = r23_compute(sc, profs)
            if got != expected:
                raise AssertionError(f"Go/Python parity failure in cell {cid}")
            ledgers[cid] = got
            counts = {}
            for e in got["events"]:
                counts[e["type"]] = counts.get(e["type"], 0) + 1
            row = {"cell": cid,
                   "payload": sc.get("payload_profile"),
                   "branching": sc["branching"],
                   "max_leg_ly": sc["max_leg_ly"], "end_year": sc["end_year"],
                   "receiver_capability": sc.get("receiver_capability", "default(1.0)"),
                   "meme_carriers": sc.get("meme_carriers", "default"),
                   "settled": got["settled"], "matured": got["matured"],
                   "events": counts, "ledger_sha256": digest(got)}
            if "meme_package" in sc or sc.get("payload_profile") == "meme":
                row.update(holding_metrics(got, sc))
            rows.append(row)
    by_id = {r["cell"]: r for r in rows}
    # --- gates ---
    if by_id["phys-legacy-robotic-r25-e2470"]["ledger_sha256"] != \
            slice1["core-legacy-ftl-robotic-r25-i5"]["ledger_sha256"]:
        raise AssertionError("physical comparison cell != slice-1 core row digest")
    f0 = by_id["meme-r25-e2900-f0"]
    if f0["settled"] != 0 or f0["events"].get("ADOPT", 0) != 0 or f0["events"].get("REJECTED", 0) < 1:
        raise AssertionError("f=0 gate: expected settled 0, no ADOPT, some REJECTED")
    f05 = by_id["meme-r25-e2900-f05"]
    if f05["events"].get("ADOPT", 0) < 1 or f05["events"].get("REJECTED", 0) < 1:
        raise AssertionError("f=0.5 gate: expected both ADOPT and REJECTED")
    br = ledgers["meme-r25-e2900-f1"]
    if by_id["meme-r25-e2900-f1"]["settled"] != 7:
        raise AssertionError("branching f=1 gate: expected settled 7")
    if not any(e["type"] == "ADOPT" and e["from"] != ORIGIN for e in br["events"]):
        raise AssertionError("branching f=1 gate: no second-generation ADOPT (re-transmission chain)")
    if not by_id["meme-r25-e2900-central-f1"]["settled"] < by_id["meme-r25-e2900-f1"]["settled"]:
        raise AssertionError("central-only gate: expected fewer settled than branching")
    phys_settled = by_id["phys-legacy-robotic-r25-e2900"]["settled"]
    for cid in ("carrier-carriage-only", "carrier-transmission-only", "carrier-both"):
        if by_id[cid]["settled"] != phys_settled:
            raise AssertionError(f"carrier gate: {cid} settled != physical comparison cell")
    # --- paired comparisons ---
    def g_col(got):
        return next((c for c in got["colonies"] if c["id"] == "G"), None)
    phys_led = ledgers["phys-legacy-robotic-r25-e2900"]
    comparisons = {
        "meme_vs_physical_e2900": {
            "meme_settled": by_id["meme-r25-e2900-f1"]["settled"],
            "physical_settled": phys_settled,
            "meme_target_G_arrival": g_col(br)["arrived"],
            "physical_target_G_arrival": g_col(phys_led)["arrived"],
            "meme_target_G_ready": g_col(br)["mature"],
            "physical_target_G_ready": g_col(phys_led)["mature"],
            "meme_time_to_full_spread": by_id["meme-r25-e2900-f1"]["time_to_full_spread"],
            "physical_time_to_full_settlement": max(c["arrived"] for c in phys_led["colonies"]
                                                    if c["id"] != ORIGIN),
        },
        "carriers": {cid: {"holding_count": by_id[cid]["holding_count"],
                           "time_to_full_spread": by_id[cid]["time_to_full_spread"],
                           "transmit_events": by_id[cid]["events"].get("TRANSMIT", 0),
                           "adopt_events": by_id[cid]["events"].get("ADOPT", 0),
                           "carriage_foundings": sum(1 for e in ledgers[cid]["events"]
                                                     if e["type"] == "SETTLE" and "meme_package" in e)}
                     for cid in ("carrier-carriage-only", "carrier-transmission-only", "carrier-both")},
    }
    result = {"schema": "public.world-systems.r23-doe.v3",
              "status": "R23_DOE_V3_PASS",
              "cells": len(rows), "parity_executions": 2 * len(rows),
              "rows": rows, "comparisons": comparisons,
              "chain_ledger": ledgers["meme-r25-e2900-f1"]["events"]}
    Path(out_path).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R23_DOE_V3_PASS", "cells": len(rows)}, sort_keys=True))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--fixture", required=True)
    ap.add_argument("--profiles", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.go, a.fixture, a.profiles, a.out)
