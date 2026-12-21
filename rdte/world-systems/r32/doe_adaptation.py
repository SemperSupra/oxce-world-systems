#!/usr/bin/env python3
"""R32 Acceptance DOE: studies A1-A4 (README §6 + adaptation.json)."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import adaptation as a  # noqa: E402


def run(out_path: Path) -> dict:
    rows = []

    # A1: phenotype-environment-mismatch
    col1 = {"id": "A", "fit": 0.4}
    m_before = a.hazard_mortality_multiplier(col1["fit"])
    ev1 = a.apply_adaptation(col1, "rad-repair", 1.0, "genetic", 2420.0)
    m_after = a.hazard_mortality_multiplier(col1["fit"])
    rows.append({"study": "A1", "mult_before": m_before, "mult_after": m_after, "event": ev1["type"], "pass": (m_before == 2.5 and m_after == 1.0)})

    # A2: discovery-before-production-gate
    col2 = {"id": "MARS", "population": 600000.0, "K": 1000000.0, "industry_stock": 50.0, "tech": {"isru-propellant"}}
    blocked_before_discover = False
    try:
        a.bring_production_online(col2, "isru-propellant", 1.0, 2040.0)
    except a.PipelineGateError:
        blocked_before_discover = True
    a.record_discovery(col2, "isru-propellant", "resource", 2038.0)
    p_ev = a.bring_production_online(col2, "isru-propellant", 1.0, 2040.0)
    rows.append({"study": "A2", "blocked_before_discover": blocked_before_discover, "event": p_ev["type"], "pass": (blocked_before_discover and p_ev["type"] == "PRODUCTION_ONLINE")})

    # A3: institutional-diffusion-throttle
    m_fed, ev_fed = a.institutional_diffusion_step("SOL", "A", "fusion-torch", 2450.0, economic_posture="federated")
    m_aut, ev_aut = a.institutional_diffusion_step("SOL", "A", "fusion-torch", 2450.0, economic_posture="autarky")
    rows.append({"study": "A3", "fed_mult": m_fed, "aut_mult": m_aut, "aut_event": ev_aut["type"], "pass": (m_fed == 1.0 and ev_fed["type"] == "TECH_SEND" and m_aut == 0.0 and ev_aut["type"] == "REFUSE")})

    # A4: compat-adaptation-off
    geom = json.loads((a.WS_DIR / "r16" / "fixtures" / "geometry.json").read_text(encoding="utf-8"))
    sc4 = {"geometry": geom, "branching": True, "max_leg_ly": 11, "speed_c": 2, "maturation_years": 15, "launch_interval_years": 5, "start_year": 2400, "end_year": 2470}
    r23 = a._load_r23_oracle()
    profs = json.loads((a.R23_DIR / "profiles.json").read_text(encoding="utf-8"))
    d_match = (a.sha256_obj(r23.compute(sc4, profs)) == a.sha256_obj(a.run_r23_compat(sc4, adaptation_mode="off")))
    rows.append({"study": "A4", "compat_sha256_match": d_match, "pass": d_match})

    assert all(r["pass"] for r in rows), rows
    doc = {"schema": "public.world-systems.r32.doe-adaptation.v1", "studies": rows}
    doc["digest"] = hashlib.sha256(a.canon(rows).encode("utf-8")).hexdigest()
    out_path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return doc


def main() -> int:
    ap = argparse.ArgumentParser(description="Run R32 acceptance DOE (A1-A4).")
    ap.add_argument("--out", default=str(HERE / "results-adaptation.json"))
    args = ap.parse_args()
    doc = run(Path(args.out))
    print(f"R32_DOE_PASS: {len(doc['studies'])} studies, digest={doc['digest'][:16]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
