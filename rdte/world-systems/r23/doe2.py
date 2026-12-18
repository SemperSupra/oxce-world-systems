#!/usr/bin/env python3
"""R23 slice-2 DOE v2: longer horizon + tech-tree modes (README section 10).

29 scenario cells, each executed by the Go engine and the independent
Python oracle (58 parity executions). Fixture: R18 fictional geometry;
branching; maturation 15 yr; interval 5 yr; range 25 ly; start 2400.

Arms:
  A long-horizon (tech off, lambda=0, Ts=null): {fusion-torch, one-g-flip}
    x {generation, seed, robotic} x end {2900, 3400} = 12
  B lifetime/failure overlay at end 3400 (tech off):
    {fusion-torch x generation, one-g-flip x seed} x Ts {100, 300}
    x lambda {0, payload default} = 8
  C paired tech (README 10.6 protocol), generation x fusion-torch,
    lambda = payload default, end 3400:
    pair arm (Ts=null): off / emergent [T1,T2] / scheduled
      artificial-gravity@2600 origin / scheduled ectogenesis@2600 origin = 4
    tier arm (Ts=250): off / emergent [T1] / [T1,T2] / [T1,T2,T3] = 4
  D uneven-development readout: robotic x one-g-flip, lambda=0, Ts=250,
    emergent [T1,T2], end 3400 = 1

Hard gates: Go == Python (parsed-JSON equality) on every cell; the
long-horizon arm must show fusion-torch settling > 0 (slice 1 settled 0
inside the 70-year horizon). results.json (slice 1) is NOT touched; this
harness writes results-v2.json.
"""
import argparse, hashlib, itertools, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from oracle import compute as r23_compute
from doe import canon, digest

def cells(geom):
    common = {"geometry": geom, "branching": True, "maturation_years": 15,
              "launch_interval_years": 5, "max_leg_ly": 25, "start_year": 2400}
    out = []
    def add(cid, **kw):
        sc = dict(common)
        sc.update(kw)
        out.append((cid, sc))
    # A: long horizon
    for prop, pay, end in itertools.product(
            ("fusion-torch", "one-g-flip"), ("generation", "seed", "robotic"), (2900, 3400)):
        kw = {"propulsion_profile": prop, "payload_profile": pay, "end_year": end,
              "failure_rate_per_year": 0}
        if pay == "seed":
            kw["breakthroughs"] = ["ai-childrearing"]
        add(f"long-{prop}-{pay}-e{end}", **kw)
    # B: lifetime/failure overlay at 3400
    for prop, pay, ts, lam in itertools.product(
            ("fusion-torch", "one-g-flip"), ("generation", "seed"), (100, 300), (0, None)):
        if (prop, pay) not in (("fusion-torch", "generation"), ("one-g-flip", "seed")):
            continue
        kw = {"propulsion_profile": prop, "payload_profile": pay, "end_year": 3400,
              "settlement_lifetime_years": ts}
        if pay == "seed":
            kw["breakthroughs"] = ["ai-childrearing"]
        if lam is not None:
            kw["failure_rate_per_year"] = lam
        add(f"overlay2-{prop}-{pay}-ts{ts}-lam{'0' if lam == 0 else 'def'}", **kw)
    # C pair arm: generation x fusion-torch, lambda default, Ts null, end 3400
    pair = {"propulsion_profile": "fusion-torch", "payload_profile": "generation", "end_year": 3400}
    add("pair-gen-fusion-off", **pair)
    add("pair-gen-fusion-emergent", tech_mode="emergent", tech_tiers_enabled=["T1", "T2"], **pair)
    add("pair-gen-fusion-sched-ag", tech_mode="scheduled",
        scheduled_unlocks=[{"node": "artificial-gravity", "year": 2600, "scope": "origin"}], **pair)
    add("pair-gen-fusion-sched-ecto", tech_mode="scheduled",
        scheduled_unlocks=[{"node": "ectogenesis", "year": 2600, "scope": "origin"}], **pair)
    # C tier arm: generation x fusion-torch, lambda default, Ts 250, end 3400
    tier = dict(pair, settlement_lifetime_years=250)
    add("tier-gen-fusion-off", **tier)
    add("tier-gen-fusion-t1", tech_mode="emergent", tech_tiers_enabled=["T1"], **tier)
    add("tier-gen-fusion-t12", tech_mode="emergent", tech_tiers_enabled=["T1", "T2"], **tier)
    add("tier-gen-fusion-t123", tech_mode="emergent", tech_tiers_enabled=["T1", "T2", "T3"], **tier)
    # D: uneven-development readout
    add("readout-robotic-oneg", propulsion_profile="one-g-flip", payload_profile="robotic",
        end_year=3400, failure_rate_per_year=0, settlement_lifetime_years=250,
        tech_mode="emergent", tech_tiers_enabled=["T1", "T2"])
    return out

