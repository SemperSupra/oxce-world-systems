#!/usr/bin/env python3
"""R24 consistency checker: sol.json parses, required fields present,
and every body id / tech node id / propulsion id appears in README.md."""
import json, pathlib, sys
here = pathlib.Path(__file__).parent
sol = json.loads((here / "sol.json").read_text())
readme = (here / "README.md").read_text()
errs = []
if sol.get("schema") != "public.world-systems.r24.sol.v1":
    errs.append("schema id mismatch")
for b in sol["bodies"]:
    for f in ("id", "name", "roles"):
        if f not in b: errs.append(f"body {b.get('id')} missing {f}")
    if b["id"] not in readme: errs.append(f"body {b['id']} not in README")
for n in sol["tech_tree"]["nodes"]:
    for f in ("id", "tier", "prereqs", "effect"):
        if f not in n: errs.append(f"node {n.get('id')} missing {f}")
    if n["id"] not in readme: errs.append(f"node {n['id']} not in README")
    for p in n["prereqs"]:
        if p not in {x["id"] for x in sol["tech_tree"]["nodes"]}:
            errs.append(f"node {n['id']} prereq {p} unknown")
for p in sol["propulsion_profiles"]:
    if p["id"] not in readme: errs.append(f"propulsion {p['id']} not in README")
for w in sol["windows"]:
    if not w["pair"].startswith("earth-"): errs.append(f"window {w['pair']} malformed")
for d in sol["dv_budgets_km_s_from_leo"]:
    if not isinstance(d["dv"], (int, float)): errs.append(f"dv entry {d} not numeric")
if errs:
    print("FAIL"); [print(" -", e) for e in errs]; sys.exit(1)
print(f"PASS: {len(sol['bodies'])} bodies, {len(sol['tech_tree']['nodes'])} tech nodes, "
      f"{len(sol['propulsion_profiles'])} propulsion profiles, {len(sol['windows'])} windows, "
      f"{len(sol['dv_budgets_km_s_from_leo'])} dv budgets — JSON matches README")
