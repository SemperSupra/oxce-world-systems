#!/usr/bin/env python3
"""Independent R23 oracle: spherical-distance implementation of the R23
technology-layer spec (README sections 6 + 10), mirroring cmd/expansion
(Go). Public-original synthetic only."""
import json, math, sys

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
    # Receiver-capability draw (section 3.6 admission): the section 6.3 /
    # 10.4 construction keyed on the target system. Capability is a stable
    # per-system property (Landis P / Carroll-Nellenback f read in reverse).
    key = (to + "|receiver").encode("utf-8")
    z = splitmix64((seed & MASK) ^ fnv1a64(key))
    return (z >> 11) * (2.0 ** -53)

def gene_draw_u(seed, frm, to, pkg, depart):
    key = f"gene|{frm}|{to}|{pkg}|{depart:.6f}".encode("utf-8")
    z = splitmix64((seed & MASK) ^ fnv1a64(key))
    return (z >> 11) * (2.0 ** -53)

GENE_FOUNDER_CARRY_P = {
    "generation": 1.0,
    "sleeper": 1.0,
    "cyborg": 0.9,
    "seed": 0.5,
}
FAB_CLASS_RANK = {"F0": 0, "F1": 1, "F2": 2, "F3": 3}
FAB_DEFECT_RATE = {"F0": 0.0, "F1": 0.05, "F2": 0.02, "F3": 0.005}

def design_draw_u(seed, frm, to, pkg, depart):
    key = f"design|{frm}|{to}|{pkg}|{depart:.6f}".encode("utf-8")
    z = splitmix64((seed & MASK) ^ fnv1a64(key))
    return (z >> 11) * (2.0 ** -53)

def corrupt_draw_u(seed, frm, to, pkg, arrive):
    key = f"corrupt|{frm}|{to}|{pkg}|{arrive:.6f}".encode("utf-8")
    z = splitmix64((seed & MASK) ^ fnv1a64(key))
    return (z >> 11) * (2.0 ** -53)

def fab_draw_u(seed, colony, pkg, at):
    key = f"fab|{colony}|{pkg}|{at:.6f}".encode("utf-8")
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

