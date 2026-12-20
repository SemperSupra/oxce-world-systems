#!/usr/bin/env python3
"""R29 Scenario Feasibility Workcell.

Design authority: rdte/world-systems/r29/README.md + feasibility.json
(schema: public.world-systems.r29.feasibility.v1).

Read-only consumer of the landed engines (r23-expansion, r25-civ, r24-sol)
and baseline catalogs. Writes only to its explicit study output directory
or explicit registry path.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import itertools
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
WS_DIR = HERE.parent
R16_GEOM = WS_DIR / "r16" / "fixtures" / "geometry.json"
R23_DIR = WS_DIR / "r23"
R24_DIR = WS_DIR / "r24"
R25_DIR = WS_DIR / "r25"
R26_DIR = WS_DIR / "r26"
R27_DIR = WS_DIR / "r27"
R28_DIR = WS_DIR / "r28"

FEASIBILITY_DOC = json.loads((HERE / "feasibility.json").read_text(encoding="utf-8"))


def canon(obj: Any) -> str:
    """Canonical JSON serialization matching the R23-R28 DOE discipline."""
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


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Stage 0: Spec Validation
# ---------------------------------------------------------------------------

class SpecError(ValueError):
    """Raised when a scenario spec fails Stage 0 validation."""


def _allowed_enums() -> dict[str, set[str]]:
    civ = _load_json(R25_DIR / "civ.json")
    pol = _load_json(R27_DIR / "polities.json")
    reg = _load_json(R28_DIR / "regression.json")

    expire_causes = {
        (x["id"] if isinstance(x, dict) else x)
        for x in civ.get("expire_causes", [])
    }
    refuse_reasons = set(FEASIBILITY_DOC["refuse_reasons"]["baseline"]) | set(
        FEASIBILITY_DOC["refuse_reasons"]["design_additions"]
    )
    tech_lost_causes: set[str] = set()
    for ev in reg.get("events", []):
        if ev.get("id") == "TECH_LOST":
            tech_lost_causes.update(ev.get("causes", []))
    # Also include landed civ/polities causes
    for ev in civ.get("events", []):
        if isinstance(ev, dict) and ev.get("id") == "REFUSE":
            refuse_reasons.update(ev.get("reason_enum", []))
    refuse_reasons.update(pol.get("refuse_extensions", {}).get("reason_enum_additions", []))

    return {
        "expire_causes": expire_causes,
        "refuse_reasons": refuse_reasons,
        "tech_lost_causes": tech_lost_causes,
    }


def _fixture_horizon(engine: str, fixture: str) -> tuple[float, float]:
    """Return (start_year, end_year) for a known fixture."""
    if engine == "r23-expansion":
        return (2400.0, 2470.0)
    if engine == "r25-civ":
        if "arm-c" in fixture or "hub-spoke" in fixture:
            return (2400.0, 3000.0)
        return (2400.0, 3200.0)
    if engine == "r24-sol":
        return (2025.0, 2500.0)
    return (0.0, 10000.0)


def _known_engine_knobs(engine: str) -> set[str]:
    common = {"end_year", "start_year"}
    if engine == "r23-expansion":
        return common | {
            "propulsion_profile",
            "payload_profile",
            "max_leg_ly",
            "speed_c",
            "maturation_years",
            "launch_interval_years",
            "failure_rate_per_year",
            "settlement_lifetime_years",
            "branching",
            "breakthroughs",
            "breakthroughs.direct-panspermia",
            "breakthroughs.directed-panspermia",
            "breakthroughs.ai-childrearing",
            "breakthroughs.artificial-gravity",
            "breakthroughs.hibernation-cryo",
            "breakthroughs.nuclear-pulse",
            "breakthroughs.beam-core-fusion",
        }
    if engine == "r25-civ":
        return common | {
            "propulsion_profile",
            "payload_profile",
            "max_leg_ly",
            "launch_interval_years",
            "settlement_lifetime_years",
            "failure_rate_per_year",
            "spoke.stock_cap_years",
            "spoke.local_industry_fraction",
            "hub.settlement_lifetime_years",
            "stock_cap_years",
            "local_industry_fraction",
            "drift_rate_multiplier",
            "belief_compatibility",
            "breakthroughs",
        }
    if engine == "r24-sol":
        return common | {
            "propulsion_profile",
            "max_leg_ly",
            "tier",
            "window_strict",
            "breakaway",
            "diffusion",
            "economic_posture",
            "drift_rate_multiplier",
            "secession_threshold",
        }
    return common


def validate_spec(spec: dict[str, Any], *, include_r28_vocab: bool = False) -> dict[str, Any]:
    """Stage 0 validation. Raises SpecError on invalid spec; returns stage-0 summary."""
    schema = FEASIBILITY_DOC["spec_schema"]
    for req in schema["required_fields"]:
        if req not in spec:
            raise SpecError(f"missing required field {req!r}")

    engine = spec["engine"]
    if engine not in schema["engines"]:
        raise SpecError(f"unknown engine {engine!r}")

    vocab_map = {e["id"]: e for e in FEASIBILITY_DOC["vocabulary"]}
    enums = _allowed_enums()
    horizon_lo, horizon_hi = _fixture_horizon(engine, spec["fixture"])

    # Validate clauses
    all_clauses = list(spec.get("pattern", [])) + list(spec.get("forbidden", []))
    clause_ids: set[str] = set()
    for idx, cl in enumerate(spec.get("pattern", [])):
        cid = cl.get("id", f"c{idx + 1}")
        if cid in clause_ids:
            raise SpecError(f"duplicate clause id {cid!r}")
        clause_ids.add(cid)

    for cl in all_clauses:
        ev = cl.get("event")
        if ev not in vocab_map:
            raise SpecError(f"unknown event {ev!r}")
        bind = cl.get("bind", {})
        if ev == "EXPIRE":
            causes = []
            if "cause" in bind and not str(bind["cause"]).startswith("?"):
                causes.append(bind["cause"])
            causes.extend(bind.get("cause_in", []))
            for c in causes:
                if c not in enums["expire_causes"]:
                    raise SpecError(f"invalid EXPIRE cause {c!r}")
        if ev == "REFUSE":
            reasons = []
            if "reason" in bind and not str(bind["reason"]).startswith("?"):
                reasons.append(bind["reason"])
            reasons.extend(bind.get("reason_in", []))
            for r in reasons:
                if r not in enums["refuse_reasons"]:
                    raise SpecError(f"invalid REFUSE reason {r!r}")
        if ev == "TECH_LOST":
            causes = []
            if "cause" in bind and not str(bind["cause"]).startswith("?"):
                causes.append(bind["cause"])
            causes.extend(bind.get("cause_in", []))
            for c in causes:
                if c not in enums["tech_lost_causes"]:
                    raise SpecError(f"invalid TECH_LOST cause {c!r}")

        when = cl.get("when")
        if when:
            if "by_year" in when and float(when["by_year"]) < horizon_lo:
                raise SpecError(f"unsatisfiable by_year {when['by_year']} < {horizon_lo}")
            if "after_year" in when and float(when["after_year"]) > horizon_hi:
                raise SpecError(f"unsatisfiable after_year {when['after_year']} > {horizon_hi}")
            if "between" in when:
                y0, y1 = float(when["between"][0]), float(when["between"][1])
                if y0 > y1 or y1 < horizon_lo or y0 > horizon_hi:
                    raise SpecError(f"unsatisfiable between {when['between']}")

    # Cycle detection on `after` edges
    deps: dict[str, str] = {}
    for idx, cl in enumerate(spec.get("pattern", [])):
        cid = cl.get("id", f"c{idx + 1}")
        if "after" in cl:
            target = cl["after"]
            if target not in clause_ids:
                raise SpecError(f"after target {target!r} is not a declared clause id")
            deps[cid] = target
    for cid in deps:
        seen = set()
        cur: str | None = cid
        while cur is not None:
            if cur in seen:
                raise SpecError(f"cycle detected in `after` edges involving {cur!r}")
            seen.add(cur)
            cur = deps.get(cur)

    # Check required vs forbidden exact overlap
    for req_cl in spec.get("pattern", []):
        for forb_cl in spec.get("forbidden", []):
            if req_cl.get("event") == forb_cl.get("event") and req_cl.get("bind", {}) == forb_cl.get("bind", {}):
                if req_cl.get("when") == forb_cl.get("when"):
                    raise SpecError(
                        f"forbidden clause contradicts required clause {req_cl.get('id', req_cl.get('event'))!r}"
                    )

    # Aggregates validation
    metrics = set(schema["metrics"])
    ops = set(schema["aggregate_ops"])
    for agg in spec.get("aggregates", []):
        if agg.get("metric") not in metrics:
            raise SpecError(f"unknown aggregate metric {agg.get('metric')!r}")
        if agg.get("op") not in ops:
            raise SpecError(f"unknown aggregate op {agg.get('op')!r}")

    # Search space knobs & budget
    knobs = _known_engine_knobs(engine)
    axes = spec.get("search_space", {}).get("axes", [])
    if not axes:
        raise SpecError("search_space.axes must be non-empty")
    for ax in axes:
        param = ax.get("parameter", "")
        if param not in knobs:
            raise SpecError(f"parameter {param!r} not read by host engine {engine!r}")
        if "values" not in ax and "range" not in ax:
            raise SpecError(f"axis {param!r} missing values or range")

    budget = spec.get("budget", {})
    if budget.get("max_cells", 0) <= 0 or budget.get("max_executions", 0) <= 0:
        raise SpecError("budget.max_cells and budget.max_executions must be positive")

    # Vocabulary pending detection
    pending_events: list[str] = []
    for cl in all_clauses:
        ev = cl["event"]
        entry = vocab_map[ev]
        if entry["status"] == "design-only" and not include_r28_vocab:
            pending_events.append(ev)
        if ev == "TECH_UNLOCK" and cl.get("bind", {}).get("cause") == "recovery" and not include_r28_vocab:
            pending_events.append("TECH_UNLOCK{cause=recovery}")

    return {
        "valid": True,
        "pending_events": sorted(set(pending_events)),
        "horizon": [horizon_lo, horizon_hi],
    }


# ---------------------------------------------------------------------------
# Pattern Language & Ledger Matcher (§3)
# ---------------------------------------------------------------------------

def normalize_ledger(ledger: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalize ledger events (R18-style untyped records gain type='SETTLE')."""
    out: list[dict[str, Any]] = []
    for idx, raw in enumerate(ledger.get("events", [])):
        ev = dict(raw)
        if "type" not in ev:
            ev["type"] = "SETTLE"
        ev["_idx"] = idx
        out.append(ev)
    return out


