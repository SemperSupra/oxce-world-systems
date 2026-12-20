#!/usr/bin/env python3
"""Independent R23 oracle: spherical-distance implementation of the R23
technology-layer spec (README sections 6 + 10), mirroring cmd/expansion
(Go). Public-original synthetic only."""
import heapq, json, math, sys

C_MS = 299792458.0
G_MS2 = 9.80665
LY_M = 9460730472580800.0
YR_S = 365.25 * 86400.0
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

def failure_u(seed, frm, to, depart):
    key = (frm + "|" + to + "|" + format(depart, ".6f")).encode("utf-8")
    z = splitmix64((seed & MASK) ^ fnv1a64(key))
    return (z >> 11) * (2.0 ** -53)

def jitter_u(seed, colony_id, node_id):
    key = (colony_id + "|" + node_id).encode("utf-8")
    z = splitmix64((seed & MASK) ^ fnv1a64(key))
    return (z >> 11) * (2.0 ** -53)

def capability_u(seed, to):
    # Receiver-capability draw (R23 section 3.6 admission, reused by R25
    # section 4 belief admission): the section 6.3 / 10.4 construction
    # keyed on the target system. Identical integer spec to r23/oracle.py.
    key = (to + "|receiver").encode("utf-8")
    z = splitmix64((seed & MASK) ^ fnv1a64(key))
    return (z >> 11) * (2.0 ** -53)

def travel_time(d, prof, eff_cruise, speed_c):
    pid = prof["id"]
    if pid == "legacy-ftl":
        return d / speed_c, 0.0, False
    if pid in ("chem-ion", "beam-sail"):
        return d / eff_cruise, 0.0, False
    if pid == "fusion-torch":
        a = prof["accel_ms2"]
        v = eff_cruise * C_MS
        ta = v / a / YR_S
        xa = v * v / (2 * a) / LY_M
        if 2 * xa >= d:
            aly = a * YR_S * YR_S / LY_M
            return 2 * math.sqrt(d / aly), 0.0, False
        return 2 * ta + (d - 2 * xa) / eff_cruise, 0.0, False
    a_g = prof["accel_g"]
    a = a_g * G_MS2
    cav = C_MS / a / YR_S
    c2a = C_MS * C_MS / a / LY_M
    phi = math.atanh(eff_cruise)
    ta = cav * math.sinh(phi)
    xa = c2a * (math.cosh(phi) - 1)
    tau = cav * phi
    if 2 * xa >= d:
        ph = math.acosh(1 + (d / 2) / c2a)
        return 2 * cav * math.sinh(ph), 2 * cav * ph, True
    tc = (d - 2 * xa) / eff_cruise
    gamma = 1 / math.sqrt(1 - eff_cruise * eff_cruise)
    return 2 * ta + tc, 2 * tau + tc / gamma, True

def derive(inp, prof, pay, toggles):
    lag = float(inp["maturation_years"])
    pid = pay["id"]
    if pid == "sleeper":
        lag = 10 + 0.5 * lag
    elif pid == "seed":
        lag = lag + 20
    elif pid == "robotic":
        lag = 0.5 * lag
    elif pid == "cyborg":
        lag = 0.75 * lag
    if "ectogenesis" in toggles and pid == "generation":
        lag *= 0.75
    if "synbio-bootstrap" in toggles and pid == "seed":
        lag *= 0.6
    if "synbio-bootstrap" in toggles and pid == "robotic":
        lag *= 0.75
    if pid == "robotic" and lag < 2:
        lag = 2.0
    accel_cap = pay["accel_cap_g_sustained"]
    cruise_cap = pay["cruise_cap_c"]
    transit_cap = pay["max_transit_years"]
    if "inertial-damping" in toggles and pid in ("generation", "sleeper", "cyborg"):
        accel_cap = 100.0
    if "radiation-hardening" in toggles and pid == "generation":
        cruise_cap = 0.5
    if "radiation-hardening" in toggles and pid == "sleeper":
        cruise_cap = 0.8
    if "longevity" in toggles and pid == "generation":
        transit_cap = 5000.0
    if "genome-vault-synthesis" in toggles and pid == "seed":
        transit_cap = None
    if "self-repairing-materials" in toggles and transit_cap is not None and pid in ("sleeper", "cyborg"):
        transit_cap = transit_cap * 2
    if "mind-uploading" in toggles and pid == "cyborg":
        accel_cap = 100.0
        transit_cap = 1000000.0
    lam = pay["failure_rate_per_year"]
    if inp.get("failure_rate_per_year") is not None:
        lam = float(inp["failure_rate_per_year"])
    mult = 1.0
    if "closed-loop-ecosystem" in toggles and pid == "generation":
        mult *= 0.5
    if "longevity" in toggles and pid == "generation":
        mult *= 0.75
    if "hibernation-torpor" in toggles and pid == "sleeper":
        mult *= 0.5
    if "self-repairing-materials" in toggles and pid not in ("meme", "legacy-unspecified"):
        mult *= 0.5
    if prof["id"] == "legacy-ftl":
        eff_cruise = float(inp.get("speed_c", 0))
    else:
        eff_cruise = prof["cruise_cap_c"]
        if cruise_cap is not None and cruise_cap < eff_cruise:
            eff_cruise = cruise_cap
    legacy_mode = (prof["id"] == "legacy-ftl" and pid == "legacy-unspecified"
                   and lam == 0 and inp.get("settlement_lifetime_years") is None
                   and len(inp.get("breakthroughs", [])) == 0)
    return dict(lag=lag, accel_cap=accel_cap, cruise_cap=cruise_cap,
                transit_cap=transit_cap, lambda_base=lam, lambda_mult=mult,
                eff_cruise=eff_cruise, legacy_mode=legacy_mode)

def beam_sail_delivery(pay, toggles):
    if pay["id"] == "seed":
        return "directed-panspermia" in toggles
    if pay["id"] == "robotic":
        return True
    return False

RESOURCE_ORDER = ["life-support", "propellant", "industry"]

# Default civ constants: faithful equivalent of the committed civ.json
# (schema public.world-systems.r25.civ.v1). Only exercised with civ off
# in the gates when no civ argument is passed; when a civ dict IS passed
# to compute(), ALL civ constants are parsed from it instead.
DEFAULT_CIV = {
    "resources": [
        {"id": "life-support", "per_capita_need_per_year": 1.0, "stock_cap_years": 5},
        {"id": "propellant", "propellant_yield_per_population_per_year": 0.02, "stock_cap_years": 5},
        {"id": "industry", "per_capita_production_per_year_above_gate": 0.05, "stock_cap_years": 5},
    ],
    "capacity_model": {
        "envelope_classes": {"classes": {"marginal": 100, "modest": 10000,
                                         "substantial": 1000000,
                                         "origin-scale": 100000000, "none": 0}},
        "local_fractions": {"by_capacity_class": {
            "marginal": {"life-support": 0.6, "propellant": 0.0, "industry": 0.3},
            "modest": {"life-support": 0.85, "propellant": 0.3, "industry": 0.6},
            "substantial": {"life-support": 1.0, "propellant": 0.7, "industry": 0.9},
            "origin-scale": {"life-support": 1.0, "propellant": 1.0, "industry": 1.0},
        }},
    },
    "population_model": {
        "p_min": 50,
        "growth_rate_per_year_by_payload": {"generation": 0.02, "sleeper": 0.02,
                                            "cyborg": 0.015, "seed": 0.01,
                                            "robotic": None, "meme": None},
    },
    "launch_policy": {
        "launch_fraction": 0.5,
        "colony_kit_industry_cost": 500,
        "p0_default_by_payload": {"generation": 5000, "sleeper": 5000,
                                  "cyborg": 1000, "seed": 200, "robotic": None},
    },
    "decline_model": {
        "delta_per_year": {"starvation": 0.1, "supplier-loss": 0.1},
        "overshoot_factor": 2.0,
    },
    "drift_model": {"drift_rate_per_year": 0.002,
                    "isolation_reference_years": 10,
                    "contact_pull_value": 0.01},
    "relations_model": {"relations_rate_per_year": 0.05},
    "thresholds": {"schism": 0.6, "secede": 0.75, "secede_relations": -0.25,
                   "refuse_launch_relations": -0.25,
                   "refuse_transfer_relations": -0.5,
                   "diffusion_tolerance": 0.7,
                   "belief_schism": 0.4, "belief_tolerance": 0.5,
                   "retention_drift_limit": 0.8,
                   "normative_gate_threshold": 0.5,
                   "adherence_contact_step": 0.05},
}

