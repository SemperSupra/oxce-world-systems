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

def _pol3(pid, unlocked, policy="open", posture="neutral", mult=1.0,
          drift=0.0, econ="market"):
    """Slice-3 polity with the full trait surface."""
    return {"id": pid, "seat": "earth", "drift_offset": drift,
            "tech": {"unlocked": list(unlocked),
                     "tier_access": ["T1", "T2", "T3"],
                     "accrual_rate_multiplier": mult,
                     "research_priority": ["spin-gravity",
                                           "fusion-propulsion"]},
            "traits": {"diffusion_policy": policy,
                       "membership_regime": "dual",
                       "secession_posture": posture,
                       "launch_authority": "federal",
                       "establishment": "plural",
                       "economic_posture": econ}}


_MERIDIAN_SET = ["reusable-heavy-lift", "orbital-refuelling",
                 "isru-propellant", "closed-loop-eclss",
                 "in-space-construction"]


def test_secession_founds_polity():
    # Forced drift regime (drift_rate_multiplier 50, the R27 Arm D
    # forcing provision): a colony crosses the tolerant thresholds
    # and its SECEDE founds a polity with the section 7 derivation
    # and the secession membership transfer.
    pol = _pol3("pol-p", _MERIDIAN_SET, posture="tolerant")
    r = compute({"end_year": 2150, "polity_mode": "on",
                 "drift_rate_multiplier": 50, "polities": [pol]}, fx)
    founded = [e for e in r["events"] if e["type"] == "POLITY_FOUNDED"]
    assert founded, "forced drift regime produced no POLITY_FOUNDED"
    ev = founded[0]
    body = ev["colony"]
    assert ev["parent_polity"] == "pol-p" and ev["cause"] == "secession"
    assert ev["polity"] == "pol:" + body
    sec = [e for e in r["events"] if e["type"] == "SECEDE"]
    assert sec and sec[0]["colony"] == body and sec[0]["cause"] == "drift"
    assert sec[0]["new_origin"] == body and sec[0]["at"] == ev["at"]
    lost = [e for e in r["events"] if e["type"] == "MEMBERSHIP_LOST"
            and e["colony"] == body and e["cause"] == "secession"]
    gained = [e for e in r["events"] if e["type"] == "MEMBERSHIP_GAINED"
              and e["colony"] == body and e["cause"] == "secession"]
    assert lost == [{"type": "MEMBERSHIP_LOST", "colony": body,
                     "polity": "pol-p", "at": ev["at"],
                     "cause": "secession"}], lost
    assert gained == [{"type": "MEMBERSHIP_GAINED", "colony": body,
                       "polity": "pol:" + body, "weight": 1.0,
                       "at": ev["at"], "cause": "secession"}], gained
    entry = next(p for p in r["polities"] if p["polity"] == "pol:" + body)
    assert entry["emergent"] is True and entry["seat"] == body
    assert entry["parent_polity"] == "pol-p"
    tr = entry["traits"]
    assert tr == {"launch_authority": "distributed",
                  "secession_posture": "tolerant",
                  "diffusion_policy": "open",
                  "establishment": "plural",
                  "membership_regime": "dual",
                  "economic_posture": "market",
                  "accrual_rate_multiplier": 1.0,
                  "drift_offset": tr["drift_offset"]}, tr
    col = next(c for c in r["colonies"] if c["id"] == body)
    assert col["drift_reference"] == body and col["is_origin"]
    # Control: unforced, nothing founds by 2150.
    r0 = compute({"end_year": 2150, "polity_mode": "on",
                  "polities": [pol]}, fx)
    assert not [e for e in r0["events"]
                if e["type"] in ("SCHISM", "SECEDE", "POLITY_FOUNDED")]


def test_secession_closed_derives_guarded():
    pol = _pol3("pol-k", _MERIDIAN_SET, policy="closed",
                posture="suppressive", mult=0.7, drift=0.0)
    r = compute({"end_year": 2200, "polity_mode": "on",
                 "drift_rate_multiplier": 50, "polities": [pol]}, fx)
    founded = [e for e in r["events"] if e["type"] == "POLITY_FOUNDED"]
    assert founded, "closed parent produced no POLITY_FOUNDED"
    entry = next(p for p in r["polities"]
                 if p["polity"] == founded[0]["polity"])
    assert entry["traits"]["diffusion_policy"] == "guarded"
    assert entry["traits"]["secession_posture"] == "tolerant"
    assert entry["traits"]["accrual_rate_multiplier"] == 0.7