def compute(inp, profs):
    inp = dict(inp)
    inp.setdefault("propulsion_profile", "legacy-ftl")
    inp.setdefault("payload_profile", "legacy-unspecified")
    inp.setdefault("tech_mode", "off")
    inp.setdefault("breakthroughs", [])
    inp.setdefault("scenario_seed", 0)
    inp.setdefault("scheduled_unlocks", [])
    inp.setdefault("research_priority", [])
    inp.setdefault("tech_jitter", False)
    inp.setdefault("meme_carriers", None)
    inp.setdefault("receiver_capability", None)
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
    tech_on = mode != "off"
    emergent_on = mode in ("emergent", "both")
    sched_on = mode in ("scheduled", "both")
    # ---- R26 slice 1: spread_mode / carrier_mode / dependency_carriage ----
    spread_mode = inp.get("spread_mode") or "legacy"
    if spread_mode not in ("legacy", "two-carrier"):
        raise ValueError("unknown spread_mode: " + str(spread_mode))
    two_carrier = (spread_mode == "two-carrier")
    carrier_mode_raw = inp.get("carrier_mode") or ""
    dep_carriage_raw = bool(inp.get("dependency_carriage"))
    if not two_carrier and (carrier_mode_raw != "" or dep_carriage_raw):
        raise ValueError("carrier_mode and dependency_carriage require spread_mode two-carrier")
    carrier_mode = carrier_mode_raw or "both"
    if carrier_mode not in ("both", "transmission-only", "carriage-only"):
        raise ValueError("unknown carrier_mode: " + str(carrier_mode))
    dep_carriage = two_carrier and dep_carriage_raw and carrier_mode != "transmission-only"
    gene_packages = list(inp.get("gene_packages") or [])
    gene_carry_override = inp.get("gene_founder_carry_p")
    if not two_carrier and (gene_packages or gene_carry_override is not None):
        raise ValueError("gene_packages and gene_founder_carry_p require spread_mode two-carrier")
    if gene_carry_override is not None:
        gene_carry_override = float(gene_carry_override)
        if not math.isfinite(gene_carry_override) or not (0.0 <= gene_carry_override <= 1.0):
            raise ValueError("gene_founder_carry_p outside [0,1]")
    gene_seen = set()
    for gp in gene_packages:
        if not gp or gp in gene_seen:
            raise ValueError("invalid or duplicate gene package: " + str(gp))
        gene_seen.add(gp)
    genes_active = two_carrier and bool(gene_packages)
    design_packages_in = list(inp.get("design_packages") or [])
    design_carry_override = inp.get("design_founder_carry_p")
    rad_index = {k: float(v) for k, v in (inp.get("radiation_index") or {}).items()}
    col_fab_class = dict(inp.get("colony_fab_class") or {})
    if not two_carrier and (design_packages_in or design_carry_override is not None or rad_index or col_fab_class):
        raise ValueError("design_packages, design_founder_carry_p, radiation_index, and colony_fab_class require spread_mode two-carrier")
    if design_carry_override is not None:
        design_carry_override = float(design_carry_override)
        if not math.isfinite(design_carry_override) or not (0.0 <= design_carry_override <= 1.0):
            raise ValueError("design_founder_carry_p outside [0,1]")
    for s, ri in rad_index.items():
        if not math.isfinite(ri) or ri < 0:
            raise ValueError(f"radiation_index[{s}] must be >= 0")
    for s, fc in col_fab_class.items():
        if fc not in FAB_CLASS_RANK:
            raise ValueError(f"colony_fab_class[{s}] invalid: {fc}")
    design_by_id = {}
    design_packages = []
    for dp in design_packages_in:
        did = dp.get("id", "")
        if not did:
            raise ValueError("design package id required")
        if did in design_by_id:
            raise ValueError("duplicate design package: " + did)
        req_fab = dp.get("requires_fab") or "F1"
        if req_fab not in FAB_CLASS_RANK:
            raise ValueError(f"design package {did} bad requires_fab: {req_fab}")
        lag_v = dp.get("fab_lag_years")
        if lag_v is not None and (not math.isfinite(float(lag_v)) or float(lag_v) < 0):
            raise ValueError(f"design package {did} bad fab_lag_years")
        norm_dp = {"id": did, "requires_fab": req_fab,
                   "replication_critical": bool(dp.get("replication_critical")),
                   "fab_lag_years": (float(lag_v) if lag_v is not None else 1.0)}
        design_by_id[did] = norm_dp
        design_packages.append(norm_dp)
    designs_active = two_carrier and bool(design_packages)
    # ---- R26 slice 4: normative packages (section 6) ----
    norm_packages_in = list(inp.get("normative_packages") or [])
    prot_systems_in = list(inp.get("protected_systems") or [])
    norm_gate_thresh_in = inp.get("normative_gate_threshold")
    adherence_step_in = inp.get("adherence_contact_step")
    norm_tx_interval_in = inp.get("normative_transmit_interval")
    if not two_carrier and (norm_packages_in or prot_systems_in or norm_gate_thresh_in is not None or adherence_step_in is not None or norm_tx_interval_in is not None):
        raise ValueError("normative_packages, protected_systems, normative_gate_threshold, adherence_contact_step, and normative_transmit_interval require spread_mode two-carrier")
    norm_gate_thresh = 0.5
    if norm_gate_thresh_in is not None:
        norm_gate_thresh = float(norm_gate_thresh_in)
        if not math.isfinite(norm_gate_thresh) or not (0.0 <= norm_gate_thresh <= 1.0):
            raise ValueError("normative_gate_threshold outside [0,1]")
    adherence_step = 0.05
    if adherence_step_in is not None:
        adherence_step = float(adherence_step_in)
        if not math.isfinite(adherence_step) or not (0.0 <= adherence_step <= 1.0):
            raise ValueError("adherence_contact_step outside [0,1]")
    norm_tx_interval = None
    if norm_tx_interval_in is not None:
        norm_tx_interval = float(norm_tx_interval_in)
        if not math.isfinite(norm_tx_interval) or norm_tx_interval <= 0.0:
            raise ValueError("normative_transmit_interval must be > 0")
    norm_by_id = {}
    norm_packages = []
    for np in norm_packages_in:
        nid = str(np.get("id") or "")
        if not nid:
            raise ValueError("normative package id required")
        if nid in norm_by_id:
            raise ValueError("duplicate normative package: " + nid)
        cod = float(np.get("codification", 0.0))
        if not math.isfinite(cod) or not (0.0 <= cod <= 1.0):
            raise ValueError(f"normative package {nid} codification outside [0,1]")
        enf = str(np.get("enforcement") or "social")
        if enf not in ("institutional", "social", "none"):
            raise ValueError(f"normative package {nid} bad enforcement: {enf}")
        init_adh_in = np.get("initial_adherence")
        init_adh = 1.0 if init_adh_in is None else float(init_adh_in)
        if not math.isfinite(init_adh) or not (0.0 <= init_adh <= 1.0):
            raise ValueError(f"normative package {nid} initial_adherence outside [0,1]")
        norm_np = {
            "id": nid,
            "codification": cod,
            "enforcement": enf,
            "protects_biospheres": bool(np.get("protects_biospheres")),
            "initial_adherence": init_adh,
        }
        norm_by_id[nid] = norm_np
        norm_packages.append(norm_np)
    protected_systems = set(prot_systems_in)
    normative_active = two_carrier and bool(norm_packages)
    # ---- meme layer (README section 3.6 + ship-borne carriage) ----
    meme_payload = pay.get("ledger_variant") == "meme"
    meme_package = inp.get("meme_package")
    if meme_payload and meme_package is None:
        meme_package = "meme"
    meme_in_play = meme_package is not None
    if meme_in_play and (not isinstance(meme_package, str) or not meme_package or len(meme_package) > 64):
        raise ValueError("invalid meme_package")
    if meme_in_play and pay.get("compat_only"):
        raise ValueError("meme_package with compat-only payload legacy-unspecified: not a scenario combination")
    if inp["meme_carriers"] is None:
        carriers = {"transmission"} if meme_payload else \
            ({"transmission", "carriage"} if meme_in_play else set())
    else:
        if not meme_in_play:
            raise ValueError("meme_carriers declared but no meme_package in play")
        carriers = set()
        for cname in inp["meme_carriers"]:
            if cname not in ("transmission", "carriage"):
                raise ValueError("unknown meme carrier: " + str(cname))
            carriers.add(cname)
        if not carriers:
            raise ValueError("meme_carriers must be a non-empty subset of [transmission, carriage]")
    rc = inp["receiver_capability"]
    if rc is not None and (not math.isfinite(float(rc)) or float(rc) < 0 or float(rc) > 1):
        raise ValueError("receiver_capability outside [0,1]")
    receiver_capability = 1.0 if rc is None else float(rc)
    if meme_payload:
        if mode != "off":
            raise ValueError("payload meme with tech_mode %s: NOT_RUN (section 10.3: meme does not discover; tech tree over meme colonies unspecified)" % mode)
        if inp["breakthroughs"]:
            raise ValueError("payload meme with breakthroughs: NOT_RUN (no catalogued mechanical effect on meme transmission)")
        if inp.get("settlement_lifetime_years") is not None or inp.get("failure_rate_per_year") is not None:
            raise ValueError("payload meme with settlement_lifetime_years/failure_rate_per_year overlays: NOT_RUN (section 3.6: failure lives entirely in admission; expiry of meme-founded colonies is unspecified)")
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
    Ts = inp.get("settlement_lifetime_years")
    start, end = f["start_year"], f["end_year"]
    now = start
    root_variant = (meme_package + "@" + origin) if meme_in_play else None
    origin_col = dict(sys=origin, parent="", arrived=start, mature=start, next=start, gen=1,
                      expired=False, tech=set(toggles) if tech_on else set(), latent=set(),
                      latent_waive_mat=set(), latent_cause={},
                      genes=set(gene_packages) if genes_active else set(),
                      held_genes=set(), stored_genes=set(),
                      designs={dp["id"] for dp in design_packages} if designs_active else set(),
                      held_designs=set(),
                      fab_class=col_fab_class.get(origin, "F3"),
                      design_stalled=False,
                      accrued=0.0, accr_last=None,
                      meme=({"package": meme_package, "variant": root_variant, "issuer": origin}
                            if meme_in_play else None),
                      meme_next=start,
                      normative=({np["id"]: rnd(np["initial_adherence"]) for np in norm_packages}
                                 if normative_active else {}),
                      norm_next=start)
    colonies = [origin_col]
    alive = {origin: origin_col}
    ever_settled = set()
    last_gen = {origin: 1}
    reserved = set()
    pending = []
    transfers = []
    signals = []
    rejected_pairs = set()
    adjacency = {}
    events = []
    warnings = []
    def colony_order():
        return sorted(colonies, key=lambda c: (c["sys"], c["gen"]))
    def excluded(col, node):
        return (node == "longevity" and "mind-uploading" in col["tech"]) or \
               (node == "mind-uploading" and "longevity" in col["tech"])
    gene_signals = []
    design_signals = []
    design_insts = []
    norm_signals = []
    norm_sent = {}
    refused_launch = set()
    def send_norm(col, pkg, t):
        if not normative_active or carrier_mode == "carriage-only" or pkg not in col["normative"]:
            return
        adh = col["normative"][pkg]
        targets = sorted(
            dst["sys"] for dst in colonies
            if not dst["expired"] and dst["sys"] != col["sys"]
            and sep(col["sys"], dst["sys"]) <= f["max_leg_ly"] + 1e-9
        )
        for nb in targets:
            key = (col["sys"], nb, pkg)
            if key in norm_sent and adh <= norm_sent[key] + 1e-9:
                continue
            arr = rnd(t + sep(col["sys"], nb) / float(inp.get("speed_c", 0)))
            if arr <= end:
                norm_sent[key] = adh
                norm_signals.append({"from": col["sys"], "to": nb, "pkg": pkg, "depart": t, "arrive": arr, "adhere": adh})
    def send_design(col, pkg, t):
        if not designs_active or carrier_mode == "carriage-only":
            return
        for nb in sorted(adjacency.get(col["sys"], ())):
            tgt = alive.get(nb)
            if tgt is None or pkg in tgt["designs"]:
                continue
            events.append({"type": "DESIGN_SEND", "from": col["sys"], "to": nb, "package": pkg, "depart": t})
            design_signals.append({"from": col["sys"], "to": nb, "pkg": pkg, "arrive": rnd(t + sep(col["sys"], nb))})
    def integrate_design(col, pkg, cause, t):
        if pkg in col["designs"]:
            return
        col["designs"].add(pkg)
        col["held_designs"].discard(pkg)
        def_rate = FAB_DEFECT_RATE[col["fab_class"]]
        defective = def_rate > 0 and fab_draw_u(int(inp["scenario_seed"]), col["sys"], pkg, t) < def_rate
        ev = {"type": "DESIGN_INTEGRATE", "colony": col["sys"], "package": pkg, "at": t, "cause": cause}
        if defective:
            ev["defective"] = True
        events.append(ev)
        if col["design_stalled"]:
            if all(dp["id"] in col["designs"] for dp in design_packages if dp["replication_critical"]):
                col["design_stalled"] = False
                col["mature"] = rnd(t + f["maturation_years"])
                col["next"] = col["mature"]
        send_design(col, pkg, t)
    def send_gene(col, pkg, t):
        if not genes_active or carrier_mode == "carriage-only":
            return
        for nb in sorted(adjacency.get(col["sys"], ())):
            tgt = alive.get(nb)
            if tgt is None or pkg in tgt["genes"]:
                continue
            events.append({"type": "GENE_SEND", "from": col["sys"], "to": nb, "package": pkg, "depart": t})
            gene_signals.append({"from": col["sys"], "to": nb, "pkg": pkg, "arrive": rnd(t + sep(col["sys"], nb))})
    def send_tech(col, node, t):
        for nb in sorted(adjacency.get(col["sys"], ())):
            tgt = alive.get(nb)
            if tgt is None:
                continue
            if not two_carrier or carrier_mode != "carriage-only":
                ev = {"type": "TECH_SEND", "from": col["sys"], "to": nb, "node": node, "depart": t}
                if two_carrier:
                    ev["carrier"] = "transmission"
                events.append(ev)
                transfers.append({"from": col["sys"], "to": nb, "node": node,
                                  "arrive": rnd(t + sep(col["sys"], nb)), "carrier": "transmission"})
            if dep_carriage and tgt["parent"] == col["sys"]:
                tt, _, _ = travel_time(sep(col["sys"], nb), prof, eff_for(col)["eff_cruise"], inp.get("speed_c", 0.0))
                transfers.append({"from": col["sys"], "to": nb, "node": node,
                                  "arrive": rnd(t + tt), "carrier": "carriage"})
    def gain_node(col, node, cause, t):
        if node in col["tech"]:
            return False
        col["tech"].add(node)
        col["latent"].discard(node)
        col["latent_waive_mat"].discard(node)
        col["latent_cause"].pop(node, None)
        events.append({"type": "TECH_UNLOCK", "colony": col["sys"], "node": node, "cause": cause, "at": t})
        send_tech(col, node, t)
        return True
    def eff_cost(col, node):
        cost = node_by_id[node]["cost_research_points"]
        if inp["tech_jitter"]:
            cost *= 0.5 + jitter_u(int(inp["scenario_seed"]), col["sys"], node)
        return cost
    def pick_target(col):
        avail = set()
        for nd in profs["tech_tree"]["nodes"]:
            nid = nd["id"]
            if nd["tier"] not in tiers_enabled or nid in col["tech"] or nid in col["latent"] or excluded(col, nid):
                continue
            if all(p in col["tech"] for p in nd["prerequisites"]):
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
        if meme_payload:
            return None  # section 3.6: there is no ship
        options = []
        for c in colonies:
            if c["expired"] or c["design_stalled"]:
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
                if dst in alive or dst in reserved or (c["sys"], dst) in refused_launch:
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
    def execute_launch(best):
        dep, arr, src, dst, srccol, eff = best
        if normative_active and dst in protected_systems and pay["id"] in ("seed", "panspermia"):
            for pid in sorted(srccol["normative"]):
                np = norm_by_id[pid]
                adh = srccol["normative"][pid]
                if np["protects_biospheres"] and adh >= norm_gate_thresh - 1e-9:
                    events.append({"type": "REFUSE", "from": src, "to": dst, "depart": dep,
                                   "package": pid, "reason": "normative", "adherence": adh})
                    refused_launch.add((src, dst))
                    return
        srccol["next"] = rnd(dep + f["launch_interval_years"])
        d = sep(src, dst)
        tt_raw, crew, has_crew = travel_time(d, prof, eff["eff_cruise"], float(inp.get("speed_c", 0)))
        tt = rnd(tt_raw)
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
            # Ship-borne meme carriage: founders are the carriers (no
            # receiver-capability gate, no ADOPT/REJECTED). Carriage is
            # recorded in the SETTLE event's fields and the daughter's
            # colony record; cargo/data carriage is the same mechanism.
            carried = srccol["meme"] if ("carriage" in carriers and srccol["meme"] is not None) else None
            if carried is not None:
                ev["meme_package"] = carried["package"]
                ev["meme_variant"] = carried["variant"]
            events.append(ev)
            gen = 1 if (dst not in ever_settled and dst != origin) else last_gen.get(dst, 0) + 1
            last_gen[dst] = gen
            def_fab = col_fab_class.get(dst, "F2" if pay["id"] == "robotic" else "F1")
            nc = dict(sys=dst, parent=src, arrived=arr, mature=mat, next=mat, gen=gen, expired=False,
                      tech=(set(srccol["tech"]) if (tech_on and (not two_carrier or carrier_mode != "transmission-only")) else set()),
                      latent=set(), latent_waive_mat=set(), latent_cause={},
                      genes=set(), held_genes=set(), stored_genes=set(),
                      designs=set(), held_designs=set(), fab_class=def_fab, design_stalled=False,
                      accrued=0.0, accr_last=None,
                      meme=dict(carried) if carried is not None else None,
                      meme_next=mat if carried is not None else 0.0,
                      normative={},
                      norm_next=mat)
            if normative_active and carrier_mode != "transmission-only" and srccol["normative"]:
                for pid in sorted(srccol["normative"]):
                    adh = srccol["normative"][pid]
                    nc["normative"][pid] = adh
                    np = norm_by_id[pid]
                    events.append({"type": "ADOPT", "from": src, "to": dst, "depart": dep,
                                   "arrive": arr, "at": arr, "carrier": "carriage",
                                   "package": pid, "enforcement": np["enforcement"], "adherence": adh})
            carried_designs = []
            if designs_active and carrier_mode != "transmission-only" and srccol["designs"]:
                pool = sorted(srccol["designs"])
                crit_missing = []
                for d in pool:
                    dp = design_by_id[d]
                    p = design_carry_override if design_carry_override is not None else (0.95 if dp["replication_critical"] else 0.7)
                    if p >= 1.0 or (p > 0.0 and design_draw_u(int(inp["scenario_seed"]), src, dst, d, dep) < p):
                        carried_designs.append(d)
                    elif dp["replication_critical"]:
                        crit_missing.append(d)
                ev = {"type": "DESIGN_CARRY", "from": src, "to": dst, "depart": dep, "arrive": arr,
                      "via": "founding", "packages_carried": len(carried_designs), "packages_total": len(pool)}
                if crit_missing:
                    ev["critical_missing"] = crit_missing
                events.append(ev)
                if pay["id"] == "robotic" and crit_missing:
                    nc["design_stalled"] = True
                for d in carried_designs:
                    nc["designs"].add(d)
                    def_rate = FAB_DEFECT_RATE[nc["fab_class"]]
                    defective = def_rate > 0 and fab_draw_u(int(inp["scenario_seed"]), dst, d, arr) < def_rate
                    iev = {"type": "DESIGN_INTEGRATE", "colony": dst, "package": d, "at": arr, "cause": "carriage"}
                    if defective:
                        iev["defective"] = True
                    events.append(iev)
            carried_genes = []
            if genes_active and carrier_mode != "transmission-only" and srccol["genes"]:
                p = gene_carry_override if gene_carry_override is not None else GENE_FOUNDER_CARRY_P.get(pay["id"], 0.0)
                if p > 0.0:
                    pool = sorted(srccol["genes"])
                    for g in pool:
                        if p >= 1.0 or gene_draw_u(int(inp["scenario_seed"]), src, dst, g, dep) < p:
                            carried_genes.append(g)
                    events.append({"type": "GENE_CARRY", "from": src, "to": dst,
                                   "depart": dep, "arrive": arr, "via": "founding",
                                   "packages_carried": len(carried_genes), "packages_total": len(pool)})
                    if pay["id"] == "seed" and mat > arr:
                        nc["stored_genes"].update(carried_genes)
                    else:
                        for g in carried_genes:
                            nc["genes"].add(g)
                            events.append({"type": "GENE_INTEGRATE", "colony": dst, "package": g,
                                           "at": arr, "cause": "carriage"})
            colonies.append(nc)
            alive[dst] = nc
            ever_settled.add(dst)
            adjacency.setdefault(src, set()).add(dst)
            adjacency.setdefault(dst, set()).add(src)
            if tech_on:
                for nid in sorted(nc["tech"]):
                    events.append({"type": "TECH_UNLOCK", "colony": dst, "node": nid, "cause": "inheritance", "at": arr})
            if not (pay["id"] == "seed" and mat > arr):
                for g in carried_genes:
                    send_gene(nc, g, arr)
            for d in carried_designs:
                send_design(nc, d, arr)
            if designs_active and carrier_mode != "carriage-only" and srccol["designs"]:
                for d in sorted(srccol["designs"]):
                    if d not in nc["designs"]:
                        events.append({"type": "DESIGN_SEND", "from": src, "to": dst, "package": d, "depart": arr})
                        design_signals.append({"from": src, "to": dst, "pkg": d, "arrive": rnd(arr + sep(src, dst))})
            if genes_active and carrier_mode != "carriage-only" and srccol["genes"]:
                for g in sorted(srccol["genes"]):
                    if g not in nc["genes"] and g not in nc["stored_genes"]:
                        events.append({"type": "GENE_SEND", "from": src, "to": dst, "package": g, "depart": arr})
                        gene_signals.append({"from": src, "to": dst, "pkg": g, "arrive": rnd(arr + sep(src, dst))})
        elif outcome == "SHIP_LOST":
            events.append({"type": "SHIP_LOST", "from": src, "to": dst, "depart": dep, "arrive": arr})
            reserved.add(dst)
            pending.append({"from": src, "to": dst, "depart": dep, "arrive": arr})
        else:
            events.append({"type": "FLYBY", "from": src, "to": dst, "depart": dep, "arrive": arr})
            reserved.add(dst)
            pending.append({"from": src, "to": dst, "depart": dep, "arrive": arr})
    def best_transmit():
        if not meme_in_play or "transmission" not in carriers:
            return None
        options = []
        for c in colonies:
            if c["expired"] or c["meme"] is None:
                continue
            if not inp["branching"] and c["sys"] != origin:
                continue
            dep = max(c["meme_next"], now)
            if Ts is not None and not (dep - c["arrived"] < Ts):
                continue
            if meme_payload:
                targets = [dst for dst in byid if dst not in alive and dst not in reserved]
            else:
                # Overlay: transmissions target existing non-holding
                # colonies only; an uncolonised system has no receiver.
                targets = [cc["sys"] for cc in alive.values() if cc["meme"] is None]
            for dst in targets:
                if dst == c["sys"] or (c["sys"], dst) in rejected_pairs:
                    continue
                d = sep(c["sys"], dst)
                if d < 1e-9 or d > f["max_leg_ly"] + 1e-9:
                    continue
                arr = rnd(dep + rnd(d))
                if arr <= end:
                    options.append((dep, arr, c["sys"], dst, c))
        if not options:
            return None
        dep, arr, src, dst, c = min(options, key=lambda o: (o[0], o[1], o[2], o[3]))
        return (dep, arr, src, dst, c)
    def execute_transmit(best):
        dep, arr, src, dst, srccol = best
        srccol["meme_next"] = rnd(dep + f["launch_interval_years"])
        holding = srccol["meme"]
        events.append({"type": "TRANSMIT", "from": src, "to": dst, "depart": dep,
                       "package": holding["package"], "variant": holding["variant"]})
        if meme_payload:
            reserved.add(dst)
        signals.append({"from": src, "to": dst, "depart": dep, "arrive": arr,
                        "package": holding["package"], "variant": holding["variant"],
                        "issuer": holding["issuer"]})
    def process_receive(sg):
        frm, to, arr = sg["from"], sg["to"], sg["arrive"]
        holding = {"package": sg["package"], "variant": sg["variant"], "issuer": sg["issuer"]}
        def rejected(gate):
            events.append({"type": "REJECTED", "from": frm, "to": to, "depart": sg["depart"],
                           "arrive": arr, "gate": gate,
                           "package": sg["package"], "variant": sg["variant"]})
            rejected_pairs.add((frm, to))
        if not meme_payload:
            tgt = alive.get(to)
            if tgt is None:
                rejected("no-receiver")
                return
            if tgt["meme"] is not None:
                return  # already holds the package: RECEIVE only
        if capability_u(int(inp["scenario_seed"]), to) >= receiver_capability:
            rejected("receiver-capability")
            return
        adopt = rnd(arr + f["maturation_years"])
        if meme_payload:
            events.append({"type": "ADOPT", "from": frm, "to": to, "depart": sg["depart"],
                           "arrive": arr, "at": adopt,
                           "package": sg["package"], "variant": sg["variant"]})
            gen = 1 if (to not in ever_settled and to != origin) else last_gen.get(to, 0) + 1
            last_gen[to] = gen
            nc = dict(sys=to, parent=frm, arrived=arr, mature=adopt, next=adopt, gen=gen, expired=False,
                      tech=set(), latent=set(), latent_waive_mat=set(), latent_cause={},
                      genes=set(), held_genes=set(), stored_genes=set(),
                      accrued=0.0, accr_last=None,
                      meme=holding, meme_next=adopt)
            colonies.append(nc)
            alive[to] = nc
            ever_settled.add(to)
            adjacency.setdefault(frm, set()).add(to)
            adjacency.setdefault(to, set()).add(frm)
        else:
            events.append({"type": "ADOPT", "from": frm, "to": to, "depart": sg["depart"],
                           "arrive": arr, "at": adopt,
                           "package": sg["package"], "variant": sg["variant"]})
            tgt["meme"] = holding
            tgt["meme_next"] = adopt
    for _ in range(1000000):
        t = math.inf
        for s in pending:
            t = min(t, s["arrive"])
        for tr in transfers:
            t = min(t, tr["arrive"])
        for sg in signals:
            t = min(t, sg["arrive"])
        for gs in gene_signals:
            t = min(t, gs["arrive"])
        for ds in design_signals:
            t = min(t, ds["arrive"])
        for di in design_insts:
            t = min(t, di["at"])
        for ns in norm_signals:
            t = min(t, ns["arrive"])
        if normative_active and carrier_mode != "carriage-only" and norm_tx_interval is not None:
            for c in colonies:
                if c["expired"] or not c["normative"]:
                    continue
                nt = max(c["norm_next"], c["mature"])
                if nt <= end and nt < t:
                    t = nt
        if genes_active:
            for c in colonies:
                if not c["expired"] and c["stored_genes"] and now < c["mature"] <= end and c["mature"] < t:
                    t = c["mature"]
        if Ts is not None:
            for c in colonies:
                if c["expired"]:
                    continue
                et = c["arrived"] + Ts
                if et <= end and et < t:
                    t = et
        best = best_launch()
        if best is not None and best[0] < t:
            t = best[0]
        bt = best_transmit()
        if bt is not None and bt[0] < t:
            t = bt[0]
        for ss in scheds:
            if not ss["done"] and now < ss["year"] <= end and ss["year"] < t:
                t = ss["year"]
        if t == math.inf:
            break
        if t > now:
            now = t
        # (1) arrivals: ship releases + meme RECEIVE + TECH_RECEIVE,
        # (from, to, node, kind-rank) order
        arrs = []
        for s in pending:
            if s["arrive"] <= t:
                arrs.append((s["from"], s["to"], "", 0, "ship", s))
        for sg in signals:
            if sg["arrive"] <= t:
                arrs.append((sg["from"], sg["to"], "", 1, "signal", sg))
        for tr in transfers:
            if tr["arrive"] <= t:
                rk = 3 if tr.get("carrier") == "carriage" else 2
                arrs.append((tr["from"], tr["to"], tr["node"], rk, "transfer", tr))
        for gs in gene_signals:
            if gs["arrive"] <= t:
                arrs.append((gs["from"], gs["to"], gs["pkg"], 4, "gene", gs))
        for ds in design_signals:
            if ds["arrive"] <= t:
                arrs.append((ds["from"], ds["to"], ds["pkg"], 5, "design", ds))
        for ns in norm_signals:
            if ns["arrive"] <= t:
                arrs.append((ns["from"], ns["to"], ns["pkg"], 6, "norm", ns))
        arrs.sort(key=lambda a: (a[0], a[1], a[2], a[3]))
        for frm, to, node, rank, kind, obj in arrs:
            if kind == "ship":
                pending.remove(obj)
                reserved.discard(to)
            elif kind == "signal":
                signals.remove(obj)
                if meme_payload:
                    reserved.discard(to)
                events.append({"type": "RECEIVE", "from": frm, "to": to, "depart": obj["depart"],
                               "arrive": obj["arrive"],
                               "package": obj["package"], "variant": obj["variant"]})
                process_receive(obj)
            elif kind == "gene":
                gene_signals.remove(obj)
                tgt = alive.get(to)
                if tgt is None:
                    continue
                if "genome-vault-synthesis" in tgt["tech"] or (not tech_on and "genome-vault-synthesis" in toggles):
                    events.append({"type": "GENE_RECEIVE", "from": frm, "to": to,
                                   "package": node, "arrive": t, "outcome": "integrated"})
                    if node not in tgt["genes"]:
                        tgt["genes"].add(node)
                        tgt["held_genes"].discard(node)
                        events.append({"type": "GENE_INTEGRATE", "colony": to, "package": node,
                                       "at": t, "cause": "transmission"})
                        send_gene(tgt, node, t)
                else:
                    events.append({"type": "GENE_RECEIVE", "from": frm, "to": to,
                                   "package": node, "arrive": t, "outcome": "held-no-synthesis"})
                    if node not in tgt["genes"]:
                        tgt["held_genes"].add(node)
            elif kind == "design":
                design_signals.remove(obj)
                tgt = alive.get(to)
                if tgt is None:
                    continue
                p_corrupt = min(1.0, 0.05 * rad_index.get(to, 0.0))
                if p_corrupt > 0.0 and corrupt_draw_u(int(inp["scenario_seed"]), frm, to, node, t) < p_corrupt:
                    events.append({"type": "DESIGN_RECEIVE", "from": frm, "to": to,
                                   "package": node, "arrive": t, "outcome": "held-corrupt"})
                    continue
                dp = design_by_id[node]
                if FAB_CLASS_RANK[tgt["fab_class"]] < FAB_CLASS_RANK[dp["requires_fab"]]:
                    events.append({"type": "DESIGN_RECEIVE", "from": frm, "to": to,
                                   "package": node, "arrive": t, "outcome": "held-no-fabricator"})
                    if node not in tgt["designs"]:
                        tgt["held_designs"].add(node)
                    continue
                events.append({"type": "DESIGN_RECEIVE", "from": frm, "to": to,
                               "package": node, "arrive": t, "outcome": "integrated"})
                lag_v = dp["fab_lag_years"]
                if lag_v == 0.0:
                    integrate_design(tgt, node, "transmission", t)
                else:
                    design_insts.append({"colony": to, "pkg": node, "at": rnd(t + lag_v), "cause": "transmission"})
            elif kind == "norm":
                norm_signals.remove(obj)
                tgt = alive.get(to)
                if tgt is None or tgt["expired"]:
                    continue
                np = norm_by_id[node]
                if node not in tgt["normative"]:
                    a0 = rnd(np["codification"])
                    tgt["normative"][node] = a0
                    events.append({"type": "ADOPT", "from": frm, "to": to, "depart": obj["depart"],
                                   "arrive": t, "at": t, "carrier": "transmission",
                                   "package": node, "enforcement": np["enforcement"], "adherence": a0})
                else:
                    cur = tgt["normative"][node]
                    delta = obj["adhere"] - cur
                    if abs(delta) > 1e-9:
                        step = min(adherence_step, abs(delta))
                        if delta < 0:
                            step = -step
                        next_adh = rnd(cur + step)
                        tgt["normative"][node] = next_adh
                        events.append({"type": "ADHERENCE_STEP", "from": frm, "to": to, "depart": obj["depart"],
                                       "arrive": t, "at": t, "carrier": "transmission",
                                       "package": node, "adherence": next_adh})
            else:
                transfers.remove(obj)
                tgt = alive.get(to)
                if tgt is None:
                    continue
                ev = {"type": "TECH_RECEIVE", "from": frm, "to": to, "node": node, "arrive": t}
                if two_carrier:
                    ev["carrier"] = obj["carrier"]
                events.append(ev)
                if node not in tgt["tech"]:
                    tgt["latent"].add(node)
                    if two_carrier and obj["carrier"] == "carriage":
                        tgt["latent_waive_mat"].add(node)
                        tgt["latent_cause"][node] = "carriage"
                    elif node not in tgt["latent_cause"]:
                        tgt["latent_cause"][node] = "transfer"
        # (1b) latent re-check + stored/held genes
        if designs_active and design_insts:
            due = sorted([di for di in design_insts if di["at"] <= t], key=lambda x: (x["colony"], x["pkg"]))
            design_insts[:] = [di for di in design_insts if di["at"] > t]
            for di in due:
                c = alive.get(di["colony"])
                if c is not None and not c["expired"]:
                    integrate_design(c, di["pkg"], di["cause"], t)
        if genes_active:
            for c in colony_order():
                if not c["expired"] and t >= c["mature"] and c["stored_genes"]:
                    sg = sorted(c["stored_genes"])
                    c["stored_genes"] = set()
                    for g in sg:
                        if g not in c["genes"]:
                            c["genes"].add(g)
                            c["held_genes"].discard(g)
                            events.append({"type": "GENE_INTEGRATE", "colony": c["sys"],
                                           "package": g, "at": t, "cause": "carriage"})
                            send_gene(c, g, t)
        if tech_on:
            changed = True
            while changed:
                changed = False
                for c in colony_order():
                    if c["expired"]:
                        continue
                    for node in sorted(c["latent"]):
                        if t < c["mature"] and not (two_carrier and node in c["latent_waive_mat"]):
                            continue
                        if node in c["tech"]:
                            c["latent"].discard(node)
                            c["latent_waive_mat"].discard(node)
                            c["latent_cause"].pop(node, None)
                            continue
                        nd = node_by_id[node]
                        if nd["tier"] not in tiers_enabled or excluded(c, node):
                            continue
                        if not all(p in c["tech"] for p in nd["prerequisites"]):
                            continue
                        cause = c["latent_cause"].get(node, "transfer") if two_carrier else "transfer"
                        gain_node(c, node, cause, t)
                        changed = True
        if genes_active:
            for c in colony_order():
                if c["expired"] or not ("genome-vault-synthesis" in c["tech"] or (not tech_on and "genome-vault-synthesis" in toggles)) or not c["held_genes"]:
                    continue
                hg = sorted(c["held_genes"])
                c["held_genes"] = set()
                for g in hg:
                    if g not in c["genes"]:
                        c["genes"].add(g)
                        events.append({"type": "GENE_INTEGRATE", "colony": c["sys"],
                                       "package": g, "at": t, "cause": "transmission"})
                        send_gene(c, g, t)
        # (2) EXPIRE
        if Ts is not None:
            for c in colony_order():
                if c["expired"]:
                    continue
                et = c["arrived"] + Ts
                if et <= t and et <= end:
                    c["expired"] = True
                    if alive.get(c["sys"]) is c:
                        del alive[c["sys"]]
                    c["tech"] = set()
                    c["latent"] = set()
                    c["latent_waive_mat"] = set()
                    c["latent_cause"] = {}
                    c["genes"] = set()
                    c["held_genes"] = set()
                    c["stored_genes"] = set()
                    c["designs"] = set()
                    c["held_designs"] = set()
                    c["normative"] = {}
                    c["accrued"] = 0.0
                    c["accr_last"] = None
                    c["meme"] = None
                    if dep_carriage:
                        transfers[:] = [tr for tr in transfers
                                        if not (tr["from"] == c["sys"] and tr.get("carrier") == "carriage")]
                    events.append({"type": "EXPIRE", "colony": c["sys"], "at": et})
        # (3) accrual + emergent unlocks
        if tech_on and emergent_on:
            for c in colony_order():
                if c["expired"] or c["design_stalled"] or t < c["mature"]:
                    continue
                base = c["mature"] if c["accr_last"] is None else c["accr_last"]
                if t > base:
                    c["accrued"] += accrual_rate * (t - base)
                c["accr_last"] = t
                tgt = pick_target(c)
                if tgt is not None and c["accrued"] >= eff_cost(c, tgt):
                    c["accrued"] = 0.0
                    gain_node(c, tgt, "emergent", t)
        # (4) scheduled unlocks due
        if tech_on and sched_on:
            for ss in scheds:
                if not ss["done"] and ss["year"] <= t:
                    apply_sched(ss, t)
        # (4b) periodic normative transmissions when normative_transmit_interval is set
        if normative_active and carrier_mode != "carriage-only" and norm_tx_interval is not None:
            for c in colony_order():
                if c["expired"] or not c["normative"]:
                    continue
                nt = max(c["norm_next"], c["mature"])
                if nt <= t + 1e-9:
                    for pid in sorted(c["normative"]):
                        send_norm(c, pid, t)
                    c["norm_next"] = rnd(t + norm_tx_interval)
        # (5) launch selection: ships and transmissions share the greedy
        # order (depart, arrive, from, to); a ship wins an exact tie.
        best = best_launch()
        bt = best_transmit()
        if bt is not None and bt[0] <= t and \
                (best is None or (bt[0], bt[1], bt[2], bt[3], 1) < (best[0], best[1], best[2], best[3], 0)):
            execute_transmit(bt)
        elif best is not None and best[0] <= t:
            execute_launch(best)
    else:
        raise ValueError("iteration cap exceeded")
    ordered = colony_order()
    if global_eff["legacy_mode"] and not tech_on:
        out_col = [{"id": c["sys"], "parent": c["parent"], "arrived": c["arrived"], "mature": c["mature"]} for c in sorted(colonies, key=lambda c: c["sys"])]
        out_ev = [{"from": e["from"], "to": e["to"], "depart": e["depart"], "arrive": e["arrive"], "mature": e["mature"]} for e in events]
        return {"schema": "public.world-systems.expansion.r18.v1", "branching": inp["branching"],
                "settled": len(colonies) - 1,
                "matured": sum(1 for c in colonies if c["sys"] != origin and c["mature"] <= end),
                "colonies": out_col, "events": out_ev}
    def colony_out(c, tech_fields):
        d = {"id": c["sys"], "parent": c["parent"], "arrived": c["arrived"], "mature": c["mature"],
             "generation": c["gen"]}
        d.update(tech_fields)
        if meme_in_play and c["meme"] is not None:
            d["memes"] = [dict(c["meme"])]
        if genes_active and c["genes"]:
            d["genes"] = sorted(c["genes"])
        if designs_active and c["designs"]:
            d["designs"] = sorted(c["designs"])
        if normative_active and c["normative"]:
            d["normative"] = dict(c["normative"])
        return d
    if tech_on:
        out_col = [colony_out(c, {"tech_unlocked": sorted(c["tech"]),
                                  "research_accrued": rnd(c["accrued"])}) for c in ordered]
    else:
        out_col = [colony_out(c, {}) for c in ordered]
    settled = len({s for s in ever_settled if s != origin})
    matured = len({c["sys"] for c in colonies if c["sys"] != origin and not c.get("design_stalled") and c["mature"] <= end})
    return {"schema": "public.world-systems.expansion.r23.v1", "branching": inp["branching"],
            "settled": settled, "matured": matured, "colonies": out_col, "events": events, "warnings": warnings}

if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: oracle.py scenario.json profiles.json")
    with open(sys.argv[1]) as h:
        scenario = json.load(h)
    with open(sys.argv[2]) as h:
        profiles = json.load(h)
    print(json.dumps(compute(scenario, profiles), sort_keys=True))
