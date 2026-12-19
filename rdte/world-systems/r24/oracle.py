#!/usr/bin/env python3
"""Independent R24 oracle: Sol-fixture in-system expansion engine.

Implements the R24 design (README sections 2-5) with the R23 section 10
tech-tree machinery and the R23 section 6.3 deterministic failure draw.
Fixture data comes from sol.json (the file validate_sol.py checks);
implementation-pinned ASSUMED constants come from model.json.
Mirrors cmd/sol (Go). Public-original; measured fixture, synthetic runs.
"""
import json, math, sys

MASK = (1 << 64) - 1

def rnd(t):
    return math.floor(t * 1000000 + 0.5) / 1000000

def fnv1a64(data):
    h = 14695981039346656037
    for c in data:
        h ^= c
        h = (h * 1099511628211) & MASK
    return h

def splitmix64(z):
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & MASK
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & MASK
    return (z ^ (z >> 31)) & MASK

def draw_u(seed, key):
    z = splitmix64((seed & MASK) ^ fnv1a64(key.encode("utf-8")))
    return (z >> 11) * (2.0 ** -53)

def failure_u(seed, frm, to, depart):
    return draw_u(seed, frm + "|" + to + "|" + format(depart, ".6f"))

# R27 slice 1 (polities in the Sol engine): the export-control threshold of
# polities.json political_traits[diffusion_policy].guarded
# (export_control_relations_threshold), pinned here as R24 pinned its
# ASSUMED constants in model.json.
EXPORT_CONTROL_THRESHOLD = -0.25

# R27 slice 2 (memberships, drift, relations in the Sol engine): constants
# from r25/civ.json (drift_model, relations_model) and r27/polities.json
# (constants, overlap_model.membership_dynamics), pinned the same way.
DRIFT_RATE = 0.002            # civ.json drift_rate_per_year
ISO_REF_YEARS = 10.0          # civ.json isolation_reference_years
CONTACT_PULL = 0.01           # civ.json contact_pull_value
RELATIONS_RATE = 0.05         # civ.json relations_rate_per_year
TURNOVER_RATE = 0.01          # polities.json turnover_rate_per_year
MEMBERSHIP_FLOOR = 0.05       # polities.json membership_floor
KINSHIP_OVERLAP = 0.5         # polities.json shared_membership_kinship_overlap
AFFINITY_COEF = 0.3           # polities.json polity_affinity_coefficient
MEMBERSHIP_CAPS = {"exclusive": 1, "dual": 2, "open": None}

# R27 slice 3 (emergent polities): constants from r25/civ.json
# (thresholds) and r27/polities.json
# (political_traits[secession_posture].values: threshold modifiers
# and the post-secession R_pol(parent, new) floor).
SCHISM_BASE = 0.6             # civ.json thresholds.schism
SECEDE_BASE = 0.75            # civ.json thresholds.secede
SECEDE_RELATIONS = -0.25      # civ.json thresholds.secede_relations
POSTURE_MODS = {              # (schism_mod, secede_mod, floor)
    "tolerant": (-0.05, -0.1, -0.25),
    "neutral": (0.0, 0.0, -0.25),
    "suppressive": (0.05, 0.1, -0.25),
    "confederal": (-0.1, -0.2, 0.0),
}
STOCK_CAP_YEARS = 5.0         # civ.json resources.stock_cap_years
DECLINE_DELTA = 0.2           # civ.json decline_model.delta_per_year
P_MIN = 0.2                   # civ.json population_model.p_min
ECON_POSTURES = {
    "neutral":  {"ls_prod": 1.0, "prop_prod": 1.0, "ind_prod": 1.0, "cap_mult": 1.0,
                 "export_margin": 0.2, "ls_bonus": 0.0, "dep_sel": "nearest", "commons_comp_zero": False},
    "market":   {"ls_prod": 1.0, "prop_prod": 1.1, "ind_prod": 1.25, "cap_mult": 0.6,
                 "export_margin": 0.2, "ls_bonus": 0.0, "dep_sel": "nearest", "commons_comp_zero": False},
    "planned":  {"ls_prod": 1.15, "prop_prod": 1.0, "ind_prod": 1.0, "cap_mult": 1.5,
                 "export_margin": 0.2, "ls_bonus": 0.05, "dep_sel": "same-first", "commons_comp_zero": False},
    "autarkic": {"ls_prod": 1.0, "prop_prod": 0.9, "ind_prod": 0.9, "cap_mult": 1.25,
                 "export_margin": 0.2, "ls_bonus": 0.0, "dep_sel": "same-only", "commons_comp_zero": False},
    "commons":  {"ls_prod": 1.1, "prop_prod": 1.0, "ind_prod": 0.9, "cap_mult": 1.0,
                 "export_margin": 0.3, "ls_bonus": 0.0, "dep_sel": "nearest", "commons_comp_zero": True},
}


def _clamp_thresh(x):
    """Design section 4: posture-modified thresholds clamp to (0, 1].
    The design values never reach the clamp."""
    return max(1e-6, min(1.0, x))


def _finalise_weights(raw):
    """Renormalise a weight vector to sum 1 on the 6dp grid (R25 section
    1 rounding): round each weight, then give the residual to the
    maximum-weight entry (ties by polity id). Deterministic; mirrored
    exactly by cmd/sol."""
    if not raw:
        return {}
    ssum = 0.0
    for p in sorted(raw):
        ssum += raw[p]
    out = {}
    for p in sorted(raw):
        out[p] = rnd(raw[p] / ssum)
    residual = rnd(1.0 - sum(out[p] for p in sorted(out)))
    if residual != 0.0:
        top = sorted(out, key=lambda p: (-out[p], p))[0]
        out[top] = rnd(out[top] + residual)
    return out


def turnover_weights(own, neighbour_vectors, dt):
    """R27 section 3.4 turnover law, pure form (unit-tested directly in
    both engines). own: {polity: weight}; neighbour_vectors: the contact
    records' weight vectors (the colony itself is added here with
    weight 1, as is each neighbour). Returns (new_weights, gained,
    lost), gained/lost sorted. An empty neighbour list - or a zero dt -
    returns (own, [], []) untouched: isolation preserves the founding
    mix exactly, by construction."""
    if not neighbour_vectors or dt <= 0:
        return dict(own), [], []
    tot = {}
    for vec in [own] + list(neighbour_vectors):
        for p in sorted(vec):
            tot[p] = tot.get(p, 0.0) + vec[p]
    count = 1 + len(neighbour_vectors)
    step = TURNOVER_RATE * dt
    moved = {}
    for p in sorted(set(own) | set(tot)):
        w0 = own.get(p, 0.0)
        d = tot.get(p, 0.0) / count - w0
        if d > step:
            d = step
        elif d < -step:
            d = -step
        moved[p] = w0 + d
    kept = {p: w for p, w in moved.items() if w >= MEMBERSHIP_FLOOR}
    if moved:
        # The maximum-weight entry is never dropped by the floor.
        top = sorted(moved, key=lambda p: (-moved[p], p))[0]
        if top not in kept:
            kept[top] = moved[top]
    lost = sorted(set(own) - set(kept))
    gained = sorted(set(kept) - set(own))
    return _finalise_weights(kept), gained, lost

class Fixture:
    """sol.json + model.json, resolved into leg/tech tables."""
    def __init__(self, sol, model):
        self.sol = sol
        self.model = model
        self.bodies = {b["id"]: b for b in sol["bodies"]}
        self.origin = "earth"
        win_pair = {  # destination body -> windows pair id (model-pinned mapping)
            "moon": "earth-moon", "venus-cloud": "earth-venus",
            "mercury": "earth-mercury", "mars": "earth-mars",
            "ceres": "earth-ceres", "belt-general": "earth-ceres",
            "europa": "earth-jupiter", "ganymede": "earth-jupiter",
            "callisto": "earth-jupiter", "enceladus": "earth-saturn",
            "titan": "earth-saturn", "triton": "earth-neptune",
            "free-space": "earth-moon",
        }
        windows = {w["pair"]: w for w in sol["windows"]}
        self.leg = {}  # dest -> dict(dv, transfer_days, synodic_days, aerocapture)
        ee = {}
        for d in sol["dv_budgets_km_s_from_leo"]:
            leg = d["leg"]
            if "LEO to surface" in leg or "LEO to orbit" in leg or "LEO to low" in leg \
               or "with aerocapture" in leg:
                ee.setdefault(d["to"], []).append(d)
        overrides = model["leg_overrides"]
        aero_dests = set()
        for dest, body in self.bodies.items():
            if dest == self.origin:
                continue
            w = windows[win_pair[dest]]
            entry = {"synodic_days": w["synodic_days"],
                     "transfer_days": w["hohmann_days"], "aerocapture": False}
            if dest in overrides:
                ov = overrides[dest]
                entry["dv"] = ov["dv_km_s"]
                if "transfer_days" in ov:
                    entry["transfer_days"] = ov["transfer_days"]
                entry["aerocapture"] = bool(ov.get("aerocapture_dependent"))
            else:
                cands = ee.get(dest)
                if not cands:
                    raise ValueError("no dv budget for " + dest)
                # end-to-end budget: prefer surface, then orbit, then aerocapture entry
                pick = cands[0]
                for c in cands:
                    if "with aerocapture" in c["leg"]:
                        pick = c
                        entry["aerocapture"] = True
                entry["dv"] = pick["dv"]
            self.leg[dest] = entry
        self.nodes = {n["id"]: n for n in sol["tech_tree"]["nodes"]}
        self.costs = model["tech_costs_research_points"]
        self.props = model["propulsion"]
        self.excluded = set(model["excluded_targets"])
        self.admission = model["admission_gates"]
        self.mat_gates_default = model["maturation_gates"]["default_beyond_moon"]
        self.mat_gates = {k: v for k, v in model["maturation_gates"].items()
                          if k in self.bodies}
        self.breakaway_sets = model["breakaway_sets"]
        self.candidates = set(sol["origins"]["breakaway_candidates"])
        self.pre_unlocked = model["pre_unlocked_at_origin"]
        self.dpy = model["time"]["days_per_year"]

    def lag_min(self, body):
        ll = self.bodies[body].get("light_lag_one_way_min")
        if not ll:
            return 0.0
        return (ll["min"] + ll["max"]) / 2.0

    def transfer_years(self, dest, prof, window_mode):
        e = self.leg[dest]
        base = e["transfer_days"] / self.dpy
        p = self.props[prof]
        if window_mode == "relaxed" and "relaxed_transfer_multiplier" in p:
            return base * p["relaxed_transfer_multiplier"]
        return base * p["transfer_multiplier"]

    def leg_dv(self, dest, origin_tech):
        e = self.leg[dest]
        dv = e["dv"]
        if e["aerocapture"] and "aerocapture-routine" not in origin_tech:
            dv += self.model["aerocapture_absent_penalty_km_s"]
        return dv

    def capability(self, prof, origin_tech):
        p = self.props[prof]
        if prof == "chem" and "orbital-refuelling" in origin_tech:
            return p["dv_capability_with_orbital_refuelling_km_s"]
        return p["dv_capability_km_s"]

    def profile_usable(self, prof, origin_tech, tiers, payload):
        p = self.props[prof]
        if p["tier"] not in tiers:
            return False
        if p["gating_node"] and p["gating_node"] not in origin_tech:
            return False
        return payload in p["payloads"]

    def choose_profile(self, mode, dest, origin_tech, tiers, payload):
        """Returns (profile_id, transfer_years, dv) or None if leg infeasible."""
        dv = self.leg_dv(dest, origin_tech)
        order = [mode] if mode != "best" else \
            ["fusion-in-system", "ntp", "nep", "chem", "sep-ion"]
        for prof in order:
            if not self.profile_usable(prof, origin_tech, tiers, payload):
                continue
            if self.capability(prof, origin_tech) + 1e-9 < dv:
                continue
            return prof
        return None

    def window_align(self, ready, dest, prof, window_mode, start):
        p = self.props[prof]
        if window_mode == "relaxed" or p["window_behaviour"] != "strict":
            return ready
        syn = self.leg[dest]["synodic_days"]
        if syn is None:
            return ready
        syn_y = syn / self.dpy
        k = math.ceil((ready - start) / syn_y - 1e-9)
        if k < 0:
            k = 0
        return start + k * syn_y

    def mat_gate(self, body):
        if body in (self.origin, "moon"):
            return []
        return self.mat_gates.get(body, self.mat_gates_default)