def _event_year(ev: dict[str, Any]) -> float:
    for key in ("at", "year", "arrived"):
        if key in ev and ev[key] is not None:
            return float(ev[key])
    return 0.0


def _bind_matches(ev: dict[str, Any], bind: dict[str, Any], env: dict[str, str]) -> tuple[bool, dict[str, str]]:
    new_env = dict(env)
    for k, v in bind.items():
        if k.endswith("_in") and isinstance(v, list):
            field = k[:-3]
            if ev.get(field) not in v:
                return False, env
            continue
        actual = ev.get(k)
        # Fallback aliases across R23/R25/R24 ledgers
        if actual is None and k == "colony":
            actual = ev.get("to") or ev.get("id") or ev.get("system")
        if isinstance(v, str) and v.startswith("?"):
            if v in new_env:
                if str(actual) != str(new_env[v]):
                    return False, env
            else:
                if actual is None:
                    return False, env
                new_env[v] = str(actual)
        else:
            if actual != v:
                return False, env
    return True, new_env


def _when_matches(ev: dict[str, Any], when: dict[str, Any] | None, clause_years: dict[str, float]) -> tuple[bool, float]:
    """Return (matches, slack_years >= 0 if missed)."""
    if not when:
        return True, 0.0
    yr = _event_year(ev)
    if "by_year" in when:
        limit = float(when["by_year"])
        return (yr <= limit, max(0.0, yr - limit))
    if "after_year" in when:
        limit = float(when["after_year"])
        return (yr >= limit, max(0.0, limit - yr))
    if "between" in when:
        y0, y1 = float(when["between"][0]), float(when["between"][1])
        if yr < y0:
            return False, y0 - yr
        if yr > y1:
            return False, yr - y1
        return True, 0.0
    if "within_years_of" in when:
        ref_id = when["within_years_of"]
        dur = float(when.get("years", 0.0))
        if ref_id not in clause_years:
            return False, 1e9
        diff = abs(yr - clause_years[ref_id])
        return (diff <= dur, max(0.0, diff - dur))
    return True, 0.0


