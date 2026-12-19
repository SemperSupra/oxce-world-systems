#!/usr/bin/env python3
"""Validate R25 design consistency: README.md <-> civ.json (+ cross-checks
against the R23 profiles.json and R24 sol.json it builds on).

Checks (see README section 11):
  1. civ.json parses as JSON.
  2. Every resource / event / expire-cause id in civ.json appears in
     README.md, and every event id in the README section 5 table appears
     in civ.json.
  3. Reference resolution: event cause enums resolve to expire_causes or
     to the event's own declared enum; resource enums resolve to
     resources[]; dependency/launch rules name only declared resources.
  4. Threshold ordering: belief_schism < schism < secede <
     retention_drift_limit.
  5. DOE arithmetic: arm cells sum to total_cells; total + controls =
     total_with_controls; executions = 2 * total_with_controls.
  6. Capacity classes used in capacity_model.sol_bodies exist in
     capacity_model.envelope_classes; Sol body ids resolve against
     ../r24/sol.json when present.
  7. Payload ids used in population_model / launch_policy resolve against
     ../r23/profiles.json payload_profiles when present.

Usage: python3 validate_civ.py [dir]   (default: this file's directory)
Exit code 0 = all checks pass; 1 = failures printed to stdout.
"""
import json
import os
import sys

BASE = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
failures = []


def check(cond, msg):
    if not cond:
        failures.append(msg)
    return cond


doc = json.load(open(os.path.join(BASE, "civ.json")))
readme = open(os.path.join(BASE, "README.md")).read()

check(doc["schema"] == "public.world-systems.r25.civ.v1",
      f"unexpected schema {doc['schema']!r}")

# 2. id cross-consistency (civ.json -> README)
resource_ids = [r["id"] for r in doc["resources"]]
event_ids = [e["id"] for e in doc["events"]]
cause_ids = [c["id"] for c in doc["expire_causes"]]
for i in resource_ids + event_ids + cause_ids:
    check(i in readme, f"id {i!r} from civ.json missing in README.md")
for name in doc["thresholds"]:
    if name != "status" and name != "meanings":
        check(name in readme, f"threshold {name!r} from civ.json missing in README.md")

# 2b. README section 5 table -> civ.json (event ids are the backticked
# leading token of each table row in section 5)
sec5 = readme.split("## 5. Event vocabulary", 1)[1].split("## 6.", 1)[0]
for line in sec5.splitlines():
    if line.startswith("| `"):
        token = line.split("`")[1].split()[0].rstrip("`")
        for part in token.split("/"):
            check(part in event_ids,
                  f"event {part!r} in README section 5 table missing in civ.json")

# 3. reference resolution
for e in doc["events"]:
    for c in e.get("cause_enum", []):
        if e["id"] in ("EXPIRE", "DECLINE"):
            check(c in cause_ids,
                  f"event {e['id']}: cause {c!r} not in expire_causes")
    for r in e.get("resource_enum", []):
        check(r in resource_ids,
              f"event {e['id']}: resource {r!r} not in resources")
    for v in e.get("refused_enum", []) + e.get("reason_enum", []):
        check(v in readme, f"event {e['id']}: enum value {v!r} missing in README.md")
check(set(doc["dependency_model"]["events"]) <= set(event_ids),
      "dependency_model names an undeclared event")
check(doc["launch_policy"]["population_gate"] and doc["dependency_model"]["cascade_rule"],
      "launch/dependency rules missing")

# 4. threshold ordering
t = doc["thresholds"]
check(t["belief_schism"] < t["schism"] < t["secede"] < t["retention_drift_limit"],
      "threshold ordering violated: need belief_schism < schism < secede < retention_drift_limit")
check(t["secede_relations"] == doc["thresholds"]["refuse_launch_relations"],
      "secede_relations and refuse_launch_relations disagree")
bands = doc["relations_model"]["bands"]
check("hostile" in bands and "-0.5" in bands["hostile"],
      "relations bands: hostile band missing or not at R <= -0.5")

