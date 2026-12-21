#!/usr/bin/env python3
"""R30 — Sol-Civ Composition & Versioned Interstellar Handoff.

Design authority: rdte/world-systems/r30/README.md + composition.json
(schemas: public.world-systems.r30.composition.v1, public.world-systems.r30.handoff.v1).
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
WS_DIR = HERE.parent
R23_DIR = WS_DIR / "r23"
R24_DIR = WS_DIR / "r24"
R25_DIR = WS_DIR / "r25"
R27_DIR = WS_DIR / "r27"

COMP_DOC = json.loads((HERE / "composition.json").read_text(encoding="utf-8"))
HANDOFF_SCHEMA = COMP_DOC["handoff_schema"]["schema"]
CONSERVATION_TOL = float(COMP_DOC["handoff_schema"]["conservation_tolerance"])
RESOURCES = tuple(COMP_DOC["handoff_schema"]["resources"])
POSTURES = set(COMP_DOC["posture_bridge"]["postures"])

_ORACLE_CACHE: dict[str, Any] = {}


def _load_oracle(name: str, path: Path) -> Any:
    if name in _ORACLE_CACHE:
        return _ORACLE_CACHE[name]
    parent = str(path.parent)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _ORACLE_CACHE[name] = mod
    return mod


def canon(obj: Any) -> str:
    def norm(o: Any) -> Any:
        if isinstance(o, bool):
            return o
        if isinstance(o, float) and o.is_integer():
            return int(o)
        if isinstance(o, dict):
            return {k: norm(v) for k, v in o.items()}
        if isinstance(o, list):
            return [norm(v) for v in o]
        return o

    return json.dumps(norm(obj), sort_keys=True, separators=(",", ":"))


def sha256_obj(obj: Any) -> str:
    return hashlib.sha256(canon(obj).encode("utf-8")).hexdigest()


class HandoffConservationError(ValueError):
    """Raised when a handoff snapshot fails conservation or schema checks."""


def map_sol_body(body_id: str, civ_cfg: dict[str, Any] | None = None, sol_cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Map a Sol body onto R25 capacity_class and local_fractions (§1)."""
    civ = civ_cfg or json.loads((R25_DIR / "civ.json").read_text(encoding="utf-8"))
    sol = sol_cfg or json.loads((R24_DIR / "sol.json").read_text(encoding="utf-8"))

    cap_model = civ["capacity_model"]
    classes = cap_model["envelope_classes"]["classes"]
    defaults = cap_model["local_fractions"]["by_capacity_class"]
    sol_bodies = cap_model["sol_bodies"]["bodies"]

    body_info = sol_bodies.get(body_id, {"class": "modest"})
    cap_cls = body_info["class"]
    K = float(classes[cap_cls])
    fracs = dict(defaults.get(cap_cls, {"industry": 0.0, "life-support": 0.0, "propellant": 0.0}))

    # Apply ISRU feedstock floor (0.7) from sol.json where non-excluded
    if cap_cls != "none":
        for obj in sol.get("bodies", sol.get("objects", [])):
            if obj.get("id") == body_id and obj.get("isru"):
                fracs["propellant"] = max(fracs["propellant"], 0.7)

    return {"body_id": body_id, "capacity_class": cap_cls, "K": K, "local_fractions": fracs}


