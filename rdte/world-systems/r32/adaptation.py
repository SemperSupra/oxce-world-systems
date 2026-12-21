#!/usr/bin/env python3
"""R32 — Phenotype/Environment Adaptation, Discovery-to-Production & Institutional Diffusion.

Design authority: rdte/world-systems/r32/README.md + adaptation.json
(schema: public.world-systems.r32.adaptation.v1).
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

ADAPT_DOC = json.loads((HERE / "adaptation.json").read_text(encoding="utf-8"))
ADAPT_CAUSES = set(ADAPT_DOC["adaptation_causes"])
DISCOVERY_DOMAINS = set(ADAPT_DOC["discovery_domains"])


class PipelineGateError(ValueError):
    """Raised when a pipeline stage or adaptation transition violates ordering/capacity gates."""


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


def _load_r23_oracle() -> Any:
    parent = str(R23_DIR)
    if parent not in sys.path:
        sys.path.insert(0, parent)
    spec = importlib.util.spec_from_file_location("r23_oracle_r32", str(R23_DIR / "oracle.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def hazard_mortality_multiplier(fit: float) -> float:
    """Low environmental fit (< 1.0) scales failure/decline inversely; fit=1.0 -> 1.0x."""
    clamped = max(0.1, min(1.0, float(fit)))
    return round(1.0 / clamped, 6)


def apply_adaptation(
    colony_state: dict[str, Any],
    trait: str,
    fit_after: float,
    cause: str,
    at_year: float,
) -> dict[str, Any]:
    """Emit ADAPT event and update colony fit (§1)."""
    if cause not in ADAPT_CAUSES:
        raise ValueError(f"invalid adaptation cause {cause!r}")
    fit_before = float(colony_state.get("fit", 1.0))
    new_fit = max(fit_before, min(1.0, float(fit_after)))
    colony_state["fit"] = new_fit
    return {
        "type": "ADAPT",
        "colony": colony_state["id"],
        "trait": trait,
        "fit_before": fit_before,
        "fit_after": new_fit,
        "cause": cause,
        "at": float(at_year),
    }


def record_discovery(
    colony_state: dict[str, Any],
    target: str,
    domain: str,
    at_year: float,
    *,
    present_at_site: bool = True,
) -> dict[str, Any]:
    """Stage 1: DISCOVER requires physical presence/survey at target site (§2)."""
    if domain not in DISCOVERY_DOMAINS:
        raise ValueError(f"invalid discovery domain {domain!r}")
    if not present_at_site:
        raise PipelineGateError(f"DISCOVER requires physical presence/survey at {target!r}")
    colony_state.setdefault("discovered", set()).add(target)
    return {
        "type": "DISCOVER",
        "colony": colony_state["id"],
        "target": target,
        "domain": domain,
        "at": float(at_year),
    }


def bring_production_online(
    colony_state: dict[str, Any],
    node: str,
    rate_scale: float,
    at_year: float,
    *,
    launch_fraction: float = 0.5,
) -> dict[str, Any]:
    """Stage 3: PRODUCTION_ONLINE requires DISCOVER + TECH_UNLOCK + P >= launch_fraction * K."""
    if node not in colony_state.get("discovered", ()):
        raise PipelineGateError(f"PRODUCTION_ONLINE blocked: {node!r} not discovered")
    if node not in colony_state.get("tech", ()):
        raise PipelineGateError(f"PRODUCTION_ONLINE blocked: {node!r} not unlocked")
    pop = float(colony_state.get("population", 0.0))
    cap_k = float(colony_state.get("K", 0.0))
    ind_stock = float(colony_state.get("industry_stock", 0.0))
    if cap_k <= 0.0 or pop < launch_fraction * cap_k or ind_stock <= 0.0:
        raise PipelineGateError("PRODUCTION_ONLINE blocked: insufficient population or industry stock")
    colony_state.setdefault("production_nodes", set()).add(node)
    return {
        "type": "PRODUCTION_ONLINE",
        "colony": colony_state["id"],
        "node": node,
        "rate_scale": float(rate_scale),
        "at": float(at_year),
    }


def institutional_diffusion_step(
    from_colony: str,
    to_colony: str,
    node: str,
    at_year: float,
    *,
    economic_posture: str = "federated",
    archive_policy: str = "public",
) -> tuple[float, dict[str, Any]]:
    """Return (diffusion_multiplier, emitted event) per §3 institutional diffusion laws."""
    if economic_posture == "autarky" or archive_policy == "restricted":
        return 0.0, {
            "type": "REFUSE",
            "from": from_colony,
            "to": to_colony,
            "node": node,
            "refused": "diffusion",
            "reason": "export-control" if economic_posture == "autarky" else "political",
            "at": float(at_year),
        }
    if economic_posture == "extractive":
        return 0.5, {
            "type": "TECH_SEND",
            "from": from_colony,
            "to": to_colony,
            "node": node,
            "rate_scale": 0.5,
            "at": float(at_year),
        }
    return 1.0, {
        "type": "TECH_SEND",
        "from": from_colony,
        "to": to_colony,
        "node": node,
        "rate_scale": 1.0,
        "at": float(at_year),
    }


def run_r23_compat(scenario: dict[str, Any], *, adaptation_mode: str = "off") -> dict[str, Any]:
    """Verify adaptation_mode='off' delegates unchanged to R23 oracle (§4)."""
    if adaptation_mode != "off":
        raise ValueError("use explicit R32 hooks for adaptation_mode='full'")
    r23 = _load_r23_oracle()
    profs = json.loads((R23_DIR / "profiles.json").read_text(encoding="utf-8"))
    return r23.compute(scenario, profs)