def compute(inp, profs, civ=None):
    inp = dict(inp)
    inp.setdefault("propulsion_profile", "legacy-ftl")
    inp.setdefault("payload_profile", "legacy-unspecified")
    inp.setdefault("tech_mode", "off")
    inp.setdefault("civ_mode", "off")
    inp.setdefault("breakthroughs", [])
    inp.setdefault("scenario_seed", 0)
    inp.setdefault("scheduled_unlocks", [])
    inp.setdefault("research_priority", [])
    inp.setdefault("tech_jitter", False)
    geom = inp["geometry"]
    sites = geom["objects"]
    f = {k: float(inp[k]) for k in ("max_leg_ly", "maturation_years", "launch_interval_years", "start_year", "end_year")}
    if geom["schema"] != "synthetic.stellar-route.v1" or not 2 <= len(sites) <= 128 or \
       not all(math.isfinite(x) for x in f.values()) or f["max_leg_ly"] < 0 or f["max_leg_ly"] > 1e6 or \
       f["maturation_years"] < 0 or f["launch_interval_years"] <= 0 or f["end_year"] < f["start_year"]:
        raise ValueError("invalid model factors")
    prof = next((p for p in profs["propulsion_profiles"] if p["id"] == inp["propulsion_profile"]), None)
    pay = next((p for p in profs["payload_profiles"] if p["id"] == inp["payload_profile"]), None)
    if prof is None:
        raise ValueError("unknown propulsion_profile: " + inp["propulsion_profile"])
    if pay is None:
        raise ValueError("unknown payload_profile: " + inp["payload_profile"])
    if prof["id"] == "legacy-ftl":
        sp = float(inp.get("speed_c", 0))
        if not math.isfinite(sp) or sp <= 0 or sp > 1e6:
            raise ValueError("invalid speed_c for legacy-ftl")
    mode = inp["tech_mode"]
    if mode not in ("off", "emergent", "scheduled", "both"):
        raise ValueError("unknown tech_mode: " + str(mode))
    civ_mode = inp["civ_mode"]
    if civ_mode not in ("off", "resources", "full"):
        raise ValueError("unknown civ_mode: " + str(civ_mode))
    civ_on = civ_mode != "off"
    civ_full = civ_mode == "full"
    # --- civ constants: parsed from the passed civ dict (civ.json), or
    # from DEFAULT_CIV (the committed civ.json values) when none is passed.
    civ_cfg = civ if civ is not None else DEFAULT_CIV
    civ_res = {r["id"]: r for r in civ_cfg["resources"]}
    ls_need = float(civ_res["life-support"]["per_capita_need_per_year"])
    ls_cap_years = float(civ_res["life-support"]["stock_cap_years"])
    prop_yield = float(civ_res["propellant"]["propellant_yield_per_population_per_year"])
    prop_cap_years = float(civ_res["propellant"]["stock_cap_years"])
    ind_rate = float(civ_res["industry"]["per_capita_production_per_year_above_gate"])
    ind_cap_years = float(civ_res["industry"]["stock_cap_years"])
    cap_years_by_res = {"life-support": ls_cap_years, "propellant": prop_cap_years,
                        "industry": ind_cap_years}
    capacity_classes = civ_cfg["capacity_model"]["envelope_classes"]["classes"]
    fractions_by_class = {k: dict(v) for k, v in
                          civ_cfg["capacity_model"]["local_fractions"]["by_capacity_class"].items()}
    if "none" not in fractions_by_class:
        fractions_by_class["none"] = {"life-support": 0.0, "propellant": 0.0, "industry": 0.0}
    p_min = float(civ_cfg["population_model"]["p_min"])
    growth_by_payload = civ_cfg["population_model"]["growth_rate_per_year_by_payload"]
    launch_fraction = float(civ_cfg["launch_policy"]["launch_fraction"])
    kit_cost = float(civ_cfg["launch_policy"]["colony_kit_industry_cost"])
    p0_by_payload = civ_cfg["launch_policy"]["p0_default_by_payload"]
    decline_delta = civ_cfg["decline_model"]["delta_per_year"]
    overshoot_factor = float(civ_cfg["decline_model"]["overshoot_factor"])
    drift_rate_default = float(civ_cfg["drift_model"]["drift_rate_per_year"])
    iso_ref_years = float(civ_cfg["drift_model"]["isolation_reference_years"])
    contact_pull = float(civ_cfg["drift_model"]["contact_pull_value"])
    relations_rate = float(civ_cfg["relations_model"]["relations_rate_per_year"])
    civ_thresholds = civ_cfg["thresholds"]
    # Scenario civ overrides (validated later, once sites are known).
    civ_inp = inp.get("civ") if isinstance(inp.get("civ"), dict) else {}
    civ_sites_inp = civ_inp.get("sites", {}) if civ_on else {}
    drift_rate = drift_rate_default
    stock_cap_override = None
    if civ_on:
        if civ_inp.get("drift_rate") is not None:
            drift_rate = float(civ_inp["drift_rate"])
        if civ_inp.get("stock_cap_years") is not None:
            stock_cap_override = float(civ_inp["stock_cap_years"])
    # Belief inputs (design section 4): declared under the civ object and
    # validated in the civ validation block below. The civ object is
    # ignored entirely when civ_mode is off, so belief is in play only
    # under civ_mode full with at least one declared package.
    belief_schism_thr = float(civ_thresholds["belief_schism"])
    belief_tolerance = float(civ_thresholds["belief_tolerance"])
    retention_limit = float(civ_thresholds["retention_drift_limit"])
    belief_packages = []
    belief_carriers = {"transmission", "carriage"}
    belief_on = False
    # Normative inputs (R26 section 6): a meme subclass declared under
    # the civ object, validated in the civ validation block below. In
    # play only under civ_mode full with at least one declared package;
    # constants are R26 carriers.json's ASSUMED values, carried in
    # civ.json thresholds (normative_model section).
    norm_gate_thr = float(civ_thresholds.get("normative_gate_threshold", 0.5))
    adherence_step = float(civ_thresholds.get("adherence_contact_step", 0.05))
    norm_packages = []
    norm_by_id = {}
    norm_carriers = {"transmission", "carriage"}
    norm_on = False
    rc_inp = inp.get("receiver_capability")
    receiver_capability = 1.0
    tech_on = mode != "off"
    emergent_on = mode in ("emergent", "both")
    sched_on = mode in ("scheduled", "both")
    if pay.get("ledger_variant") == "meme":
        raise ValueError("payload meme: NOT_RUN (design section 3.6: meme ledger reviewed separately; section 10 diffusion reuses its transmission semantics only)")
    known_toggles = {b["id"] for b in profs["breakthroughs"]}
    toggles = set()
    for t in inp["breakthroughs"]:
        if t not in known_toggles:
            raise ValueError("unknown breakthrough: " + t)
        toggles.add(t)
    node_by_id = {n["id"]: n for n in profs["tech_tree"]["nodes"]}
    if inp.get("tech_tiers_enabled") is None:
        tiers_enabled = {"T1", "T2", "T3"}
    else:
        tiers_enabled = set()
        for tr in inp["tech_tiers_enabled"]:
            if tr not in ("T1", "T2", "T3"):
                raise ValueError("unknown tech tier: " + str(tr))
            tiers_enabled.add(tr)
    if tech_on:
        if inp.get("local_cost_modifiers"):
            raise ValueError("local_cost_modifiers: NOT_RUN (no envelope fields in this geometry)")
        rr = inp.get("research_rate")
        if rr is not None and (not math.isfinite(float(rr)) or float(rr) < 0):
            raise ValueError("invalid research_rate")
        for t in inp["breakthroughs"]:
            nd = node_by_id.get(t)
            if nd is not None and nd["tier"] not in tiers_enabled:
                raise ValueError("breakthrough %s in disabled tier %s (tech_mode on)" % (t, nd["tier"]))
        if "longevity" in toggles and "mind-uploading" in toggles:
            raise ValueError("mutually exclusive breakthroughs in pre-unlocked set: longevity + mind-uploading (section 10.3)")
        for pid in inp["research_priority"]:
            if pid not in node_by_id:
                raise ValueError("unknown research_priority node: " + pid)
    if not sched_on and inp["scheduled_unlocks"]:
        raise ValueError("scheduled_unlocks require tech_mode scheduled or both")
    byid = {}
    for p in sites:
        n, ra, dec, d = p["id"], p["ra_deg"], p["dec_deg"], p["distance_ly"]
        if not n or len(n) > 64 or n in byid or not all(math.isfinite(x) for x in (ra, dec, d)) or not (0 <= ra < 360 and -90 <= dec <= 90 and 0 <= d <= 1000000):
            raise ValueError("invalid or duplicate site")
        byid[n] = p
    origin = geom["origin"]
    if origin not in byid or byid[origin]["distance_ly"] != 0:
        raise ValueError("invalid origin")
    if civ_on:
        # PINS section 1 validation (the "civ" object is ignored entirely
        # when civ_mode is off, so none of this runs then).
        if civ_inp.get("drift_rate") is not None and \
                (not math.isfinite(drift_rate) or drift_rate < 0):
            raise ValueError("invalid civ drift_rate")
        if stock_cap_override is not None and \
                (not math.isfinite(stock_cap_override) or stock_cap_override <= 0):
            raise ValueError("invalid civ stock_cap_years")
        if not isinstance(civ_sites_inp, dict):
            raise ValueError("invalid civ sites")
        for sid, sentry in civ_sites_inp.items():
            if sid not in byid:
                raise ValueError("unknown civ site: " + str(sid))
            if not isinstance(sentry, dict):
                raise ValueError("invalid civ site entry: " + str(sid))
            cc = sentry.get("capacity_class")
            if cc is not None and cc not in capacity_classes:
                raise ValueError("unknown capacity_class: " + str(cc))
            lf = sentry.get("local_fractions")
            if lf is not None:
                if not isinstance(lf, dict):
                    raise ValueError("invalid civ local_fractions for site " + str(sid))
                for rk, rv in lf.items():
                    if rk not in RESOURCE_ORDER:
                        raise ValueError("unknown civ resource: " + str(rk))
                    if not math.isfinite(float(rv)) or not (0 <= float(rv) <= 1):
                        raise ValueError("invalid civ local_fraction for site " + str(sid))
            lt = sentry.get("lifetime_years")
            if lt is not None and (not math.isfinite(float(lt)) or float(lt) <= 0):
                raise ValueError("invalid civ lifetime_years for site " + str(sid))
        # Belief declaration validation (design section 4).
        bp_raw = civ_inp.get("belief_packages")
        if bp_raw is not None:
            if not civ_full:
                raise ValueError("belief_packages require civ_mode full (design section 4)")
            if not isinstance(bp_raw, list):
                raise ValueError("invalid belief_packages")
            seen_pkgs = set()
            for pkg in bp_raw:
                if not isinstance(pkg, str) or not pkg.startswith("belief:") or \
                        len(pkg) <= len("belief:") or len(pkg) > 64 or pkg in seen_pkgs:
                    raise ValueError("invalid belief package id: " + str(pkg))
                seen_pkgs.add(pkg)
            belief_packages = list(bp_raw)
        bc_raw = civ_inp.get("belief_carriers")
        if bc_raw is not None:
            if not belief_packages:
                raise ValueError("belief_carriers declared but no belief_packages in play")
            if not isinstance(bc_raw, list) or not bc_raw:
                raise ValueError("belief_carriers must be a non-empty subset of [transmission, carriage]")
            belief_carriers = set()
            for cname in bc_raw:
                if cname not in ("transmission", "carriage"):
                    raise ValueError("unknown belief carrier: " + str(cname))
                belief_carriers.add(cname)
        belief_on = civ_full and len(belief_packages) > 0
        if belief_on and rc_inp is not None:
            if not math.isfinite(float(rc_inp)) or float(rc_inp) < 0 or float(rc_inp) > 1:
                raise ValueError("receiver_capability outside [0,1]")
            receiver_capability = float(rc_inp)
        # Normative declaration validation (R26 section 6.1): a
        # normative package is a meme package (kind: normative) with
        # declared codification and enforcement; protects / forbids are
        # the section 6.4 gate declarations.
        np_raw = civ_inp.get("normative_packages")
        if np_raw is not None:
            if not civ_full:
                raise ValueError("normative_packages require civ_mode full (R26 section 6)")
            if not isinstance(np_raw, list):
                raise ValueError("invalid normative_packages")
            for decl in np_raw:
                if not isinstance(decl, dict):
                    raise ValueError("invalid normative package declaration")
                pid = decl.get("id")
                if not isinstance(pid, str) or not pid.startswith("norm:") or \
                        len(pid) <= len("norm:") or len(pid) > 64 or pid in norm_by_id:
                    raise ValueError("invalid normative package id: " + str(pid))
                cod = decl.get("codification")
                if cod is None or not math.isfinite(float(cod)) or not (0 <= float(cod) <= 1):
                    raise ValueError("invalid codification for normative package " + pid)
                enf = decl.get("enforcement")
                if enf not in ("institutional", "social", "none"):
                    raise ValueError("invalid enforcement for normative package " + pid)
                ia = decl.get("initial_adherence", 1.0)
                if not math.isfinite(float(ia)) or not (0 <= float(ia) <= 1):
                    raise ValueError("invalid initial_adherence for normative package " + pid)
                protects = decl.get("protects", [])
                if not isinstance(protects, list) or \
                        any((not isinstance(s, str)) or s not in byid for s in protects):
                    raise ValueError("invalid protects for normative package " + pid)
                forbids = decl.get("forbids", [])
                if not isinstance(forbids, list) or \
                        any((not isinstance(s, str)) or not s or len(s) > 64 for s in forbids):
                    raise ValueError("invalid forbids for normative package " + pid)
                nd = {"id": pid, "codification": float(cod),
                      "enforcement": enf, "initial_adherence": float(ia),
                      "protects": set(protects), "forbids": set(forbids)}
                norm_packages.append(nd)
                norm_by_id[pid] = nd
        nc_raw = civ_inp.get("normative_carriers")
        if nc_raw is not None:
            if not norm_packages:
                raise ValueError("normative_carriers declared but no normative_packages in play")
            if not isinstance(nc_raw, list) or not nc_raw:
                raise ValueError("normative_carriers must be a non-empty subset of [transmission, carriage]")
            norm_carriers = set()
            for cname in nc_raw:
                if cname not in ("transmission", "carriage"):
                    raise ValueError("unknown normative carrier: " + str(cname))
                norm_carriers.add(cname)
        norm_on = civ_full and len(norm_packages) > 0
    if tech_on and sched_on:
        for se in inp["scheduled_unlocks"]:
            nd = node_by_id.get(se["node"])
            if nd is None:
                raise ValueError("unknown scheduled node: " + se["node"])
            if nd["tier"] not in tiers_enabled:
                raise ValueError("scheduled node %s in disabled tier %s" % (se["node"], nd["tier"]))
            if not math.isfinite(float(se["year"])):
                raise ValueError("invalid scheduled year for node " + se["node"])
            scope = se["scope"]
            if scope not in ("origin", "all-mature"):
                if not scope.startswith("colony:"):
                    raise ValueError("invalid scheduled scope: " + scope)
                cid = scope[len("colony:"):]
                if cid not in byid:
                    raise ValueError("scheduled scope names nonexistent colony: " + cid)
    if not tech_on:
        for req in pay.get("viability_requires", []):
            if req not in toggles:
                raise ValueError("NOT_VIABLE: payload %s requires breakthrough %s" % (pay["id"], req))
    if pay["id"] == "legacy-unspecified" and inp.get("settlement_lifetime_years") is not None:
        raise ValueError("settlement_lifetime_years must be null with legacy-unspecified")
    if not pay.get("compat_only") and not tech_on:
        for ix in profs["interactions"]:
            if ix["payload"] == pay["id"] and ix["propulsion"] == prof["id"] and ix["verdict"] == "INCOMPATIBLE":
                flipped = pay["id"] == "cyborg" and prof["id"] == "beam-sail" and "mind-uploading" in toggles
                if not flipped:
                    raise ValueError("INCOMPATIBLE: payload %s x propulsion %s" % (pay["id"], prof["id"]))
    global_eff = derive(inp, prof, pay, toggles)
    def sep(a, b):
        a, b = byid[a], byid[b]
        ra = math.radians(a["ra_deg"] - b["ra_deg"])
        da, db = math.radians(a["dec_deg"]), math.radians(b["dec_deg"])
        ca = max(-1, min(1, math.sin(da) * math.sin(db) + math.cos(da) * math.cos(db) * math.cos(ra)))
        return math.sqrt(max(0, a["distance_ly"] ** 2 + b["distance_ly"] ** 2 - 2 * a["distance_ly"] * b["distance_ly"] * ca))
    eff_cache = {}
    def eff_for(col):
        if not tech_on:
            return global_eff
        key = ",".join(sorted(col["tech"]))
        if key not in eff_cache:
            eff_cache[key] = derive(inp, prof, pay, set(col["tech"]))
        return eff_cache[key]
    def can_launch(col):
        if not tech_on:
            return global_eff, True
        for req in pay.get("viability_requires", []):
            if req not in col["tech"]:
                return None, False
        if not pay.get("compat_only"):
            for ix in profs["interactions"]:
                if ix["payload"] == pay["id"] and ix["propulsion"] == prof["id"] and ix["verdict"] == "INCOMPATIBLE":
                    flipped = pay["id"] == "cyborg" and prof["id"] == "beam-sail" and "mind-uploading" in col["tech"]
                    if not flipped:
                        return None, False
        return eff_for(col), True
    # --- civ site / colony helpers (PINS sections 1, 2, 4) ---
    def site_class(sid):
        sentry = civ_sites_inp.get(sid, {}) if civ_on else {}
        cc = sentry.get("capacity_class")
        if cc is not None:
            return cc
        return "origin-scale" if sid == origin else "substantial"
    def site_K(sid):
        return float(capacity_classes[site_class(sid)])
    def site_frac(sid):
        fr = dict(fractions_by_class[site_class(sid)])
        sentry = civ_sites_inp.get(sid, {}) if civ_on else {}
        for rk, rv in (sentry.get("local_fractions") or {}).items():
            fr[rk] = float(rv)
        return fr
    def eff_ts(col):
        if civ_on:
            sentry = civ_sites_inp.get(col["sys"], {})
            if sentry.get("lifetime_years") is not None:
                return float(sentry["lifetime_years"])
        return Ts_raw
    def cap_years_for(res):
        return stock_cap_override if stock_cap_override is not None else cap_years_by_res[res]
    payload_growth = growth_by_payload.get(pay["id"])
    pop_free = payload_growth is None
    growth_r = 0.0 if pop_free else float(payload_growth)
    p0_default = p0_by_payload.get(pay["id"])
    def civ_rates(col):
        pop = col.get("civ_pop")
        fr = col["civ_frac"]
        cons_ls = (pop if pop is not None else 0.0) * ls_need
        prod_ls = (1.2 * cons_ls) if fr["life-support"] == 1.0 else fr["life-support"] * cons_ls
        scale = pop if pop is not None else col["civ_K"]
        prod_prop = scale * prop_yield * fr["propellant"]
        prod_ind = scale * ind_rate * fr["industry"] if (pop is None or pop >= launch_fraction * col["civ_K"]) else 0.0
        return {"prod": {"life-support": prod_ls, "propellant": prod_prop, "industry": prod_ind},
                "cons": {"life-support": cons_ls, "propellant": 0.0, "industry": 0.0}}
    def civ_cap(col, res, rates):
        if res == "life-support":
            return cap_years_for(res) * rates["cons"][res]
        return cap_years_for(res) * rates["prod"][res]
    def clamp_stock(v, cap):
        return max(0.0, min(cap, v))
    def init_civ_fields(col, pop, drift, launcher):
        col["civ_K"] = site_K(col["sys"])
        col["civ_frac"] = site_frac(col["sys"])
        col["civ_pop"] = pop
        ls_stock = cap_years_for("life-support") * (pop if pop is not None else 0.0) * ls_need
        col["civ_stocks"] = {"life-support": ls_stock, "propellant": 0.0, "industry": 0.0}
        col["civ_last"] = col["arrived"]
        col["decline_cause"] = ""
        col["supplier_loss_pending"] = False
        col["civ_edges"] = {}
        col["civ_D"] = drift
        col["drift_ref"] = origin
        col["schismed"] = False
        col["schism_cause"] = ""
        col["schism_at"] = None
        col["seceded"] = False
        if belief_on:
            col["belief"] = {}
            col["belief_next"] = {}
            col["belief_forks"] = {}
        if norm_on:
            col["norm"] = {}
            col["norm_next"] = {}
            col["norm_forks"] = {}
        if launcher is None:
            col["origin_id"] = col["sys"]
            col["origin_via"] = ""
            col["lineage"] = []
        else:
            col["origin_id"] = launcher["origin_id"]
            col["origin_via"] = launcher["origin_via"]
            col["lineage"] = list(launcher["lineage"]) + [launcher["sys"]]
        col["last_launch"] = None
        col["refused_transfers"] = set()
        col["refused_launches"] = set()
        col["norm_refused_launches"] = set()
        col["civ_rates"] = None
        col["civ_coverage"] = None
        col["civ_dt"] = None
        col["latent_sender"] = {}
    def route_distances(src_sys):
        dist = {src_sys: 0.0}
        pq = [(0.0, src_sys)]
        while pq:
            du, u = heapq.heappop(pq)
            if du > dist.get(u, math.inf):
                continue
            for v in adjacency.get(u, ()):
                nd = du + sep(u, v)
                if nd < dist.get(v, math.inf):
                    dist[v] = nd
                    heapq.heappush(pq, (nd, v))
        return dist
    def isolation(col):
        if col["sys"] == origin:
            return 0.0
        eff = eff_for(col)
        # Dijkstra with lexicographic (totalDist, totalTravel) cost.
        best = {col["sys"]: (0.0, 0.0)}
        pred = {col["sys"]: None}
        pq = [(0.0, 0.0, col["sys"])]
        while pq:
            du, tu, u = heapq.heappop(pq)
            if (du, tu) != best.get(u):
                continue
            if u == origin:
                break
            for v in sorted(adjacency.get(u, ())):
                w = sep(u, v)
                tt_leg = rnd(travel_time(w, prof, eff["eff_cruise"], float(inp.get("speed_c", 0)))[0])
                nc = (du + w, tu + tt_leg)
                cur = best.get(v)
                if cur is None or nc < cur or (nc == cur and (pred.get(v) is None or u < pred[v])):
                    best[v] = nc
                    pred[v] = u
                    heapq.heappush(pq, (nc[0], nc[1], v))
        if origin not in best:
            return 1.0
        td, ttrav = best[origin]
        return min(1.0, (td + ttrav) / iso_ref_years)
    Ts = inp.get("settlement_lifetime_years")
    Ts_raw = Ts
    start, end = f["start_year"], f["end_year"]
    now = start
    origin_col = dict(sys=origin, parent="", arrived=start, mature=start, next=start, gen=1,
                      expired=False, tech=set(toggles) if tech_on else set(), latent=set(),
                      accrued=0.0, accr_last=None)
    if civ_on:
        # Origin founding init (PINS section 4): pop = K, full LS stock cap.
        init_civ_fields(origin_col, None if pop_free else site_K(origin), 0.0, None)
        origin_col["drift_ref"] = origin
        if belief_on:
            # The origin holds each declared package's root variant from
            # the start (design section 4; root variant naming per the
            # R23 meme slice's recorded alignment).
            for pkg in belief_packages:
                origin_col["belief"][pkg] = {"variant": pkg + "@" + origin,
                                             "issuer": origin, "issuer_drift": 0.0}
                origin_col["belief_next"][pkg] = start
                origin_col["belief_forks"][pkg] = 0
        if norm_on:
            # The origin holds each declared normative package's root
            # variant from the start, at its declared initial adherence
            # (R26 section 6.2: the carriage rule reads a parent's
            # adherence for the issuer too; the declaration supplies
            # it, defaulting to full adherence).
            for decl in norm_packages:
                pid = decl["id"]
                origin_col["norm"][pid] = {"variant": pid + "@" + origin,
                                           "issuer": origin, "issuer_drift": 0.0,
                                           "adherence": decl["initial_adherence"]}
                origin_col["norm_next"][pid] = start
                origin_col["norm_forks"][pid] = 0
    colonies = [origin_col]
    relations = {}
    loop_state = {"changed": False}
    def shared_parentage(ca, cb):
        if ca is None or cb is None:
            return False
        return ca["parent"] == cb["sys"] or cb["parent"] == ca["sys"] or \
            (ca["parent"] != "" and ca["parent"] == cb["parent"])
    def register_contact(a_sys, b_sys, t):
        if not civ_full or a_sys == b_sys:
            return
        key = (a_sys, b_sys) if a_sys < b_sys else (b_sys, a_sys)
        if key in relations:
            return
        init_r = 0.8 if shared_parentage(alive.get(a_sys), alive.get(b_sys)) else 0.4
        relations[key] = {"a": key[0], "b": key[1], "value": init_r, "lastT": t}
    def expire_colony(col, event_at, cause):
        col["expired"] = True
        if alive.get(col["sys"]) is col:
            del alive[col["sys"]]
        col["tech"] = set()
        col["latent"] = set()
        if "latent_sender" in col:
            col["latent_sender"] = {}
        col["accrued"] = 0.0
        col["accr_last"] = None
        if civ_on:
            col["civ_edges"] = {}
        if belief_on:
            col["belief"] = {}
            col["belief_next"] = {}
        if norm_on:
            col["norm"] = {}
            col["norm_next"] = {}
        ev = {"type": "EXPIRE", "colony": col["sys"], "at": event_at}
        if civ_on:
            ev["cause"] = cause
        events.append(ev)
        loop_state["changed"] = True
    alive = {origin: origin_col}
    ever_settled = set()
    last_gen = {origin: 1}
    reserved = set()
    pending = []
    transfers = []
    belief_signals = []
    belief_rejected = set()
    norm_signals = []
    norm_rejected = set()
    adjacency = {}
    events = []
    warnings = []
    def colony_order():
        return sorted(colonies, key=lambda c: (c["sys"], c["gen"]))
    def excluded(col, node):
        return (node == "longevity" and "mind-uploading" in col["tech"]) or \
               (node == "mind-uploading" and "longevity" in col["tech"])
    def send_tech(col, node, t):
        for nb in sorted(adjacency.get(col["sys"], ())):
            if alive.get(nb) is None:
                continue
            events.append({"type": "TECH_SEND", "from": col["sys"], "to": nb, "node": node, "depart": t})
            transfers.append({"from": col["sys"], "to": nb, "node": node,
                              "arrive": rnd(t + sep(col["sys"], nb)), "sender_col": col})
            register_contact(col["sys"], nb, t)
    # ---- R28 regression & recovery validation ----
    reg_mode = inp.get("regression_mode") or "off"
    if reg_mode not in ("off", "on"):
        raise ValueError(f"bad regression_mode: {reg_mode}")
    regression_on = reg_mode == "on"
    if regression_on and not civ_full:
        raise ValueError("regression_mode on requires civ_mode full")
    if not regression_on and (inp.get("remnants_enabled") is not None or inp.get("upkeep_scale") is not None):
        raise ValueError("remnants_enabled and upkeep_scale require regression_mode on")
    remnants_enabled = True if inp.get("remnants_enabled") is None else bool(inp["remnants_enabled"])
    upkeep_scale = 1.0 if inp.get("upkeep_scale") is None else float(inp["upkeep_scale"])
    if not math.isfinite(upkeep_scale) or upkeep_scale < 0.0:
        raise ValueError("invalid upkeep_scale")
    REG_SPECS = {
        "hibernation-torpor":       ("population", 1.0, 500.0),
        "closed-loop-ecosystem":    ("population", 1.5, 500.0),
        "artificial-gravity":       ("industry", 2.0, 0.0),
        "ectogenesis":              ("industry", 3.0, 0.0),
        "ai-childrearing":          ("industry", 4.0, 0.0),
        "genome-vault-synthesis":   ("vault", 2.0, 0.0),
        "radiation-hardening":      ("population", 3.0, 2000.0),
        "directed-panspermia":      ("industry", 6.5, 0.0),
        "synbio-bootstrap":         ("industry", 7.0, 0.0),
        "longevity":                ("population", 4.0, 2000.0),
        "self-repairing-materials": ("fab", 9.0, 0.0),
        "mind-uploading":           ("fab", 15.0, 0.0),
        "inertial-damping":         ("industry", 50.0, 0.0),
    }
    REMNANT_MIN_POP = 200.0
    REMNANT_COST_FRACTION = 0.25

    def gain_node(col, node, cause, t, sender_col=None):
        if node in col["tech"]:
            return False
        orig_cause = cause
        if regression_on and node in col.setdefault("lapsed", set()):
            cause = "recovery"
            col["lapsed"].discard(node)
            col.setdefault("remnants", set()).discard(node)
        col["tech"].add(node)
        col["latent"].discard(node)
        if "latent_sender" in col:
            col["latent_sender"].pop(node, None)
        events.append({"type": "TECH_UNLOCK", "colony": col["sys"], "node": node, "cause": cause, "at": t})
        loop_state["changed"] = True
        if regression_on and col.get("reg_active"):
            if all(p in col["tech"] for p in col.get("reg_preset", ())):
                col["reg_active"] = False
                col["reg_recov_yr"] = t
        if civ_full and orig_cause == "transfer" and sender_col is not None:
            # Contact pull (PINS section 6 (1b)).
            if sender_col.get("civ_D") is not None and col.get("civ_D") is not None \
                    and sender_col["civ_D"] < col["civ_D"]:
                col["civ_D"] = rnd(max(0.0, col["civ_D"] - contact_pull))
        send_tech(col, node, t)
        return True
    def eff_cost(col, node):
        cost = node_by_id[node]["cost_research_points"]
        if regression_on and node in col.get("remnants", ()):
            cost *= REMNANT_COST_FRACTION
        if inp["tech_jitter"]:
            cost *= 0.5 + jitter_u(int(inp["scenario_seed"]), col["sys"], node)
        return cost
    def pick_target(col):
        avail = set()
        rems = col.get("remnants", ())
        for nd in profs["tech_tree"]["nodes"]:
            nid = nd["id"]
            if nd["tier"] not in tiers_enabled or nid in col["tech"] or nid in col["latent"] or excluded(col, nid):
                continue
            if all((p in col["tech"] or (regression_on and nid in rems and p in rems)) for p in nd["prerequisites"]):
                avail.add(nid)
        for pid in inp["research_priority"]:
            if pid in avail:
                return pid
        if not avail:
            return None
        return min(avail, key=lambda nid: (eff_cost(col, nid), nid))
    rr = inp.get("research_rate")
    research_rate = 1.0 if rr is None else float(rr)
    mult = profs["tech_tree"]["research"]["payload_multipliers"].get(pay["id"])
    accrual_rate = research_rate * (1.0 if mult is None else mult)
    scheds = []
    if tech_on and sched_on:
        for se in inp["scheduled_unlocks"]:
            scheds.append({"node": se["node"], "year": float(se["year"]), "scope": se["scope"], "done": False})
        scheds.sort(key=lambda s: (s["year"], s["node"], s["scope"]))
    def best_launch():
        options = []
        for c in colonies:
            if c["expired"]:
                continue
            if not inp["branching"] and c["sys"] != origin:
                continue
            eff, okc = can_launch(c)
            if not okc:
                continue
            dep = max(c["mature"], c["next"], now)
            if Ts is not None and not (dep - c["arrived"] < Ts):
                continue
            for dst in byid:
                if dst in alive or dst in reserved:
                    continue
                d = sep(c["sys"], dst)
                if d < 1e-9 or d > f["max_leg_ly"] + 1e-9:
                    continue
                tt_raw, _, _ = travel_time(d, prof, eff["eff_cruise"], float(inp.get("speed_c", 0)))
                tt = rnd(tt_raw)
                if eff["transit_cap"] is not None and tt > eff["transit_cap"]:
                    continue
                arr = rnd(dep + tt)
                if arr <= end:
                    options.append((dep, arr, c["sys"], dst, c, eff))
        if not options:
            return None
        dep, arr, src, dst, c, eff = min(options, key=lambda o: (o[0], o[1], o[2], o[3]))
        return (dep, arr, src, dst, c, eff)
    def civ_candidates():
        # PINS section 7 enumeration for civOn: filters (a) all colonies are
        # candidate launchers, (b) K == 0 destinations skipped, (c) the
        # depart-window check uses effective Ts. Gates and refusals are
        # ignored here (they are applied only at execution, step (6)).
        options = []
        for c in colonies:
            if c["expired"]:
                continue
            eff, okc = can_launch(c)
            if not okc:
                continue
            dep = max(c["mature"], c["next"], now)
            ets = eff_ts(c)
            if ets is not None and not (dep - c["arrived"] < ets):
                continue
            for dst in byid:
                if dst in alive or dst in reserved:
                    continue
                if site_K(dst) == 0:
                    continue
                d = sep(c["sys"], dst)
                if d < 1e-9 or d > f["max_leg_ly"] + 1e-9:
                    continue
                tt_raw, _, _ = travel_time(d, prof, eff["eff_cruise"], float(inp.get("speed_c", 0)))
                tt = rnd(tt_raw)
                if eff["transit_cap"] is not None and tt > eff["transit_cap"]:
                    continue
                arr = rnd(dep + tt)
                if arr <= end:
                    options.append((dep, arr, c["sys"], dst, c, eff))
        options.sort(key=lambda o: (o[0], o[1], o[2], o[3]))
        return options
    def leg_cost(src_sys, dst_sys):
        return rnd(100.0 * sep(src_sys, dst_sys) / 11.0)
    def void_sched(ss):
        warnings.append("SCHEDULED_VOID %s year=%.6f scope=%s" % (ss["node"], ss["year"], ss["scope"]))
        ss["done"] = True
    def apply_sched(ss, t):
        node = ss["node"]
        if ss["scope"] == "origin":
            c = alive.get(origin)
            if c is None:
                void_sched(ss)
                return
            if t < c["mature"]:
                return
            if node in c["tech"]:
                ss["done"] = True
                return
            if excluded(c, node):
                void_sched(ss)
                return
            gain_node(c, node, "scheduled", t)
            ss["done"] = True
        elif ss["scope"] == "all-mature":
            for c in colony_order():
                if c["arrived"] > ss["year"] or c["mature"] > ss["year"]:
                    continue
                if Ts is not None and c["arrived"] + Ts <= ss["year"]:
                    continue
                if c["expired"] or node in c["tech"] or excluded(c, node):
                    continue
                gain_node(c, node, "scheduled", t)
            ss["done"] = True
        else:
            cid = ss["scope"][len("colony:"):]
            c = alive.get(cid)
            if c is not None:
                if t < c["mature"]:
                    return
                if node in c["tech"]:
                    ss["done"] = True
                    return
                if excluded(c, node):
                    void_sched(ss)
                    return
                gain_node(c, node, "scheduled", t)
                ss["done"] = True
                return
            if any(cc["sys"] == cid for cc in colonies):
                void_sched(ss)
    def execute_launch(best, civ_info=None):
        dep, arr, src, dst, srccol, eff = best
        srccol["next"] = rnd(dep + f["launch_interval_years"])
        d = sep(src, dst)
        tt_raw, crew, has_crew = travel_time(d, prof, eff["eff_cruise"], float(inp.get("speed_c", 0)))
        tt = rnd(tt_raw)
        loop_state["changed"] = True
        if civ_on and civ_info is not None:
            # PINS section 7 civ additions: debits and emigration apply to
            # every executed launch, any outcome.
            eff_p0, lcost = civ_info
            srccol["civ_stocks"]["propellant"] = rnd(srccol["civ_stocks"]["propellant"] - lcost)
            srccol["civ_stocks"]["industry"] = rnd(srccol["civ_stocks"]["industry"] - kit_cost)
            if srccol["civ_pop"] is not None:
                srccol["civ_pop"] = rnd(srccol["civ_pop"] - eff_p0)
            srccol["last_launch"] = {"to": dst, "depart": dep}
        ctoggles = srccol["tech"] if tech_on else toggles
        outcome = "SETTLE"
        if prof["decel_mode"] == "none-flyby" and not beam_sail_delivery(pay, ctoggles):
            outcome = "FLYBY"
        if eff["lambda_base"] > 0:
            lam = eff["lambda_base"] * eff["lambda_mult"]
            if pay["id"] == "generation" and prof["id"] not in ("one-g-flip", "legacy-ftl") \
               and "artificial-gravity" not in ctoggles and tt > 10:
                lam *= 2
            p = math.exp(-lam * tt)
            if not (failure_u(int(inp["scenario_seed"]), src, dst, dep) < p):
                outcome = "SHIP_LOST"
        if outcome == "SETTLE":
            mat = rnd(arr + eff["lag"])
            ev = {"type": "SETTLE", "from": src, "to": dst, "depart": dep, "arrive": arr, "mature": mat}
            if has_crew:
                ev["crew_time_years"] = rnd(crew)
            if civ_full and srccol.get("origin_id") is not None and srccol["origin_id"] != origin:
                ev["origin"] = srccol["origin_id"]
                if srccol.get("origin_via") == "secession":
                    ev["via"] = "secession"
            if belief_on and "carriage" in belief_carriers and srccol["belief"]:
                # Ship-borne belief carriage (design section 4 via R23
                # section 3.6): founders are the carriers; the daughter
                # inherits the launcher's variants with issuer and
                # issuer_drift preserved. No admission gate applies.
                ev["belief"] = {pkg: srccol["belief"][pkg]["variant"]
                                for pkg in sorted(srccol["belief"])}
            if norm_on and "carriage" in norm_carriers and srccol["norm"]:
                # Ship-borne normative carriage (R26 section 6.2):
                # practice rides with practitioners — the daughter
                # inherits the launcher's variants AND its adherence
                # at departure, issuer preserved. No admission gate.
                ev["normative"] = {pkg: srccol["norm"][pkg]["variant"]
                                   for pkg in sorted(srccol["norm"])}
            events.append(ev)
            gen = 1 if (dst not in ever_settled and dst != origin) else last_gen.get(dst, 0) + 1
            last_gen[dst] = gen
            nc = dict(sys=dst, parent=src, arrived=arr, mature=mat, next=mat, gen=gen, expired=False,
                      tech=set(srccol["tech"]) if tech_on else set(), latent=set(), accrued=0.0, accr_last=None)
            if civ_on:
                # Daughter founding init (PINS section 4).
                eff_p0 = civ_info[0] if civ_info is not None else None
                i_leg = min(1.0, (d + tt) / iso_ref_years)
                d_drift = max(0.0, min(1.0, rnd(srccol["civ_D"] + drift_rate * i_leg * tt)))
                init_civ_fields(nc, None if pop_free else eff_p0, d_drift, srccol)
                if belief_on and "carriage" in belief_carriers:
                    for pkg in sorted(srccol["belief"]):
                        nc["belief"][pkg] = dict(srccol["belief"][pkg])
                        nc["belief_next"][pkg] = mat
                        nc["belief_forks"][pkg] = 0
                if norm_on and "carriage" in norm_carriers:
                    for pkg in sorted(srccol["norm"]):
                        nc["norm"][pkg] = dict(srccol["norm"][pkg])
                        nc["norm_next"][pkg] = mat
                        nc["norm_forks"][pkg] = 0
            colonies.append(nc)
            alive[dst] = nc
            ever_settled.add(dst)
            adjacency.setdefault(src, set()).add(dst)
            adjacency.setdefault(dst, set()).add(src)
            register_contact(src, dst, dep)
            if tech_on:
                for nid in sorted(nc["tech"]):
                    events.append({"type": "TECH_UNLOCK", "colony": dst, "node": nid, "cause": "inheritance", "at": arr})
        elif outcome == "SHIP_LOST":
            events.append({"type": "SHIP_LOST", "from": src, "to": dst, "depart": dep, "arrive": arr})
            reserved.add(dst)
            pending.append({"from": src, "to": dst, "depart": dep, "arrive": arr})
        else:
            events.append({"type": "FLYBY", "from": src, "to": dst, "depart": dep, "arrive": arr})
            reserved.add(dst)
            pending.append({"from": src, "to": dst, "depart": dep, "arrive": arr})
    # R26 section 6.4 gate test, shared by every receive path: does
    # the receiving colony hold a normative package at or above the
    # gate threshold whose declaration forbids this item (a package id
    # for adoptions, a node id for tech transfers)?
    def norm_forbids(tgt, item):
        if not norm_on:
            return False
        for qpkg, qh in tgt["norm"].items():
            if qh["adherence"] >= norm_gate_thr and item in norm_by_id[qpkg]["forbids"]:
                return True
        return False
    # --- belief transmission machinery (design section 4, over the R23
    # section 3.6 semantics): TRANSMIT at exactly c, RECEIVE at arrival,
    # ADOPT after the adoption lag if admission passes, REJECTED if not.
    # R25 extends section 3.6 admission with the drift gates of section
    # 3.4 case 3 and the section 4 transplant ceiling. A rejected or
    # refused (package, transmitter, receiver) pair is terminal for that
    # transmitter (section 3.6's recorded pair rule, per package).
    def best_belief_transmit():
        if not belief_on or "transmission" not in belief_carriers:
            return None
        options = []
        for c in colonies:
            if c["expired"] or not c["belief"]:
                continue
            if not inp["branching"] and c["sys"] != origin:
                continue
            for pkg in sorted(c["belief"]):
                dep = max(c["belief_next"].get(pkg, now), now)
                for dst_sys in sorted(alive):
                    if dst_sys == c["sys"]:
                        continue
                    if (pkg, c["sys"], dst_sys) in belief_rejected:
                        continue
                    held = alive[dst_sys]["belief"].get(pkg)
                    if held is not None and held["variant"] == c["belief"][pkg]["variant"]:
                        continue
                    d = sep(c["sys"], dst_sys)
                    if d < 1e-9 or d > f["max_leg_ly"] + 1e-9:
                        continue
                    arr = rnd(dep + rnd(d))
                    if arr <= end:
                        options.append((dep, arr, c["sys"], dst_sys, pkg, c))
        if not options:
            return None
        return min(options, key=lambda o: (o[0], o[1], o[2], o[3], o[4]))
    def execute_belief_transmit(best):
        dep, arr, src, dst, pkg, srccol = best
        srccol["belief_next"][pkg] = rnd(dep + f["launch_interval_years"])
        holding = srccol["belief"][pkg]
        events.append({"type": "TRANSMIT", "from": src, "to": dst, "depart": dep,
                       "package": pkg, "variant": holding["variant"], "kind": "belief"})
        belief_signals.append({"from": src, "to": dst, "depart": dep, "arrive": arr,
                               "package": pkg, "variant": holding["variant"],
                               "issuer": holding["issuer"],
                               "issuer_drift": holding["issuer_drift"],
                               "sender_col": srccol})
        register_contact(src, dst, dep)
        loop_state["changed"] = True
    def process_belief_receive(sg, t):
        frm, to, pkg = sg["from"], sg["to"], sg["package"]
        arr = sg["arrive"]
        events.append({"type": "RECEIVE", "from": frm, "to": to, "depart": sg["depart"],
                       "arrive": arr, "package": pkg, "variant": sg["variant"],
                       "kind": "belief"})
        loop_state["changed"] = True
        register_contact(to, frm, t)
        tgt = alive.get(to)
        sender_col = sg["sender_col"]
        # Contact pull (section 3.1): a belief RECEIVE from a colony of
        # lower drift reduces the receiver's D, floor 0.
        if tgt is not None and sender_col["civ_D"] < tgt["civ_D"]:
            tgt["civ_D"] = rnd(max(0.0, tgt["civ_D"] - contact_pull))
        def rejected(gate):
            events.append({"type": "REJECTED", "from": frm, "to": to,
                           "depart": sg["depart"], "arrive": arr, "gate": gate,
                           "package": pkg, "variant": sg["variant"], "kind": "belief"})
            belief_rejected.add((pkg, frm, to))
            loop_state["changed"] = True
        def refused(reason, gate):
            # REFUSE is the colony's act (section 3.4 case 3), emitted
            # once per (package, sender, receiver) pair — the refusal
            # stands, as with case 2's once-per-pair rule; REJECTED is
            # the section 3.6 bookkeeping it rides alongside, recorded
            # per signal (signals already in flight are not recalled).
            if (pkg, frm, to) not in belief_rejected:
                emit_civ({"type": "REFUSE", "colony": to, "refused": "adoption",
                          "from": frm, "at": t, "reason": reason})
            rejected(gate)
        if tgt is None:
            rejected("no-receiver")
            return
        held = tgt["belief"].get(pkg)
        if held is not None:
            if held["variant"] == sg["variant"]:
                return  # already holds this variant: RECEIVE only
            # Section 3.4 case 3a: an incompatible variant is held. A
            # held variant is never displaced by broadcast (the section
            # 3.6 holding rule: adoption is for colonies holding no
            # variant of the package); past belief_tolerance the colony
            # actively refuses (REFUSE + REJECTED), below it the
            # broadcast is received and not adopted.
            if abs(tgt["civ_D"] - sender_col["civ_D"]) > belief_tolerance:
                refused("belief", "belief-incompatible")
            return
        else:
            # R26 section 6.4: a held normative package whose content
            # forbids this package refuses its adoption on stated
            # ethical grounds, ahead of the drift gates — the refusal
            # is a property of the receiver's commitments, not of the
            # geometry.
            if norm_forbids(tgt, pkg):
                refused("normative", "normative-forbidden")
                return
            # Section 4 transplant ceiling (gap to the variant's
            # issuer), then section 3.4 case 3b (gap to the sender).
            if abs(tgt["civ_D"] - sg["issuer_drift"]) >= retention_limit:
                refused("drift", "retention-ceiling")
                return
            if abs(tgt["civ_D"] - sender_col["civ_D"]) > belief_tolerance:
                refused("drift", "belief-tolerance")
                return
        if capability_u(int(inp["scenario_seed"]), to) >= receiver_capability:
            rejected("receiver-capability")
            return
        adopt = rnd(arr + f["maturation_years"])
        events.append({"type": "ADOPT", "from": frm, "to": to, "depart": sg["depart"],
                       "arrive": arr, "at": adopt, "package": pkg,
                       "variant": sg["variant"], "kind": "belief"})
        tgt["belief"][pkg] = {"variant": sg["variant"], "issuer": sg["issuer"],
                              "issuer_drift": sg["issuer_drift"]}
        tgt["belief_next"][pkg] = adopt
        if pkg not in tgt["belief_forks"]:
            tgt["belief_forks"][pkg] = 0
    # --- normative transmission machinery (R26 section 6): the section
    # 3.6 carrier semantics unchanged — same selection rule (a holder
    # of the same variant is never a target), same drift gates, same
    # capability admission — with the section 6.2 adherence state on
    # top: adoption by transmission sets a0 = codification; a
    # reception by a same-variant holder (an in-flight signal sent
    # before the receiver adopted) steps the receiver's adherence
    # toward the sender's departure adherence by adherence_contact_
    # step, never overshooting. No draws are added (section 7.2).
    def best_norm_transmit():
        if not norm_on or "transmission" not in norm_carriers:
            return None
        options = []
        for c in colonies:
            if c["expired"] or not c["norm"]:
                continue
            if not inp["branching"] and c["sys"] != origin:
                continue
            for pkg in sorted(c["norm"]):
                dep = max(c["norm_next"].get(pkg, now), now)
                for dst_sys in sorted(alive):
                    if dst_sys == c["sys"]:
                        continue
                    if (pkg, c["sys"], dst_sys) in norm_rejected:
                        continue
                    held = alive[dst_sys]["norm"].get(pkg)
                    if held is not None and held["variant"] == c["norm"][pkg]["variant"]:
                        continue
                    d = sep(c["sys"], dst_sys)
                    if d < 1e-9 or d > f["max_leg_ly"] + 1e-9:
                        continue
                    arr = rnd(dep + rnd(d))
                    if arr <= end:
                        options.append((dep, arr, c["sys"], dst_sys, pkg, c))
        if not options:
            return None
        return min(options, key=lambda o: (o[0], o[1], o[2], o[3], o[4]))
    def execute_norm_transmit(best):
        dep, arr, src, dst, pkg, srccol = best
        srccol["norm_next"][pkg] = rnd(dep + f["launch_interval_years"])
        holding = srccol["norm"][pkg]
        events.append({"type": "TRANSMIT", "from": src, "to": dst, "depart": dep,
                       "package": pkg, "variant": holding["variant"], "kind": "normative"})
        norm_signals.append({"from": src, "to": dst, "depart": dep, "arrive": arr,
                             "package": pkg, "variant": holding["variant"],
                             "issuer": holding["issuer"],
                             "issuer_drift": holding["issuer_drift"],
                             "sender_adherence": holding["adherence"],
                             "sender_col": srccol})
        register_contact(src, dst, dep)
        loop_state["changed"] = True
    def process_norm_receive(sg, t):
        frm, to, pkg = sg["from"], sg["to"], sg["package"]
        arr = sg["arrive"]
        events.append({"type": "RECEIVE", "from": frm, "to": to, "depart": sg["depart"],
                       "arrive": arr, "package": pkg, "variant": sg["variant"],
                       "kind": "normative"})
        loop_state["changed"] = True
        register_contact(to, frm, t)
        tgt = alive.get(to)
        sender_col = sg["sender_col"]
        # Contact pull (section 3.1): a meme RECEIVE from a colony of
        # lower drift reduces the receiver's D, floor 0 — normative
        # traffic is meme traffic for contact purposes.
        if tgt is not None and sender_col["civ_D"] < tgt["civ_D"]:
            tgt["civ_D"] = rnd(max(0.0, tgt["civ_D"] - contact_pull))
        def rejected(gate):
            events.append({"type": "REJECTED", "from": frm, "to": to,
                           "depart": sg["depart"], "arrive": arr, "gate": gate,
                           "package": pkg, "variant": sg["variant"], "kind": "normative"})
            norm_rejected.add((pkg, frm, to))
            loop_state["changed"] = True
        def refused(reason, gate):
            if (pkg, frm, to) not in norm_rejected:
                emit_civ({"type": "REFUSE", "colony": to, "refused": "adoption",
                          "from": frm, "at": t, "reason": reason})
            rejected(gate)
        if tgt is None:
            rejected("no-receiver")
            return
        held = tgt["norm"].get(pkg)
        if held is not None:
            if held["variant"] == sg["variant"]:
                # Section 6.2 contact step: the sender's practice, as
                # embodied in the transmission at departure, pulls the
                # receiver's adherence toward it by one step.
                delta = sg["sender_adherence"] - held["adherence"]
                if delta != 0:
                    step = min(adherence_step, abs(delta))
                    held["adherence"] = rnd(held["adherence"] +
                                            (step if delta > 0 else -step))
                    loop_state["changed"] = True
                return
            # Section 3.4 case 3a, as for belief: a held variant is
            # never displaced by broadcast; past tolerance the colony
            # actively refuses.
            if abs(tgt["civ_D"] - sender_col["civ_D"]) > belief_tolerance:
                refused("belief", "belief-incompatible")
            return
        else:
            # Section 6.4 forbids gate first (the receiver's own
            # commitments), then the section 4 ceiling and case 3b.
            if norm_forbids(tgt, pkg):
                refused("normative", "normative-forbidden")
                return
            if abs(tgt["civ_D"] - sg["issuer_drift"]) >= retention_limit:
                refused("drift", "retention-ceiling")
                return
            if abs(tgt["civ_D"] - sender_col["civ_D"]) > belief_tolerance:
                refused("drift", "belief-tolerance")
                return
        if capability_u(int(inp["scenario_seed"]), to) >= receiver_capability:
            rejected("receiver-capability")
            return
        adopt = rnd(arr + f["maturation_years"])
        # Section 6.2: adoption by transmission sets initial adherence
        # a0 = codification — the written part is what a signal can
        # carry. The ADOPT event gains the adherence field (R26
        # carriers.json, event delta for section 6.2).
        a0 = norm_by_id[pkg]["codification"]
        events.append({"type": "ADOPT", "from": frm, "to": to, "depart": sg["depart"],
                       "arrive": arr, "at": adopt, "package": pkg,
                       "variant": sg["variant"], "kind": "normative",
                       "adherence": a0})
        tgt["norm"][pkg] = {"variant": sg["variant"], "issuer": sg["issuer"],
                            "issuer_drift": sg["issuer_drift"], "adherence": a0}
        tgt["norm_next"][pkg] = adopt
        if pkg not in tgt["norm_forks"]:
            tgt["norm_forks"][pkg] = 0
    # --- civ step machinery (PINS sections 5 and 6) ---
    civ_state = {"processed": set()}
    def emit_civ(ev):
        events.append(ev)
        loop_state["changed"] = True
    def decline_delta_of(col):
        cause = col["decline_cause"]
        if cause == "overshoot":
            if col["civ_K"] == 0:
                return 0.1
            return 0.1 * (col["civ_pop"] / col["civ_K"] - 1)
        if cause in decline_delta:
            return float(decline_delta[cause])
        return 0.0
    def relations_target(ca, cb):
        comp = 0.0
        for res in RESOURCE_ORDER:
            ea = ca["civ_edges"].get(res)
            if ea is not None and ea == cb["civ_edges"].get(res):
                comp = 0.3
                break
        if comp == 0.0:
            la, lb = ca["last_launch"], cb["last_launch"]
            if la is not None and lb is not None and la["to"] == lb["to"] and \
                    abs(la["depart"] - lb["depart"]) <= f["launch_interval_years"]:
                comp = 0.3
        kin = 0.0
        if abs(ca["civ_D"] - cb["civ_D"]) <= 0.5 and shared_parentage(ca, cb):
            kin = 0.2
        belief_term = 0.0
        if belief_on:
            # Section 3.2 belief term, per package: +0.2 for the same
            # variant, -0.4 for incompatible variants of one package,
            # 0 when either colony does not hold the package. Summed
            # over packages (single-package scenarios are unaffected).
            for pkg in sorted(set(ca["belief"]) | set(cb["belief"])):
                ha = ca["belief"].get(pkg)
                hb = cb["belief"].get(pkg)
                if ha is not None and hb is not None:
                    belief_term += 0.2 if ha["variant"] == hb["variant"] else -0.4
        if norm_on:
            # R26 section 6.5: a normative variant IS a belief variant
            # for relations purposes — the same unweighted term, summed
            # over normative packages (adherence weighting deferred by
            # the design, section 9).
            for pkg in sorted(set(ca["norm"]) | set(cb["norm"])):
                ha = ca["norm"].get(pkg)
                hb = cb["norm"].get(pkg)
                if ha is not None and hb is not None:
                    belief_term += 0.2 if ha["variant"] == hb["variant"] else -0.4
        return max(-1.0, min(1.0, 0.8 - 1.6 * abs(ca["civ_D"] - cb["civ_D"]) - comp + kin + belief_term))
    def pair_key(a_sys, b_sys):
        return (a_sys, b_sys) if a_sys < b_sys else (b_sys, a_sys)
    def best_supplier(col, res):
        dists = route_distances(col["sys"])
        best_sys, best_key = None, None
        for s2 in colony_order():
            if s2 is col or id(s2) not in civ_state["processed"] or s2["expired"]:
                continue
            r2 = s2["civ_rates"]
            if r2["prod"][res] > r2["cons"][res] and s2["civ_stocks"][res] > 0:
                dd = dists.get(s2["sys"])
                if dd is None:
                    continue
                key = (dd, s2["sys"])
                if best_key is None or key < best_key:
                    best_key, best_sys = key, s2["sys"]
        return best_sys
    def form_depend(col, supplier_sys, res, t):
        col["civ_edges"][res] = supplier_sys
        emit_civ({"type": "DEPEND", "colony": col["sys"], "supplier": supplier_sys,
                  "resource": res, "at": t})
        register_contact(col["sys"], supplier_sys, t)
        if res == "life-support":
            col["supplier_loss_pending"] = False
    def civ_step(t):
        processed = set()
        civ_state["processed"] = processed
        # (3a) rates, population advance, own stock update
        for c in colony_order():
            if c["expired"] or c["arrived"] > t:
                c["civ_rates"] = None
                c["civ_coverage"] = None
                c["civ_dt"] = None
                continue
            dt = t - c["civ_last"]
            if dt < 0:
                dt = 0.0
            rates = civ_rates(c)
            c["civ_rates"] = rates
            if dt > 0 or c["civ_coverage"] is None:
                # Coverage scratch is refreshed only on a real advance:
                # a zero-dt repeat step transfers nothing, and zeroing
                # the scratch there makes W4 fire a bump micro-step on
                # every repeat (Zeno churn). The last real step's
                # coverage remains the estimate.
                c["civ_coverage"] = {res: 0.0 for res in RESOURCE_ORDER}
            c["civ_dt"] = dt
            processed.add(id(c))
            pop = c["civ_pop"]
            if pop is not None:
                if c["decline_cause"] != "":
                    c["civ_pop"] = rnd(pop * math.exp(-decline_delta_of(c) * dt))
                elif pop < c["civ_K"]:
                    if pop > 0 and c["civ_K"] > 0:
                        c["civ_pop"] = rnd(c["civ_K"] / (1 + (c["civ_K"] / pop - 1) * math.exp(-growth_r * dt)))
                elif pop > c["civ_K"]:
                    c["civ_pop"] = rnd(c["civ_K"] + (pop - c["civ_K"]) * math.exp(-growth_r * dt))
            for res in RESOURCE_ORDER:
                new_stock = rnd(c["civ_stocks"][res] + (rates["prod"][res] - rates["cons"][res]) * dt)
                c["civ_stocks"][res] = clamp_stock(new_stock, civ_cap(c, res, rates))
            c["civ_last"] = t
        # (3b) import transfers over edges as of step start
        snapshot = {id(c): dict(c["civ_edges"]) for c in colonies if civ_on}
        budgets = {}
        for res in RESOURCE_ORDER:
            for d in colony_order():
                if id(d) not in processed:
                    continue
                s_sys = snapshot.get(id(d), {}).get(res)
                if s_sys is None:
                    continue
                s_col = alive.get(s_sys)
                if s_col is None or id(s_col) not in processed:
                    continue
                deficit = d["civ_rates"]["cons"][res] - d["civ_rates"]["prod"][res]
                if deficit <= 0:
                    continue
                dt_d = d["civ_dt"]
                if dt_d == 0:
                    continue
                bkey = (res, s_sys)
                if bkey not in budgets:
                    budgets[bkey] = max(0.0, s_col["civ_rates"]["prod"][res] - s_col["civ_rates"]["cons"][res]) * dt_d \
                        + s_col["civ_stocks"][res]
                cov = min(deficit, budgets[bkey] / dt_d)
                if cov <= 0:
                    continue
                amt = cov * dt_d
                d["civ_stocks"][res] = clamp_stock(rnd(d["civ_stocks"][res] + amt), civ_cap(d, res, d["civ_rates"]))
                s_col["civ_stocks"][res] = clamp_stock(rnd(s_col["civ_stocks"][res] - amt), civ_cap(s_col, res, s_col["civ_rates"]))
                budgets[bkey] -= amt
                d["civ_coverage"][res] = cov
        # (3c) dependency re-selection
        for c in colony_order():
            if id(c) not in processed:
                continue
            for res in RESOURCE_ORDER:
                e = c["civ_edges"].get(res)
                deficit = c["civ_rates"]["prod"][res] < c["civ_rates"]["cons"][res]
                s_alive = alive.get(e) if e is not None else None
                if e is not None and s_alive is None:
                    emit_civ({"type": "DEPEND_LOST", "colony": c["sys"], "supplier": e,
                              "resource": res, "at": t, "cause": "supplier-expired"})
                    del c["civ_edges"][res]
                    if res == "life-support":
                        c["supplier_loss_pending"] = True
                    if deficit:
                        b = best_supplier(c, res)
                        if b is not None:
                            form_depend(c, b, res, t)
                elif e is not None:
                    if not deficit:
                        del c["civ_edges"][res]
                    else:
                        b = best_supplier(c, res)
                        if b is None:
                            emit_civ({"type": "DEPEND_LOST", "colony": c["sys"], "supplier": e,
                                      "resource": res, "at": t, "cause": "no-source"})
                            del c["civ_edges"][res]
                        elif b != e:
                            form_depend(c, b, res, t)
                elif deficit:
                    b = best_supplier(c, res)
                    if b is not None:
                        form_depend(c, b, res, t)
        # (3d) decline evaluation, fixed point
        while True:
            progress = False
            for c in colony_order():
                if c["expired"] or c["arrived"] > t or c["civ_pop"] is None or id(c) not in processed:
                    continue
                rates = c["civ_rates"]
                net_ls = rates["prod"]["life-support"] + c["civ_coverage"]["life-support"] - rates["cons"]["life-support"]
                if c["decline_cause"] == "":
                    driver = None
                    if c["supplier_loss_pending"] and "life-support" not in c["civ_edges"] \
                            and c["civ_stocks"]["life-support"] == 0 and net_ls < 0:
                        driver = "supplier-loss"
                    elif c["civ_stocks"]["life-support"] == 0 and net_ls < 0:
                        driver = "starvation"
                    elif c["civ_pop"] > overshoot_factor * c["civ_K"]:
                        driver = "overshoot"
                    if driver is not None:
                        c["decline_cause"] = driver
                        emit_civ({"type": "DECLINE", "colony": c["sys"], "at": t, "cause": driver})
                        progress = True
                if c["decline_cause"] != "":
                    if c["civ_pop"] < p_min:
                        recorded = c["decline_cause"]
                        this_sys = c["sys"]
                        expire_colony(c, t, recorded)
                        for d in colony_order():
                            if d["expired"]:
                                continue
                            for res in [r for r in RESOURCE_ORDER if d["civ_edges"].get(r) == this_sys]:
                                emit_civ({"type": "DEPEND_LOST", "colony": d["sys"], "supplier": this_sys,
                                          "resource": res, "at": t, "cause": "supplier-expired"})
                                del d["civ_edges"][res]
                                if res == "life-support":
                                    d["supplier_loss_pending"] = True
                                if id(d) in processed and \
                                        d["civ_rates"]["prod"][res] < d["civ_rates"]["cons"][res]:
                                    b = best_supplier(d, res)
                                    if b is not None:
                                        form_depend(d, b, res, t)
                        progress = True
                    else:
                        cleared = False
                        if c["decline_cause"] in ("supplier-loss", "starvation"):
                            cleared = not (c["civ_stocks"]["life-support"] == 0 and net_ls < 0)
                        elif c["decline_cause"] == "overshoot":
                            cleared = c["civ_pop"] <= overshoot_factor * c["civ_K"]
                        if cleared:
                            c["decline_cause"] = ""
                            emit_civ({"type": "RECOVER", "colony": c["sys"], "at": t})
            if not progress:
                break
        if regression_on:
            def is_lapsable(c, n):
                for held in c["tech"]:
                    if held != n and n in node_by_id[held]["prerequisites"]:
                        return False
                return True
            def basis_fail(c, n):
                sp = REG_SPECS.get(n)
                if sp is None:
                    return ""
                basis, _, min_pop = sp
                if basis == "population" and c["civ_pop"] is not None and c["civ_pop"] < min_pop:
                    return "population"
                return ""
            def has_ancestor_fail(c, n):
                for p in node_by_id[n]["prerequisites"]:
                    if p in c["tech"] and (basis_fail(c, p) != "" or has_ancestor_fail(c, p)):
                        return True
                return False
            def lapse_node(c, n, cause):
                if not c.get("reg_active"):
                    c["reg_active"] = True
                    c["reg_episodes"] = c.get("reg_episodes", 0) + 1
                    c["reg_first_yr"] = t
                    c["reg_recov_yr"] = None
                    c["reg_preset"] = set(c["tech"])
                c["tech"].discard(n)
                lapsed = c.setdefault("lapsed", set())
                lapsed.add(n)
                c["reg_total_lost"] = c.get("reg_total_lost", 0) + 1
                c["reg_max_depth"] = max(c.get("reg_max_depth", 0), len(lapsed))
                rem = bool(remnants_enabled and c["civ_pop"] is not None and c["civ_pop"] >= REMNANT_MIN_POP)
                if rem:
                    c.setdefault("remnants", set()).add(n)
                events.append({"type": "TECH_LOST", "colony": c["sys"], "node": n, "at": t, "cause": cause, "remnant": rem})
            for c in colony_order():
                if c["expired"] or alive.get(c["sys"]) is not c or c["arrived"] > t or c["civ_dt"] is None or c["civ_dt"] <= 0:
                    continue
                if c["mature"] <= t and c["tech"]:
                    while True:
                        direct = [n for n in c["tech"] if is_lapsable(c, n) and basis_fail(c, n) != ""]
                        cascade = [] if direct else [n for n in c["tech"] if is_lapsable(c, n) and has_ancestor_fail(c, n)]
                        cands = direct if direct else cascade
                        if not cands:
                            break
                        pick = min(cands, key=lambda n: (-REG_SPECS[n][1], n))
                        cause = basis_fail(c, pick) if direct else "upkeep"
                        lapse_node(c, pick, cause)
                    sust_rate = c["civ_pop"] * 0.05 * c["civ_frac"]["industry"]
                    upkeep_total = sum(upkeep_scale * REG_SPECS[n][1] for n in c["tech"])
                    if upkeep_total > sust_rate + 1e-12:
                        deficit = upkeep_total - sust_rate
                        draw = deficit * c["civ_dt"]
                        if c["civ_stocks"]["industry"] >= draw - 1e-12:
                            c["civ_stocks"]["industry"] = rnd(max(0.0, c["civ_stocks"]["industry"] - draw))
                        else:
                            c["civ_stocks"]["industry"] = 0.0
                            while upkeep_total > sust_rate + 1e-12 and c["tech"]:
                                cands = [n for n in c["tech"] if is_lapsable(c, n)]
                                if not cands:
                                    break
                                pick = min(cands, key=lambda n: (-REG_SPECS[n][1], n))
                                lapse_node(c, pick, "upkeep")
                                upkeep_total -= upkeep_scale * REG_SPECS[pick][1]
                rems = c.get("remnants")
                if rems and c["civ_pop"] is not None and c["civ_pop"] < REMNANT_MIN_POP:
                    for n in sorted(rems):
                        rems.discard(n)
                        events.append({"type": "REMNANT_LOST", "colony": c["sys"], "node": n, "at": t, "cause": "population"})
        # (3e) drift accrual (full only)
        if civ_full:
            for c in colony_order():
                if c["expired"] or c["arrived"] > t:
                    continue
                dt = c["civ_dt"]
                if dt is None or dt <= 0:
                    continue
                iso = isolation(c)
                if c["civ_edges"]:
                    iso *= 0.5
                c["civ_D"] = max(0.0, min(1.0, rnd(c["civ_D"] + drift_rate * iso * dt)))
        # (3f) relations relaxation (full only)
        if civ_full:
            for key in sorted(relations.keys()):
                pair = relations[key]
                ca, cb = alive.get(key[0]), alive.get(key[1])
                if ca is None or cb is None:
                    continue
                dt = t - pair["lastT"]
                rstar = relations_target(ca, cb)
                r = pair["value"]
                pair["value"] = max(-1.0, min(1.0, rnd(r + max(-relations_rate * dt,
                                                              min(relations_rate * dt, rstar - r)))))
                pair["lastT"] = t
        # (3g) thresholds (full only): BELIEF_FORK, then SCHISM, then
        # SECEDE, then REFUSE-flag clearing (design section 6 order).
        if civ_full:
            for c in colony_order():
                if c["expired"] or c["arrived"] > t:
                    continue
                if belief_on:
                    for pkg in sorted(c["belief"]):
                        h = c["belief"][pkg]
                        if abs(c["civ_D"] - h["issuer_drift"]) < belief_schism_thr:
                            continue
                        from_variant = h["variant"]
                        issuer_sys = h["issuer"]
                        n = c["belief_forks"].get(pkg, 0) + 1
                        c["belief_forks"][pkg] = n
                        to_variant = pkg + "@" + c["sys"] if n == 1 else \
                            pkg + "@" + c["sys"] + "#" + str(n)
                        c["belief"][pkg] = {"variant": to_variant, "issuer": c["sys"],
                                            "issuer_drift": c["civ_D"]}
                        emit_civ({"type": "BELIEF_FORK", "colony": c["sys"],
                                  "package": pkg, "from_variant": from_variant,
                                  "to_variant": to_variant, "at": t})
                        # A fork in a colony whose variant's issuing
                        # colony still holds the parent variant fires
                        # SCHISM with cause belief at the fork (section
                        # 4); SCHISM fires once per colony (section 3.3).
                        if not c["schismed"]:
                            iss = alive.get(issuer_sys)
                            if iss is not None and \
                                    iss["belief"].get(pkg, {}).get("variant") == from_variant:
                                c["schismed"] = True
                                c["schism_cause"] = "belief"
                                c["schism_at"] = t
                                c["drift_ref"] = c["sys"]
                                emit_civ({"type": "SCHISM", "colony": c["sys"], "at": t,
                                          "cause": "belief", "drift": c["civ_D"]})
                if norm_on:
                    # R26 section 6.3: a normative package forks
                    # exactly as a belief package does, with one
                    # addition — for codification > 0 the fork records
                    # text_version, the identifier of the codified
                    # text the fork revises (the parent variant id: a
                    # schism with a paper trail). The forked holding
                    # keeps the colony's adherence to the parent
                    # variant (section 6.2).
                    for pkg in sorted(c["norm"]):
                        h = c["norm"][pkg]
                        if abs(c["civ_D"] - h["issuer_drift"]) < belief_schism_thr:
                            continue
                        from_variant = h["variant"]
                        issuer_sys = h["issuer"]
                        n = c["norm_forks"].get(pkg, 0) + 1
                        c["norm_forks"][pkg] = n
                        to_variant = pkg + "@" + c["sys"] if n == 1 else \
                            pkg + "@" + c["sys"] + "#" + str(n)
                        c["norm"][pkg] = {"variant": to_variant, "issuer": c["sys"],
                                          "issuer_drift": c["civ_D"],
                                          "adherence": h["adherence"]}
                        fev = {"type": "BELIEF_FORK", "colony": c["sys"],
                               "package": pkg, "from_variant": from_variant,
                               "to_variant": to_variant, "at": t}
                        if norm_by_id[pkg]["codification"] > 0:
                            fev["text_version"] = from_variant
                        emit_civ(fev)
                        if not c["schismed"]:
                            iss = alive.get(issuer_sys)
                            if iss is not None and \
                                    iss["norm"].get(pkg, {}).get("variant") == from_variant:
                                c["schismed"] = True
                                c["schism_cause"] = "belief"
                                c["schism_at"] = t
                                c["drift_ref"] = c["sys"]
                                emit_civ({"type": "SCHISM", "colony": c["sys"], "at": t,
                                          "cause": "belief", "drift": c["civ_D"]})
                if not c["schismed"] and c["civ_D"] >= float(civ_thresholds["schism"]):
                    c["schismed"] = True
                    c["schism_cause"] = "drift"
                    c["schism_at"] = t
                    c["drift_ref"] = c["sys"]
                    emit_civ({"type": "SCHISM", "colony": c["sys"], "at": t,
                              "cause": "drift", "drift": c["civ_D"]})
                if not c["seceded"]:
                    drift_ok = c["civ_D"] >= float(civ_thresholds["secede"])
                    rel_ok = False
                    if c["sys"] != origin and alive.get(origin) is not None:
                        pair = relations.get(pair_key(c["sys"], origin))
                        if pair is not None and pair["value"] <= float(civ_thresholds["secede_relations"]):
                            rel_ok = True
                    secede_cause = None
                    if drift_ok or rel_ok:
                        # Section 3.3 precedence: a belief schism crossed
                        # strictly earlier takes the cause (the secession
                        # is its escalation); same-step ties break in
                        # the order drift, relations, belief.
                        if c["schism_cause"] == "belief" and c["schism_at"] is not None \
                                and c["schism_at"] < t:
                            secede_cause = "belief"
                        elif drift_ok:
                            secede_cause = "drift"
                        elif rel_ok:
                            secede_cause = "relations"
                    if secede_cause is not None:
                        c["seceded"] = True
                        c["origin_id"] = c["sys"]
                        c["origin_via"] = "secession"
                        c["drift_ref"] = c["sys"]
                        emit_civ({"type": "SECEDE", "colony": c["sys"], "new_origin": c["sys"],
                                  "at": t, "cause": secede_cause})
                if c["refused_launches"]:
                    pair = relations.get(pair_key(c["sys"], origin)) if c["sys"] != origin else None
                    if pair is None or alive.get(origin) is None or \
                            pair["value"] > float(civ_thresholds["refuse_launch_relations"]):
                        c["refused_launches"].clear()
    def civ_wakes():
        wakes = []
        if not civ_on:
            return wakes
        all_cands = civ_candidates()
        for c in colony_order():
            if c["expired"] or c["arrived"] > now:
                continue
            rates = civ_rates(c)
            cl = c["civ_last"]
            def add(w):
                w = rnd(w)
                if w <= now:
                    # Knife-edge bump (mirrors Go): a crossing that rounds
                    # to the current ledger time fires one 6dp quantum
                    # later so the crossing is actually stepped over.
                    w = rnd(now + 1e-6)
                if now < w <= end:
                    wakes.append(w)
            pop = c["civ_pop"]
            # W1 gate crossing
            if pop is not None and c["decline_cause"] == "" and growth_r > 0 and c["civ_K"] > 0 \
                    and 0 < pop < launch_fraction * c["civ_K"]:
                denom = (1.0 / launch_fraction - 1.0) if launch_fraction > 0 else 1.0
                arg = (c["civ_K"] / pop - 1) / denom
                if arg > 0:
                    add(cl + (1.0 / growth_r) * math.log(arg))
            # W2 stock sufficiency
            my_cands = [o for o in all_cands if o[4] is c]
            if my_cands:
                cheapest = min(leg_cost(c["sys"], o[3]) for o in my_cands)
                need_p = c["civ_stocks"]["propellant"] < cheapest
                need_i = c["civ_stocks"]["industry"] < kit_cost
                passes = True
                if pop is not None:
                    if pop < launch_fraction * c["civ_K"]:
                        passes = False
                    elif p0_default is None:
                        passes = False
                    else:
                        eff_p0 = min(float(p0_default), 0.1 * pop, pop - p_min)
                        if eff_p0 < p_min:
                            passes = False
                if (need_p or need_i) and passes:
                    if not (need_p and rates["prod"]["propellant"] <= 0) and \
                            not (need_i and rates["prod"]["industry"] <= 0):
                        terms = []
                        if need_p:
                            terms.append((cheapest - c["civ_stocks"]["propellant"]) / rates["prod"]["propellant"])
                        if need_i:
                            terms.append((kit_cost - c["civ_stocks"]["industry"]) / rates["prod"]["industry"])
                        add(cl + max(terms))
            # W3 decline crossing
            if c["decline_cause"] != "" and pop is not None and pop >= p_min:
                delta = decline_delta_of(c)
                if delta > 0:
                    add(cl + math.log(pop / p_min) / delta)
            # W4 LS exhaustion (coverage = last step's scratch coverage)
            if c["decline_cause"] == "" and pop is not None:
                cov_ls = c["civ_coverage"]["life-support"] if c["civ_coverage"] else 0.0
                net = rates["prod"]["life-support"] + cov_ls - rates["cons"]["life-support"]
                if net < 0 and c["civ_stocks"]["life-support"] > 0:
                    add(cl + c["civ_stocks"]["life-support"] / abs(net))
            if civ_full:
                # W5 drift thresholds
                iso = isolation(c)
                if c["civ_edges"]:
                    iso *= 0.5
                a = drift_rate * iso
                if a > 0:
                    cand = []
                    if not c["schismed"] and c["civ_D"] < float(civ_thresholds["schism"]):
                        cand.append(cl + (float(civ_thresholds["schism"]) - c["civ_D"]) / a)
                    if not c["seceded"] and c["civ_D"] < float(civ_thresholds["secede"]):
                        cand.append(cl + (float(civ_thresholds["secede"]) - c["civ_D"]) / a)
                    if cand:
                        add(min(cand))
                # W7 belief fork crossings (design section 4): the next
                # time a held variant's issuer gap reaches belief_schism.
                if belief_on:
                    for pkg in sorted(c["belief"]):
                        h = c["belief"][pkg]
                        if abs(c["civ_D"] - h["issuer_drift"]) >= belief_schism_thr:
                            add(cl + 0.0)
                        elif a > 0 and c["civ_D"] < h["issuer_drift"] + belief_schism_thr:
                            add(cl + (h["issuer_drift"] + belief_schism_thr - c["civ_D"]) / a)
                # W7 for normative holdings (R26 section 6.3): same
                # crossing, same wake.
                if norm_on:
                    for pkg in sorted(c["norm"]):
                        h = c["norm"][pkg]
                        if abs(c["civ_D"] - h["issuer_drift"]) >= belief_schism_thr:
                            add(cl + 0.0)
                        elif a > 0 and c["civ_D"] < h["issuer_drift"] + belief_schism_thr:
                            add(cl + (h["issuer_drift"] + belief_schism_thr - c["civ_D"]) / a)
                # W6 relations secession
                if not c["seceded"] and c["sys"] != origin and alive.get(origin) is not None:
                    pair = relations.get(pair_key(c["sys"], origin))
                    if pair is not None and pair["value"] > float(civ_thresholds["secede_relations"]) and \
                            relations_target(c, alive[origin]) < float(civ_thresholds["secede_relations"]):
                        add(cl + (pair["value"] - float(civ_thresholds["secede_relations"])) / relations_rate)
        return wakes
    force_advance = False
    def loop_signature():
        # Mirrors the Go engine's progress signature: any change in these
        # quantities means the iteration was not a no-op.
        return (len(events), len(colonies), len(pending), len(transfers),
                sum(1 for ss in scheds if ss["done"]), len(alive),
                sum(c["accrued"] + c["next"] for c in colonies))
    for _ in range(1000000):
        loop_state["changed"] = False
        sig_before = loop_signature()
        cand_times = []
        def consider(x):
            if x is None:
                return
            if force_advance and not (x > now):
                return
            cand_times.append(x)
        for s in pending:
            consider(s["arrive"])
        for tr in transfers:
            consider(tr["arrive"])
        for c in colonies:
            if c["expired"]:
                continue
            ets = eff_ts(c) if civ_on else Ts
            if ets is not None:
                et = c["arrived"] + ets
                if et <= end:
                    consider(et)
        if civ_on:
            for c in colonies:
                if not c["expired"] and c["arrived"] > now:
                    consider(c["arrived"])
            for o in civ_candidates():
                consider(o[0])
            best0 = best_launch()
            if best0 is not None:
                consider(best0[0])
            for w in civ_wakes():
                consider(w)
            if belief_on:
                for sg in belief_signals:
                    consider(sg["arrive"])
                bt0 = best_belief_transmit()
                if bt0 is not None:
                    consider(bt0[0])
            if norm_on:
                for sg in norm_signals:
                    consider(sg["arrive"])
                nt0 = best_norm_transmit()
                if nt0 is not None:
                    consider(nt0[0])
        else:
            best0 = best_launch()
            if best0 is not None:
                consider(best0[0])
        for ss in scheds:
            if not ss["done"] and now < ss["year"] <= end:
                consider(ss["year"])
        if not cand_times:
            break
        t = min(cand_times)
        now_advanced = t > now
        if now_advanced:
            now = t
            force_advance = False
        # (1) arrivals: ship releases + belief RECEIVE + TECH_RECEIVE,
        # (from, to, node) order with ship < signal < transfer on ties
        # (stable sort over append order), as R23 section 10.5 step (1).
        arrs = []
        for s in pending:
            if s["arrive"] <= t:
                arrs.append((s["from"], s["to"], "", "ship", s))
        for sg in belief_signals:
            if sg["arrive"] <= t:
                arrs.append((sg["from"], sg["to"], "", "signal", sg))
        for sg in norm_signals:
            if sg["arrive"] <= t:
                arrs.append((sg["from"], sg["to"], "", "normsignal", sg))
        for tr in transfers:
            if tr["arrive"] <= t:
                arrs.append((tr["from"], tr["to"], tr["node"], "transfer", tr))
        arrs.sort(key=lambda a: (a[0], a[1], a[2]))
        if arrs:
            loop_state["changed"] = True
        for frm, to, node, kind, obj in arrs:
            if kind == "ship":
                pending.remove(obj)
                reserved.discard(to)
            elif kind == "signal":
                belief_signals.remove(obj)
                process_belief_receive(obj, t)
            elif kind == "normsignal":
                norm_signals.remove(obj)
                process_norm_receive(obj, t)
            else:
                transfers.remove(obj)
                tgt = alive.get(to)
                if tgt is None:
                    continue
                if civ_full:
                    # R26 section 6.4: a held normative package whose
                    # content forbids this node refuses its transfer
                    # on stated ethical grounds — a content refusal,
                    # evaluated ahead of the relations band, with the
                    # same once-per-(node, sender) standing.
                    if norm_forbids(tgt, node):
                        if (node, frm) not in tgt["refused_transfers"]:
                            emit_civ({"type": "REFUSE", "colony": to, "refused": "transfer",
                                      "from": frm, "at": t, "reason": "normative"})
                            tgt["refused_transfers"].add((node, frm))
                        continue
                    # Transfer refusal (PINS section 6 (1)).
                    pair = relations.get(pair_key(to, frm))
                    if pair is not None and pair["value"] <= float(civ_thresholds["refuse_transfer_relations"]):
                        if (node, frm) not in tgt["refused_transfers"]:
                            emit_civ({"type": "REFUSE", "colony": to, "refused": "transfer",
                                      "from": frm, "at": t, "reason": "relations"})
                            tgt["refused_transfers"].add((node, frm))
                        continue
                events.append({"type": "TECH_RECEIVE", "from": frm, "to": to, "node": node, "arrive": t})
                register_contact(to, frm, t)
                if node not in tgt["tech"]:
                    tgt["latent"].add(node)
                    if civ_on:
                        tgt["latent_sender"][node] = obj.get("sender_col")
        # (1b) latent re-check
        if tech_on:
            changed = True
            while changed:
                changed = False
                for c in colony_order():
                    if c["expired"] or t < c["mature"]:
                        continue
                    for node in sorted(c["latent"]):
                        if node in c["tech"]:
                            c["latent"].discard(node)
                            continue
                        nd = node_by_id[node]
                        if nd["tier"] not in tiers_enabled or excluded(c, node):
                            continue
                        rems = c.get("remnants", ())
                        if not all((p in c["tech"] or (regression_on and node in rems and p in rems)) for p in nd["prerequisites"]):
                            continue
                        sender_col = c.get("latent_sender", {}).get(node) if civ_on else None
                        if civ_full and sender_col is not None and sender_col.get("civ_D") is not None \
                                and abs(c["civ_D"] - sender_col["civ_D"]) > float(civ_thresholds["diffusion_tolerance"]):
                            continue
                        gain_node(c, node, "transfer", t, sender_col)
                        changed = True
        # (2) EXPIRE (effective Ts under civ; shared expire helper)
        for c in colony_order():
            if c["expired"]:
                continue
            ets = eff_ts(c) if civ_on else Ts
            if ets is None:
                continue
            et = c["arrived"] + ets
            if et <= t and et <= end:
                expire_colony(c, et, "lifetime")
        # (3) CIV step
        if civ_on:
            civ_step(t)
        # (4) accrual + emergent unlocks (R23 step (3), civ multiplier)
        if tech_on and emergent_on:
            for c in colony_order():
                if c["expired"] or t < c["mature"]:
                    continue
                base = c["mature"] if c["accr_last"] is None else c["accr_last"]
                if t > base:
                    mult_c = 1.0
                    if civ_on and c["civ_rates"] is not None:
                        if c["decline_cause"] != "":
                            mult_c = 0.5
                        else:
                            rates = c["civ_rates"]
                            bal_ls = rates["prod"]["life-support"] + c["civ_coverage"]["life-support"] \
                                - rates["cons"]["life-support"]
                            if bal_ls >= 0 and rates["prod"]["propellant"] >= 0 and rates["prod"]["industry"] >= 0 \
                                    and (c["civ_pop"] is None or c["civ_pop"] >= 0.75 * c["civ_K"]):
                                mult_c = 1.25
                    c["accrued"] += accrual_rate * mult_c * (t - base)
                c["accr_last"] = t
                tgt = pick_target(c)
                if tgt is not None and c["accrued"] >= eff_cost(c, tgt):
                    c["accrued"] = 0.0
                    gain_node(c, tgt, "emergent", t)
        # (5) scheduled unlocks due
        if tech_on and sched_on:
            for ss in scheds:
                if not ss["done"] and ss["year"] <= t:
                    apply_sched(ss, t)
        # (6) launch selection
        if civ_on:
            for cand in civ_candidates():
                dep_c, arr_c, src_c, dst_c, lcol, eff_c = cand
                if dep_c > t:
                    break
                # Refusal (full only, PINS section 7)
                if civ_full and not inp["branching"] and lcol["sys"] != origin \
                        and lcol["origin_id"] == origin:
                    pair = relations.get(pair_key(lcol["sys"], origin))
                    if pair is not None and pair["value"] <= float(civ_thresholds["refuse_launch_relations"]):
                        if dst_c not in lcol["refused_launches"]:
                            emit_civ({"type": "REFUSE", "colony": lcol["sys"], "refused": "launch",
                                      "from": origin, "at": t, "reason": "relations"})
                            lcol["refused_launches"].add(dst_c)
                        continue
                # R26 section 6.4 planetary-protection gate: a colony
                # holding a protection package at or above the gate
                # threshold will not launch a seed delivery (this
                # engine's panspermia delivery class) to a biosphere
                # the package protects. The REFUSE is the colony's own
                # act (from = the colony itself), recorded once per
                # destination while the gate binds; the marker clears
                # when the gate no longer applies to that destination.
                if civ_full and norm_on and pay["id"] == "seed" and lcol["norm"]:
                    gated = False
                    for qpkg, qh in lcol["norm"].items():
                        if qh["adherence"] >= norm_gate_thr and \
                                dst_c in norm_by_id[qpkg]["protects"]:
                            gated = True
                            break
                    if gated:
                        if dst_c not in lcol["norm_refused_launches"]:
                            emit_civ({"type": "REFUSE", "colony": lcol["sys"],
                                      "refused": "launch", "from": lcol["sys"],
                                      "at": t, "reason": "normative"})
                            lcol["norm_refused_launches"].add(dst_c)
                        continue
                    lcol["norm_refused_launches"].discard(dst_c)
                pop = lcol["civ_pop"]
                if pop is not None and pop < launch_fraction * lcol["civ_K"]:
                    continue
                eff_p0 = None
                if pop is not None:
                    if p0_default is None:
                        continue
                    eff_p0 = min(float(p0_default), 0.1 * pop, pop - p_min)
                    if eff_p0 < p_min:
                        continue
                lcost = leg_cost(src_c, dst_c)
                if lcol["civ_stocks"]["propellant"] < lcost or lcol["civ_stocks"]["industry"] < kit_cost:
                    continue
                execute_launch(cand, (eff_p0, lcost))
                break
            # Belief transmissions execute at the end of launch
            # selection, one per step (design section 4 via R23
            # section 3.6 cadence).
            if belief_on:
                bt = best_belief_transmit()
                if bt is not None and bt[0] <= t:
                    execute_belief_transmit(bt)
            if norm_on:
                nt = best_norm_transmit()
                if nt is not None and nt[0] <= t:
                    execute_norm_transmit(nt)
        else:
            best = best_launch()
            if best is not None and best[0] <= t:
                execute_launch(best)
        # Force-advance bookkeeping (PINS section 5)
        if loop_state["changed"] or now_advanced or loop_signature() != sig_before:
            force_advance = False
        else:
            force_advance = True
    else:
        raise ValueError("iteration cap exceeded")
    ordered = colony_order()
    if civ_on:
        out_col = []
        for c in ordered:
            oc = {"id": c["sys"], "parent": c["parent"], "arrived": c["arrived"], "mature": c["mature"],
                  "generation": c["gen"]}
            if tech_on:
                oc["tech_unlocked"] = sorted(c["tech"])
                oc["research_accrued"] = rnd(c["accrued"])
                if regression_on:
                    oc["tech_remnants"] = sorted(c.get("remnants", ()))
                    oc["tech_lapsed"] = sorted(c.get("lapsed", ()))
                    reg_sum = {
                        "episodes": c.get("reg_episodes", 0),
                        "max_depth": c.get("reg_max_depth", 0),
                        "total_lost": c.get("reg_total_lost", 0),
                    }
                    if c.get("reg_first_yr") is not None:
                        reg_sum["first_lapse_year"] = c["reg_first_yr"]
                    if c.get("reg_recov_yr") is not None:
                        reg_sum["recovered_year"] = c["reg_recov_yr"]
                    oc["regression"] = reg_sum
            oc["population"] = c["civ_pop"]
            oc["capacity"] = c["civ_K"]
            oc["stocks"] = {"life-support": c["civ_stocks"]["life-support"],
                            "propellant": c["civ_stocks"]["propellant"],
                            "industry": c["civ_stocks"]["industry"]}
            if civ_full:
                oc["drift"] = c["civ_D"]
                oc["drift_reference"] = c["drift_ref"]
                oc["origin_id"] = c["origin_id"]
            if belief_on:
                oc["belief"] = {pkg: {"variant": h["variant"], "issuer": h["issuer"],
                                      "issuer_drift": h["issuer_drift"]}
                                for pkg, h in sorted(c["belief"].items())}
            if norm_on:
                oc["normative"] = {pkg: {"variant": h["variant"], "issuer": h["issuer"],
                                         "issuer_drift": h["issuer_drift"],
                                         "adherence": h["adherence"]}
                                   for pkg, h in sorted(c["norm"].items())}
            out_col.append(oc)
        settled = len({s for s in ever_settled if s != origin})
        matured = len({c["sys"] for c in colonies if c["sys"] != origin and c["mature"] <= end})
        deps = []
        for c in ordered:
            if c["expired"]:
                continue
            for res, sup in c["civ_edges"].items():
                deps.append({"colony": c["sys"], "supplier": sup, "resource": res})
        deps.sort(key=lambda d: (d["colony"], d["resource"], d["supplier"]))
        out = {"schema": "public.world-systems.expansion.r25.v1", "branching": inp["branching"],
               "settled": settled, "matured": matured, "colonies": out_col, "events": events,
               "warnings": warnings, "dependencies": deps}
        if civ_full:
            out["relations"] = [{"a": p["a"], "b": p["b"], "value": p["value"]}
                                for _, p in sorted(relations.items())]
        return out
    if global_eff["legacy_mode"] and not tech_on:
        out_col = [{"id": c["sys"], "parent": c["parent"], "arrived": c["arrived"], "mature": c["mature"]} for c in sorted(colonies, key=lambda c: c["sys"])]
        out_ev = [{"from": e["from"], "to": e["to"], "depart": e["depart"], "arrive": e["arrive"], "mature": e["mature"]} for e in events]
        return {"schema": "public.world-systems.expansion.r18.v1", "branching": inp["branching"],
                "settled": len(colonies) - 1,
                "matured": sum(1 for c in colonies if c["sys"] != origin and c["mature"] <= end),
                "colonies": out_col, "events": out_ev}
    if tech_on:
        out_col = [{"id": c["sys"], "parent": c["parent"], "arrived": c["arrived"], "mature": c["mature"],
                    "generation": c["gen"], "tech_unlocked": sorted(c["tech"]),
                    "research_accrued": rnd(c["accrued"])} for c in ordered]
    else:
        out_col = [{"id": c["sys"], "parent": c["parent"], "arrived": c["arrived"], "mature": c["mature"],
                    "generation": c["gen"]} for c in ordered]
    settled = len({s for s in ever_settled if s != origin})
    matured = len({c["sys"] for c in colonies if c["sys"] != origin and c["mature"] <= end})
    return {"schema": "public.world-systems.expansion.r23.v1", "branching": inp["branching"],
            "settled": settled, "matured": matured, "colonies": out_col, "events": events, "warnings": warnings}

if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        raise SystemExit("usage: oracle.py scenario.json profiles.json [civ.json]")
    with open(sys.argv[1]) as h:
        scenario = json.load(h)
    with open(sys.argv[2]) as h:
        profiles = json.load(h)
    civ_data = None
    if len(sys.argv) == 4:
        with open(sys.argv[3]) as h:
            civ_data = json.load(h)
    print(json.dumps(compute(scenario, profiles, civ_data), sort_keys=True))