def metrics(got, geom):
    dist = {o["id"]: o["distance_ly"] for o in geom["objects"]}
    settled_sys = {c["id"] for c in got["colonies"]} - {geom["origin"]}
    front = max((dist[s] for s in settled_sys), default=0)
    def reach(threshold):
        years = [c["arrived"] for c in got["colonies"] if dist[c["id"]] >= threshold and c["id"] != geom["origin"]]
        return min(years) if years else None
    launches = [e["depart"] for e in got["events"] if e.get("type") == "SETTLE"]
    expiries = [e["at"] for e in got["events"] if e.get("type") == "EXPIRE"]
    g = next((c["arrived"] for c in got["colonies"] if c["id"] == "G"), None)
    return {"front_ly": front, "front_reach_10ly_year": reach(10), "front_reach_25ly_year": reach(25),
            "first_daughter_launch_year": min(launches) if launches else None,
            "first_expire_year": min(expiries) if expiries else None,
            "target_G_arrival": g}

def run(go_binary, fixture, profiles_path, out_path):
    geom = json.loads(Path(fixture).read_text())
    profs = json.loads(Path(profiles_path).read_text())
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
                t = e.get("type", "SETTLE")
                counts[t] = counts.get(t, 0) + 1
            row = {"cell": cid,
                   "propulsion": sc.get("propulsion_profile"),
                   "payload": sc.get("payload_profile"),
                   "start_year": sc["start_year"], "end_year": sc["end_year"],
                   "horizon_years": sc["end_year"] - sc["start_year"],
                   "tech_mode": sc.get("tech_mode", "off"),
                   "tech_tiers_enabled": sc.get("tech_tiers_enabled"),
                   "breakthroughs": sc.get("breakthroughs", []),
                   "Ts": sc.get("settlement_lifetime_years"),
                   "lambda": sc.get("failure_rate_per_year", "payload-default"),
                   "settled": got["settled"], "matured": got["matured"],
                   "events": counts, "warnings": got.get("warnings", []),
                   "ledger_sha256": digest(got)}
            row.update(metrics(got, geom))
            rows.append(row)
    by_id = {r["cell"]: r for r in rows}
    # Headline gate: realistic profiles settle at long horizon (slice 1: 0).
    for cid in ("long-fusion-torch-generation-e3400", "long-fusion-torch-seed-e3400",
                "long-one-g-flip-generation-e3400"):
        if by_id[cid]["settled"] <= 0:
            raise AssertionError(f"long-horizon gate: {cid} settled 0")
    deltas = {"horizon": [], "overlay2": [], "paired_tech": [], "tiers": []}
    for prop, pay in itertools.product(("fusion-torch", "one-g-flip"), ("generation", "seed", "robotic")):
        a, b = by_id[f"long-{prop}-{pay}-e2900"], by_id[f"long-{prop}-{pay}-e3400"]
        deltas["horizon"].append({"pair": f"{prop}/{pay}: horizon 1000 vs 500 yr",
                                   "settled_delta": b["settled"] - a["settled"],
                                   "matured_delta": b["matured"] - a["matured"]})
    for prop, pay in (("fusion-torch", "generation"), ("one-g-flip", "seed")):
        for lam in ("0", "def"):
            a, b = by_id[f"overlay2-{prop}-{pay}-ts300-lam{lam}"], by_id[f"overlay2-{prop}-{pay}-ts100-lam{lam}"]
            deltas["overlay2"].append({"pair": f"{prop}/{pay}: Ts 100 vs 300 (lambda={lam})",
                                        "settled_delta": b["settled"] - a["settled"],
                                        "matured_delta": b["matured"] - a["matured"]})
        for ts in (100, 300):
            a, b = by_id[f"overlay2-{prop}-{pay}-ts{ts}-lam0"], by_id[f"overlay2-{prop}-{pay}-ts{ts}-lamdef"]
            deltas["overlay2"].append({"pair": f"{prop}/{pay}: lambda default vs 0 (Ts={ts})",
                                        "settled_delta": b["settled"] - a["settled"],
                                        "matured_delta": b["matured"] - a["matured"]})
    def paired(off_id, on_id, label):
        a, b = by_id[off_id], by_id[on_id]
        return {"pair": label,
                "settled_delta": b["settled"] - a["settled"],
                "matured_delta": b["matured"] - a["matured"],
                "front_ly_delta": b["front_ly"] - a["front_ly"],
                "target_G_arrival_delta": (None if a["target_G_arrival"] is None or b["target_G_arrival"] is None
                                           else b["target_G_arrival"] - a["target_G_arrival"]),
                "first_expire_year_on": b["first_expire_year"]}
    deltas["paired_tech"].append(paired("pair-gen-fusion-off", "pair-gen-fusion-emergent",
                                        "generation x fusion-torch: emergent [T1,T2] vs off"))
    deltas["paired_tech"].append(paired("pair-gen-fusion-off", "pair-gen-fusion-sched-ag",
                                        "generation x fusion-torch: scheduled artificial-gravity@2600 vs off"))
    deltas["paired_tech"].append(paired("pair-gen-fusion-off", "pair-gen-fusion-sched-ecto",
                                        "generation x fusion-torch: scheduled ectogenesis@2600 vs off"))
    deltas["tiers"].append(paired("tier-gen-fusion-off", "tier-gen-fusion-t1",
                                  "generation x fusion-torch Ts250: emergent [T1] vs off"))
    deltas["tiers"].append(paired("tier-gen-fusion-off", "tier-gen-fusion-t12",
                                  "generation x fusion-torch Ts250: emergent [T1,T2] vs off"))
    deltas["tiers"].append(paired("tier-gen-fusion-off", "tier-gen-fusion-t123",
                                  "generation x fusion-torch Ts250: emergent [T1,T2,T3] vs off"))
    readouts = {}
    for cid in ("readout-robotic-oneg", "tier-gen-fusion-t12"):
        got = ledgers[cid]
        readouts[cid] = {
            "unlocks": [{"colony": e["colony"], "node": e["node"], "cause": e["cause"], "at": e["at"]}
                        for e in got["events"] if e.get("type") == "TECH_UNLOCK"],
            "diffusion_trace": [{"type": e["type"], "from": e["from"], "to": e["to"], "node": e["node"],
                                 "at": e.get("depart", e.get("arrive"))}
                                for e in got["events"] if e.get("type") in ("TECH_SEND", "TECH_RECEIVE")],
        }
    result = {"schema": "public.world-systems.r23-doe.v2",
              "status": "R23_DOE_V2_PASS",
              "cells": len(rows), "parity_executions": 2 * len(rows),
              "rows": rows, "deltas": deltas, "readouts": readouts}
    Path(out_path).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R23_DOE_V2_PASS", "cells": len(rows)}, sort_keys=True))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--fixture", required=True)
    ap.add_argument("--profiles", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.go, a.fixture, a.profiles, a.out)
