#!/usr/bin/env python3
"""R24 oracle unit tests: fixture loading, window alignment, maturation
gates, scheduled regime, lifetime/failure machinery, breakaway."""
import math, sys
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

if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f()
        print("PASS", f.__name__)
    print(f"{len(fns)} tests passed")