def compute_aggregates(ledger: dict[str, Any], events: list[dict[str, Any]]) -> dict[str, tuple[float | None, bool]]:
    """Compute fixed registry metrics -> (value, censored)."""
    counts = {}
    for ev in events:
        t = ev["type"]
        counts[t] = counts.get(t, 0) + 1

    max_depth = 0.0
    max_dur = 0.0
    rec_times: list[float] = []
    censored_reg = False
    for col in ledger.get("colonies", []):
        reg = col.get("regression")
        if reg:
            max_depth = max(max_depth, float(reg.get("max_depth", 0)))
            if reg.get("first_lapse_year") is not None:
                if reg.get("recovered_year") is not None:
                    dur = float(reg["recovered_year"]) - float(reg["first_lapse_year"])
                    rec_times.append(dur)
                    max_dur = max(max_dur, dur)
                else:
                    censored_reg = True

    rec_val = min(rec_times) if rec_times else None
    return {
        "settled_count": (float(ledger.get("settled", counts.get("SETTLE", 0))), False),
        "matured_count": (float(ledger.get("matured", 0)), False),
        "expire_count": (float(counts.get("EXPIRE", 0)), False),
        "schism_count": (float(counts.get("SCHISM", 0)), False),
        "secede_count": (float(counts.get("SECEDE", 0)), False),
        "tech_lost_count": (float(counts.get("TECH_LOST", 0)), False),
        "regression.max_depth": (max_depth, False),
        "regression.duration_years": (max_dur, censored_reg),
        "recovery_time_years": (rec_val, rec_val is None),
    }


def _eval_aggregate(metric_val: float | None, censored: bool, op: str, target: float) -> tuple[bool, float]:
    """Horizon-censored values fail <= and pass >= only if censoring bound satisfies it."""
    if metric_val is None:
        return False, abs(target)
    if censored and op == "<=":
        return False, max(0.0, metric_val - target) + 1.0
    if op == ">=":
        return (metric_val >= target, max(0.0, target - metric_val))
    if op == "<=":
        return (metric_val <= target, max(0.0, metric_val - target))
    if op == "==":
        return (metric_val == target, abs(metric_val - target))
    return False, 1.0


def match_ledger(spec: dict[str, Any], ledger: dict[str, Any]) -> dict[str, Any]:
    """Evaluate spec pattern, forbidden clauses, and aggregates against one ledger."""
    events = normalize_ledger(ledger)
    env: dict[str, str] = {}
    subj = spec.get("subject", {})
    if isinstance(subj, dict) and subj.get("selector") not in (None, "any", "spoke"):
        env["?subject"] = str(subj["selector"])

    clause_years: dict[str, float] = {}
    clause_indices: dict[str, int] = {}
    clause_vector: list[dict[str, Any]] = []
    witnesses: dict[str, list[int]] = {}
    total_slack = 0.0
    failed_required = 0

    for idx, cl in enumerate(spec.get("pattern", [])):
        cid = cl.get("id", f"c{idx + 1}")
        ev_type = cl["event"]
        bind = cl.get("bind", {})
        when = cl.get("when")
        after_id = cl.get("after")
        min_count = int(cl.get("count", {}).get("min", 1))
        max_count = cl.get("count", {}).get("max")

        min_idx = clause_indices[after_id] if (after_id and after_id in clause_indices) else -1
        matched_idxs: list[int] = []
        best_slack = float("inf")
        best_env = env

        for ev in events:
            if ev["type"] != ev_type:
                continue
            if ev["_idx"] <= min_idx:
                continue
            ok_bind, cand_env = _bind_matches(ev, bind, env)
            if not ok_bind:
                continue
            ok_when, slack = _when_matches(ev, when, clause_years)
            if slack < best_slack:
                best_slack = slack
            if ok_when:
                matched_idxs.append(ev["_idx"])
                if len(matched_idxs) == 1:
                    best_env = cand_env

        ok_count = len(matched_idxs) >= min_count and (max_count is None or len(matched_idxs) <= int(max_count))
        if ok_count:
            env = best_env
            witnesses[cid] = matched_idxs
            clause_indices[cid] = matched_idxs[0]
            clause_years[cid] = _event_year(events[matched_idxs[0]])
            clause_vector.append({"id": cid, "event": ev_type, "matched": True, "count": len(matched_idxs), "slack": 0.0})
        else:
            failed_required += 1
            eff_slack = best_slack if best_slack < float("inf") else 1000.0
            total_slack += eff_slack
            clause_vector.append({"id": cid, "event": ev_type, "matched": False, "count": len(matched_idxs), "slack": round(eff_slack, 6)})

    # Forbidden clauses
    violated_forbidden = 0
    forbidden_hits: list[dict[str, Any]] = []
    for cl in spec.get("forbidden", []):
        ev_type = cl["event"]
        bind = cl.get("bind", {})
        when = cl.get("when")
        for ev in events:
            if ev["type"] != ev_type:
                continue
            ok_bind, _ = _bind_matches(ev, bind, env)
            if not ok_bind:
                continue
            ok_when, _ = _when_matches(ev, when, clause_years)
            if ok_when:
                violated_forbidden += 1
                forbidden_hits.append({"event": ev_type, "index": ev["_idx"], "cause": ev.get("cause"), "reason": ev.get("reason")})
                break

    # Aggregates
    aggs = compute_aggregates(ledger, events)
    agg_shortfall = 0.0
    agg_results: list[dict[str, Any]] = []
    for agg in spec.get("aggregates", []):
        metric = agg["metric"]
        val, censored = aggs[metric]
        ok, sf = _eval_aggregate(val, censored, agg["op"], float(agg["value"]))
        if not ok:
            agg_shortfall += sf
        agg_results.append({"metric": metric, "actual": val, "censored": censored, "op": agg["op"], "target": agg["value"], "matched": ok, "shortfall": round(sf, 6)})

    matched = (failed_required == 0) and (violated_forbidden == 0) and (agg_shortfall == 0.0)
    distance = (failed_required, violated_forbidden, round(total_slack, 6), round(agg_shortfall, 6))
    return {
        "matched": matched,
        "witnesses": witnesses,
        "clause_vector": clause_vector,
        "forbidden_hits": forbidden_hits,
        "aggregates": agg_results,
        "distance": list(distance),
    }


