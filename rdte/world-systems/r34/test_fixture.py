#!/usr/bin/env python3
"""Validate the R34 neighborhood fixture against its snapshot and rule."""
import csv, json
from pathlib import Path

HERE = Path(__file__).resolve().parent
PC_TO_LY = 3.26156


def main():
    fixture = json.loads((HERE / "fixtures" / "neighborhood.json").read_text())
    rows = list(csv.DictReader(open(HERE / "fixtures" / " exoplanet-archive-snapshot-20261224.csv".strip())))
    objs = fixture["objects"]

    assert objs[0]["id"] == "SOL" and objs[0]["distance_ly"] == 0.0
    dists = [o["distance_ly"] for o in objs]
    assert dists == sorted(dists), "objects must be sorted by distance"
    assert len({o["id"] for o in objs}) == len(objs), "ids unique"

    snap_hosts = {r["hostname"] for r in rows if float(r["sy_dist"]) <= 7.67}
    excluded = {e["host"] for e in fixture["excluded"]}
    built = {o["hostname"] for o in objs if o["id"] != "SOL"}
    assert built | excluded == snap_hosts, "every snapshot host is built or excluded"
    assert not (built & excluded)

    by_host = {}
    for r in rows:
        by_host.setdefault(r["hostname"], []).append(r)
    for o in objs:
        if o["id"] == "SOL":
            continue
        src = by_host[o["hostname"]]
        assert abs(o["distance_ly"] - round(float(src[0]["sy_dist"]) * PC_TO_LY, 4)) < 1e-9
        assert o["ra_deg"] == float(src[0]["ra"]) and o["dec_deg"] == float(src[0]["dec"])
        assert len(o["planets"]) == len(src), "planet count matches snapshot rows"
        assert o["distance_ly"] <= 25.0 + 0.01
        assert 0.0 <= o["ra_deg"] < 360.0 and -90.0 <= o["dec_deg"] <= 90.0
    print("FIXTURE TEST PASS:", len(objs), "objects,", len(built), "hosts,",
          sum(len(o['planets']) for o in objs), "planets")


if __name__ == "__main__":
    main()
