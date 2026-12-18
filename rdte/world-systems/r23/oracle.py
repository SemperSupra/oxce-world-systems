#!/usr/bin/env python3
"""Independent R23 oracle: spherical-distance implementation of the R23
technology-layer spec (README section 6), mirroring cmd/expansion (Go).
Public-original synthetic only."""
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
    if inp["tech_mode"] != "off":
        raise ValueError("tech_mode %s: NOT_RUN in slice 1 (design sections 7/10.6: tech arm is a later slice)" % inp["tech_mode"])
    if pay.get("ledger_variant") == "meme":
        raise ValueError("payload meme: NOT_RUN in slice 1 (design section 7: meme enters in slice 2, reviewed separately)")
    known_toggles = {b["id"] for b in profs["breakthroughs"]}
    toggles = set()
    for t in inp["breakthroughs"]:
        if t not in known_toggles:
            raise ValueError("unknown breakthrough: " + t)
        toggles.add(t)
    for req in pay.get("viability_requires", []):
        if req not in toggles:
            raise ValueError("NOT_VIABLE: payload %s requires breakthrough %s" % (pay["id"], req))
    if pay["id"] == "legacy-unspecified" and inp.get("settlement_lifetime_years") is not None:
        raise ValueError("settlement_lifetime_years must be null with legacy-unspecified")
    if not pay.get("compat_only"):
        for ix in profs["interactions"]:
            if ix["payload"] == pay["id"] and ix["propulsion"] == prof["id"] and ix["verdict"] == "INCOMPATIBLE":
                flipped = pay["id"] == "cyborg" and prof["id"] == "beam-sail" and "mind-uploading" in toggles
                if not flipped:
                    raise ValueError("INCOMPATIBLE: payload %s x propulsion %s" % (pay["id"], prof["id"]))
    eff = derive(inp, prof, pay, toggles)
    byid = {}
    for p in sites:
        n, ra, dec, d = p["id"], p["ra_deg"], p["dec_deg"], p["distance_ly"]
        if not n or n in byid or not all(math.isfinite(x) for x in (ra, dec, d)) or not (0 <= ra < 360 and -90 <= dec <= 90 and 0 <= d <= 1000000):
            raise ValueError("invalid or duplicate site")
        byid[n] = p
    origin = geom["origin"]
    if origin not in byid or byid[origin]["distance_ly"] != 0:
        raise ValueError("invalid origin")
    def sep(a, b):
        a, b = byid[a], byid[b]
        ra = math.radians(a["ra_deg"] - b["ra_deg"])
        da, db = math.radians(a["dec_deg"]), math.radians(b["dec_deg"])
        ca = max(-1, min(1, math.sin(da) * math.sin(db) + math.cos(da) * math.cos(db) * math.cos(ra)))
        return math.sqrt(max(0, a["distance_ly"] ** 2 + b["distance_ly"] ** 2 - 2 * a["distance_ly"] * b["distance_ly"] * ca))
    Ts = inp.get("settlement_lifetime_years")
    start, end = f["start_year"], f["end_year"]
    now = start  # causal clock: launches never depart before the last processed happening
    origin_col = dict(sys=origin, parent="", arrived=start, mature=start, next=start, gen=1, expired=False)
    colonies = [origin_col]
    alive = {origin: origin_col}
    ever_settled = set()
    last_gen = {origin: 1}
    reserved = set()
    pending = []
    events = []
    def next_happening():
        best = None
        for s in pending:
            key = (s["arrive"], 0, s["from"], s["to"])
            if best is None or key < best[0]:
                best = (key, "ship", s)
        if Ts is not None:
            for c in colonies:
                if c["expired"]:
                    continue
                t = c["arrived"] + Ts
                if t > end:
                    continue
                key = (t, 1, c["sys"], "")
                if best is None or key < best[0]:
                    best = (key, "expiry", c)
        return best
    def best_launch():
        options = []
        for c in colonies:
            if c["expired"]:
                continue
            if not inp["branching"] and c["sys"] != origin:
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
                    options.append((dep, arr, c["sys"], dst))
        return min(options) if options else None
    for _ in range(1000000):
        best = best_launch()
        h = next_happening()
        if h is not None and (best is None or h[0][0] <= best[0]):
            if h[0][0] > now:
                now = h[0][0]
            if h[1] == "ship":
                s = h[2]
                pending.remove(s)
                reserved.discard(s["to"])
            else:
                c = h[2]
                c["expired"] = True
                if alive.get(c["sys"]) is c:
                    del alive[c["sys"]]
                events.append({"type": "EXPIRE", "colony": c["sys"], "at": h[0][0]})
            continue
        if best is None:
            break
        dep, arr, src, dst = best
        srccol = alive[src]
        srccol["next"] = rnd(dep + f["launch_interval_years"])
        d = sep(src, dst)
        tt_raw, crew, has_crew = travel_time(d, prof, eff["eff_cruise"], float(inp.get("speed_c", 0)))
        tt = rnd(tt_raw)
        outcome = "SETTLE"
        if prof["decel_mode"] == "none-flyby" and not beam_sail_delivery(pay, toggles):
            outcome = "FLYBY"
        if eff["lambda_base"] > 0:
            lam = eff["lambda_base"] * eff["lambda_mult"]
            if pay["id"] == "generation" and prof["id"] not in ("one-g-flip", "legacy-ftl") \
               and "artificial-gravity" not in toggles and tt > 10:
                lam *= 2
            p = math.exp(-lam * tt)
            if not (failure_u(int(inp["scenario_seed"]), src, dst, dep) < p):
                outcome = "SHIP_LOST"
        if outcome == "SETTLE":
            mat = rnd(arr + eff["lag"])
            ev = {"type": "SETTLE", "from": src, "to": dst, "depart": dep, "arrive": arr, "mature": mat}
            if has_crew:
                ev["crew_time_years"] = rnd(crew)
            events.append(ev)
            gen = 1 if (dst not in ever_settled and dst != origin) else last_gen.get(dst, 0) + 1
            last_gen[dst] = gen
            nc = dict(sys=dst, parent=src, arrived=arr, mature=mat, next=mat, gen=gen, expired=False)
            colonies.append(nc)
            alive[dst] = nc
            ever_settled.add(dst)
        elif outcome == "SHIP_LOST":
            events.append({"type": "SHIP_LOST", "from": src, "to": dst, "depart": dep, "arrive": arr})
            reserved.add(dst)
            pending.append({"from": src, "to": dst, "depart": dep, "arrive": arr})
        else:
            events.append({"type": "FLYBY", "from": src, "to": dst, "depart": dep, "arrive": arr})
            reserved.add(dst)
            pending.append({"from": src, "to": dst, "depart": dep, "arrive": arr})
    else:
        raise ValueError("iteration cap exceeded")
    colonies.sort(key=lambda c: (c["sys"], c["gen"]))
    if eff["legacy_mode"]:
        out_col = [{"id": c["sys"], "parent": c["parent"], "arrived": c["arrived"], "mature": c["mature"]} for c in colonies]
        out_ev = [{"from": e["from"], "to": e["to"], "depart": e["depart"], "arrive": e["arrive"], "mature": e["mature"]} for e in events]
        return {"schema": "public.world-systems.expansion.r18.v1", "branching": inp["branching"],
                "settled": len(colonies) - 1,
                "matured": sum(1 for c in colonies if c["sys"] != origin and c["mature"] <= end),
                "colonies": out_col, "events": out_ev}
    out_col = [{"id": c["sys"], "parent": c["parent"], "arrived": c["arrived"], "mature": c["mature"], "generation": c["gen"]} for c in colonies]
    settled = len({s for s in ever_settled if s != origin})
    matured = len({c["sys"] for c in colonies if c["sys"] != origin and c["mature"] <= end})
    return {"schema": "public.world-systems.expansion.r23.v1", "branching": inp["branching"],
            "settled": settled, "matured": matured, "colonies": out_col, "events": events, "warnings": []}

if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: oracle.py scenario.json profiles.json")
    with open(sys.argv[1]) as h:
        scenario = json.load(h)
    with open(sys.argv[2]) as h:
        profiles = json.load(h)
    print(json.dumps(compute(scenario, profiles), sort_keys=True))
