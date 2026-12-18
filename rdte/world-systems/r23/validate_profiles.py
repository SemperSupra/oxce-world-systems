#!/usr/bin/env python3
"""Validate R23 design consistency: README.md <-> profiles.json.

Checks (see README section 9):
  1. profiles.json parses as JSON.
  2. Every propulsion / payload / breakthrough id in profiles.json appears
     in README.md (the reverse direction holds by construction of the
     catalog tables; spot anchors are checked via the id list).
  3. interactions[] covers exactly the 36 scenario-payload x propulsion
     cells, each once.
  4. Every relaxed_by and viability_requires reference resolves to a
     breakthrough id.
  5. The worked examples recompute from the profile parameters using the
     README section 2 formulas (Newtonian phases; relativistic rocket
     equations) and match the values recorded in profiles.json.

Usage: python3 validate_profiles.py [dir]   (default: this file's directory)
Exit code 0 = all checks pass; 1 = failures printed to stdout.
"""
import json
import math
import os
import sys

BASE = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
failures = []


def check(cond, msg):
    if not cond:
        failures.append(msg)
    return cond


doc = json.load(open(os.path.join(BASE, "profiles.json")))
readme = open(os.path.join(BASE, "README.md")).read()

# 2. id cross-consistency
ids = []
for key in ("propulsion_profiles", "payload_profiles", "breakthroughs"):
    ids += [x["id"] for x in doc[key]]
for i in ids:
    check(i in readme, f"id {i!r} from profiles.json missing in README.md")

# 3. matrix coverage (scenario payloads only; legacy-unspecified has no matrix)
scenario_payloads = [y["id"] for y in doc["payload_profiles"] if not y.get("compat_only")]
props = [p["id"] for p in doc["propulsion_profiles"]]
pairs = [(i["payload"], i["propulsion"]) for i in doc["interactions"]]
check(len(pairs) == len(set(pairs)), "duplicate interaction cells")
expected = {(y, p) for y in scenario_payloads for p in props}
check(set(pairs) == expected,
      f"interaction coverage mismatch: missing={sorted(expected - set(pairs))} extra={sorted(set(pairs) - expected)}")

# 4. reference resolution
toggles = {b["id"] for b in doc["breakthroughs"]}
for i in doc["interactions"]:
    for r in i["relaxed_by"]:
        check(r in toggles, f"interaction {i['payload']}x{i['propulsion']}: relaxed_by {r!r} unresolved")
for y in doc["payload_profiles"]:
    for r in y.get("viability_requires", []):
        check(r in toggles, f"payload {y['id']}: viability_requires {r!r} unresolved")

# 4b. tech tree: nodes are exactly the breakthroughs, tiers match classes,
# prerequisites resolve and the graph is acyclic
tt = doc.get("tech_tree")
check(tt is not None, "tech_tree section missing")
if tt:
    cls2tier = {"NEAR-TERM": "T1", "SPECULATIVE": "T2", "FICTIONAL": "T3"}
    bmap = {b["id"]: b for b in doc["breakthroughs"]}
    nmap = {n["id"]: n for n in tt["nodes"]}
    check(set(nmap) == set(bmap),
          f"tech nodes != breakthroughs: {sorted(set(bmap) ^ set(nmap))}")
    for n in tt["nodes"]:
        check(n["tier"] == cls2tier[bmap[n["id"]]["class"]],
              f"node {n['id']}: tier {n['tier']} != class {bmap[n['id']]['class']}")
        check(n["cost_research_points"] > 0, f"node {n['id']}: non-positive cost")
        for pre in n["prerequisites"]:
            check(pre in nmap, f"node {n['id']}: prerequisite {pre!r} unresolved")
    # acyclicity via Kahn's algorithm
    indeg = {i: 0 for i in nmap}
    adj = {i: [] for i in nmap}
    for n in tt["nodes"]:
        for pre in n["prerequisites"]:
            adj[pre].append(n["id"])
            indeg[n["id"]] += 1
    queue = [i for i, d in indeg.items() if d == 0]
    seen = 0
    while queue:
        cur = queue.pop()
        seen += 1
        for nxt in adj[cur]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                queue.append(nxt)
    check(seen == len(nmap), "tech tree has a prerequisite cycle")
    for pair in tt["per_colony_state"]["divergence"]["mutual_exclusion"]:
        for member in pair["pair"]:
            check(member in nmap, f"exclusion pair member {member!r} unresolved")

# 5. worked-example arithmetic
C = 299792458.0
G = 9.80665
LY = 9.4607e15
YR = 365.25 * 86400


def rocket(dist_ly, a_g, beta):
    a = a_g * G
    cav = C / a / YR
    c2a = C * C / a / LY
    phi = math.atanh(beta)
    ta = cav * math.sinh(phi)
    xa = c2a * (math.cosh(phi) - 1.0)
    tau = cav * phi
    if 2 * xa >= dist_ly:
        ph = math.acosh(1 + (dist_ly / 2) / c2a)
        return 2 * cav * math.sinh(ph), 2 * cav * ph
    tc = (dist_ly - 2 * xa) / beta
    gamma = 1 / math.sqrt(1 - beta * beta)
    return 2 * ta + tc, 2 * tau + tc / gamma


def newton(dist_ly, a_ms2, beta):
    v = beta * C
    ta = v / a_ms2 / YR
    xa = v * v / (2 * a_ms2) / LY
    return 2 * ta + (dist_ly - 2 * xa) / beta


prof = {p["id"]: p for p in doc["propulsion_profiles"]}
for ex in doc["worked_examples"]:
    p = prof[ex["propulsion"]]
    d = ex["leg_ly"]
    if ex["propulsion"] == "fusion-torch":
        got = round(newton(d, p["accel_ms2"], p["cruise_cap_c"]), 2)
    elif p.get("relativistic"):
        tot, crew = rocket(d, p["accel_g"], p["cruise_cap_c"])
        got = round(tot, 3)
        check(abs(round(crew, 3) - ex["crew_proper_years"]) <= 0.001,
              f"example {ex['id']}: crew time {crew} != {ex['crew_proper_years']}")
    elif ex["propulsion"] == "legacy-ftl":
        got = d / 2.0  # reference speed 2 c, README example D
    else:
        got = d / p["cruise_cap_c"]
    check(abs(got - ex["profile_years"]) <= 0.011,
          f"example {ex['id']}: recomputed {got} != recorded {ex['profile_years']}")

if failures:
    print("FAIL")
    for f in failures:
        print(" -", f)
    sys.exit(1)
print(f"PASS: {len(ids)} catalog ids, {len(pairs)} interaction cells, "
      f"{len(doc['worked_examples'])} worked examples recomputed")