def payload_lag(rule, base):
    if rule == "identity":
        return base
    if rule == "10 + 0.5*lag":
        return 10 + 0.5 * base
    if rule == "lag + 20":
        return base + 20
    if rule == "0.5*lag, floor 2":
        return max(0.5 * base, 2.0)
    if rule == "0.75*lag":
        return 0.75 * base
    raise ValueError("unknown lag rule " + rule)


def compute(inp, fx, polities_data=None):
    inp = dict(inp)
    tm = fx.model["time"]
    start = float(inp.get("start_year", tm["start_year"]))
    end = float(inp["end_year"])
    payload = inp.get("payload_profile", "generation")
    if payload not in fx.model["payloads"]:
        raise ValueError("unknown payload_profile: " + payload)
    pay = fx.model["payloads"][payload]
    lag = payload_lag(pay["lag_rule"], float(inp.get("maturation_years", tm["maturation_years"])))
    lam = float(inp.get("failure_rate_per_year", pay["failure_rate_per_year"]))
    Ts = inp.get("settlement_lifetime_years")
    seed = int(inp.get("scenario_seed", tm["scenario_seed"]))
    interval = float(inp.get("launch_interval_years", tm["launch_interval_years"]))
    prop_mode = inp.get("propulsion", "best")
    if prop_mode != "best" and prop_mode not in fx.props:
        raise ValueError("unknown propulsion: " + prop_mode)
    window_mode = inp.get("window_mode", "strict")
    if window_mode not in ("strict", "relaxed"):
        raise ValueError("unknown window_mode: " + window_mode)
    tech_mode = inp.get("tech_mode", "emergent")
    if tech_mode not in ("off", "emergent", "scheduled", "both"):
        raise ValueError("unknown tech_mode: " + tech_mode)
    tiers = inp.get("tech_tiers_enabled", ["T1", "T2", "T3"])
    for t in tiers:
        if t not in ("T1", "T2", "T3"):
            raise ValueError("unknown tier: " + t)
    research_rate = float(inp.get("research_rate", fx.model["accrual"]["base_rate_points_per_year"]))
    diffusion = bool(inp.get("diffusion", True))
    breakaway = bool(inp.get("breakaway", True))
    jitter = bool(inp.get("discovery_jitter", False))
    scheduled = inp.get("scheduled_unlocks", [])
    for s in scheduled:
        if s["node"] not in fx.nodes:
            raise ValueError("unknown scheduled node: " + s["node"])
        if fx.nodes[s["node"]]["tier"] not in tiers:
            raise ValueError("scheduled node in disabled tier: " + s["node"])
        scope = s["scope"]
        if scope not in ("origin", "all-mature") and not scope.startswith("colony:"):
            raise ValueError("unknown scheduled scope: " + scope)
        if scope.startswith("colony:") and scope[7:] not in fx.bodies:
            raise ValueError("scheduled scope names nonexistent colony: " + scope)
    if not (math.isfinite(end) and end >= start):
        raise ValueError("invalid horizon")
    # R27 slice 3: scenario drift-rate multiplier (the R25 Arm B /
    # R27 Arm D cell parameter); default 1.0 (x1.0 is exact).
    drift_rate_eff = DRIFT_RATE
    if inp.get("drift_rate_multiplier") is not None:
        _dm = float(inp["drift_rate_multiplier"])
        if not _dm > 0:
            raise ValueError("drift_rate_multiplier must be > 0")
        drift_rate_eff = DRIFT_RATE * _dm
    economic_mode = inp.get("economic_mode", "") or "off"
    if economic_mode not in ("off", "on"):
        raise ValueError("unknown economic_mode: " + str(economic_mode))
    if economic_mode == "on" and inp.get("polity_mode", "off") != "on":
        raise ValueError("economic_mode on requires polity_mode on")
    economic_on = (economic_mode == "on")
    local_fractions = inp.get("body_local_fractions") or {}
    for _b, _lf in local_fractions.items():
        if not (0.0 <= float(_lf) <= 1.0):
            raise ValueError(f"body_local_fractions[{_b}] out of [0,1]: {_lf}")

    # --- R27 slices 1-2: founding polities (design: r27 README sections 2,
    # 3, 6; polities.json). Polity layer is OFF unless polity_mode == "on".
    # Slice 1 scope: founding polities seated on the fixture origin, per-
    # polity tech state (asymmetric unlocked set, accrual multiplier, tier
    # access, research priority, seat launch interval), carriage inheritance
    # at founding, inter-polity diffusion gate (diffusion_policy: closed
    # suppresses sends; guarded refuses at receipt under REFUSE case 5).
    # Slice 2 scope: weighted multi-polity memberships (section 3.1) via
    # foundings[] declarations, union-by-carriage composition (3.2),
    # membership-weighted accrual and drift blends (3.2), colony relations
    # with the shared-membership kinship / polity-affinity terms (3.3),
    # R_pol relaxation (3.3), and contact-neighbourhood turnover (3.4).
    # Slice 3 scope: threshold evaluation (SCHISM / SECEDE, R25
    # section 3.3 with the section 4 posture modifiers) and emergent
    # polities (section 7). Resources and belief remain NOT_RUN in
    # this engine (see r27 RESULTS.md).
    polity_mode = inp.get("polity_mode", "off")
    if polity_mode not in ("off", "on"):
        raise ValueError("unknown polity_mode: " + str(polity_mode))
    if polity_mode != "on" and inp.get("foundings"):
        raise ValueError("foundings requires polity_mode on")
    poldefs = []          # validated polity dicts, declaration order
    pol_by_id = {}
    rpol = {}             # (polity_a, polity_b) sorted tuple -> R_pol
    decls = {}            # dest -> {"shares": [(polity, weight)], "weights": {}}
    decl_used = set()     # destinations whose declaration has founded
    if polity_mode == "on":
        if "founded_by" in inp:
            raise ValueError("founded_by has no founding-declaration surface "
                             "in the Sol engine; use foundings[] declarations "
                             "(R27 slice 2)")
        raw = inp.get("polities")
        if raw is None:
            raise ValueError("polity_mode on requires polities")
        rel_pairs = list(inp.get("polity_relations", []))
        if isinstance(raw, str):
            if polities_data is None:
                raise ValueError("polities fixture reference requires the "
                                 "polities file: " + raw)
            ff = polities_data["founding_fixture"]
            if ff["id"] != raw:
                raise ValueError("unknown polities fixture: " + raw)
            raw = ff["polities"]
            rel_pairs = list(ff.get("initial_polity_relations", {})
                             .get("pairs", [])) + rel_pairs
        for p in raw:
            pid = p["id"]
            if pid in pol_by_id:
                raise ValueError("duplicate polity id: " + pid)
            if p.get("seat", fx.origin) != fx.origin:
                raise ValueError("polity seat must be the fixture origin in "
                                 "R27 slice 1: " + pid)
            tech = p["tech"]
            for n in tech["unlocked"]:
                if n not in fx.nodes:
                    raise ValueError("polity " + pid +
                                     " unlocks unknown node: " + n)
            for t in tech["tier_access"]:
                if t not in ("T1", "T2", "T3"):
                    raise ValueError("polity " + pid + " bad tier_access: " + t)
            mult = float(tech["accrual_rate_multiplier"])
            if not mult > 0:
                raise ValueError("polity " + pid +
                                 " accrual_rate_multiplier must be > 0")
            for n in tech.get("research_priority", []):
                if n not in fx.nodes:
                    raise ValueError("polity " + pid +
                                     " priority names unknown node: " + n)
            policy = (p.get("traits") or {}).get("diffusion_policy", "open")
            if policy not in ("open", "guarded", "closed"):
                raise ValueError("polity " + pid +
                                 " bad diffusion_policy: " + str(policy))
            regime = (p.get("traits") or {}).get("membership_regime", "open")
            if regime not in MEMBERSHIP_CAPS:
                raise ValueError("polity " + pid +
                                 " bad membership_regime: " + str(regime))
            # R27 slice 3: the section 4 / section 8 trait values.
            traits = p.get("traits") or {}
            posture = traits.get("secession_posture", "neutral")
            if posture not in POSTURE_MODS:
                raise ValueError("polity " + pid +
                                 " bad secession_posture: " + str(posture))
            _smod, _xmod, _pfloor = POSTURE_MODS[posture]
            establishment = traits.get("establishment", "none")
            if establishment not in ("established", "plural", "secular",
                                     "none"):
                raise ValueError("polity " + pid +
                                 " bad establishment: " + str(establishment))
            _belief = p.get("belief") or {}
            official_package = _belief.get("official_package") or ""
            lp = p.get("launch_policy") or {}
            li = lp.get("launch_interval_years")
            if li is not None and not float(li) > 0:
                raise ValueError("polity " + pid +
                                 " launch_interval_years must be > 0")
            pol = {"id": pid, "unlocked": list(tech["unlocked"]),
                   "tier_access": set(tech["tier_access"]), "acc_mult": mult,
                   "priority": list(tech.get("research_priority", [])),
                   "diffusion_policy": policy,
                   "member_cap": MEMBERSHIP_CAPS[regime],
                   "member_regime": regime,
                   "launch_interval": (float(li) if li is not None else None),
                   "drift_offset": float(p.get("drift_offset", 0.0)),
                   "launch_authority": traits.get("launch_authority", ""),
                   "secession_posture": posture,
                   "schism_mod": _smod, "secede_mod": _xmod,
                   "post_floor": _pfloor,
                   "establishment": establishment,
                   "official_package": official_package,
                   "economic_posture": (traits.get("economic_posture") or "neutral")}
            if pol["economic_posture"] not in ECON_POSTURES:
                raise ValueError("polity " + pid + " bad economic_posture: " + str(pol["economic_posture"]))
            poldefs.append(pol)
            pol_by_id[pid] = pol
        if not poldefs:
            raise ValueError("polity_mode on requires at least one polity")
        for pr in rel_pairs:
            a, b, r = pr["a"], pr["b"], float(pr["r"])
            if a == b or a not in pol_by_id or b not in pol_by_id:
                raise ValueError("polity_relations pair names undeclared "
                                 "polity: " + a + "/" + b)
            if not -1.0 <= r <= 1.0:
                raise ValueError("polity relation out of range: " + str(r))
            rpol[tuple(sorted((a, b)))] = r
        # R_pol is state over every distinct declared pair (section 3.3):
        # unlisted pairs initialise at 0.0 and can still relax.
        _ids = sorted(pol_by_id)
        for _i, _p in enumerate(_ids):
            for _q in _ids[_i + 1:]:
                rpol.setdefault((_p, _q), 0.0)
        # --- R27 slice 2: founding declarations (section 3.1). A
        # declaration binds at the destination's first successful settle;
        # its carried set is the union over contributor seats at departure
        # (section 3.2). The binding membership cap is the minimum over
        # the founders' membership_regime caps (section 4); exceeding it
        # fails validation, closed.
        for fd in inp.get("foundings", []):
            to = fd["to"]
            if to not in fx.bodies or to == fx.origin:
                raise ValueError("founding declaration names unknown or "
                                 "origin body: " + str(to))
            if to in decls:
                raise ValueError("duplicate founding declaration: " + to)
            shares_in = fd["founded_by"]
            if not shares_in:
                raise ValueError("founding declaration with no founders: "
                                 + to)
            caps = []
            total = 0.0
            seen = set()
            for sh in shares_in:
                pid = sh["polity"]
                if pid not in pol_by_id:
                    raise ValueError("founding declaration names undeclared "
                                     "polity: " + str(pid))
                if pid in seen:
                    raise ValueError("founding declaration lists a polity "
                                     "twice: " + pid)
                seen.add(pid)
                w = float(sh["weight"])
                if not w > 0:
                    raise ValueError("founding share must be > 0: " + pid)
                cap = pol_by_id[pid]["member_cap"]
                if cap is not None:
                    caps.append(cap)
                total += w
            if caps and len(shares_in) > min(caps):
                raise ValueError("joint founding exceeds the binding "
                                 "membership cap: " + to)
            raw = {}
            for sh in shares_in:
                raw[sh["polity"]] = float(sh["weight"]) / total
            weights = {p: w for p, w in _finalise_weights(raw).items()
                       if w > 0}
            if not weights:
                raise ValueError("founding shares normalise to nothing: "
                                 + to)
            decls[to] = {"weights": weights,
                         "shares": [(sh["polity"], weights[sh["polity"]])
                                    for sh in shares_in
                                    if sh["polity"] in weights]}
    multi = len(poldefs) >= 2

    warnings = []
    events = []
    colonies = {}   # body -> colony record (current)
    colony_list = []
    ships = []      # pending: dict(arrive, frm, to, origin, tech frozenset, depart)
    transfers = []  # pending: dict(arrive, frm, to, node)
    reserved = set()
    ever_settled = set()
    routes = set()  # frozenset({a,b}) flown settled routes

    def new_colony(body, parent, origin_id, arrived, tech, polity="",
                   is_seat=False, tier_access=None, acc_mult=1.0,
                   priority=None, launch_interval=None):
        c = {"body": body, "parent": parent, "origin_id": origin_id,
             "arrived": arrived, "mature": None, "mature_emitted": False,
             "tech": set(tech),
             "latent": set(), "accrued": 0.0, "t_last": arrived,
             "target": None, "expired": False, "is_origin": False,
             "origin_since": None, "next": arrived,
             "polity": polity, "is_seat": is_seat,
             "tier_access": tier_access, "acc_mult": acc_mult,
             "priority": (list(priority) if priority is not None
                          else list(inp.get("research_priority", []))),
             "interval": (launch_interval if launch_interval is not None
                          else interval),
             # R27 slice 2 polity state (polity mode only; defaults keep
             # legacy records inert): memberships {polity: weight}, drift
             # D on the root scale, per-record civ clock, founding-leg
             # isolation factor, last launch (relations competition),
             # latent senders (contact pull), record index (pair keys).
             "memberships": {}, "drift": 0.0, "civ_last": arrived,
             "iso": 0.0, "last_launch": None, "latent_sender": {},
             "idx": len(colony_list),
             # R27 slice 3 polity state: threshold crossings (once
             # per record), drift-reference re-basing, emergent-seat
             # attribution.
             "schismed": False, "seceded": False,
             "drift_ref_self": False, "seat_polity": "",
             "emergent_parent": "",
             # R27 slice 4 resource/dependency state
             "pop": 1.0, "ls_stock": 0.0, "ls_coverage": 0.0,
             "dep_supplier": None, "decline_cause": "",
             "supplier_loss_pending": False}
        if not is_seat:
            colonies[body] = c
        colony_list.append(c)
        return c

    seats = []            # polity seat records (polity mode only)
    seat_by_polity = {}
    if polity_mode == "on":
        # One seat per founding polity, all on the fixture origin body.
        # A seat replaces the legacy single Earth colony as launcher and
        # researcher; it is mature and an origin from the start, exactly
        # as the legacy Earth colony is. With the neutral single-polity
        # template (unlocked == pre-unlocked, multiplier 1.0, full tier
        # access, no priority, no launch-policy override) the seat is
        # mechanically identical to that colony: the section 11 reduction.
        for pol in poldefs:
            sc = new_colony(fx.origin, "",
                            pol["id"] if multi else fx.origin, start,
                            set(pol["unlocked"]), polity=pol["id"],
                            is_seat=True, tier_access=pol["tier_access"],
                            acc_mult=pol["acc_mult"],
                            priority=(pol["priority"] if pol["priority"]
                                      else None),
                            launch_interval=pol["launch_interval"])
            sc["is_origin"] = True
            sc["origin_since"] = start
            sc["mature"] = start
            sc["mature_emitted"] = True
            sc["t_last"] = start
            # Slice 2: a seat's membership is constitutive - it holds its
            # own polity at weight 1 for the whole run (turnover exempts
            # seats; see polity_step) - and its drift is the polity's
            # drift_offset on the root scale (Earth-internal isolation
            # is 0, so it does not accrue).
            sc["memberships"] = {pol["id"]: 1.0}
            sc["drift"] = pol["drift_offset"]
            sc["civ_last"] = start
            seats.append(sc)
            seat_by_polity[pol["id"]] = sc
        origin_col = seats[0]
    else:
        origin_col = new_colony(fx.origin, "", fx.origin, start,
                                set(fx.pre_unlocked))
        origin_col["is_origin"] = True
        origin_col["origin_since"] = start
        origin_col["mature"] = start
        origin_col["mature_emitted"] = True
        origin_col["t_last"] = start

    def holder_records():
        """Colonies (body map) plus seats, in (body, polity) order. In
        legacy mode this is exactly sorted(colonies) order; a seat sits
        at its body's position, polity-id order among seats."""
        recs = list(colonies.values()) + seats
        recs.sort(key=lambda c: (c["body"], c["polity"]))
        return recs

    # --- R27 slice 2: relations state and membership composition ---
    relations = {}  # (idx_a, idx_b) -> {"a", "b", "value", "last"}
    # --- R27 slice 3: emergent-polity state ---
    emergent_seats = []   # seat records of secession-founded polities
    founded_count = {}    # body -> POLITY_FOUNDED count (id suffixes)

    def shared_parentage(a, b):
        """R25 section 3.2 kinship read, body-based as R25 keys it by
        system: one is the other's parent body, or both share a
        non-empty parent body."""
        return a["parent"] == b["body"] or b["parent"] == a["body"] or \
            (a["parent"] != "" and a["parent"] == b["parent"])

    def register_contact(a, b, t):
        """First contact initialises a relations pair (R25 section 3.2:
        +0.8 shared parentage, +0.4 otherwise). Polity mode only."""
        if a is b:
            return
        key = (a["idx"], b["idx"]) if a["idx"] < b["idx"] \
            else (b["idx"], a["idx"])
        if key in relations:
            return
        init = 0.8 if shared_parentage(a, b) else 0.4
        relations[key] = {"a": a, "b": b, "value": init, "last": t}

    def primary_of(memberships):
        """Section 1: the maximum-weight entry, ties by polity id."""
        return sorted(memberships, key=lambda p: (-memberships[p], p))[0]

    def mem_mult(col):
        """Section 3.2 accrual composition: the membership-weighted
        blend of polity multipliers over the colony's CURRENT weights.
        Outside polity mode the slice-1 stored factor stands."""
        if polity_mode != "on":
            return col["acc_mult"]
        acc = 0.0
        for p in sorted(col["memberships"]):
            acc += col["memberships"][p] * pol_by_id[p]["acc_mult"]
        return acc

    def tier_ok(col, tier):
        """Section 6 tier access: outside polity mode the slice-1 stored
        set stands; in polity mode the union over CURRENT memberships -
        an out-of-access node is held latent with cause tier, re-checked
        as memberships move."""
        if polity_mode != "on":
            return col["tier_access"] is None or tier in col["tier_access"]
        return any(tier in pol_by_id[p]["tier_access"]
                   for p in col["memberships"])

    refused_transfers = set()  # (node, from body, from polity, to body, to polity)

    def eff_cost(col, node):
        cost = float(fx.costs[node])
        if jitter:
            u = draw_u(seed, col["body"] + "|" + node)
            cost *= (0.5 + u)
        return cost

    def retarget(col):
        if tech_mode not in ("emergent", "both"):
            col["target"] = None
            return
        avail = []
        for nid, n in fx.nodes.items():
            if nid in col["tech"] or nid in col["latent"]:
                continue
            if n["tier"] not in tiers:
                continue
            # R27 section 6: the holder polity's tier_access bounds emergent
            # unlocks (and transfer activation, in the latent re-check).
            if not tier_ok(col, n["tier"]):
                continue
            if all(p in col["tech"] for p in n["prereqs"]):
                avail.append(nid)
        if not avail:
            col["target"] = None
            return
        for want in col["priority"]:
            if want in avail:
                col["target"] = want
                return
        col["target"] = min(avail, key=lambda n: (eff_cost(col, n), n))

    def accrual_rate(col):
        if col["mature"] is None or col["expired"]:
            return 0.0
        site = fx.model["accrual"]["homeworld_site_factor"] if col["body"] == fx.origin \
            else fx.model["accrual"]["other_site_factor"]
        # R27 section 3.2: accrual is membership-weighted (mem_mult);
        # slice 1 colonies are single-membership, so the blend is the
        # founding polity's accrual_rate_multiplier (1.0 outside polity
        # mode, and for the neutral template - the reduction stays exact).
        return research_rate * pay["accrual_multiplier"] * site \
            * mem_mult(col)

    def send_diffusion(col, node, t):
        if not diffusion or tech_mode == "off":
            return
        sp = col["polity"]

        def emit_send(tgt, to_seat):
            lag_y = abs(fx.lag_min(col["body"]) - fx.lag_min(tgt["body"])) \
                / (60 * 24 * fx.dpy)
            transfers.append({"arrive": t + lag_y, "frm": col["body"],
                              "to": tgt["body"], "node": node,
                              "from_polity": sp, "to_polity": tgt["polity"],
                              "to_seat": to_seat, "sender_rec": col})
            if polity_mode == "on":
                # Transmission counterparts are in contact (R25 3.2).
                register_contact(col, tgt, t)
            ev = {"type": "TECH_SEND", "from": col["body"], "to": tgt["body"],
                  "node": node, "at": rnd(t), "arrive": rnd(t + lag_y)}
            if multi:
                ev["from_polity"] = sp
                ev["to_polity"] = tgt["polity"]
            events.append(ev)

        # Seat-to-seat diffusion on the shared origin body (R27 section 6:
        # Earth-internal lag is minutes - effectively the same step;
        # policy, not distance, is the friction). Polity-id order.
        if col["is_seat"]:
            for s2 in sorted(seats, key=lambda s: s["polity"]):
                if s2 is col or s2["expired"] or node in s2["tech"]:
                    continue
                if pol_by_id[sp]["diffusion_policy"] == "closed":
                    continue  # closed: the send is never emitted (section 4)
                emit_send(s2, s2["polity"])
        for edge in sorted(routes, key=lambda e: sorted(e)):
            a, b = sorted(edge)
            other = b if a == col["body"] else (a if b == col["body"] else None)
            if other is None:
                continue
            if other == fx.origin and polity_mode == "on":
                # Home-flow (R27 section 6): a colony's gain reaches its
                # own polity's seat over the route graph. Intra-polity by
                # construction in slice 1, so the inter-polity gate cannot
                # apply; reverse export control would need a colony whose
                # polity differs from its seat's (post-secession state) -
                # NOT_RUN in this slice.
                tgt = seat_by_polity.get(sp)
                if tgt is None or tgt["expired"] or node in tgt["tech"]:
                    continue
                emit_send(tgt, sp)
                continue
            oc = colonies.get(other)
            if oc is None or oc["expired"] or node in oc["tech"]:
                continue
            if sp and oc["polity"] and sp != oc["polity"] \
                    and pol_by_id[sp]["diffusion_policy"] == "closed":
                continue  # closed: inter-polity sends never occur (section 4)
            emit_send(oc, None)

    def gain(col, node, cause, t, sender=None):
        """Colony gains a node: ledger, diffusion, gate/breakaway re-checks."""
        if polity_mode == "on" and cause == "transfer" and sender is not None:
            # R25 section 3.1 contact pull: an activating transmission
            # from a lower-drift colony pulls the receiver toward home.
            if sender["drift"] < col["drift"]:
                col["drift"] = rnd(max(0.0, col["drift"] - CONTACT_PULL))
        col["tech"].add(node)
        col["latent"].discard(node)
        ev = {"type": "TECH_UNLOCK", "colony": col["body"], "node": node,
              "cause": cause, "at": rnd(t)}
        if multi:
            ev["polity"] = col["polity"]
        events.append(ev)
        send_diffusion(col, node, t)
        retarget(col)
        check_maturation(col, t)
        check_breakaway(col, t)

    def check_maturation(col, t):
        if col["mature"] is not None or col["expired"]:
            return
        gate = fx.mat_gate(col["body"])
        if all(g in col["tech"] for g in gate):
            m = max(col["arrived"] + lag, t)
            col["mature"] = m
            if m <= t:
                events.append({"type": "MATURE", "colony": col["body"], "at": rnd(m)})
                col["mature_emitted"] = True
                col["t_last"] = m
                retarget(col)

    def check_breakaway(col, t):
        if not breakaway or col["is_origin"] or col["mature"] is None or col["expired"]:
            return
        if col["body"] not in fx.candidates:
            return
        need = fx.breakaway_sets.get(col["body"])
        if need and all(n in col["tech"] for n in need):
            col["is_origin"] = True
            col["origin_since"] = t
            col["next"] = max(col["next"], t)
            events.append({"type": "ORIGIN", "colony": col["body"], "at": rnd(t)})

    # --- R27 slice 2: the polity sub-step (design section 10: inside
    # R25 section 6's step 3, in the order drift accrual, colony
    # relations relaxation, polity-relations relaxation, membership
    # turnover; the Sol engine evaluates it at each scheduler step,
    # after expiries and before accrual, with per-entity clocks) ---
    last_polity_t = [start]

    def relations_target(a, b):
        """R25 section 3.2 target with R27 section 3.3's two changes:
        kinship is the MAX of the shared-parentage value and the
        shared-membership value (+0.2 each, same drift-difference
        decay), and the target gains the polity-affinity term
        +0.3 * Rbar_pol(a,b) over the previous step's R_pol. The
        belief term is 0 here (belief is NOT_RUN in this engine);
        competition is the launch clause only (no dependency edges
        exist in this engine)."""
        comp = 0.0
        la, lb = a["last_launch"], b["last_launch"]
        if la is not None and lb is not None and la["to"] == lb["to"] \
                and abs(la["depart"] - lb["depart"]) <= interval:
            comp = 0.3
        if economic_on:
            if a["dep_supplier"] is not None and a["dep_supplier"] is b["dep_supplier"]:
                comp = 0.3
            pa, pb = pol_by_id.get(a["polity"]), pol_by_id.get(b["polity"])
            if pa is not None and pb is not None and \
                    ECON_POSTURES[pa["economic_posture"]]["commons_comp_zero"] and \
                    ECON_POSTURES[pb["economic_posture"]]["commons_comp_zero"]:
                comp = 0.0
        dd = abs(a["drift"] - b["drift"])
        kin = 0.0
        if dd <= 0.5 and shared_parentage(a, b):
            kin = 0.2
        if dd <= 0.5 and (len(a["memberships"]) >= 2
                          or len(b["memberships"]) >= 2):
            om = 0.0
            for p in sorted(set(a["memberships"]) | set(b["memberships"])):
                om += min(a["memberships"].get(p, 0.0),
                          b["memberships"].get(p, 0.0))
            if om >= KINSHIP_OVERLAP:
                kin = max(kin, 0.2)
        aff = 0.0
        for p in sorted(a["memberships"]):
            for q in sorted(b["memberships"]):
                if p == q:
                    continue
                aff += a["memberships"][p] * b["memberships"][q] \
                    * rpol[tuple(sorted((p, q)))]
        return max(-1.0, min(1.0, 0.8 - 1.6 * dd - comp + kin
                             + AFFINITY_COEF * aff))

    def ls_rates(c):
        pol = pol_by_id.get(c["polity"])
        posture = ECON_POSTURES[pol["economic_posture"]] if pol else ECON_POSTURES["neutral"]
        cons = c["pop"]
        base_lf = 0.5
        if c["is_seat"] or c["body"] == fx.origin or "closed-loop-eclss" in c["tech"]:
            base_lf = 1.0
        if c["body"] in local_fractions:
            base_lf = float(local_fractions[c["body"]])
        lf = max(0.0, min(1.0, base_lf + posture["ls_bonus"]))
        if lf >= 1.0 - 1e-9:
            prod = cons * (1.0 + posture["export_margin"]) * posture["ls_prod"]
        else:
            prod = cons * lf * posture["ls_prod"]
        cap = STOCK_CAP_YEARS * posture["cap_mult"] * cons
        return prod, cons, cap

    def best_supplier(c, recs):
        pol = pol_by_id.get(c["polity"])
        dep_sel = ECON_POSTURES[pol["economic_posture"]]["dep_sel"] if pol else "nearest"
        best = None
        best_key = None
        for r in recs:
            if r is c or r["expired"]:
                continue
            rp, rc, _ = ls_rates(r)
            if not (rp > rc + 1e-9):
                continue
            same = (r["polity"] == c["polity"])
            if dep_sel == "same-only" and not same:
                continue
            dist = abs(fx.lag_min(c["body"]) - fx.lag_min(r["body"]))
            if dep_sel == "same-first":
                k = (0 if same else 1, dist, r["body"], r["polity"])
            else:
                k = (dist, r["body"], r["polity"])
            if best is None or k < best_key:
                best = r
                best_key = k
        return best

    def economic_step(t, recs, dts):
        for c in recs:
            if c["expired"]:
                continue
            dt = dts.get(c["idx"], 0.0)
            c["ls_coverage"] = 0.0
            if dt > 0:
                if c["decline_cause"] != "":
                    c["pop"] = rnd(c["pop"] * math.exp(-DECLINE_DELTA * dt))
                prod, cons, cap = ls_rates(c)
                c["ls_stock"] = max(0.0, min(cap, rnd(c["ls_stock"] + (prod - cons) * dt)))
        budgets = {}
        for d in recs:
            sup = d["dep_supplier"]
            if d["expired"] or sup is None or sup["expired"]:
                continue
            dt = dts.get(d["idx"], 0.0)
            if dt <= 0:
                continue
            dp, dc, dcap = ls_rates(d)
            deficit = dc - dp
            if deficit <= 1e-9:
                continue
            sp, sc, scap = ls_rates(sup)
            if sup["idx"] not in budgets:
                budgets[sup["idx"]] = max(0.0, sp - sc) * dt + sup["ls_stock"]
            b = budgets[sup["idx"]]
            cov = min(deficit, b / dt)
            if cov <= 1e-9:
                continue
            amt = cov * dt
            d["ls_stock"] = max(0.0, min(dcap, rnd(d["ls_stock"] + amt)))
            sup["ls_stock"] = max(0.0, min(scap, rnd(sup["ls_stock"] - amt)))
            budgets[sup["idx"]] = b - amt
            d["ls_coverage"] = cov
        for c in recs:
            if c["expired"]:
                continue
            cp, cc, _ = ls_rates(c)
            deficit = cp < cc - 1e-9
            if c["dep_supplier"] is not None and c["dep_supplier"]["expired"]:
                events.append({"type": "DEPEND_LOST", "colony": c["body"],
                               "supplier": c["dep_supplier"]["body"],
                               "resource": "life-support", "at": rnd(t),
                               "cause": "supplier-expired"})
                c["dep_supplier"] = None
                c["supplier_loss_pending"] = True
            if c["dep_supplier"] is not None and not deficit:
                c["dep_supplier"] = None
            elif c["dep_supplier"] is not None and deficit:
                b = best_supplier(c, recs)
                if b is None:
                    events.append({"type": "DEPEND_LOST", "colony": c["body"],
                                   "supplier": c["dep_supplier"]["body"],
                                   "resource": "life-support", "at": rnd(t),
                                   "cause": "no-source"})
                    c["dep_supplier"] = None
                elif b is not c["dep_supplier"]:
                    c["dep_supplier"] = b
                    events.append({"type": "DEPEND", "colony": c["body"],
                                   "supplier": b["body"], "resource": "life-support",
                                   "colony_polity": c["polity"],
                                   "supplier_polity": b["polity"], "at": rnd(t)})
            elif c["dep_supplier"] is None and deficit:
                b = best_supplier(c, recs)
                if b is not None:
                    c["dep_supplier"] = b
                    events.append({"type": "DEPEND", "colony": c["body"],
                                   "supplier": b["body"], "resource": "life-support",
                                   "colony_polity": c["polity"],
                                   "supplier_polity": b["polity"], "at": rnd(t)})
        while True:
            progress = False
            for c in recs:
                if c["expired"]:
                    continue
                cp, cc, _ = ls_rates(c)
                net_ls = cp + c["ls_coverage"] - cc
                if c["decline_cause"] == "":
                    if c["ls_stock"] == 0 and net_ls < -1e-9:
                        cause = "supplier-loss" if (c["supplier_loss_pending"] and c["dep_supplier"] is None) else "starvation"
                        c["decline_cause"] = cause
                        events.append({"type": "DECLINE", "colony": c["body"],
                                       "at": rnd(t), "cause": cause})
                        progress = True
                if c["decline_cause"] != "":
                    if c["pop"] < P_MIN:
                        recorded = c["decline_cause"]
                        c["expired"] = True
                        if colonies.get(c["body"]) is c:
                            del colonies[c["body"]]
                        events.append({"type": "EXPIRE", "colony": c["body"],
                                       "at": rnd(t), "cause": recorded})
                        for d in recs:
                            if d["expired"] or d["dep_supplier"] is not c:
                                continue
                            events.append({"type": "DEPEND_LOST", "colony": d["body"],
                                           "supplier": c["body"], "resource": "life-support",
                                           "at": rnd(t), "cause": "supplier-expired"})
                            d["dep_supplier"] = None
                            d["supplier_loss_pending"] = True
                            dp, dc, _ = ls_rates(d)
                            if dp < dc - 1e-9:
                                b = best_supplier(d, recs)
                                if b is not None:
                                    d["dep_supplier"] = b
                                    events.append({"type": "DEPEND", "colony": d["body"],
                                                   "supplier": b["body"], "resource": "life-support",
                                                   "colony_polity": d["polity"],
                                                   "supplier_polity": b["polity"], "at": rnd(t)})
                        progress = True
                    elif not (c["ls_stock"] == 0 and net_ls < -1e-9):
                        c["decline_cause"] = ""
                        c["supplier_loss_pending"] = False
                        events.append({"type": "RECOVER", "colony": c["body"], "at": rnd(t)})
                        progress = True
            if not progress:
                break

    def polity_step(t):
        dt_step = t - last_polity_t[0]
        last_polity_t[0] = t
        recs = holder_records()
        # (i) drift accrual (R25 3.1): dD/dt = drift_rate * I, per-record
        # clock; seats have I = 0 (same body as the reference seat).
        dts = {}
        for c in recs:
            if c["expired"]:
                continue
            dt = t - c["civ_last"]
            dts[c["idx"]] = dt
            if dt > 0:
                if c["iso"] > 0:
                    c["drift"] = max(0.0, min(1.0, rnd(
                        c["drift"] + drift_rate_eff * c["iso"] * dt)))
                c["civ_last"] = t
        if economic_on:
            economic_step(t, recs, dts)
        # (ii) colony relations relaxation (R25 3.2 linear approach,
        # per-pair clock), reading R_pol from the previous step.
        for key in sorted(relations):
            pair = relations[key]
            a, b = pair["a"], pair["b"]
            if a["expired"] or b["expired"]:
                continue
            dt = t - pair["last"]
            rstar = relations_target(a, b)
            r = pair["value"]
            pair["value"] = max(-1.0, min(1.0, rnd(
                r + max(-RELATIONS_RATE * dt,
                        min(RELATIONS_RATE * dt, rstar - r)))))
            pair["last"] = t
        # (iii) polity-relations relaxation (section 3.3): toward the
        # membership-weighted mean of the freshly relaxed colony-pair
        # relations of colonies holding p and q.
        if dt_step > 0:
            for (p, q) in sorted(rpol):
                num = 0.0
                den = 0.0
                for key in sorted(relations):
                    pair = relations[key]
                    a, b = pair["a"], pair["b"]
                    if a["expired"] or b["expired"]:
                        continue
                    w = a["memberships"].get(p, 0.0) \
                        * b["memberships"].get(q, 0.0) \
                        + a["memberships"].get(q, 0.0) \
                        * b["memberships"].get(p, 0.0)
                    if w > 0:
                        num += w * pair["value"]
                        den += w
                if den > 0:
                    target = num / den
                    cur = rpol[(p, q)]
                    rpol[(p, q)] = max(-1.0, min(1.0, rnd(
                        cur + max(-RELATIONS_RATE * dt_step,
                                  min(RELATIONS_RATE * dt_step,
                                      target - cur)))))
        # (iv) membership turnover (section 3.4). Seats are exempt: a
        # seat's membership is constitutive (it IS the polity's seat),
        # though seats count as neighbours in other colonies' mixes.
        adj = {}
        for e in routes:
            x, y = sorted(e)
            adj.setdefault(x, set()).add(y)
            adj.setdefault(y, set()).add(x)
        for c in recs:
            if c["expired"] or c["is_seat"]:
                continue
            dt = dts.get(c["idx"], 0.0)
            if dt <= 0:
                continue
            nbrs = [r for r in recs
                    if r is not c and not r["expired"]
                    and r["body"] in adj.get(c["body"], ())]
            if not nbrs:
                continue  # isolated: the founding mix is preserved exactly
            new, gained, lost = turnover_weights(
                c["memberships"], [r["memberships"] for r in nbrs], dt)
            if gained or lost or new != c["memberships"]:
                for p in lost:
                    events.append({"type": "MEMBERSHIP_LOST",
                                   "colony": c["body"], "polity": p,
                                   "at": rnd(t), "cause": "turnover"})
                c["memberships"] = new
                for p in gained:
                    events.append({"type": "MEMBERSHIP_GAINED",
                                   "colony": c["body"], "polity": p,
                                   "weight": rnd(new[p]), "at": rnd(t),
                                   "cause": "turnover"})
                c["polity"] = primary_of(new)
        # (v) threshold evaluation (R25 section 3.3; R27 sections 7,
        # 10): SCHISM then SECEDE per colony, in holder order, after
        # turnover. R25's thresholds read the colony's drift on the
        # root scale against an origin at 0; here the parent polity's
        # seat carries the polity's drift_offset, so the tests read
        # the drift DIFFERENCE from the parent seat - the quantity
        # R25's own drift-difference drivers read. Thresholds carry
        # the parent posture's section 4 modifiers. Belief causes are
        # NOT_RUN in this engine (no belief layer), so the cause set
        # is {drift, relations} and drift takes precedence, as in R25.
        for c in recs:
            if c["expired"] or c["is_seat"] or c["seceded"]:
                continue
            parent = c["polity"]
            pdef = pol_by_id.get(parent)
            if pdef is None:
                continue
            seat = seat_by_polity.get(parent)
            if seat is c:
                continue
            dd = abs(c["drift"] - pdef["drift_offset"])
            if not c["schismed"] and dd >= _clamp_thresh(
                    SCHISM_BASE + pdef["schism_mod"]):
                c["schismed"] = True
                c["drift_ref_self"] = True
                events.append({"type": "SCHISM", "colony": c["body"],
                               "at": rnd(t), "cause": "drift",
                               "drift": rnd(c["drift"])})
            drift_ok = dd >= _clamp_thresh(
                SECEDE_BASE + pdef["secede_mod"])
            rel_ok = False
            if seat is not None:
                key = (c["idx"], seat["idx"]) if c["idx"] < seat["idx"] \
                    else (seat["idx"], c["idx"])
                pair = relations.get(key)
                if pair is not None and pair["value"] <= SECEDE_RELATIONS:
                    rel_ok = True
            cause = ""
            if drift_ok:
                cause = "drift"
            elif rel_ok:
                cause = "relations"
            if cause:
                found_polity(c, parent, pdef, cause, t)

    def found_polity(c, parent, pdef, cause, t):
        """Design section 7: a SECEDE founds a polity in the same
        step. The seceding colony becomes the new polity's seat and a
        breakaway origin; its tech state is the polity's founding set
        (carriage in R26's sense); traits derive by the section 7
        table; initial R_pol follows section 7; the section 3.4
        secession membership transfer moves the parent weight in
        full to the new polity."""
        c["seceded"] = True
        c["drift_ref_self"] = True
        events.append({"type": "SECEDE", "colony": c["body"],
                       "new_origin": c["body"], "at": rnd(t),
                       "cause": cause})
        if not c["is_origin"]:
            c["is_origin"] = True
            c["origin_since"] = t
        c["origin_id"] = c["body"]
        # Identity (section 7): pol:<colony-id>; a re-settled
        # generation seceding again appends its generation, as R25
        # section 4's fork naming does.
        founded_count[c["body"]] = founded_count.get(c["body"], 0) + 1
        new_id = "pol:" + c["body"]
        if founded_count[c["body"]] > 1:
            new_id += "#" + str(founded_count[c["body"]])
        # Trait derivation (section 7 table).
        _smod, _xmod, _pfloor = POSTURE_MODS["tolerant"]
        np = {"id": new_id, "unlocked": sorted(c["tech"]),
              "tier_access": set(pdef["tier_access"]),
              "acc_mult": pdef["acc_mult"],
              "priority": list(pdef["priority"]),
              "diffusion_policy": pdef["diffusion_policy"],
              "member_cap": MEMBERSHIP_CAPS["dual"],
              "member_regime": "dual",
              "launch_interval": pdef["launch_interval"],
              "drift_offset": c["drift"],
              "launch_authority": "distributed",
              "secession_posture": "tolerant",
              "schism_mod": _smod, "secede_mod": _xmod,
              "post_floor": _pfloor,
              # Establishment: established on the dominant held
              # belief variant's package if the colony holds one,
              # else plural. This engine carries no belief holdings
              # (R25 section 4 NOT_RUN here): the plural branch is
              # the live one.
              "establishment": "plural",
              "official_package": "",
              "economic_posture": pdef["economic_posture"]}
        if np["diffusion_policy"] == "closed":
            # A polity born of departure does not start by
            # forbidding signals (section 7).
            np["diffusion_policy"] = "guarded"
        pol_by_id[new_id] = np
        seat_by_polity[new_id] = c
        c["seat_polity"] = new_id
        c["emergent_parent"] = parent
        emergent_seats.append(c)
        events.append({"type": "POLITY_FOUNDED", "polity": new_id,
                       "parent_polity": parent, "colony": c["body"],
                       "at": rnd(t), "cause": "secession"})
        # Initial polity relations (section 7): the parent pair
        # reads the colony's relations to its origin at secession,
        # floored by the parent posture's post-secession floor;
        # every other pair reads the membership-weighted mean of the
        # colony's relations to that polity's member colonies, or
        # 0.0 (ASSUMED).
        for q in sorted(p for p in pol_by_id if p != new_id):
            if q == parent:
                v = 0.0
                seat = seat_by_polity.get(parent)
                if seat is not None and seat is not c:
                    key = (c["idx"], seat["idx"]) \
                        if c["idx"] < seat["idx"] \
                        else (seat["idx"], c["idx"])
                    pair = relations.get(key)
                    if pair is not None:
                        v = pair["value"]
                v = max(v, pdef["post_floor"])
            else:
                num = 0.0
                den = 0.0
                for r in holder_records():
                    if r is c or r["expired"]:
                        continue
                    w = r["memberships"].get(q, 0.0)
                    if w <= 0:
                        continue
                    key = (c["idx"], r["idx"]) if c["idx"] < r["idx"] \
                        else (r["idx"], c["idx"])
                    pair = relations.get(key)
                    if pair is None:
                        continue
                    num += w * pair["value"]
                    den += w
                v = num / den if den > 0 else 0.0
            rpol[tuple(sorted((new_id, q)))] = v
        # Secession membership transfer (section 3.4): the parent
        # weight moves in full to the new polity; other memberships
        # are retained - overlap survives secession.
        w = c["memberships"].get(parent, 0.0)
        if w > 0:
            del c["memberships"][parent]
            c["memberships"][new_id] = w
            events.append({"type": "MEMBERSHIP_LOST",
                           "colony": c["body"], "polity": parent,
                           "at": rnd(t), "cause": "secession"})
            events.append({"type": "MEMBERSHIP_GAINED",
                           "colony": c["body"], "polity": new_id,
                           "weight": rnd(w), "at": rnd(t),
                           "cause": "secession"})
            c["polity"] = primary_of(c["memberships"])

    if polity_mode == "on":
        for sc in seats:
            retarget(sc)
    else:
        retarget(origin_col)
    sched_pending = list(scheduled)
    now = start

    def advance_accrual(t):
        for c in colony_list:
            if c["mature"] is None:
                continue
            r = accrual_rate(c)
            frm = max(c["t_last"], c["mature"])
            if r > 0 and t > frm:
                c["accrued"] += r * (t - frm)
            if t > c["t_last"]:
                c["t_last"] = t

    def next_launch():
        best = None
        for c in colony_list:
            if c["expired"] or not c["is_origin"] or c["mature"] is None:
                continue
            if Ts is not None and not (max(c["next"], now) - c["arrived"] < Ts):
                continue
            ready = max(c["next"], now)
            for dest in fx.bodies:
                if dest == fx.origin or dest in colonies or dest in reserved:
                    continue
                if dest in fx.excluded:
                    continue
                gate = fx.admission.get(dest, [])
                if any(g not in c["tech"] for g in gate):
                    continue
                prof = fx.choose_profile(prop_mode, dest, c["tech"], tiers, payload)
                if prof is None:
                    continue
                dep = fx.window_align(ready, dest, prof, window_mode, start)
                tt = fx.transfer_years(dest, prof, window_mode)
                arr = dep + tt
                if arr > end or dep > end:
                    continue
                # Final tie-break is the launching record's polity: two
                # seats share body and can tie on (dep, arr, dest). Empty
                # outside polity mode, so legacy ordering is unchanged.
                key = (dep, arr, c["body"], dest, c["polity"])
                if best is None or key < best[0]:
                    best = (key, c, dest, prof, dep, arr, tt)
        return best

    guard = 0
    while True:
        guard += 1
        if guard > 1000000:
            raise ValueError("iteration cap exceeded")
        # --- compute next happening time ---
        cand = []
        for s in ships:
            cand.append(s["arrive"])
        for tr in transfers:
            cand.append(tr["arrive"])
        if Ts is not None:
            for c in colony_list:
                if not c["expired"]:
                    t = c["arrived"] + Ts
                    if t <= end:
                        cand.append(t)
        for c in colony_list:
            if c["expired"]:
                continue
            if c["mature"] is None:
                gate = fx.mat_gate(c["body"])
                if all(g in c["tech"] for g in gate):
                    cand.append(c["arrived"] + lag)
            elif not c["mature_emitted"]:
                cand.append(c["mature"])
        if tech_mode in ("emergent", "both"):
            for c in colony_list:
                r = accrual_rate(c)
                if r > 0 and c["target"] is not None:
                    need = eff_cost(c, c["target"]) - c["accrued"]
                    base = max(c["t_last"], c["mature"])
                    cand.append(max(now, base + need / r) if need > 0 else now)
        for s in sched_pending:
            if s["scope"].startswith("colony:"):
                tc = colonies.get(s["scope"][7:])
                if tc is None and polity_mode == "on" \
                        and s["scope"][7:] == fx.origin and seats:
                    tc = seats[0]  # seats are mature from the start
                if tc is None or tc["mature"] is None:
                    continue  # deferred: re-checked at every later step; never a step driver
            cand.append(max(float(s["year"]), now))
        bl = next_launch()
        if bl is not None:
            cand.append(bl[4])
        if economic_on:
            for c in holder_records():
                if c["expired"]:
                    continue
                if c["decline_cause"] != "" and c["pop"] >= P_MIN:
                    cand.append(c["civ_last"] + math.log(c["pop"] / P_MIN) / DECLINE_DELTA + 1e-6)
                elif c["ls_stock"] > 0 and c["dep_supplier"] is None:
                    p, cons, _ = ls_rates(c)
                    if p < cons - 1e-9:
                        cand.append(c["civ_last"] + c["ls_stock"] / (cons - p) + 1e-6)
        cand = [t for t in cand if t >= now - 1e-12]
        if not cand:
            break
        t = min(cand)
        if t > end:
            # only launches/arrivals beyond horizon remain unprocessed; stop
            if all(x > end for x in cand):
                break
            t = min(cand)
        if t < now:
            t = now
        now = t
        # --- step (1) arrivals, receives, latent re-checks, maturations ---
        due_ships = sorted([s for s in ships if abs(s["arrive"] - t) < 1e-9],
                           key=lambda s: (s["frm"], s["to"]))
        for s in due_ships:
            ships.remove(s)
            reserved.discard(s["to"])
            if not s["settle"]:
                continue  # SHIP_LOST was emitted at launch; arrival only releases the reservation
            spol = pol_by_id.get(s.get("polity"))
            nc = new_colony(s["to"], s["frm"], s["origin"], s["arrive"],
                            set(s["tech"]), polity=s.get("polity", ""),
                            tier_access=(spol["tier_access"] if spol else None),
                            acc_mult=(spol["acc_mult"] if spol else 1.0),
                            priority=s.get("priority"))
            if polity_mode == "on":
                # Slice 2 founding state, snapshotted at departure on the
                # ship: memberships (declared shares, or the launcher's
                # mix inherited whole), initial drift (section 3.2 blend
                # plus the R25 3.1 transit increment), founding-leg
                # isolation factor. Contact with the launcher is route
                # contact (R25 3.2).
                nc["memberships"] = dict(s["memberships"])
                nc["polity"] = primary_of(nc["memberships"])
                nc["drift"] = max(0.0, min(1.0, rnd(
                    s["d0_base"] + drift_rate_eff * s["i_route"]
                    * s["travel_years"])))
                nc["iso"] = s["i_route"]
                nc["civ_last"] = s["arrive"]
                register_contact(s["launcher_rec"], nc, t)
            ever_settled.add(s["to"])
            routes.add(frozenset((s["frm"], s["to"])))
            ev = {"type": "SETTLE", "from": s["frm"], "to": s["to"],
                  "origin": s["origin"], "depart": rnd(s["depart"]),
                  "arrive": rnd(s["arrive"])}
            if multi:
                ev["polity"] = s.get("polity", "")
            gate = fx.mat_gate(s["to"])
            if all(g in nc["tech"] for g in gate):
                ev["mature"] = rnd(s["arrive"] + lag)
            events.append(ev)
            if polity_mode == "on" and s["declared"]:
                # Section 3.4: a joint founding emits MEMBERSHIP_GAINED
                # for each member beyond the first-listed.
                decl_used.add(s["to"])
                for (p, w) in s["decl_shares"][1:]:
                    events.append({"type": "MEMBERSHIP_GAINED",
                                   "colony": s["to"], "polity": p,
                                   "weight": rnd(w), "at": rnd(s["arrive"]),
                                   "cause": "founding"})
            for node in sorted(nc["tech"]):
                if tech_mode != "off":
                    uev = {"type": "TECH_UNLOCK", "colony": s["to"], "node": node,
                           "cause": "inheritance", "at": rnd(s["arrive"])}
                    if multi:
                        uev["polity"] = s.get("polity", "")
                    events.append(uev)
            retarget(nc)
            check_maturation(nc, t)
        due_tr = sorted([x for x in transfers if abs(x["arrive"] - t) < 1e-9],
                        key=lambda x: (x["frm"], x["to"], x["node"],
                                       x.get("from_polity", ""),
                                       x.get("to_polity", "")))
        for tr in due_tr:
            transfers.remove(tr)
            if tr.get("to_seat"):
                rc = seat_by_polity.get(tr["to_seat"])
            else:
                rc = colonies.get(tr["to"])
            if rc is None or rc["expired"] or tr["node"] in rc["tech"]:
                continue
            # R27 REFUSE case 5 (export control), evaluated at receipt as
            # R25 section 3.4 case 2 evaluates its refusal: a guarded
            # sender polity's inter-polity transfer is refused when
            # R_pol(sender, receiver) <= the threshold; the node is
            # dropped, not held latent. Once per (node, sender holder,
            # receiver holder), as R25 keys its refusal set.
            fp, tp = tr.get("from_polity", ""), tr.get("to_polity", "")
            if fp and tp and fp != tp \
                    and pol_by_id[fp]["diffusion_policy"] == "guarded" \
                    and rpol.get(tuple(sorted((fp, tp))), 0.0) \
                    <= EXPORT_CONTROL_THRESHOLD:
                key = (tr["node"], tr["frm"], fp, tr["to"], tp)
                if key not in refused_transfers:
                    refused_transfers.add(key)
                    ev = {"type": "REFUSE", "colony": tr["to"],
                          "refused": "transfer", "from": tr["frm"],
                          "at": rnd(t), "reason": "export-control"}
                    if multi:
                        ev["from_polity"] = fp
                        ev["to_polity"] = tp
                    events.append(ev)
                continue
            rev = {"type": "TECH_RECEIVE", "from": tr["frm"], "to": tr["to"],
                   "node": tr["node"], "at": rnd(t)}
            if multi:
                rev["from_polity"] = fp
                rev["to_polity"] = tp
            events.append(rev)
            rc["latent"].add(tr["node"])
            if polity_mode == "on":
                # The activating sender, for the contact pull at gain.
                rc["latent_sender"][tr["node"]] = tr["sender_rec"]
        # latent activations (step 1 re-check, colony-id order, cascading
        # within step 1 only). R24 pin: a node in the colony's maturation
        # gate activates on receipt even while immature - it is the
        # maturation mechanism itself; other nodes follow R23 10.3 holding.
        # R27 section 6: a node in a tier outside the holder polity's
        # tier_access additionally stays latent (cause tier).
        changed = True
        while changed:
            changed = False
            for c in holder_records():
                if c["expired"]:
                    continue
                for node in sorted(c["latent"]):
                    if not all(p in c["tech"] for p in fx.nodes[node]["prereqs"]):
                        continue
                    if not tier_ok(c, fx.nodes[node]["tier"]):
                        continue
                    if c["mature"] is not None or node in fx.mat_gate(c["body"]):
                        gain(c, node, "transfer", t,
                             sender=c["latent_sender"].pop(node, None))
                        changed = True
        # maturations due at t (gates already held)
        for c in holder_records():
            body = c["body"]
            if c["expired"]:
                continue
            if c["mature"] is None:
                gate = fx.mat_gate(body)
                if all(g in c["tech"] for g in gate) and abs(c["arrived"] + lag - t) < 1e-9:
                    check_maturation(c, t)
            elif not c["mature_emitted"] and abs(c["mature"] - t) < 1e-9:
                events.append({"type": "MATURE", "colony": body, "at": rnd(c["mature"])})
                c["mature_emitted"] = True
                c["t_last"] = c["mature"]
                retarget(c)
                check_breakaway(c, t)
        # --- step (2) expiries ---
        if Ts is not None:
            for c in holder_records():
                body = c["body"]
                if not c["expired"] and abs(c["arrived"] + Ts - t) < 1e-9:
                    c["expired"] = True
                    if colonies.get(body) is c:
                        del colonies[body]
                    events.append({"type": "EXPIRE", "colony": body, "at": rnd(t)})
        # --- step (3a) polity sub-step (slice 2; design section 10) ---
        if polity_mode == "on":
            polity_step(t)
        # --- step (3) accrual + emergent unlocks ---
        advance_accrual(t)
        if tech_mode in ("emergent", "both"):
            for c in holder_records():
                if c["expired"] or c["target"] is None:
                    continue
                # Knife-edge pin: accrued within 1e-9 points of the cost
                # counts as reached. Without it, a candidate time computed
                # as base + need/rate can collapse onto the current time at
                # float resolution (need ~1e-13 at year ~2000) and the
                # scheduler Zeno-crawls - reachable once per-polity accrual
                # multipliers (e.g. 0.7) make need/rate a repeating decimal.
                # Same precedent as R25's wake knife-edge bump.
                if c["accrued"] >= eff_cost(c, c["target"]) - 1e-9:
                    node = c["target"]
                    c["accrued"] = 0.0
                    gain(c, node, "emergent", t)
        # --- step (4) scheduled unlocks due ---
        if tech_mode in ("scheduled", "both"):
            due = sorted([s for s in sched_pending if float(s["year"]) <= t + 1e-9],
                         key=lambda s: (float(s["year"]), s["node"], s["scope"]))
            for s in due:
                node, scope = s["node"], s["scope"]
                targets = []
                if scope == "origin":
                    if polity_mode == "on":
                        # The origin's holders are its seats (R27 slice 1
                        # pin: an origin-scoped act applies to every seat).
                        targets = [s for s in seats if not s["expired"]]
                    else:
                        oc = colonies.get(fx.origin)
                        if oc is not None and not oc["expired"]:
                            targets = [oc]
                elif scope == "all-mature":
                    targets = [c for c in holder_records()
                               if c["mature"] is not None and not c["expired"]]
                elif polity_mode == "on" and scope[7:] == fx.origin:
                    targets = [s for s in seats
                               if not s["expired"] and s["mature"] is not None]
                else:
                    tc = colonies.get(scope[7:])
                    if tc is not None and not tc["expired"]:
                        if tc["mature"] is None:
                            continue  # deferred until maturation
                        targets = [tc]
                applied = False
                for c in targets:
                    if node not in c["tech"]:
                        gain(c, node, "scheduled", t)
                        applied = True
                if targets and (applied or all(node in c["tech"] for c in targets)):
                    sched_pending.remove(s)
                elif not targets and scope != "all-mature":
                    warnings.append("SCHEDULED_VOID: %s -> %s (no live target)" % (node, scope))
                    sched_pending.remove(s)
                elif scope == "all-mature":
                    sched_pending.remove(s)  # snapshot semantics: applies to current set or voids silently per design
        # --- step (5) launches at t ---
        while True:
            bl = next_launch()
            if bl is None or bl[4] > t + 1e-9:
                break
            _, c, dest, prof, dep, arr, tt = bl
            c["next"] = dep + c["interval"]
            outcome = "SETTLE"
            if lam > 0:
                p = math.exp(-lam * tt)
                if not (failure_u(seed, c["body"], dest, dep) < p):
                    outcome = "SHIP_LOST"
            if outcome == "SHIP_LOST":
                events.append({"type": "SHIP_LOST", "from": c["body"], "to": dest,
                               "origin": c["body"], "depart": rnd(dep), "arrive": rnd(arr)})
            # Carriage (R27 section 3.2): the ship carries the launching
            # record's tech state at departure, and the founding polity is
            # the launcher's - a seat's polity, or a breakaway origin's
            # founding polity.
            ship = {"arrive": arr, "frm": c["body"], "to": dest,
                    "origin": c["body"], "tech": frozenset(c["tech"]),
                    "depart": dep, "settle": outcome == "SETTLE",
                    "polity": c["polity"], "priority": list(c["priority"])}
            if polity_mode == "on":
                # Slice 2 departure snapshots: memberships, drift base and
                # the founding leg's isolation factor, stamped at
                # departure and fixed at arrival (section 3.2). A declared
                # founding carries the union over contributor seats and
                # blends their seats' drift by the declared shares; the
                # union does not alter launch feasibility, which remains
                # the launching record's own gates.
                c["last_launch"] = {"to": dest, "depart": dep}
                lag_y = abs(fx.lag_min(c["body"]) - fx.lag_min(dest)) \
                    / (60 * 24 * fx.dpy)
                ship["launcher_rec"] = c
                ship["travel_years"] = tt
                ship["i_route"] = min(1.0, (lag_y + tt) / ISO_REF_YEARS)
                if dest in decls and dest not in decl_used:
                    d = decls[dest]
                    union = set(c["tech"])
                    d0 = 0.0
                    for p in sorted(d["weights"]):
                        seat = seat_by_polity[p]
                        union |= seat["tech"]
                        d0 += d["weights"][p] * seat["drift"]
                    prim = primary_of(d["weights"])
                    ship["tech"] = frozenset(union)
                    ship["memberships"] = dict(d["weights"])
                    ship["d0_base"] = d0
                    ship["declared"] = True
                    ship["decl_shares"] = list(d["shares"])
                    ship["polity"] = prim
                    ship["priority"] = list(seat_by_polity[prim]["priority"])
                else:
                    ship["memberships"] = dict(c["memberships"])
                    ship["d0_base"] = c["drift"]
                    ship["declared"] = False
                    ship["decl_shares"] = []
            ships.append(ship)
            reserved.add(dest)

    for s in sched_pending:
        warnings.append("SCHEDULED_VOID: %s -> %s (never applied before horizon)"
                        % (s["node"], s["scope"]))
    if multi:
        colony_order = sorted(colony_list,
                              key=lambda c: (c["body"], c["arrived"], c["polity"]))
    else:
        colony_order = sorted(colony_list, key=lambda c: (c["body"], c["arrived"]))
    # Slice 2 output surface: memberships/drift on colony records and the
    # relations summaries are emitted only when the membership layer is
    # active in the run (a founding declaration exists, a colony holds
    # two or more memberships, or a membership event fired). Inactive
    # runs - including every slice-1 DOE cell - keep the slice-1 output
    # schema exactly, which is what makes the slice-1 regeneration gate
    # a byte-for-byte test of this slice.
    memberships_active = polity_mode == "on" and (
        len(decls) > 0
        or any(len(c["memberships"]) >= 2 for c in colony_list)
        or any(e["type"] in ("MEMBERSHIP_GAINED", "MEMBERSHIP_LOST",
                             "POLITY_FOUNDED")
               for e in events))
    out_colonies = []
    for c in colony_order:
        entry = {
            "id": c["body"], "parent": c["parent"], "origin_id": c["origin_id"],
            "arrived": rnd(c["arrived"]),
            "mature": (rnd(c["mature"]) if c["mature"] is not None else None),
            "is_origin": c["is_origin"],
            "origin_since": (rnd(c["origin_since"]) if c["origin_since"] is not None else None),
            "tech_unlocked": sorted(c["tech"])}
        if multi:
            entry["polity"] = c["polity"]
        if memberships_active:
            entry["memberships"] = [
                {"polity": p, "weight": c["memberships"][p]}
                for p in sorted(c["memberships"])]
            entry["drift"] = rnd(c["drift"])
        if c["drift_ref_self"]:
            # Slice 3: the drift reference was re-based to the colony
            # itself (SCHISM / SECEDE, R25 section 3.3). Emitted only
            # for records that crossed, so runs without a crossing
            # keep the prior schema exactly.
            entry["drift_reference"] = c["body"]
        out_colonies.append(entry)
    settled = len({b for b in ever_settled if b != fx.origin})
    matured = len({c["body"] for c in colony_list
                   if c["body"] != fx.origin and c["mature"] is not None and c["mature"] <= end})
    if multi:
        origin_order = sorted(colony_list,
                              key=lambda c: (c["body"], c["polity"]))
    else:
        origin_order = sorted(colony_list, key=lambda c: c["body"])
    origins = [{"origin_id": (c["polity"] if (multi and c["is_seat"]) else c["body"]),
                "body": c["body"],
                "became_origin_at": rnd(c["origin_since"])}
               for c in origin_order if c["is_origin"]]
    out = {"schema": "public.world-systems.expansion.r24.v1",
           "start_year": start, "end_year": end, "payload": payload,
           "settled": settled, "matured": matured,
           "colonies": out_colonies, "origins": origins,
           "events": events, "warnings": warnings}
    if multi or emergent_seats:
        # Polity summary: emitted when the run declares two or more
        # founding polities, or when a secession founded an emergent
        # polity (slice 3). Single-polity runs without a secession
        # (including the section 11 reduction) keep the legacy output
        # schema exactly - attribution there is scenario context, and
        # the reduction is byte-exact.
        out["polities"] = [{"polity": s["polity"], "seat": fx.origin,
                            "tech_unlocked": sorted(s["tech"])}
                           for s in sorted(seats, key=lambda s: s["polity"])]
        # Emergent polities (section 7), in founding order, with the
        # derived-trait readout of the derivation table.
        for s in emergent_seats:
            np = pol_by_id[s["seat_polity"]]
            out["polities"].append({
                "polity": s["seat_polity"], "seat": s["body"],
                "tech_unlocked": sorted(s["tech"]),
                "emergent": True, "parent_polity": s["emergent_parent"],
                "traits": {
                    "launch_authority": np["launch_authority"],
                    "secession_posture": np["secession_posture"],
                    "diffusion_policy": np["diffusion_policy"],
                    "establishment": np["establishment"],
                    "membership_regime": np["member_regime"],
                    "economic_posture": np["economic_posture"],
                    "accrual_rate_multiplier": np["acc_mult"],
                    "drift_offset": rnd(np["drift_offset"])}})
    if economic_on:
        out["dependencies"] = [
            {"colony": c["body"], "colony_polity": c["polity"],
             "supplier": c["dep_supplier"]["body"],
             "supplier_polity": c["dep_supplier"]["polity"],
             "resource": "life-support"}
            for c in holder_records()
            if not c["expired"] and c["dep_supplier"] is not None
            and not c["dep_supplier"]["expired"]]
    if memberships_active:
        out["relations"] = [
            {"a": relations[k]["a"]["body"],
             "a_polity": relations[k]["a"]["polity"],
             "b": relations[k]["b"]["body"],
             "b_polity": relations[k]["b"]["polity"],
             "r": rnd(relations[k]["value"])}
            for k in sorted(relations)]
        out["polity_relations"] = [
            {"a": p, "b": q, "r": rnd(rpol[(p, q)])}
            for (p, q) in sorted(rpol)]
    return out


def load_fixture(sol_path, model_path):
    with open(sol_path) as h:
        sol = json.load(h)
    with open(model_path) as h:
        model = json.load(h)
    return Fixture(sol, model)


if __name__ == "__main__":
    if len(sys.argv) not in (4, 5):
        raise SystemExit("usage: oracle.py scenario.json sol.json model.json [polities.json]")
    with open(sys.argv[1]) as h:
        scenario = json.load(h)
    fx = load_fixture(sys.argv[2], sys.argv[3])
    polities_data = None
    if len(sys.argv) == 5:
        with open(sys.argv[4]) as h:
            polities_data = json.load(h)
    print(json.dumps(compute(scenario, fx, polities_data), sort_keys=True))