# ---------------------------------------------------------------------------
# Dual-Engine Runner (Go + Python parity)
# ---------------------------------------------------------------------------

class ParityError(RuntimeError):
    """Raised when Go and Python ledgers differ by one byte."""
    def __init__(self, cell_id: str, go_digest: str, py_digest: str):
        super().__init__(f"parity-halt in {cell_id}: go={go_digest} != py={py_digest}")
        self.cell_id = cell_id
        self.go_digest = go_digest
        self.py_digest = py_digest


class EngineRunner:
    """Runs Go + Python engines in parity mode on a given catalog path."""

    def __init__(self, engine: str, go_binary: Path, catalog_overrides: dict[str, Path] | None = None):
        self.engine = engine
        self.go_binary = go_binary
        self.catalog_overrides = catalog_overrides or {}

    def _build_scenario_input(self, spec: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
        sc: dict[str, Any] = {}
        if self.engine == "r23-expansion":
            sc = {
                "geometry": _load_json(R16_GEOM),
                "branching": bool(params.get("branching", True)),
                "max_leg_ly": params.get("max_leg_ly", 11),
                "speed_c": params.get("speed_c", 2),
                "maturation_years": params.get("maturation_years", 15),
                "launch_interval_years": params.get("launch_interval_years", 5),
                "start_year": params.get("start_year", 2400),
                "end_year": params.get("end_year", 2470),
            }
            if "propulsion_profile" in params:
                sc["propulsion_profile"] = params["propulsion_profile"]
            if "payload_profile" in params:
                sc["payload_profile"] = params["payload_profile"]
            if "failure_rate_per_year" in params:
                sc["failure_rate_per_year"] = params["failure_rate_per_year"]
            if "settlement_lifetime_years" in params:
                sc["settlement_lifetime_years"] = params["settlement_lifetime_years"]
            bts: list[str] = list(params.get("breakthroughs", []))
            for k, v in params.items():
                if k.startswith("breakthroughs.") and v:
                    bt_id = k.split(".", 1)[1]
                    if bt_id == "direct-panspermia":
                        bt_id = "directed-panspermia"
                    if bt_id not in bts:
                        bts.append(bt_id)
            if "payload_profile" in params and params["payload_profile"] == "seed" and "ai-childrearing" not in bts:
                bts.append("ai-childrearing")
            sc["breakthroughs"] = bts
        elif self.engine == "r25-civ":
            sc = {
                "geometry": _load_json(R16_GEOM),
                "branching": True,
                "max_leg_ly": params.get("max_leg_ly", 11),
                "launch_interval_years": params.get("launch_interval_years", 5),
                "start_year": params.get("start_year", 2400),
                "end_year": params.get("end_year", 3000),
                "propulsion_profile": params.get("propulsion_profile", "legacy-ftl"),
                "payload_profile": params.get("payload_profile", "legacy-unspecified"),
            }
            for k, v in params.items():
                if k in ("spoke.stock_cap_years", "stock_cap_years"):
                    sc["stock_cap_years"] = v
                elif k in ("spoke.local_industry_fraction", "local_industry_fraction"):
                    sc["local_industry_fraction"] = v
                elif k in ("hub.settlement_lifetime_years", "settlement_lifetime_years"):
                    sc["settlement_lifetime_years"] = v
        elif self.engine == "r24-sol":
            sc = dict(params)
            sc.setdefault("start_year", 2025)
            sc.setdefault("end_year", 2500)
        return sc

    def execute_cell(self, cell_id: str, spec: dict[str, Any], params: dict[str, Any]) -> tuple[dict[str, Any], str]:
        sc = self._build_scenario_input(spec, params)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "case.json"
            p.write_text(json.dumps(sc, sort_keys=True), encoding="utf-8")

            if self.engine == "r23-expansion":
                prof_path = self.catalog_overrides.get("profiles", R23_DIR / "profiles.json")
                go_out = json.loads(subprocess.check_output([str(self.go_binary), str(p), str(prof_path)], text=True, timeout=60))
                sys.path.insert(0, str(R23_DIR))
                from oracle import compute as r23_compute
                py_out = r23_compute(sc, _load_json(prof_path))
            elif self.engine == "r25-civ":
                prof_path = self.catalog_overrides.get("profiles", R23_DIR / "profiles.json")
                civ_path = self.catalog_overrides.get("civ", R25_DIR / "civ.json")
                go_out = json.loads(subprocess.check_output([str(self.go_binary), str(p), str(prof_path), str(civ_path)], text=True, timeout=120))
                sys.path.insert(0, str(R25_DIR))
                from oracle import compute as r25_compute
                py_out = r25_compute(sc, _load_json(prof_path), _load_json(civ_path))
            elif self.engine == "r24-sol":
                sol_path = self.catalog_overrides.get("sol", R24_DIR / "sol.json")
                model_path = self.catalog_overrides.get("model", R24_DIR / "model.json")
                pol_path = self.catalog_overrides.get("polities", R27_DIR / "polities.json")
                go_out = json.loads(subprocess.check_output([str(self.go_binary), str(p), str(sol_path), str(model_path), str(pol_path)], text=True, timeout=120))
                sys.path.insert(0, str(R24_DIR))
                from oracle import compute as r24_compute, load_fixture
                fx = load_fixture(str(sol_path), str(model_path), str(pol_path))
                py_out = r24_compute(sc, fx)
            else:
                raise SpecError(f"unsupported engine {self.engine!r}")

        go_dig = sha256_obj(go_out)
        py_dig = sha256_obj(py_out)
        if go_dig != py_dig:
            raise ParityError(cell_id, go_dig, py_dig)
        return go_out, go_dig


# ---------------------------------------------------------------------------
# Deterministic Surrogate (§4.4)
# ---------------------------------------------------------------------------

def _featurize(params: dict[str, Any], axes: list[dict[str, Any]]) -> list[float]:
    vec: list[float] = []
    for ax in axes:
        val = params[ax["parameter"]]
        if isinstance(val, bool):
            vec.append(1.0 if val else 0.0)
        elif isinstance(val, (int, float)):
            vec.append(float(val))
        else:
            vals = ax.get("values", [val])
            vec.append(float(vals.index(val)) if val in vals else 0.0)
    return vec


def surrogate_rank_candidates(
    completed: list[dict[str, Any]],
    candidates: list[dict[str, Any]],
    axes: list[dict[str, Any]],
) -> list[tuple[dict[str, Any], str]]:
    """Deterministic nearest-neighbor / distance regressor for sampling order only (§4.4)."""
    if not completed or not candidates:
        return [(c, "axis-lexicographic") for c in candidates]
    feats = [(_featurize(r["params"], axes), r["match"]["distance"]) for r in completed]
    scored: list[tuple[float, int, dict[str, Any]]] = []
    for idx, cand in enumerate(candidates):
        cv = _featurize(cand, axes)
        # Inverse-distance weighted predicted failed_required + slack
        num = 0.0
        den = 0.0
        for fv, dist in feats:
            d2 = sum((a - b) ** 2 for a, b in zip(cv, fv)) + 1e-6
            w = 1.0 / d2
            score_val = dist[0] * 1000.0 + dist[1] * 100.0 + dist[2] + dist[3]
            num += w * score_val
            den += w
        scored.append((num / den if den else 0.0, idx, cand))
    scored.sort(key=lambda t: (t[0], t[1]))
    return [(c, "surrogate-nearest-boundary") for _, _, c in scored]


# ---------------------------------------------------------------------------
# Gap Attribution & Registry (§6–§7)
# ---------------------------------------------------------------------------

def classify_gap(clause: dict[str, Any], forbidden_hits: list[dict[str, Any]], ledger: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    """Classify a failed clause per R29 §6.3 table and name EVENT or ABSENCE blocking fact."""
    ev_type = clause["event"]
    bind = clause.get("bind", {})

    # Check if a forbidden or terminating EVENT closed the possibility first
    events = normalize_ledger(ledger)
    for hit in forbidden_hits:
        if hit["event"] == "EXPIRE":
            cause = hit.get("cause") or "unknown"
            if cause in ("supplier-loss", "starvation", "overshoot"):
                cls = "economics-resources"
            else:
                cls = "physics-geometry"
            return cls, {"kind": "EVENT", "event": "EXPIRE", "cause": cause, "index": hit["index"]}

    for ev in events:
        if ev["type"] == "REFUSE":
            reason = ev.get("reason", "")
            if reason in ("political", "export-control"):
                return "politics", {"kind": "EVENT", "event": "REFUSE", "reason": reason, "index": ev["_idx"]}
            if reason == "belief":
                return "religion-belief", {"kind": "EVENT", "event": "REFUSE", "reason": reason, "index": ev["_idx"]}
            if reason in ("drift", "relations"):
                return "culture", {"kind": "EVENT", "event": "REFUSE", "reason": reason, "index": ev["_idx"]}
            if reason == "normative":
                return "religion-belief", {"kind": "EVENT", "event": "REFUSE", "reason": reason, "index": ev["_idx"]}
        if ev["type"] == "FLYBY" and ev_type == "SETTLE":
            return "technology", {
                "kind": "ABSENCE",
                "derived": True,
                "event": "SETTLE",
                "enabling_rule": "delivery admission requires deceleration or directed-panspermia (R23 §3/§7)",
                "last_relevant_event": {"type": "FLYBY", "index": ev["_idx"]},
            }

    # ABSENCE attribution by clause vocabulary (§6.3)
    if ev_type in ("SETTLE", "TECH_UNLOCK", "DESIGN_INTEGRATE"):
        if clause.get("when", {}).get("by_year"):
            return "physics-geometry", {
                "kind": "ABSENCE",
                "derived": True,
                "event": ev_type,
                "enabling_rule": "travel time or horizon exceeded temporal constraint",
            }
        return "technology", {
            "kind": "ABSENCE",
            "derived": True,
            "event": ev_type,
            "enabling_rule": "capability, admission, or prerequisite gate never cleared",
        }
    if ev_type in ("POLITY_FOUNDED", "MEMBERSHIP_GAINED", "MEMBERSHIP_LOST", "SECEDE"):
        return "politics", {
            "kind": "ABSENCE",
            "derived": True,
            "event": ev_type,
            "enabling_rule": "polity founding or membership precondition never held",
        }
    if ev_type in ("BELIEF_FORK", "ADOPT"):
        return "religion-belief", {
            "kind": "ABSENCE",
            "derived": True,
            "event": ev_type,
            "enabling_rule": "belief/normative adoption gate never cleared",
        }
    if ev_type in ("SCHISM",):
        return "culture", {
            "kind": "ABSENCE",
            "derived": True,
            "event": ev_type,
            "enabling_rule": "drift threshold for schism never reached",
        }
    if ev_type in ("DEPEND", "DEPEND_LOST"):
        return "economics-resources", {
            "kind": "ABSENCE",
            "derived": True,
            "event": ev_type,
            "enabling_rule": "resource dependency condition never held",
        }
    return "technology", {
        "kind": "ABSENCE",
        "derived": True,
        "event": ev_type,
        "enabling_rule": f"precondition for {ev_type} with bind {bind} never held",
    }


def gap_signature(gap_class: str, blocking_fact: dict[str, Any], target_fact: str) -> str:
    ev = blocking_fact.get("event", "NONE")
    cause_or_reason = blocking_fact.get("cause") or blocking_fact.get("reason") or "none"
    return f"{gap_class}|{ev}|{cause_or_reason}|{target_fact}"


def update_gap_registry(registry_path: Path | None, scenario_id: str, verdict: str, gaps: list[dict[str, Any]], breakthroughs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Update append-only gap_registry.json and return registry update records."""
    if registry_path is None:
        return []
    if registry_path.exists():
        reg = _load_json(registry_path)
    else:
        reg = {"schema": "public.world-systems.r29.gap-registry.v1", "entries": []}

    by_sig = {e["signature"]: e for e in reg["entries"]}
    updates: list[dict[str, Any]] = []
    lb_cands = [b for b in breakthroughs if b.get("role") == "load-bearing"]

    for g in gaps:
        sig = g["signature"]
        study_rec = {"scenario_id": scenario_id, "verdict": verdict}
        if sig not in by_sig:
            entry = {
                "signature": sig,
                "class": g["class"],
                "studies": [study_rec],
                "count": 1,
                "status": "closed-by-breakthrough" if (verdict == "FEASIBLE-WITH-BREAKTHROUGHS" and lb_cands) else ("closed-by-region" if verdict == "FEASIBLE" else "open"),
                "first_seen": scenario_id,
                "last_seen": scenario_id,
            }
            if entry["status"] == "closed-by-breakthrough" and lb_cands:
                entry["closed_by"] = {"candidate": lb_cands[0]["candidate"]["id"], "tier": lb_cands[0]["tier"], "study": scenario_id}
            reg["entries"].append(entry)
            by_sig[sig] = entry
        else:
            entry = by_sig[sig]
            if not any(s["scenario_id"] == scenario_id and s["verdict"] == verdict for s in entry["studies"]):
                entry["studies"].append(study_rec)
                entry["count"] = len(entry["studies"])
                entry["last_seen"] = scenario_id
            if verdict == "FEASIBLE" and entry["status"] == "open":
                entry["status"] = "closed-by-region"
            elif verdict == "FEASIBLE-WITH-BREAKTHROUGHS" and lb_cands:
                entry["status"] = "closed-by-breakthrough"
                entry["closed_by"] = {"candidate": lb_cands[0]["candidate"]["id"], "tier": lb_cands[0]["tier"], "study": scenario_id}
        updates.append({"signature": sig, "status": entry["status"], "count": entry["count"]})

    registry_path.parent.mkdir(parents=True, exist_ok=True)
    registry_path.write_text(json.dumps(reg, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return updates


# ---------------------------------------------------------------------------
# Sandboxed Breakthrough Loop & Ablation (§8)
# ---------------------------------------------------------------------------

def _baseline_catalog_paths(engine: str) -> dict[str, Path]:
    if engine == "r23-expansion":
        return {"profiles": R23_DIR / "profiles.json"}
    if engine == "r25-civ":
        return {"profiles": R23_DIR / "profiles.json", "civ": R25_DIR / "civ.json"}
    if engine == "r24-sol":
        return {"sol": R24_DIR / "sol.json", "model": R24_DIR / "model.json", "polities": R27_DIR / "polities.json"}
    return {}


def _sandbox_copy(base_paths: dict[str, Path], sandbox_dir: Path) -> tuple[dict[str, Path], dict[str, str]]:
    sandbox_dir.mkdir(parents=True, exist_ok=True)
    out: dict[str, Path] = {}
    digests: dict[str, str] = {}
    for k, src in base_paths.items():
        dst = sandbox_dir / src.name
        shutil.copyfile(src, dst)
        out[k] = dst
        digests[k] = sha256_file(dst)
    return out, digests


def _discover_breakthrough_candidates(spec: dict[str, Any]) -> list[dict[str, Any]]:
    """Collect candidate entries from search_space breakthrough axes or landed catalog toggles."""
    cands: list[dict[str, Any]] = []
    if spec["engine"] in ("r23-expansion", "r25-civ"):
        profs = _load_json(R23_DIR / "profiles.json")
        bt_by_id = {b["id"]: b for b in profs.get("breakthroughs", [])}
        for ax in spec.get("search_space", {}).get("axes", []):
            p = ax["parameter"]
            if p.startswith("breakthroughs.") and True in ax.get("values", []):
                bid = p.split(".", 1)[1]
                if bid == "direct-panspermia":
                    bid = "directed-panspermia"
                if bid in bt_by_id:
                    entry = copy.deepcopy(bt_by_id[bid])
                    cands.append({"axis_param": p, "candidate": entry, "tier": entry.get("class", "SPECULATIVE"), "class": "technology"})
    return cands


# ---------------------------------------------------------------------------
# Study Driver (Stages 0–3 + Attribution + Breakthrough Loop)
# ---------------------------------------------------------------------------

def _expand_axis_values(ax: dict[str, Any]) -> list[Any]:
    if "values" in ax:
        return list(ax["values"])
    lo, hi = ax["range"]
    step = ax["coarse_step"]
    vals = []
    cur = lo
    while cur <= hi + 1e-9:
        vals.append(round(cur, 6) if isinstance(step, float) else cur)
        cur += step
    return vals


def _is_baseline_cell(params: dict[str, Any]) -> bool:
    for k, v in params.items():
        if k.startswith("breakthroughs.") and v:
            return False
        if k == "breakthroughs" and v:
            return False
    return True


def run_study(
    spec: dict[str, Any],
    go_binary: Path,
    *,
    study_dir: Path | None = None,
    registry_path: Path | None = None,
    include_r28_vocab: bool = False,
    repo_head: str = "HEAD",
) -> dict[str, Any]:
    """Execute full R29 feasibility study and return the §9 study report."""
    spec_dig = sha256_obj(spec)
    study_id = f"{spec['id']}-{spec_dig[:12]}"
    stage0 = validate_spec(spec, include_r28_vocab=include_r28_vocab)

    base_paths = _baseline_catalog_paths(spec["engine"])
    base_digests = {k: sha256_file(v) for k, v in base_paths.items()}

    # Vocabulary-pending early exit (§5.4)
    if stage0["pending_events"]:
        report = {
            "study_id": study_id,
            "scenario_id": spec["id"],
            "spec_digest": spec_dig,
            "verdict": "UNDECIDED",
            "reason": "vocabulary-pending",
            "provenance": {
                "repo_head": repo_head,
                "engine": spec["engine"],
                "fixture": spec["fixture"],
                "baseline_catalog_digests": base_digests,
                "sandbox_catalog_digests": {},
                "cells_executed": 0,
                "executions": 0,
            },
            "feasible_region": {"cells": [], "axis_ranges": {}},
            "binding_constraints": [],
            "gaps": [],
            "breakthroughs": [],
            "nearest_misses": [],
            "registry_updates": [],
            "spec_notes": [f"Stage 0 vocabulary-pending: {stage0['pending_events']}"],
            "not_run": ["Stages 1-3 skipped due to vocabulary-pending at Stage 0"],
        }
        if study_dir is not None:
            study_dir.mkdir(parents=True, exist_ok=True)
            (study_dir / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        return report

    axes = spec["search_space"]["axes"]
    axis_names = [a["parameter"] for a in axes]
    # Separate baseline search space (breakthrough toggles held False/off) vs breakthrough candidates
    bt_cands = _discover_breakthrough_candidates(spec)
    baseline_axis_vals = []
    for ax in axes:
        p = ax["parameter"]
        vals = _expand_axis_values(ax)
        if p.startswith("breakthroughs.") and False in vals:
            baseline_axis_vals.append([False])
        else:
            baseline_axis_vals.append(vals)

    grid_cells = [dict(zip(axis_names, combo)) for combo in itertools.product(*baseline_axis_vals)]
    max_cells = int(spec["budget"]["max_cells"])
    max_execs = int(spec["budget"]["max_executions"])

    runner = EngineRunner(spec["engine"], go_binary)
    executed: list[dict[str, Any]] = []
    executions = 0
    seen_param_keys: set[str] = set()

    try:
        # Stage 1: Coarse grid on baseline
        for idx, params in enumerate(grid_cells):
            if len(executed) >= max_cells or executions + 2 > max_execs:
                break
            pk = canon(params)
            seen_param_keys.add(pk)
            cid = f"s1-{idx:03d}"
            ledger, led_dig = runner.execute_cell(cid, spec, params)
            executions += 2
            m = match_ledger(spec, ledger)
            executed.append({"cell_id": cid, "params": params, "ledger": ledger, "ledger_sha256": led_dig, "match": m})

        # Stage 2: Adaptive refinement on numeric boundary-adjacent cells
        numeric_axes = [ax for ax in axes if "range" in ax]
        refinement_log: list[str] = []
        if numeric_axes and len(executed) < max_cells and executions + 2 <= max_execs:
            boundary_cands: list[dict[str, Any]] = []
            for i, a in enumerate(executed):
                for j, b in enumerate(executed):
                    if i >= j:
                        continue
                    if a["match"]["clause_vector"] != b["match"]["clause_vector"]:
                        for ax in numeric_axes:
                            p = ax["parameter"]
                            if a["params"][p] != b["params"][p]:
                                mid = round((float(a["params"][p]) + float(b["params"][p])) / 2.0, 6)
                                cand = dict(a["params"])
                                cand[p] = mid
                                if canon(cand) not in seen_param_keys:
                                    boundary_cands.append(cand)
            ranked = surrogate_rank_candidates(executed, boundary_cands, axes)
            for ridx, (cand, reason) in enumerate(ranked):
                if len(executed) >= max_cells or executions + 2 > max_execs:
                    break
                pk = canon(cand)
                if pk in seen_param_keys:
                    continue
                seen_param_keys.add(pk)
                refinement_log.append(f"ref-{ridx:03d}:{reason}")
                cid = f"s2-{ridx:03d}"
                ledger, led_dig = runner.execute_cell(cid, spec, cand)
                executions += 2
                m = match_ledger(spec, ledger)
                executed.append({"cell_id": cid, "params": cand, "ledger": ledger, "ledger_sha256": led_dig, "match": m})

        # Stage 3: Exact verification of baseline matches
        verified_baseline: list[dict[str, Any]] = []
        stage3_defects: list[str] = []
        for rec in executed:
            if rec["match"]["matched"]:
                if executions + 2 > max_execs:
                    break
                v_led, v_dig = runner.execute_cell(f"v-{rec['cell_id']}", spec, rec["params"])
                executions += 2
                vm = match_ledger(spec, v_led)
                if v_dig == rec["ledger_sha256"] and vm["matched"]:
                    verified_baseline.append(rec)
                else:
                    stage3_defects.append(f"non-reproducing match in {rec['cell_id']}")

        # Nearest misses (Pareto frontier up to 5)
        misses = [r for r in executed if not r["match"]["matched"]]
        misses.sort(key=lambda r: (tuple(r["match"]["distance"]), r["cell_id"]))
        nearest_misses = [
            {
                "cell_id": r["cell_id"],
                "params": r["params"],
                "ledger_sha256": r["ledger_sha256"],
                "distance": r["match"]["distance"],
                "clause_vector": r["match"]["clause_vector"],
                "forbidden_hits": r["match"]["forbidden_hits"],
            }
            for r in misses[:5]
        ]

        # Gap attribution on nearest misses
        gaps: list[dict[str, Any]] = []
        seen_sigs: set[str] = set()
        for r in misses[:5]:
            for cv in r["match"]["clause_vector"]:
                if not cv["matched"]:
                    cl = next(c for c in spec["pattern"] if c.get("id") == cv["id"] or c["event"] == cv["event"])
                    gcls, bfact = classify_gap(cl, r["match"]["forbidden_hits"], r["ledger"])
                    if bfact["kind"] == "EVENT":
                        bfact["ledger_sha256"] = r["ledger_sha256"]
                    sig = gap_signature(gcls, bfact, f"{cl['event']}:{cv['id']}")
                    if sig not in seen_sigs:
                        seen_sigs.add(sig)
                        gaps.append({
                            "signature": sig,
                            "class": gcls,
                            "clause_id": cv["id"],
                            "blocking_fact": bfact,
                            "nearest_miss_cell": r["cell_id"],
                        })

        # Breakthrough loop (§8) if baseline failed and policy allows
        breakthrough_results: list[dict[str, Any]] = []
        verified_bt: list[dict[str, Any]] = []
        sandbox_digests: dict[str, str] = {}
        if not verified_baseline and spec.get("breakthrough_policy", {}).get("allowed") and bt_cands:
            allowed_classes = set(spec["breakthrough_policy"].get("classes_allowed", []))
            eligible = [c for c in bt_cands if c["class"] in allowed_classes]
            if eligible and executions + 2 <= max_execs:
                with tempfile.TemporaryDirectory() as sbox_tmp:
                    sbox_paths, sandbox_digests = _sandbox_copy(base_paths, Path(sbox_tmp))
                    sbox_runner = EngineRunner(spec["engine"], go_binary, sbox_paths)
                    # Test enabling eligible candidates on nearest-miss base params
                    base_params = dict(misses[0]["params"]) if misses else dict(grid_cells[0])
                    bt_params = dict(base_params)
                    for c in eligible:
                        bt_params[c["axis_param"]] = True
                    bt_led, bt_dig = sbox_runner.execute_cell("bt-all", spec, bt_params)
                    executions += 2
                    bt_m = match_ledger(spec, bt_led)
                    if bt_m["matched"] and executions + 2 <= max_execs:
                        # Stage 3 verification in sandbox
                        v_led, v_dig = sbox_runner.execute_cell("v-bt-all", spec, bt_params)
                        executions += 2
                        if v_dig == bt_dig:
                            verified_bt.append({"cell_id": "bt-all", "params": bt_params, "ledger_sha256": bt_dig, "match": bt_m})
                            # Single-candidate ablation (§8.3)
                            for c in eligible:
                                abl_params = dict(bt_params)
                                abl_params[c["axis_param"]] = False
                                if executions + 2 <= max_execs:
                                    a_led, _ = sbox_runner.execute_cell(f"abl-{c['candidate']['id']}", spec, abl_params)
                                    executions += 2
                                    a_m = match_ledger(spec, a_led)
                                    role = "load-bearing" if not a_m["matched"] else "passenger"
                                else:
                                    role = "untested"
                                breakthrough_results.append({
                                    "candidate": c["candidate"],
                                    "class": c["class"],
                                    "tier": c["tier"],
                                    "role": role,
                                    "side_effects": [],
                                })

        # Binding constraints (§9)
        binding: list[dict[str, Any]] = []
        for p in axis_names:
            distinct_vecs = len({canon(r["match"]["clause_vector"]) for r in executed})
            vals_seen = {canon(r["params"][p]) for r in executed}
            if len(vals_seen) > 1 and distinct_vecs > 1:
                binding.append({"parameter": p, "clause_vectors_changed": distinct_vecs - 1})
        binding.sort(key=lambda b: -b["clause_vectors_changed"])

        # Verdict (§5)
        reason = None
        if verified_baseline:
            verdict = "FEASIBLE"
            feas_cells = verified_baseline
        elif verified_bt:
            verdict = "FEASIBLE-WITH-BREAKTHROUGHS"
            feas_cells = verified_bt
        elif len(executed) >= len(grid_cells):
            verdict = "INFEASIBLE-IN-SPACE"
            feas_cells = []
        else:
            verdict = "UNDECIDED"
            has_partial = any(any(c["matched"] for c in r["match"]["clause_vector"]) for r in executed)
            reason = "budget-boundary" if has_partial else "no-gradient"
            feas_cells = []

        axis_ranges = {}
        if feas_cells:
            for p in axis_names:
                vals = []
                for r in feas_cells:
                    if r["params"][p] not in vals:
                        vals.append(r["params"][p])
                axis_ranges[p] = vals

        reg_updates = update_gap_registry(registry_path, spec["id"], verdict, gaps, breakthrough_results)
        report = {
            "study_id": study_id,
            "scenario_id": spec["id"],
            "spec_digest": spec_dig,
            "verdict": verdict,
            "reason": reason,
            "provenance": {
                "repo_head": repo_head,
                "engine": spec["engine"],
                "fixture": spec["fixture"],
                "baseline_catalog_digests": base_digests,
                "sandbox_catalog_digests": sandbox_digests,
                "cells_executed": len(executed),
                "executions": executions,
            },
            "feasible_region": {
                "cells": [{"cell_id": r["cell_id"], "params": r["params"], "ledger_sha256": r["ledger_sha256"], "witnesses": r["match"]["witnesses"]} for r in feas_cells],
                "axis_ranges": axis_ranges,
            },
            "binding_constraints": binding,
            "gaps": gaps,
            "breakthroughs": breakthrough_results,
            "nearest_misses": nearest_misses,
            "registry_updates": reg_updates,
            "spec_notes": stage3_defects + refinement_log,
            "not_run": [] if verdict != "INFEASIBLE-IN-SPACE" else ["axes outside declared search_space held fixed"],
        }
    except ParityError as pe:
        report = {
            "study_id": study_id,
            "scenario_id": spec["id"],
            "spec_digest": spec_dig,
            "verdict": "UNDECIDED",
            "reason": "parity-halt",
            "provenance": {
                "repo_head": repo_head,
                "engine": spec["engine"],
                "fixture": spec["fixture"],
                "baseline_catalog_digests": base_digests,
                "sandbox_catalog_digests": {},
                "cells_executed": len(executed),
                "executions": executions,
                "parity_failure": {"cell_id": pe.cell_id, "go_digest": pe.go_digest, "py_digest": pe.py_digest},
            },
            "feasible_region": {"cells": [], "axis_ranges": {}},
            "binding_constraints": [],
            "gaps": [],
            "breakthroughs": [],
            "nearest_misses": [],
            "registry_updates": [],
            "spec_notes": [str(pe)],
            "not_run": ["halted on Go/Python parity failure"],
        }

    if study_dir is not None:
        study_dir.mkdir(parents=True, exist_ok=True)
        (study_dir / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


def main() -> int:
    ap = argparse.ArgumentParser(description="Run an R29 scenario feasibility study.")
    ap.add_argument("--spec", required=True, help="Path to scenario JSON spec")
    ap.add_argument("--go", required=True, help="Path to compiled host Go engine binary")
    ap.add_argument("--study-dir", help="Optional output directory for study report")
    ap.add_argument("--registry", help="Optional gap_registry.json path")
    ap.add_argument("--include-r28-vocab", action="store_true", help="Treat R28 vocabulary as landed")
    args = ap.parse_args()

    spec = _load_json(Path(args.spec))
    rep = run_study(
        spec,
        Path(args.go),
        study_dir=Path(args.study_dir) if args.study_dir else None,
        registry_path=Path(args.registry) if args.registry else None,
        include_r28_vocab=args.include_r28_vocab,
    )
    print(json.dumps(rep, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