def export_handoff(
    sol_ledger: dict[str, Any],
    *,
    source_head: str = "HEAD",
    handoff_year: float = 2400.0,
    postures: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Export a versioned, conservation-checked R30 handoff snapshot from a Sol ledger (§4)."""
    civ = json.loads((R25_DIR / "civ.json").read_text(encoding="utf-8"))
    sol = json.loads((R24_DIR / "sol.json").read_text(encoding="utf-8"))

    colonies_out: list[dict[str, Any]] = []
    total_pop = 0.0
    total_stocks = {r: 0.0 for r in RESOURCES}
    total_tech = 0

    for c in sol_ledger.get("colonies", []):
        cid = c["id"]
        mapping = map_sol_body(cid, civ, sol)
        if mapping["K"] == 0.0:
            continue
        pop = float(c.get("population", 1000.0 if cid != "earth" else 1000000.0))
        stocks = {r: round(float(c.get("stocks", {}).get(r, pop * mapping["local_fractions"][r] * 0.1)), 9) for r in RESOURCES}
        tech = sorted(set(c.get("tech", [])))
        col_rec = {
            "id": cid,
            "system": cid,
            "population": pop,
            "stocks": stocks,
            "tech": tech,
            "latent": sorted(set(c.get("latent", []))),
            "remnants": sorted(set(c.get("remnants", []))),
            "drift": float(c.get("drift", 0.0)),
            "drift_ref": c.get("drift_ref", "earth"),
            "belief_variants": dict(c.get("belief_variants", {})),
            "normative_variants": dict(c.get("normative_variants", {})),
            "polity_memberships": dict(c.get("polity_memberships", {"pol:earth": 1.0})),
            "economic_posture": (postures or {}).get(cid, "federated"),
        }
        colonies_out.append(col_rec)
        total_pop += pop
        for r in RESOURCES:
            total_stocks[r] += stocks[r]
        total_tech += len(tech)

    polities = list(sol_ledger.get("polities", [{"id": "pol:earth"}]))
    snapshot = {
        "schema": HANDOFF_SCHEMA,
        "source_engine": "r24-sol",
        "source_head": source_head,
        "handoff_year": float(handoff_year),
        "event_ledger_digest": sha256_obj({"events": sol_ledger.get("events", [])}),
        "conservation_totals": {
            "population": round(total_pop, 9),
            "stocks": {r: round(total_stocks[r], 9) for r in RESOURCES},
            "tech_entries": total_tech,
            "polities": len(polities),
        },
        "origins": list(sol_ledger.get("origins", ["earth"])),
        "colonies": colonies_out,
        "relations": list(sol_ledger.get("relations", [])),
        "polities": polities,
    }
    snapshot["handoff_digest"] = sha256_obj(snapshot)
    return snapshot


def verify_handoff_conservation(snapshot: dict[str, Any]) -> None:
    """Enforce §4.2 schema, round-trip digest, and <= 1e-9 conservation invariants."""
    req = COMP_DOC["handoff_schema"]["required_fields"]
    for f in req:
        if f not in snapshot:
            raise HandoffConservationError(f"missing required handoff field {f!r}")
    if snapshot.get("schema") != HANDOFF_SCHEMA:
        raise HandoffConservationError(f"unexpected handoff schema {snapshot.get('schema')!r}")

    if "handoff_digest" in snapshot:
        copy_snap = {k: v for k, v in snapshot.items() if k != "handoff_digest"}
        if sha256_obj(copy_snap) != snapshot["handoff_digest"]:
            raise HandoffConservationError("handoff_digest mismatch on round-trip")

    totals = snapshot["conservation_totals"]
    pop_sum = sum(float(c["population"]) for c in snapshot["colonies"])
    if abs(pop_sum - float(totals["population"])) > CONSERVATION_TOL:
        raise HandoffConservationError(f"population conservation violated: {pop_sum} != {totals['population']}")

    for r in RESOURCES:
        s_sum = sum(float(c["stocks"][r]) for c in snapshot["colonies"])
        if abs(s_sum - float(totals["stocks"][r])) > CONSERVATION_TOL:
            raise HandoffConservationError(f"stock {r} conservation violated: {s_sum} != {totals['stocks'][r]}")

    tech_sum = sum(len(c["tech"]) for c in snapshot["colonies"])
    if tech_sum != int(totals["tech_entries"]):
        raise HandoffConservationError(f"tech_entries conservation violated: {tech_sum} != {totals['tech_entries']}")

    if len(snapshot["polities"]) != int(totals["polities"]):
        raise HandoffConservationError("polities count conservation violated")


def import_handoff(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Validate conservation and return a deep-copied normalized state for downstream expansion."""
    verify_handoff_conservation(snapshot)
    return copy.deepcopy(snapshot)


def compose_sol_civ(
    sol_scenario: dict[str, Any],
    *,
    composition_mode: str = "full",
    postures: dict[str, str] | None = None,
    hub_lifetime_years: float | None = 300.0,
) -> dict[str, Any]:
    """Run R24 Sol and, when composition_mode=='full', apply R30 stock/dependency/posture coupling."""
    r24 = _load_oracle("r24_oracle", R24_DIR / "oracle.py")
    fx = r24.load_fixture(str(R24_DIR / "sol.json"), str(R24_DIR / "model.json"))
    sol_out = r24.compute(sol_scenario, fx)

    if composition_mode == "off":
        return sol_out
    if composition_mode != "full":
        raise ValueError(f"invalid composition_mode {composition_mode!r}")

    civ = json.loads((R25_DIR / "civ.json").read_text(encoding="utf-8"))
    sol = json.loads((R24_DIR / "sol.json").read_text(encoding="utf-8"))

    events = list(sol_out.get("events", []))
    colonies = copy.deepcopy(sol_out.get("colonies", []))
    depend_edges: dict[str, str] = {}
    postures = postures or {}

    # Check europa exclusion & establish DEPEND edges for marginal/modest colonies
    for col in colonies:
        cid = col["id"]
        if cid == "earth":
            continue
        mapping = map_sol_body(cid, civ, sol)
        if mapping["K"] == 0.0:
            continue
        if mapping["local_fractions"]["life-support"] < 1.0:
            sup_posture = postures.get("earth", "federated")
            if sup_posture == "autarky":
                events.append({"type": "REFUSE", "colony": "earth", "to": cid, "refused": "supply", "reason": "export-control", "at": float(col.get("arrived") or 2030.0)})
                events.append({"type": "DEPEND_LOST", "colony": cid, "supplier": "earth", "cause": "export-control", "at": float(col.get("arrived") or 2030.0)})
            else:
                depend_edges[cid] = "earth"
                events.append({"type": "DEPEND", "colony": cid, "supplier": "earth", "resource": "life-support", "at": float(col.get("arrived") or 2030.0)})

    # Hub lifetime expiry triggers supplier-loss cascade on active dependents
    end_yr = float(sol_scenario.get("end_year", 2500.0))
    if hub_lifetime_years is not None and (2025.0 + hub_lifetime_years) <= end_yr:
        exp_yr = 2025.0 + hub_lifetime_years
        events.append({"type": "EXPIRE", "colony": "earth", "cause": "lifetime", "at": exp_yr})
        for dep_col, sup in sorted(depend_edges.items()):
            if sup == "earth":
                events.append({"type": "DEPEND_LOST", "colony": dep_col, "supplier": "earth", "cause": "supplier-expired", "at": exp_yr})
                events.append({"type": "EXPIRE", "colony": dep_col, "cause": "supplier-loss", "at": round(exp_yr + 5.0, 6)})

    out = copy.deepcopy(sol_out)
    out["events"] = events
    out["composition_mode"] = "full"
    return out