# 5. DOE arithmetic
doe = doc["doe_sketch"]
arm_sum = sum(a["cells"] for a in doe["arms"])
check(arm_sum == doe["total_cells"],
      f"DOE arms sum to {arm_sum}, total_cells says {doe['total_cells']}")
check(doe["total_cells"] + doe["controls"] == doe["total_with_controls"],
      "DOE total_with_controls arithmetic mismatch")
check(doe["executions"] == 2 * doe["total_with_controls"],
      "DOE executions != 2 * total_with_controls")

# 6. capacity classes + Sol body resolution
classes = set(doc["capacity_model"]["envelope_classes"]["classes"])
for body, entry in doc["capacity_model"]["sol_bodies"]["bodies"].items():
    check(entry["class"] in classes,
          f"sol body {body}: class {entry['class']!r} not an envelope class")
sol_path = os.path.join(BASE, "..", "r24", "sol.json")
if os.path.exists(sol_path):
    sol = json.load(open(sol_path))
    sol_ids = {b["id"] for b in sol["bodies"]}
    for body in doc["capacity_model"]["sol_bodies"]["bodies"]:
        check(body in sol_ids, f"sol body {body!r} not in r24/sol.json")

# 7. payload resolution against R23
prof_path = os.path.join(BASE, "..", "r23", "profiles.json")
if os.path.exists(prof_path):
    prof = json.load(open(prof_path))
    payload_ids = {p["id"] for p in prof["payload_profiles"]}
    for src in (doc["population_model"]["growth_rate_per_year_by_payload"],
                doc["launch_policy"]["p0_default_by_payload"]):
        for pid in src:
            check(pid in payload_ids,
                  f"payload {pid!r} not in r23/profiles.json payload_profiles")

# not_in_scope must carry the warfare deferred item with owner direction
war = [n for n in doc["not_in_scope"] if n["id"] == "warfare"]
check(len(war) == 1 and "settled" in war[0]["statement"] and "R26" in war[0]["statement"],
      "not_in_scope warfare item missing, or does not record the settled owner direction / R26 seam")

# 8. normative extension (R26 section 6): the section 6.4.2 civ.json
# amendments — REFUSE reason_enum gains normative, BELIEF_FORK gains
# text_version, ADOPT gains adherence — plus the normative_model
# record and the two section 6 constants, cross-checked against the
# design authority in r26/carriers.json.
refuse_ev = next(e for e in doc["events"] if e["id"] == "REFUSE")
check("normative" in refuse_ev["reason_enum"],
      "REFUSE reason_enum missing 'normative' (R26 section 6.4.2)")
fork_ev = next(e for e in doc["events"] if e["id"] == "BELIEF_FORK")
check("text_version" in fork_ev["fields"],
      "BELIEF_FORK fields missing 'text_version' (R26 section 6.3)")
adopt_ev = next(e for e in doc["events"] if e["id"] == "ADOPT")
check("adherence" in adopt_ev["fields"],
      "ADOPT fields missing 'adherence' (R26 section 6.2)")
check("normative_model" in doc, "civ.json missing the normative_model section (R26 section 6)")
carriers_path = os.path.join(BASE, "..", "r26", "carriers.json")
if os.path.exists(carriers_path):
    carriers = json.load(open(carriers_path))
    cparams = {p["id"]: p["value"] for p in carriers["parameters"]}
    for key in ("normative_gate_threshold", "adherence_contact_step"):
        check(doc["thresholds"].get(key) == cparams[key],
              f"threshold {key!r} != r26/carriers.json parameter value "
              f"({doc['thresholds'].get(key)!r} vs {cparams[key]!r})")

if failures:
    print(f"FAIL ({len(failures)}):")
    for f in failures:
        print(" -", f)
    sys.exit(1)
print(f"PASS: civ.json consistent with README.md "
      f"({len(resource_ids)} resources, {len(event_ids)} events, {len(cause_ids)} expire causes, "
      f"DOE {doe['total_with_controls']} cells / {doe['executions']} executions)")
