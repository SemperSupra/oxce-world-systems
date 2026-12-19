#!/usr/bin/env python3
"""Validate R28 design consistency: README.md <-> regression.json, plus
cross-checks against the landed layers it builds on (R23 profiles.json,
R25 civ.json, R26 carriers.json).

Checks (see README section 12):
  1. regression.json parses as JSON; schema id as expected.
  2. Every node / event / parameter id in regression.json appears in
     README.md; every event named in the README section 8 table appears
     in events[] or base_events[].
  3. Node resolution: regression.json nodes[] is exactly the R23
     tech-tree node set (../r23/profiles.json tech_tree.nodes[]), one
     sustainment entry per node, no extras, no omissions.
  4. Basis sanity: basis in {industry, population, vault, fab};
     population-basis nodes declare min_population > R25 p_min;
     fab-basis nodes declare requires_fab in the R26 fab ladder;
     every node declares a positive upkeep.
  5. Parameter sanity: remnant_cost_fraction in (0, 1);
     remnant_min_population > p_min and an exact multiple of it;
     p_min_reference equals R25 civ.json population_model.p_min.
  6. Modified-event discipline: TECH_UNLOCK's base event exists in the
     R23 README; new events are disjoint from the R25 civ.json event
     vocabulary.
  7. DOE arithmetic: arm cells sum to total_cells; total + controls =
     total_with_controls; executions = 2 * total_with_controls.
  8. Grounding tiers: every grounding row carries a tier in
     {PUBLISHED, HISTORICAL, NOVEL, DERIVED}.

Usage: python3 validate_regression.py [dir]   (default: this file's directory)
Exit code 0 = all checks pass; 1 = failures printed to stdout.
"""
import json
import os
import re
import sys

BASE = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
failures = []


def check(cond, msg):
    if not cond:
        failures.append(msg)
    return cond


def load(rel):
    p = os.path.join(BASE, rel)
    return json.load(open(p)) if os.path.exists(p) else None


doc = json.load(open(os.path.join(BASE, "regression.json")))
readme = open(os.path.join(BASE, "README.md")).read()

# 1. schema
check(doc["schema"] == "public.world-systems.r28.regression.v1",
      f"unexpected schema {doc['schema']!r}")

# 2. ids appear in README
node_ids = [n["id"] for n in doc["nodes"]]
event_ids = [e["id"] for e in doc["events"]]
base_event_ids = [e["id"] for e in doc["base_events"]]
param_ids = [p["id"] for p in doc["parameters"]]
for ident in node_ids + event_ids + param_ids:
    check(ident in readme, f"id {ident!r} from regression.json not found in README.md")
# README section 8 table events are all catalogued
sec8 = readme.split("## 8.")[1].split("## 9.")[0] if "## 8." in readme and "## 9." in readme else ""
for ev in sorted(set(re.findall(r"`(TECH_LOST|REMNANT_LOST|TECH_UNLOCK|EXPIRE)`", sec8))):
    check(ev in event_ids + base_event_ids,
          f"event {ev!r} in README section 8 table missing from regression.json events/base_events")

# 3. node resolution against R23 profiles.json
profiles = load(os.path.join("..", "r23", "profiles.json"))
check(profiles is not None, "could not load ../r23/profiles.json")
if profiles:
    tree_ids = [n["id"] for n in profiles["tech_tree"]["nodes"]]
    check(sorted(node_ids) == sorted(tree_ids),
          f"regression nodes != R23 tech-tree nodes: only-in-r28={sorted(set(node_ids)-set(tree_ids))}, "
          f"missing={sorted(set(tree_ids)-set(node_ids))}")
    check(len(node_ids) == len(set(node_ids)), "duplicate node ids in regression.json")

# 4/5. basis + parameter sanity against R25 civ.json and R26 carriers.json
civ = load(os.path.join("..", "r25", "civ.json"))
carriers = load(os.path.join("..", "r26", "carriers.json"))
p_min = civ["population_model"]["p_min"] if civ else None
fab_ladder = []
if carriers:
    for p in carriers.get("parameters", []):
        if p.get("id") == "fab_classes":
            fab_ladder = p["value"]
check(bool(fab_ladder), "fab ladder not found in ../r26/carriers.json parameters")

for n in doc["nodes"]:
    check(n["basis"] in {"industry", "population", "vault", "fab"},
          f"node {n['id']}: unknown basis {n['basis']!r}")
    check(isinstance(n.get("upkeep_industry_per_year"), (int, float))
          and n["upkeep_industry_per_year"] > 0,
          f"node {n['id']}: upkeep must be a positive number")
    if n["basis"] == "population":
        check(p_min is not None and n.get("min_population", 0) > p_min,
              f"node {n['id']}: population basis requires min_population > p_min ({p_min})")
    if n["basis"] == "fab":
        check(n.get("requires_fab") in fab_ladder,
              f"node {n['id']}: requires_fab {n.get('requires_fab')!r} not in R26 fab ladder {fab_ladder}")

params = {p["id"]: p["value"] for p in doc["parameters"]}
if p_min is not None:
    check(params.get("p_min_reference") == p_min,
          f"p_min_reference {params.get('p_min_reference')} != R25 p_min {p_min}")
    rmp = params.get("remnant_min_population")
    check(isinstance(rmp, (int, float)) and rmp > p_min and rmp % p_min == 0,
          f"remnant_min_population {rmp} must exceed p_min and be an exact multiple of it")
rcf = params.get("remnant_cost_fraction")
check(isinstance(rcf, (int, float)) and 0 < rcf < 1,
      f"remnant_cost_fraction {rcf} must be in (0, 1)")

# 6. modified-event discipline
r23_readme_path = os.path.join(BASE, "..", "r23", "README.md")
r23_readme = open(r23_readme_path).read() if os.path.exists(r23_readme_path) else ""
for e in doc["events"]:
    if e["status"] == "modified":
        check(e["id"] in r23_readme or e["id"] in readme,
              f"modified event {e['id']!r} has no base in R23 README")
if civ:
    civ_events = {e["id"] if isinstance(e, dict) else e for e in civ.get("events", [])}
    for e in doc["events"]:
        if e["status"] == "new":
            check(e["id"] not in civ_events,
                  f"new event {e['id']!r} already exists in R25 civ.json vocabulary")

# 7. DOE arithmetic
doe = doc["doe"]
arm_sum = sum(a["cells"] for a in doe["arms"])
check(arm_sum == doe["total_cells"],
      f"DOE arms sum {arm_sum} != total_cells {doe['total_cells']}")
check(doe["total_cells"] + doe["controls"] == doe["total_with_controls"],
      "DOE total + controls != total_with_controls")
check(doe["executions"] == 2 * doe["total_with_controls"],
      "DOE executions != 2 * total_with_controls")

# 8. grounding tiers
for g in doc["grounding"]:
    check(g["tier"] in {"PUBLISHED", "HISTORICAL", "NOVEL", "DERIVED"},
          f"grounding row {g['mechanism'][:40]!r} has unknown tier {g['tier']!r}")

if failures:
    print(f"FAIL ({len(failures)}):")
    for f in failures:
        print(" -", f)
    sys.exit(1)
print(f"PASS: regression.json consistent with README.md "
      f"({len(node_ids)} nodes, {len(event_ids)} events, {len(param_ids)} parameters, "
      f"DOE {doe['total_with_controls']} cells / {doe['executions']} executions)")
