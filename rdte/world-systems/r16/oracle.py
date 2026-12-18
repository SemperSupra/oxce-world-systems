#!/usr/bin/env python3
"""Independent spherical-law-of-cosines geometry oracle, standard library only."""
import json
import math
import sys
from collections import deque


def compute(data):
    sites = data["objects"]
    if data["schema"] != "synthetic.stellar-route.v1" or not 2 <= len(sites) <= 128:
        raise ValueError("invalid input")
    max_leg = data["max_leg_ly"]
    if not math.isfinite(max_leg) or not 0 <= max_leg <= 1_000_000:
        raise ValueError("invalid leg")
    ids = {}
    for i, site in enumerate(sites):
        name, ra, dec, distance = site["id"], site["ra_deg"], site["dec_deg"], site["distance_ly"]
        if not name or len(name) > 64 or name in ids:
            raise ValueError("duplicate or invalid id")
        if not all(math.isfinite(x) for x in (ra, dec, distance)) or not (0 <= ra < 360 and -90 <= dec <= 90 and 0 <= distance <= 1_000_000):
            raise ValueError("invalid position")
        ids[name] = i
    if data["origin"] not in ids or data["destination"] not in ids or sites[ids[data["origin"]]]["distance_ly"] != 0:
        raise ValueError("invalid origin/destination")

    def sep(a, b):
        p, q = (math.radians(x["dec_deg"]) for x in (a, b))
        dra = math.radians(a["ra_deg"] - b["ra_deg"])
        cosangle = max(-1, min(1, math.sin(p) * math.sin(q) + math.cos(p) * math.cos(q) * math.cos(dra)))
        aa, bb = a["distance_ly"], b["distance_ly"]
        return math.sqrt(max(0, aa * aa + bb * bb - 2 * aa * bb * cosangle))

    graph = {s["id"]: [] for s in sites}
    edges = 0
    for i, a in enumerate(sites):
        for b in sites[i + 1 :]:
            if sep(a, b) <= max_leg + 1e-9:
                graph[a["id"]].append(b["id"])
                graph[b["id"]].append(a["id"])
                edges += 1
    for neighbors in graph.values():
        neighbors.sort()
    origin = data["origin"]
    parent = {origin: None}
    todo = deque([origin])
    while todo:
        here = todo.popleft()
        for other in graph[here]:
            if other not in parent:
                parent[other] = here
                todo.append(other)
    path = []
    dest = data["destination"]
    if dest in parent:
        at = dest
        while at is not None:
            path.append(at)
            at = parent[at]
        path.reverse()
    n = len(sites)
    return {
        "schema": "synthetic.stellar-route.receipt.v1", "points": n, "pairs": n * (n - 1) // 2,
        "edges": edges, "reachable": sorted(parent), "path": path,
    }


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: oracle.py fixture.json")
    with open(sys.argv[1], encoding="utf-8") as file:
        print(json.dumps(compute(json.load(file)), sort_keys=True, separators=(",", ":")))
