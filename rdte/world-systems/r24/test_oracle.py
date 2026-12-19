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
    # Slice 2 note: R_pol now relaxes toward colony-pair relations
    # (design 3.3), so a bare hostile initial thaws in contact. This
    # test pins the sustained-hostility regime - pol-b's seat sits at
    # drift offset 1.0, the pair's relations target is -0.8, and the
    # embargo holds at receipt.
    b["drift_offset"] = 1.0
    r = compute({"end_year": 2060, "tech_tiers_enabled": ["T1", "T2"],
                 "propulsion": "chem", "polity_mode": "on",
                 "polities": [a, b],
                 "polity_relations": [{"a": "pol-a", "b": "pol-b", "r": -0.5}]}, fx)
    ref = [e for e in r["events"] if e["type"] == "REFUSE"]
    assert any(e["reason"] == "export-control" and e["from_polity"] == "pol-a"
               and e["to_polity"] == "pol-b" for e in ref)
    assert "isru-propellant" not in _seat(r, "pol-b")["tech_unlocked"]
    # The seat-to-seat receipt is refused while R_pol <= -0.25. (Slice 2:
    # later receipts to pol-b COLONIES can pass once frontier relations
    # pull R_pol above the threshold - the embargo thaws endogenously;
    # see r27 RESULTS.md slice 2.)
    assert not any(e["type"] == "TECH_RECEIVE" and e["node"] == "isru-propellant"
                   and e["to"] == "earth" and e.get("to_polity") == "pol-b"
                   for e in r["events"])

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

# --- R27 slice 2: overlapping memberships + weight dynamics ---

from oracle import turnover_weights

def test_turnover_isolation_preserves_mix_exactly():
    # Gate (c), law level: an isolated colony's neighbourhood is itself,
    # so the founding mix is preserved exactly, for any dt - and the
    # pure law with no neighbours at all is the identity by construction.
    own = {"pol-a": 0.5, "pol-b": 0.5}
    for dt in (0.0, 1.0, 37.5, 1000.0):
        new, gained, lost = turnover_weights(own, [], dt)
        assert new == own and gained == [] and lost == []
        new, gained, lost = turnover_weights(own, [dict(own)], dt)
        assert new == own and gained == [] and lost == []
    own = {"pol-a": 0.25, "pol-b": 0.75}
    new, gained, lost = turnover_weights(own, [dict(own)], 500.0)
    assert new == own and gained == [] and lost == []

def test_turnover_gain_and_floor_drop():
    # Contact with a pure neighbour blends; a full approach gains it.
    new, gained, lost = turnover_weights({"pol-a": 1.0}, [{"pol-b": 1.0}], 1000.0)
    assert new == {"pol-a": 0.5, "pol-b": 0.5} and gained == ["pol-b"] and lost == []
    # A small share pulled below the floor is dropped (cause turnover).
    new, gained, lost = turnover_weights(
        {"pol-a": 0.9, "pol-b": 0.1}, [{"pol-a": 1.0}, {"pol-a": 1.0}], 1000.0)
    assert new == {"pol-a": 1.0} and gained == [] and lost == ["pol-b"]
    # Movement is rate-limited: 1 year of contact moves at most 0.01.
    new, gained, lost = turnover_weights({"pol-a": 1.0}, [{"pol-b": 1.0}], 1.0)
    assert new == {"pol-a": 0.99, "pol-b": 0.01} or new == {"pol-a": 1.0}
    # (pol-b enters at 0.01 < floor on the moved weights only if the
    # floor keeps it out; the assertion that matters is the rate cap:)
    assert abs(new["pol-a"] - 1.0) <= 0.01 + 1e-9

def _fixture_polities():
    pol = json.load(open(HERE.parent / "r27" / "polities.json"))
    return {p["id"]: p for p in pol["founding_fixture"]["polities"]}

def test_joint_founding_memberships_and_union_carriage():
    fix = _fixture_polities()
    sc = {"end_year": 2200, "polity_mode": "on",
          "polities": [fix["meridian-compact"], fix["saffron-concord"]],
          "foundings": [{"to": "mars", "founded_by": [
              {"polity": "meridian-compact", "weight": 0.5},
              {"polity": "saffron-concord", "weight": 0.5}]}]}
    r = compute(sc, fx)
    mars = next(c for c in r["colonies"] if c["id"] == "mars")
    # Memberships at horizon are the founding mix EXACTLY: the two seats
    # are the colony's Earth contact and their pure vectors average back
    # to the founding shares (the symmetric-neighbourhood case of the
    # isolation invariant, exercised end-to-end).
    assert mars["memberships"] == [
        {"polity": "meridian-compact", "weight": 0.5},
        {"polity": "saffron-concord", "weight": 0.5}], mars["memberships"]
    # No turnover event touches mars; the only membership event is the
    # founding GAINED for the second-listed member.
    mev = [e for e in r["events"]
           if e["type"].startswith("MEMBERSHIP") and e["colony"] == "mars"]
    assert mev == [{"type": "MEMBERSHIP_GAINED", "colony": "mars",
                    "polity": "saffron-concord", "weight": 0.5,
                    "at": mars["arrived"], "cause": "founding"}], mev
    # Union by carriage: the founding's arrival tech holds nodes unique
    # to each contributor (saffron's spin-gravity, meridian's isru).
    arr_tech = {e["node"] for e in r["events"]
                if e["type"] == "TECH_UNLOCK" and e["cause"] == "inheritance"
                and e["colony"] == "mars"}
    assert {"spin-gravity", "aerocapture-routine", "isru-propellant",
            "orbital-refuelling", "closed-loop-eclss"} <= arr_tech

