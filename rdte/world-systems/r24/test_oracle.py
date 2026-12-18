#!/usr/bin/env python3
"""R24 oracle unit tests: fixture loading, window alignment, maturation
gates, scheduled regime, lifetime/failure machinery, breakaway."""
import json, math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from oracle import compute, load_fixture

HERE = Path(__file__).resolve().parent
fx = load_fixture(HERE / "sol.json", HERE / "model.json")

def test_fixture_loads_14_bodies():
    assert len(fx.bodies) == 14 and len(fx.nodes) == 12 and len(fx.props) == 5

def test_t1_stalls_at_moon_and_mars_expedition():
    r = compute({"end_year": 2200, "tech_tiers_enabled": ["T1"], "propulsion": "chem"}, fx)
    bodies = {c["id"]: c for c in r["colonies"]}
    assert set(bodies) == {"earth", "moon", "mars"}
    assert bodies["mars"]["mature"] is None  # expedition, never settlement
    assert bodies["moon"]["mature"] is not None

def test_window_strict_delays_mars_vs_relaxed():
    kw = {"end_year": 2200, "tech_tiers_enabled": ["T1"], "propulsion": "chem"}
    a = compute({**kw, "window_mode": "strict"}, fx)
    b = compute({**kw, "window_mode": "relaxed"}, fx)
    ma = next(c for c in a["colonies"] if c["id"] == "mars")
    mb = next(c for c in b["colonies"] if c["id"] == "mars")
    assert ma["arrived"] != mb["arrived"]

def test_eclss_wave_matures_and_breaks_away():
    r = compute({"end_year": 2200, "tech_tiers_enabled": ["T1", "T2"], "propulsion": "best"}, fx)
    origins = {o["origin_id"] for o in r["origins"]}
    assert {"earth", "mars", "moon"} <= origins
    mars = next(c for c in r["colonies"] if c["id"] == "mars")
    assert mars["mature"] is not None and mars["is_origin"]

def test_scheduled_unlock_and_void():
    sc = {"end_year": 2100, "tech_tiers_enabled": ["T1", "T2"], "propulsion": "best",
          "tech_mode": "scheduled",
          "scheduled_unlocks": [{"year": 2030, "node": "closed-loop-eclss", "scope": "origin"},
                                {"year": 2031, "node": "spin-gravity", "scope": "colony:titan"}]}
    r = compute(sc, fx)
    ev = [e for e in r["events"] if e["type"] == "TECH_UNLOCK" and e["cause"] == "scheduled"]
    assert any(e["node"] == "closed-loop-eclss" and e["at"] == 2030 for e in ev)
    assert any("SCHEDULED_VOID" in w and "spin-gravity" in w for w in r["warnings"])

def test_scheduled_disabled_tier_rejected():
    try:
        compute({"end_year": 2100, "tech_tiers_enabled": ["T1"], "tech_mode": "scheduled",
                 "scheduled_unlocks": [{"year": 2030, "node": "fusion-propulsion", "scope": "origin"}]}, fx)
    except ValueError:
        return
    raise AssertionError("disabled-tier scheduled node was accepted")

def test_lifetime_expiry_and_failure_draw_deterministic():
    kw = {"end_year": 2200, "tech_tiers_enabled": ["T1", "T2"], "propulsion": "best",
          "settlement_lifetime_years": 60}
    a = compute(kw, fx)
    b = compute(kw, fx)
    assert a == b
    assert any(e["type"] == "EXPIRE" for e in a["events"])

def test_excluded_targets_never_settled():
    r = compute({"end_year": 2200, "tech_tiers_enabled": ["T1", "T2", "T3"], "propulsion": "best"}, fx)
    settled = {c["id"] for c in r["colonies"]}
    assert not ({"europa", "mercury", "belt-general", "enceladus"} & settled)

def test_tech_off_mode_no_tech_events():
    r = compute({"end_year": 2100, "tech_mode": "off", "propulsion": "chem"}, fx)
    assert not any(e["type"].startswith("TECH") for e in r["events"])

# --- R27 slice 1: founding polities + per-polity tech ---

NEUTRAL_POLITY = {"id": "neutral-single", "seat": "earth", "drift_offset": 0.0,
                  "tech": {"unlocked": ["reusable-heavy-lift"],
                           "tier_access": ["T1", "T2", "T3"],
                           "accrual_rate_multiplier": 1.0,
                           "research_priority": []},
                  "traits": {"diffusion_policy": "open"}}

def _pol(pid, priority, policy="open", tiers=("T1", "T2", "T3"), mult=1.0):
    return {"id": pid, "seat": "earth", "drift_offset": 0.0,
            "tech": {"unlocked": ["reusable-heavy-lift"],
                     "tier_access": list(tiers),
                     "accrual_rate_multiplier": mult,
                     "research_priority": priority},
            "traits": {"diffusion_policy": policy}}

