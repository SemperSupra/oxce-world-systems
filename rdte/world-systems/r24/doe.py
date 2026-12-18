#!/usr/bin/env python3
"""R24 first-slice DOE (design section 6): 36 scenario cells, each executed
by the Go engine and the independent Python oracle (72 parity executions).

Grid (exactly as sketched in the design):
  main grid        18  tiers {T1} x {T1+T2} x {all} x horizons {2100,2150,2200}
                       x propulsion {chem, best-available-per-tier}
  Mars windows      6  chem x 3 tier sets x window {strict, relaxed}, 2200
  breakaway         8  breakaway {on, off} x tiers {T1+T2, all} x {2150, 2200}
  governance probe  4  diffusion {on, off} x tiers {T1+T2, all}, 2200
All cells: payload generation, tech_mode emergent, seed 0, start 2025.

Hard gates: Go == Python (parsed-JSON equality) on every cell; the T1/chem
control cell settles exactly {moon, mars} with mars never matured.
Any gate failure aborts nonzero; nothing is written as PASS.
"""
import argparse, hashlib, json, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from oracle import compute as oracle_compute, load_fixture

T1 = ["T1"]
T12 = ["T1", "T2"]
T123 = ["T1", "T2", "T3"]
OUTER = ["ceres", "ganymede", "callisto", "titan", "triton"]

def canon(obj):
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

def cells():
    out = []
    def add(cid, **kw):
        sc = {"payload_profile": "generation", "tech_mode": "emergent"}
        sc.update(kw)
        out.append((cid, sc))
    for tname, tiers in (("t1", T1), ("t12", T12), ("t123", T123)):
        for h in (2100, 2150, 2200):
            for prop in ("chem", "best"):
                add(f"main-{tname}-{prop}-{h}", end_year=h,
                    tech_tiers_enabled=tiers, propulsion=prop)
    for tname, tiers in (("t1", T1), ("t12", T12), ("t123", T123)):
        for wm in ("strict", "relaxed"):
            add(f"window-{tname}-chem-{wm}", end_year=2200,
                tech_tiers_enabled=tiers, propulsion="chem", window_mode=wm)
    for bk in ("on", "off"):
        for tname, tiers in (("t12", T12), ("t123", T123)):
            for h in (2150, 2200):
                add(f"breakaway-{bk}-{tname}-{h}", end_year=h,
                    tech_tiers_enabled=tiers, propulsion="best",
                    breakaway=(bk == "on"))
    for df in ("on", "off"):
        for tname, tiers in (("t12", T12), ("t123", T123)):
            add(f"diffusion-{df}-{tname}", end_year=2200,
                tech_tiers_enabled=tiers, propulsion="best",
                diffusion=(df == "on"))
    return out

def row(cid, sc, res):
    per_body = {}
    for c in res["colonies"]:
        if c["id"] == "earth":
            continue
        per_body[c["id"]] = {"arrived": c["arrived"], "mature": c["mature"],
                             "is_origin": c["is_origin"]}
    counts = {}
    for e in res["events"]:
        counts[e["type"]] = counts.get(e["type"], 0) + 1
    isru = {}
    for e in res["events"]:
        if e["type"] == "TECH_UNLOCK" and e["node"] == "isru-propellant":
            isru.setdefault(e["colony"], e["at"])
    return {"cell": cid, "scenario": sc, "settled": res["settled"],
            "matured": res["matured"], "per_body": per_body,
            "origins": res["origins"], "events": counts,
            "isru_unlock_year_by_colony": isru,
            "ledger_sha256": digest(res)}

def run(go_binary, sol_path, model_path, out_path):
    fx = load_fixture(sol_path, model_path)
    rows = []
    with tempfile.TemporaryDirectory() as temp:
        p = Path(temp) / "case.json"
        for cid, sc in cells():
            p.write_text(json.dumps(sc, sort_keys=True))
            got = json.loads(subprocess.check_output(
                [go_binary, str(p), str(sol_path), str(model_path)],
                text=True, timeout=120))
            expected = oracle_compute(sc, fx)
            if got != expected:
                raise AssertionError(f"Go/Python parity failure in cell {cid}")
            rows.append(row(cid, sc, got))
    by_id = {r["cell"]: r for r in rows}
    ctl = by_id["main-t1-chem-2200"]
    if set(ctl["per_body"]) != {"moon", "mars"} or ctl["per_body"]["mars"]["mature"] is not None:
        raise AssertionError("T1 control gate failure: expected {moon, mars-expedition}")
    deltas = {"window": [], "breakaway": [], "diffusion": [], "tiers": []}
    for tname in ("t1", "t12", "t123"):
        a = by_id[f"window-{tname}-chem-strict"]["per_body"].get("mars", {})
        b = by_id[f"window-{tname}-chem-relaxed"]["per_body"].get("mars", {})
        deltas["window"].append({
            "pair": f"{tname}: Mars first settlement, window relaxed vs strict",
            "strict_arrival": a.get("arrived"), "relaxed_arrival": b.get("arrived"),
            "arrival_delta_years": (None if a.get("arrived") is None or b.get("arrived") is None
                                    else round(b["arrived"] - a["arrived"], 6))})
    for tname in ("t12", "t123"):
        for h in (2150, 2200):
            a = by_id[f"breakaway-off-{tname}-{h}"]
            b = by_id[f"breakaway-on-{tname}-{h}"]
            outer = {}
            for body in OUTER:
                outer[body] = {"off": a["per_body"].get(body, {}).get("arrived"),
                               "on": b["per_body"].get(body, {}).get("arrived")}
            deltas["breakaway"].append({
                "pair": f"{tname}/{h}: breakaway on vs off (outer-system first settlement)",
                "settled_delta": b["settled"] - a["settled"],
                "matured_delta": b["matured"] - a["matured"], "outer": outer})
    for tname in ("t12", "t123"):
        for df in ("on", "off"):
            r = by_id[f"diffusion-{df}-{tname}"]
            yrs = r["isru_unlock_year_by_colony"]
            spread = (max(yrs.values()) - min(yrs.values())) if len(yrs) > 1 else None
            deltas["diffusion"].append({
                "pair": f"{tname}: isru-propellant unlock-year spread, diffusion {df}",
                "colonies_holding": len(yrs), "spread_years": spread, "years": yrs})
    for prop in ("chem", "best"):
        for h in (2100, 2150, 2200):
            a = by_id[f"main-t1-{prop}-{h}"]
            b = by_id[f"main-t12-{prop}-{h}"]
            c = by_id[f"main-t123-{prop}-{h}"]
            deltas["tiers"].append({
                "pair": f"{prop}/{h}: settled by tier set",
                "t1": a["settled"], "t12": b["settled"], "t123": c["settled"],
                "t1_matured": a["matured"], "t12_matured": b["matured"],
                "t123_matured": c["matured"]})
    result = {"schema": "public.world-systems.r24-doe.v1",
              "status": "R24_DOE_PASS", "cells": len(rows),
              "parity_executions": 2 * len(rows),
              "control": {"cell": "main-t1-chem-2200",
                          "settled_bodies": sorted(ctl["per_body"]),
                          "mars_mature": ctl["per_body"]["mars"]["mature"]},
              "rows": rows, "deltas": deltas}
    Path(out_path).write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": "R24_DOE_PASS", "cells": len(rows)}, sort_keys=True))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--go", required=True)
    ap.add_argument("--sol", default=str(HERE / "sol.json"))
    ap.add_argument("--model", default=str(HERE / "model.json"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    run(a.go, a.sol, a.model, a.out)