def test_secession_confederal_floor():
    # Section 7 + section 4: R_pol(new, parent) initialises at the
    # colony's relations to its origin, floored by the parent
    # posture's floor - 0.0 for confederal. Read at a horizon just
    # past the founding step, before relaxation can move it far
    # (rate 0.05/yr), the pair must sit at or above the floor.
    pol = _pol3("pol-s", _MERIDIAN_SET, posture="confederal", mult=0.8,
                drift=0.2)
    r = compute({"end_year": 2200, "polity_mode": "on",
                 "drift_rate_multiplier": 50, "polities": [pol]}, fx)
    founded = [e for e in r["events"] if e["type"] == "POLITY_FOUNDED"]
    assert founded, "confederal parent produced no POLITY_FOUNDED"
    y = founded[0]["at"]
    r2 = compute({"end_year": y + 0.01, "polity_mode": "on",
                  "drift_rate_multiplier": 50, "polities": [pol]}, fx)
    pair = next(p for p in r2["polity_relations"]
                if {p["a"], p["b"]} == {founded[0]["polity"], "pol-s"})
    assert pair["r"] >= -0.001, pair


def _fixture_polity_list():
    p = HERE.parent / "r27" / "polities.json"
    return json.loads(p.read_text())["founding_fixture"]["polities"]


def _helios_pair_r(r):
    for x in r.get("relations", []):
        if {x["a"], x["b"]} == {"earth", "ganymede"} \
                and x["a_polity"] == "helios-directorate" \
                and x["b_polity"] == "helios-directorate":
            return x["r"]
    raise AssertionError("helios seat-ganymede relations pair missing")


def _fixture_run(econ, lam):
    import copy
    ps = copy.deepcopy(_fixture_polity_list())
    for p in ps:
        if p["id"] == "helios-directorate":
            p["traits"]["economic_posture"] = econ
    return compute({"end_year": 2200, "polity_mode": "on",
                    "polities": ps, "failure_rate_per_year": lam}, fx)


def test_economic_posture_validation_fails_closed():
    # Slice 4: economic_posture is a live parameter now; an unknown
    # value is rejected, and an absent one defaults to neutral.
    bad = _pol3("pol-x", _MERIDIAN_SET, econ="bogus")
    try:
        compute({"end_year": 2100, "polity_mode": "on",
                 "polities": [bad]}, fx)
    except ValueError:
        pass
    else:
        raise AssertionError("bad economic_posture accepted")
    absent = _pol3("pol-x", _MERIDIAN_SET)
    del absent["traits"]["economic_posture"]
    compute({"end_year": 2100, "polity_mode": "on",
             "polities": [absent]}, fx)


def test_commons_exception_zeroes_competition():
    # Slice 4 (design section 5): in the founding fixture at failure
    # rate 0.25, ship losses free callisto for a re-launch and the
    # helios seat / ganymede pair meets the section 3.2 launch
    # competition clause. With helios planned the pair's relations
    # carry the -0.3 competition step; with helios commons the
    # exception zeroes it. Events and colonies are unchanged - the
    # exception moves relations only.
    planned = _fixture_run("planned", 0.25)
    commons = _fixture_run("commons", 0.25)
    assert _helios_pair_r(commons) > _helios_pair_r(planned)
    assert commons["events"] == planned["events"]
    assert commons["colonies"] == planned["colonies"]
    # Control: no ship losses, the clause never fires, and the
    # exception is inert - the two runs are identical outright.
    assert _fixture_run("commons", 0.0) == _fixture_run("planned", 0.0)


def test_section2_postures_indistinguishable_in_sol_engine():
    # Slice 4 honesty check: market / planned / autarkic differ only
    # in parameters on R25 section 2 laws, which this engine does
    # not carry - in the Sol engine their runs are identical.
    planned = _fixture_run("planned", 0.25)
    assert _fixture_run("market", 0.25) == planned
    assert _fixture_run("autarkic", 0.25) == planned


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for f in fns:
        f()
        print("PASS", f.__name__)
    print(f"{len(fns)} tests passed")
