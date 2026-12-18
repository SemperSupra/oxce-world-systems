#!/usr/bin/env python3
"""Validate R27 design consistency: README.md <-> polities.json, plus
cross-checks against the landed layers it builds on (R23 profiles.json,
R24 sol.json, R25 civ.json).

Checks (see README section 15):
  1. polities.json parses as JSON; schema id as expected.
  2. Every polity / trait / event / posture id in polities.json appears
     in README.md, and every event id in the README section 9 table
     appears in polities.json events[].
  3. Reference resolution: fixture tech nodes resolve against
     ../r24/sol.json tech_tree nodes; payload preferences against
     ../r23/profiles.json payload_profiles; resource ids against
     ../r25/civ.json resources; polity relations pairs name declared
     polities; node_cognates r24 ids resolve against sol.json.
  4. Trait sanity: secession_posture modifiers keep the R25 schism
     (0.6) and secede (0.75) thresholds inside (0, 1]; diffusion
     thresholds in range; membership caps as declared.
  5. Reduction neutrality: the neutral value of every trait exists in
     its enum and is the identity (zero modifiers, unit multipliers,
     R25 selection unchanged), as README section 11 requires.
  6. REFUSE extensions: added reasons are disjoint from the R25
     civ.json REFUSE reason enum; refused values resolve against it.
  7. DOE arithmetic: arm cells sum to total_cells; total + controls =
     total_with_controls; executions = 2 * total_with_controls.
  8. Fixture shape: >= 3 founding polities, each archetype-labelled;
     exactly one reference polity with drift_offset 0.0.

Usage: python3 validate_polities.py [dir]   (default: this file's directory)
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


def load(rel):
    p = os.path.join(BASE, rel)
    return json.load(open(p)) if os.path.exists(p) else None


doc = json.load(open(os.path.join(BASE, "polities.json")))
readme = open(os.path.join(BASE, "README.md")).read()

check(doc["schema"] == "public.world-systems.r27.polities.v1",
      f"unexpected schema {doc['schema']!r}")

polities = doc["founding_fixture"]["polities"]
polity_ids = [p["id"] for p in polities]
trait_ids = [t["id"] for t in doc["political_traits"]]
event_ids = [e["id"] for e in doc["events"]]
posture_ids = list(doc["economic_traits"][0]["values"])

# 2. id cross-consistency (polities.json -> README)
for i in polity_ids + trait_ids + event_ids + posture_ids:
    check(i in readme, f"id {i!r} from polities.json missing in README.md")
for t in doc["political_traits"]:
    for v in t["values"]:
        check(v in readme, f"trait {t['id']}: value {v!r} missing in README.md")
for name in doc["constants"]:
    if name != "status":
        check(name in readme, f"constant {name!r} from polities.json missing in README.md")

# 2b. README section 9 table -> polities.json
sec9 = readme.split("## 9. Event vocabulary", 1)[1].split("## 10.", 1)[0]
for line in sec9.splitlines():
    if line.startswith("| `"):
        token = line.split("`")[1].split()[0].rstrip("`")
        check(token in event_ids or token.replace(" (extended)", "") in event_ids,
              f"event {token!r} in README section 9 table missing in polities.json")

# 3. reference resolution against landed layers
sol = load(os.path.join("..", "r24", "sol.json"))
prof = load(os.path.join("..", "r23", "profiles.json"))
civ = load(os.path.join("..", "r25", "civ.json"))
if sol is not None:
    node_ids = {n["id"] for n in sol["tech_tree"]["nodes"]}
    body_ids = {b["id"] for b in sol["bodies"]}
    for p in polities:
        for n in p["tech"]["unlocked"] + p["tech"]["research_priority"]:
            check(n in node_ids, f"polity {p['id']}: tech node {n!r} not in r24/sol.json")
        check(set(p["tech"]["tier_access"]) <= {"T1", "T2", "T3"},
              f"polity {p['id']}: tier_access outside T1-T3")
        check(p["seat"] in body_ids, f"polity {p['id']}: seat {p['seat']!r} not a sol body")
    for pair in doc["node_cognates"]["pairs"]:
        check(pair["r24"] in node_ids,
              f"node_cognates: r24 id {pair['r24']!r} not in r24/sol.json")
if prof is not None:
    payload_ids = {x["id"] for x in prof["payload_profiles"]}
    for p in polities:
        for pid in p["launch_policy"]["payload_preferences"]:
            check(pid in payload_ids,
                  f"polity {p['id']}: payload {pid!r} not in r23/profiles.json")
if civ is not None:
    resource_ids = {r["id"] for r in civ["resources"]}
    for p in polities:
        for r in p["resources"]["initial_stocks"]:
            check(r in resource_ids, f"polity {p['id']}: resource {r!r} not in r25/civ.json")
    refuse = [e for e in civ["events"] if e["id"] == "REFUSE"][0]
    ext = doc["refuse_extensions"]
    check(not (set(ext["reason_enum_additions"]) & set(refuse["reason_enum"])),
          "REFUSE reason additions collide with the R25 enum")
    for c in ext["cases"]:
        check(c["refused"] in refuse["refused_enum"],
              f"REFUSE case {c['case']}: refused {c['refused']!r} not in R25 refused enum")
        check(c["reason"] in ext["reason_enum_additions"],
              f"REFUSE case {c['case']}: reason {c['reason']!r} not in declared additions")

for pair in doc["founding_fixture"]["initial_polity_relations"]["pairs"]:
    check(pair["a"] in polity_ids and pair["b"] in polity_ids,
          f"polity relations pair names an undeclared polity: {pair}")
    check(-1.0 <= pair["r"] <= 1.0, f"polity relations value out of range: {pair}")

for p in polities:
    op = p["belief"]["official_package"]
    check(op is None or op.startswith("belief:"),
          f"polity {p['id']}: official_package {op!r} is not a belief package id")

# 4. trait sanity
traits = {t["id"]: t["values"] for t in doc["political_traits"]}
for name, v in traits["secession_posture"].items():
    check(0.0 < 0.6 + v["schism_threshold_modifier"] <= 1.0,
          f"secession_posture {name}: modified schism threshold leaves (0, 1]")
    check(0.0 < 0.75 + v["secede_threshold_modifier"] <= 1.0,
          f"secession_posture {name}: modified secede threshold leaves (0, 1]")
gd = traits["diffusion_policy"]["guarded"]["export_control_relations_threshold"]
check(gd is not None and -1.0 <= gd < 0.0, "guarded export-control threshold out of range")
check(traits["diffusion_policy"]["closed"]["inter_polity_transmission"] == "forbidden",
      "closed diffusion policy must forbid inter-polity transmission")
check(traits["membership_regime"]["exclusive"]["max_political_memberships"] == 1,
      "exclusive membership cap must be 1")
check(traits["membership_regime"]["dual"]["max_political_memberships"] == 2,
      "dual membership cap must be 2")
check(traits["membership_regime"]["open"]["max_political_memberships"] is None,
      "open membership cap must be null (uncapped)")
for p in polities:
    for tid, val in p["traits"].items():
        if tid == "economic_posture":
            check(val in posture_ids, f"polity {p['id']}: posture {val!r} undeclared")
        else:
            check(val in traits[tid], f"polity {p['id']}: {tid} value {val!r} undeclared")

# 5. reduction neutrality (README section 11): identity values must exist
sp = traits["secession_posture"]["neutral"]
check(sp["secede_threshold_modifier"] == 0.0 and sp["schism_threshold_modifier"] == 0.0,
      "neutral secession_posture is not the identity")
est = traits["establishment"]["none"]
check(est["belief_tolerance_multiplier"] == 1.0 and est["official_package"] is None,
      "establishment 'none' is not the identity")
neu = doc["economic_traits"][0]["values"]["neutral"]
check(all(v == 1.0 for v in neu["production_multipliers"].values())
      and neu["stock_cap_years_multiplier"] == 1.0
      and "unchanged" in neu["dependency_selection"],
      "neutral economic posture is not the identity")
check(traits["launch_authority"]["distributed"]["directives"] is False
      and traits["launch_authority"]["distributed"]["authorization_test"] is False,
      "distributed launch_authority must have neither directives nor authorization")
check("neutral template" in doc["backward_compatibility"]["reduction_configuration"],
      "backward_compatibility does not name the neutral template")
check("secession" in doc["backward_compatibility"]["statement"]
      and "second polity" in doc["backward_compatibility"]["statement"],
      "backward_compatibility statement does not scope the secession boundary "
      "(README section 11: a secession ends the reduction regime)")

# 6b. emergent-polity event shape
pf = [e for e in doc["events"] if e["id"] == "POLITY_FOUNDED"]
check(len(pf) == 1 and pf[0]["cause_enum"] == ["secession"],
      "POLITY_FOUNDED must exist with cause_enum [secession]")

# 7. DOE arithmetic
doe = doc["doe_sketch"]
arm_sum = sum(a["cells"] for a in doe["arms"])
check(arm_sum == doe["total_cells"],
      f"DOE arms sum to {arm_sum}, total_cells says {doe['total_cells']}")
check(doe["total_cells"] + doe["controls"] == doe["total_with_controls"],
      "DOE total_with_controls arithmetic mismatch")
check(doe["executions"] == 2 * doe["total_with_controls"],
      "DOE executions != 2 * total_with_controls")

# 8. fixture shape
check(len(polities) >= 3, "founding fixture must carry at least 3 polities")
for p in polities:
    check("ARCHETYPE" in p["archetype_note"],
          f"polity {p['id']}: archetype_note does not label it an ARCHETYPE")
zeros = [p["id"] for p in polities if p["drift_offset"] == 0.0]
check(len(zeros) == 1, f"exactly one reference polity must have drift_offset 0.0, found {zeros}")
check(all(0.0 <= p["drift_offset"] <= 1.0 for p in polities),
      "drift_offset outside [0, 1]")

# not_in_scope must carry the warfare seam with the settled owner direction
war = [n for n in doc["not_in_scope"] if n["id"] == "warfare"]
check(len(war) == 1 and "settled" in war[0]["statement"] and "R25" in war[0]["statement"],
      "not_in_scope warfare item missing or does not record the R25 seam / settled direction")

if failures:
    print(f"FAIL ({len(failures)}):")
    for f in failures:
        print(" -", f)
    sys.exit(1)
print(f"PASS: polities.json consistent with README.md "
      f"({len(polity_ids)} polities, {len(trait_ids)} political traits, "
      f"{len(event_ids)} events, DOE {doe['total_with_controls']} cells / "
      f"{doe['executions']} executions)")