def test_contact_moves_memberships():
    fix = _fixture_polities()
    sc = {"end_year": 2200, "polity_mode": "on",
          "polities": [fix[p] for p in ("meridian-compact",
                                        "helios-directorate",
                                        "saffron-concord",
                                        "kestrel-autarky")],
          "foundings": [{"to": "mars", "founded_by": [
              {"polity": "meridian-compact", "weight": 0.5},
              {"polity": "saffron-concord", "weight": 0.5}]}]}
    r = compute(sc, fx)
    mars = next(c for c in r["colonies"] if c["id"] == "mars")
    mix = {m["polity"]: m["weight"] for m in mars["memberships"]}
    # Four seats on Earth make the contact mix four-way: the founding
    # shares do NOT survive contact.
    assert mix != {"meridian-compact": 0.5, "saffron-concord": 0.5}
    assert any(e["type"] == "MEMBERSHIP_GAINED" and e["cause"] == "turnover"
               for e in r["events"])

def test_foundings_validation_fails_closed():
    fix = _fixture_polities()
    base = {"end_year": 2100, "polity_mode": "on",
            "polities": [fix["meridian-compact"], fix["saffron-concord"],
                         fix["kestrel-autarky"]]}
    bad = [
        # kestrel is exclusive (cap 1): a 3-founder declaration exceeds
        # the binding minimum cap.
        {"foundings": [{"to": "mars", "founded_by": [
            {"polity": "meridian-compact", "weight": 0.4},
            {"polity": "saffron-concord", "weight": 0.3},
            {"polity": "kestrel-autarky", "weight": 0.3}]}]},
        {"foundings": [{"to": "mars", "founded_by": [
            {"polity": "no-such-polity", "weight": 1.0}]}]},
        {"foundings": [{"to": "mars", "founded_by": [
            {"polity": "meridian-compact", "weight": 0.5},
            {"polity": "saffron-concord", "weight": 0.5}]},
                       {"to": "mars", "founded_by": [
            {"polity": "meridian-compact", "weight": 1.0}]}]},
        {"foundings": [{"to": "earth", "founded_by": [
            {"polity": "meridian-compact", "weight": 1.0}]}]},
    ]
    for extra in bad:
        try:
            compute({**base, **extra}, fx)
        except ValueError:
            continue
        raise AssertionError("invalid foundings accepted: %s" % extra)
    # foundings without polity_mode is rejected, not ignored.
    try:
        compute({"end_year": 2100, "foundings": [{"to": "mars", "founded_by": [
            {"polity": "meridian-compact", "weight": 1.0}]}]}, fx)
    except ValueError:
        pass
    else:
        raise AssertionError("foundings accepted without polity_mode")

def test_secession_founds_emergent_polity_and_transfers_membership():
    fix = _fixture_polities()
    pa = json.loads(json.dumps(fix["meridian-compact"]))
    pa["drift_offset"] = 0.95
    pa["traits"]["diffusion_policy"] = "closed"
    pa["traits"]["secession_posture"] = "confederal"
    pb = json.loads(json.dumps(fix["saffron-concord"]))
    sc = {"end_year": 2150, "polity_mode": "on", "polities": [pa, pb],
          "foundings": [{"to": "mars", "founded_by": [
              {"polity": "meridian-compact", "weight": 0.5},
              {"polity": "saffron-concord", "weight": 0.5}]}]}
    r = compute(sc, fx)
    evs = r["events"]
    assert any(e["type"] == "POLITY_FOUNDED" and e["polity"] == "pol:mars"
               and e["parent_polity"] == "meridian-compact" and e["cause"] == "secession" for e in evs)
    assert any(e["type"] == "MEMBERSHIP_LOST" and e["colony"] == "mars"
               and e["polity"] == "meridian-compact" and e["cause"] == "secession" for e in evs)
    assert any(e["type"] == "MEMBERSHIP_GAINED" and e["colony"] == "mars"
               and e["polity"] == "pol:mars" and e["cause"] == "secession" for e in evs)
    mars = next(c for c in r["colonies"] if c["id"] == "mars")
    mix = {m["polity"]: m["weight"] for m in mars["memberships"]}
    assert "meridian-compact" not in mix
    assert "pol:mars" in mix and "saffron-concord" in mix
    pol_m = next(p for p in r["polities"] if p["polity"] == "pol:mars")
    assert pol_m["traits"]["diffusion_policy"] == "guarded"
    assert pol_m["traits"]["secession_posture"] == "tolerant"
    assert pol_m["traits"]["launch_authority"] == "distributed"
    assert pol_m["traits"]["membership_regime"] == "dual"
    rp = next(x for x in r["polity_relations"]
              if {x["a"], x["b"]} == {"meridian-compact", "pol:mars"})
    assert rp["r"] >= 0.0

def test_secession_posture_validation_fails_closed():
    fix = _fixture_polities()
    pa = json.loads(json.dumps(fix["meridian-compact"]))
    pa["traits"]["secession_posture"] = "anarchic"
    try:
        compute({"end_year": 2100, "polity_mode": "on", "polities": [pa]}, fx)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid secession_posture accepted")

if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f()
        print("PASS", f.__name__)
    print(f"{len(fns)} tests passed")
