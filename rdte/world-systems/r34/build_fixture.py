#!/usr/bin/env python3
"""Build the R34 real-neighborhood fixture from the committed NASA
Exoplanet Archive snapshot.

Selection rule (deterministic): every distinct host system in the
snapshot (pscomppars composite table, sy_dist <= 7.67 pc = 25.0 ly)
becomes one fixture object, plus Sol as origin. Planet lists are the
archive's composite-catalog entries for that host, sorted by discovery
year then name. Inclusion follows the archive's composite table as-is:
this builder does not promote candidates or adjudicate disputed
planets; it only applies the documented data-quality exclusion below.

Distances: distance_ly = sy_dist (pc) * 3.26156, rounded to 4 decimals.
Coordinates are the archive's ra/dec (degrees, J2000) for the host.

Usage:
  python3 build_fixture.py \
    --snapshot fixtures/exoplanet-archive-snapshot-20261224.csv \
    --out fixtures/neighborhood.json
"""
import argparse, csv, json
from pathlib import Path

PC_TO_LY = 3.26156
MAX_PC = 7.67

# Display names / short canvas ids for hosts whose archive hostname is
# an abbreviation or a catalog designation with a common name.
NAMES = {
    "Proxima Cen": ("Proxima Centauri", "Proxima"),
    "Barnard's star": ("Barnard's Star", "Barnard"),
    "eps Eri": ("Epsilon Eridani", "Epsilon Eri"),
    "tau Cet": ("Tau Ceti", "Tau Ceti"),
    "eps Ind A": ("Epsilon Indi A", "Epsilon Ind"),
    "Kapteyn": ("Kapteyn's Star", "Kapteyn"),
    "GJ 411": ("Lalande 21185", "Lalande"),
    "Teegarden's Star": ("Teegarden's Star", "Teegarden"),
}

# Documented data-quality exclusions (host -> reason). Values are never
# corrected by hand; a host whose catalog row is not trusted is left
# out and the reason is recorded here and in the README.
EXCLUDE = {
    "Gl 725 B": "archive sy_dist (6.84 pc) is inconsistent with its binary "
                "companion Gl 725 A (3.52 pc); the pair is ~11.5 ly away. "
                "Distance not trusted, host excluded rather than corrected.",
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--snapshot", required=True)
    p.add_argument("--out", required=True)
    a = p.parse_args()

    rows = list(csv.DictReader(open(a.snapshot)))
    hosts = {}
    for r in rows:
        if float(r["sy_dist"]) > MAX_PC:
            continue
        h = hosts.setdefault(r["hostname"], {
            "ra": float(r["ra"]), "dec": float(r["dec"]),
            "pc": float(r["sy_dist"]), "spec": r["st_spectype"], "planets": []})
        h["planets"].append({"name": r["pl_name"],
                             "year": int(r["disc_year"]) if r["disc_year"] else None})

    objects = [{
        "id": "SOL", "name": "Sol (the Sun)", "ra_deg": 0.0, "dec_deg": 0.0,
        "distance_ly": 0.0, "spectral": "G2 V",
        "note": "Origin. The Solar System: 8 known planets.",
        "planets": [],
    }]
    excluded = []
    for hostname, h in hosts.items():
        if hostname in EXCLUDE:
            excluded.append({"host": hostname, "reason": EXCLUDE[hostname]})
            continue
        name, short = NAMES.get(hostname, (hostname, hostname))
        planets = sorted(h["planets"], key=lambda x: (x["year"] or 9999, x["name"]))
        objects.append({
            "id": short, "name": name, "hostname": hostname,
            "ra_deg": h["ra"], "dec_deg": h["dec"],
            "distance_ly": round(h["pc"] * PC_TO_LY, 4),
            "spectral": h["spec"], "planets": planets,
        })
    objects.sort(key=lambda o: (o["distance_ly"], o["id"]))
    ids = [o["id"] for o in objects]
    assert len(ids) == len(set(ids)), "duplicate fixture ids"

    fixture = {
        "schema": "real.neighborhood.v1",
        "max_leg_ly": 25,
        "origin": "SOL",
        "source": "NASA Exoplanet Archive pscomppars snapshot 2026-12-24 "
                  "(fixtures/exoplanet-archive-snapshot-20261224.csv); "
                  "selection: confirmed-planet host systems with sy_dist <= 7.67 pc.",
        "excluded": excluded,
        "objects": objects,
    }
    Path(a.out).write_text(json.dumps(fixture, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"status": "FIXTURE_OK", "objects": len(objects),
                      "excluded": [e["host"] for e in excluded]}, sort_keys=True))


if __name__ == "__main__":
    main()
