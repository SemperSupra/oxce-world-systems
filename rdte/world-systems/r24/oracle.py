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


def compute(inp, fx):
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

    warnings = []
    events = []
    colonies = {}   # body -> colony record (current)
    colony_list = []
    ships = []      # pending: dict(arrive, frm, to, origin, tech frozenset, depart)
    transfers = []  # pending: dict(arrive, frm, to, node)
    reserved = set()
    ever_settled = set()
    routes = set()  # frozenset({a,b}) flown settled routes

    def new_colony(body, parent, origin_id, arrived, tech):
        c = {"body": body, "parent": parent, "origin_id": origin_id,
             "arrived": arrived, "mature": None, "mature_emitted": False,
             "tech": set(tech),
             "latent": set(), "accrued": 0.0, "t_last": arrived,
             "target": None, "expired": False, "is_origin": False,
             "origin_since": None, "next": arrived}
        colonies[body] = c
        colony_list.append(c)
        return c

    origin_col = new_colony(fx.origin, "", fx.origin, start, set(fx.pre_unlocked))
    origin_col["is_origin"] = True
    origin_col["origin_since"] = start
    origin_col["mature"] = start
    origin_col["mature_emitted"] = True
    origin_col["t_last"] = start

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
            if all(p in col["tech"] for p in n["prereqs"]):
                avail.append(nid)
        if not avail:
            col["target"] = None
            return
        for want in inp.get("research_priority", []):
            if want in avail:
                col["target"] = want
                return
        col["target"] = min(avail, key=lambda n: (eff_cost(col, n), n))

    def accrual_rate(col):
        if col["mature"] is None or col["expired"]:
            return 0.0
        site = fx.model["accrual"]["homeworld_site_factor"] if col["body"] == fx.origin \
            else fx.model["accrual"]["other_site_factor"]
        return research_rate * pay["accrual_multiplier"] * site

    def send_diffusion(col, node, t):
        if not diffusion or tech_mode == "off":
            return
        for edge in sorted(routes, key=lambda e: sorted(e)):
            a, b = sorted(edge)
            other = b if a == col["body"] else (a if b == col["body"] else None)
            if other is None:
                continue
            oc = colonies.get(other)
            if oc is None or oc["expired"] or node in oc["tech"]:
                continue
            lag_y = abs(fx.lag_min(col["body"]) - fx.lag_min(other)) / (60 * 24 * fx.dpy)
            transfers.append({"arrive": t + lag_y, "frm": col["body"], "to": other, "node": node})
            events.append({"type": "TECH_SEND", "from": col["body"], "to": other,
                           "node": node, "at": rnd(t), "arrive": rnd(t + lag_y)})

    def gain(col, node, cause, t):
        """Colony gains a node: ledger, diffusion, gate/breakaway re-checks."""
        col["tech"].add(node)
        col["latent"].discard(node)
        events.append({"type": "TECH_UNLOCK", "colony": col["body"], "node": node,
                       "cause": cause, "at": rnd(t)})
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
                key = (dep, arr, c["body"], dest)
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
                if tc is None or tc["mature"] is None:
                    continue  # deferred: re-checked at every later step; never a step driver
            cand.append(max(float(s["year"]), now))
        bl = next_launch()
        if bl is not None:
            cand.append(bl[4])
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
            nc = new_colony(s["to"], s["frm"], s["origin"], s["arrive"], set(s["tech"]))
            ever_settled.add(s["to"])
            routes.add(frozenset((s["frm"], s["to"])))
            ev = {"type": "SETTLE", "from": s["frm"], "to": s["to"],
                  "origin": s["origin"], "depart": rnd(s["depart"]),
                  "arrive": rnd(s["arrive"])}
            gate = fx.mat_gate(s["to"])
            if all(g in nc["tech"] for g in gate):
                ev["mature"] = rnd(s["arrive"] + lag)
            events.append(ev)
            for node in sorted(nc["tech"]):
                if tech_mode != "off":
                    events.append({"type": "TECH_UNLOCK", "colony": s["to"], "node": node,
                                   "cause": "inheritance", "at": rnd(s["arrive"])})
            retarget(nc)
            check_maturation(nc, t)
        due_tr = sorted([x for x in transfers if abs(x["arrive"] - t) < 1e-9],
                        key=lambda x: (x["frm"], x["to"], x["node"]))
        for tr in due_tr:
            transfers.remove(tr)
            rc = colonies.get(tr["to"])
            if rc is None or rc["expired"] or tr["node"] in rc["tech"]:
                continue
            events.append({"type": "TECH_RECEIVE", "from": tr["frm"], "to": tr["to"],
                           "node": tr["node"], "at": rnd(t)})
            rc["latent"].add(tr["node"])
        # latent activations (step 1 re-check, colony-id order, cascading
        # within step 1 only). R24 pin: a node in the colony's maturation
        # gate activates on receipt even while immature - it is the
        # maturation mechanism itself; other nodes follow R23 10.3 holding.
        changed = True
        while changed:
            changed = False
            for body in sorted(colonies):
                c = colonies[body]
                if c["expired"]:
                    continue
                for node in sorted(c["latent"]):
                    if not all(p in c["tech"] for p in fx.nodes[node]["prereqs"]):
                        continue
                    if c["mature"] is not None or node in fx.mat_gate(body):
                        gain(c, node, "transfer", t)
                        changed = True
        # maturations due at t (gates already held)
        for body in sorted(colonies):
            c = colonies[body]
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
            for body in sorted(colonies):
                c = colonies[body]
                if not c["expired"] and abs(c["arrived"] + Ts - t) < 1e-9:
                    c["expired"] = True
                    if colonies.get(body) is c:
                        del colonies[body]
                    events.append({"type": "EXPIRE", "colony": body, "at": rnd(t)})
        # --- step (3) accrual + emergent unlocks ---
        advance_accrual(t)
        if tech_mode in ("emergent", "both"):
            for body in sorted(colonies):
                c = colonies[body]
                if c["expired"] or c["target"] is None:
                    continue
                if c["accrued"] >= eff_cost(c, c["target"]):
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
                    oc = colonies.get(fx.origin)
                    if oc is not None and not oc["expired"]:
                        targets = [oc]
                elif scope == "all-mature":
                    targets = [colonies[b] for b in sorted(colonies)
                               if colonies[b]["mature"] is not None and not colonies[b]["expired"]]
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
            c["next"] = dep + interval
            outcome = "SETTLE"
            if lam > 0:
                p = math.exp(-lam * tt)
                if not (failure_u(seed, c["body"], dest, dep) < p):
                    outcome = "SHIP_LOST"
            if outcome == "SHIP_LOST":
                events.append({"type": "SHIP_LOST", "from": c["body"], "to": dest,
                               "origin": c["body"], "depart": rnd(dep), "arrive": rnd(arr)})
            ships.append({"arrive": arr, "frm": c["body"], "to": dest,
                          "origin": c["body"], "tech": frozenset(c["tech"]),
                          "depart": dep, "settle": outcome == "SETTLE"})
            reserved.add(dest)

    for s in sched_pending:
        warnings.append("SCHEDULED_VOID: %s -> %s (never applied before horizon)"
                        % (s["node"], s["scope"]))
    out_colonies = []
    for c in sorted(colony_list, key=lambda c: (c["body"], c["arrived"])):
        out_colonies.append({
            "id": c["body"], "parent": c["parent"], "origin_id": c["origin_id"],
            "arrived": rnd(c["arrived"]),
            "mature": (rnd(c["mature"]) if c["mature"] is not None else None),
            "is_origin": c["is_origin"],
            "origin_since": (rnd(c["origin_since"]) if c["origin_since"] is not None else None),
            "tech_unlocked": sorted(c["tech"])})
    settled = len({b for b in ever_settled if b != fx.origin})
    matured = len({c["body"] for c in colony_list
                   if c["body"] != fx.origin and c["mature"] is not None and c["mature"] <= end})
    origins = [{"origin_id": c["body"], "body": c["body"],
                "became_origin_at": rnd(c["origin_since"])}
               for c in sorted(colony_list, key=lambda c: c["body"]) if c["is_origin"]]
    return {"schema": "public.world-systems.expansion.r24.v1",
            "start_year": start, "end_year": end, "payload": payload,
            "settled": settled, "matured": matured,
            "colonies": out_colonies, "origins": origins,
            "events": events, "warnings": warnings}


def load_fixture(sol_path, model_path):
    with open(sol_path) as h:
        sol = json.load(h)
    with open(model_path) as h:
        model = json.load(h)
    return Fixture(sol, model)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit("usage: oracle.py scenario.json sol.json model.json")
    with open(sys.argv[1]) as h:
        scenario = json.load(h)
    fx = load_fixture(sys.argv[2], sys.argv[3])
    print(json.dumps(compute(scenario, fx), sort_keys=True))