def _seat(r, polity):
    return next(c for c in r["colonies"]
                if c["id"] == "earth" and c.get("polity") == polity)

def test_polity_reduction_identity():
    # R27 section 11: one neutral-template polity == no polity layer.
    kw = {"end_year": 2150, "tech_tiers_enabled": ["T1", "T2"],
          "propulsion": "best"}
    plain = compute(dict(kw), fx)
    red = compute({**kw, "polity_mode": "on", "polities": [NEUTRAL_POLITY]}, fx)
    assert plain == red

def test_polity_seat_starts_with_fixture_tech():
    pol = json.load(open(HERE.parent / "r27" / "polities.json"))
    helios = next(p for p in pol["founding_fixture"]["polities"]
                  if p["id"] == "helios-directorate")
    r = compute({"end_year": 2025, "polity_mode": "on", "polities": [helios]}, fx)
    seat = next(c for c in r["colonies"] if c["id"] == "earth")
    assert seat["tech_unlocked"] == sorted(helios["tech"]["unlocked"])
    assert "closed-loop-eclss" not in seat["tech_unlocked"]  # the designed gap

def test_polity_closed_blocks_outgoing_seat_transfer():
    a = _pol("pol-a", ["isru-propellant"], policy="closed")
    b = _pol("pol-b", ["orbital-refuelling"], policy="open")
    kw = {"end_year": 2060, "tech_tiers_enabled": ["T1", "T2"],
          "propulsion": "chem", "polity_mode": "on"}
    r = compute({**kw, "polities": [a, b]}, fx)
    assert "isru-propellant" in _seat(r, "pol-a")["tech_unlocked"]
    assert "isru-propellant" not in _seat(r, "pol-b")["tech_unlocked"]
    # The reverse direction is open: B's orbital-refuelling reaches A.
    assert "orbital-refuelling" in _seat(r, "pol-a")["tech_unlocked"]
    a2 = _pol("pol-a", ["isru-propellant"], policy="open")
    r2 = compute({**kw, "polities": [a2, b]}, fx)
    assert "isru-propellant" in _seat(r2, "pol-b")["tech_unlocked"]

def test_polity_guarded_refusal_is_export_control():
    a = _pol("pol-a", ["isru-propellant"], policy="guarded")
    b = _pol("pol-b", ["orbital-refuelling"], policy="open")
    r = compute({"end_year": 2060, "tech_tiers_enabled": ["T1", "T2"],
                 "propulsion": "chem", "polity_mode": "on",
                 "polities": [a, b],
                 "polity_relations": [{"a": "pol-a", "b": "pol-b", "r": -0.5}]}, fx)
    ref = [e for e in r["events"] if e["type"] == "REFUSE"]
    assert any(e["reason"] == "export-control" and e["from_polity"] == "pol-a"
               and e["to_polity"] == "pol-b" for e in ref)
    assert "isru-propellant" not in _seat(r, "pol-b")["tech_unlocked"]
    assert not any(e["type"] == "TECH_RECEIVE" and e["node"] == "isru-propellant"
                   and e.get("to_polity") == "pol-b" for e in r["events"])

def test_polity_tier_access_holds_transfer_latent():
    a = _pol("pol-a", [], tiers=("T1",))
    b = _pol("pol-b", ["isru-propellant"])
    r = compute({"end_year": 2060, "tech_tiers_enabled": ["T1", "T2"],
                 "propulsion": "chem", "polity_mode": "on",
                 "polities": [a, b]}, fx)
    assert any(e["type"] == "TECH_RECEIVE" and e["node"] == "isru-propellant"
               and e.get("to_polity") == "pol-a" for e in r["events"])
    assert "isru-propellant" not in _seat(r, "pol-a")["tech_unlocked"]

def test_polity_validation_fails_closed():
    bad = [{"polity_mode": "on"},
           {"polity_mode": "on", "polities": [NEUTRAL_POLITY],
            "founded_by": [{"polity": "neutral-single", "weight": 0.5},
                           {"polity": "other", "weight": 0.5}]},
           {"polity_mode": "on", "polities": [
               {**NEUTRAL_POLITY, "tech": {**NEUTRAL_POLITY["tech"],
                                           "unlocked": ["no-such-node"]}}]},
           {"polity_mode": "on", "polities": [NEUTRAL_POLITY, NEUTRAL_POLITY]}]
    for sc in bad:
        try:
            compute({**sc, "end_year": 2100}, fx)
        except ValueError:
            continue
        raise AssertionError("invalid polity scenario accepted: %s" % sc)

if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f()
        print("PASS", f.__name__)
    print(f"{len(fns)} tests passed")
