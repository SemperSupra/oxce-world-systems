#!/usr/bin/env python3
"""R30 Acceptance DOE: studies C1-C4 (README §7 + composition.json)."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import composition as c  # noqa: E402


def run(out_path: Path) -> dict:
    rows = []

    # C1: sol-dependency-cascade (europa K=0, marginal outer colonies lose hub supply)
    eur = c.map_sol_body("europa")
    c1_out = c.compose_sol_civ(
        {"start_year": 2025, "end_year": 2400, "propulsion_profile": "fusion-torch", "tier": "t123"},
        composition_mode="full",
        hub_lifetime_years=300.0,
    )
    c1_dep_lost = [e for e in c1_out["events"] if e["type"] == "DEPEND_LOST" and e.get("cause") == "supplier-expired"]
    c1_sup_exp = [e for e in c1_out["events"] if e["type"] == "EXPIRE" and e.get("cause") == "supplier-loss"]
    rows.append({
        "study": "C1",
        "europa_K": eur["K"],
        "depend_lost_count": len(c1_dep_lost),
        "supplier_loss_expire_count": len(c1_sup_exp),
        "pass": (eur["K"] == 0.0 and len(c1_dep_lost) >= 1 and len(c1_sup_exp) == len(c1_dep_lost)),
    })

    # C2: posture-export-control-sever
    c2_out = c.compose_sol_civ(
        {"start_year": 2025, "end_year": 2400, "propulsion_profile": "fusion-torch", "tier": "t123"},
        composition_mode="full",
        postures={"earth": "autarky"},
        hub_lifetime_years=None,
    )
    c2_ref = [e for e in c2_out["events"] if e["type"] == "REFUSE" and e.get("reason") == "export-control"]
    c2_dl = [e for e in c2_out["events"] if e["type"] == "DEPEND_LOST" and e.get("cause") == "export-control"]
    rows.append({
        "study": "C2",
        "refuse_export_control": len(c2_ref),
        "depend_lost_export_control": len(c2_dl),
        "pass": (len(c2_ref) >= 1 and len(c2_ref) == len(c2_dl)),
    })

    # C3: handoff-conservation-roundtrip
    snap = c.export_handoff(c1_out, source_head="r30-doe", handoff_year=2400.0)
    imp = c.import_handoff(snap)
    rows.append({
        "study": "C3",
        "handoff_digest": snap["handoff_digest"],
        "colonies_exported": len(imp["colonies"]),
        "conservation_totals": imp["conservation_totals"],
        "pass": (imp["handoff_digest"] == snap["handoff_digest"] and len(imp["colonies"]) >= 2),
    })

    # C4: compat-composition-off matches R24 oracle byte-for-byte
    sc4 = {"start_year": 2025, "end_year": 2200, "propulsion_profile": "chem-ion", "tier": "t1"}
    r24 = c._load_oracle("r24_oracle", c.R24_DIR / "oracle.py")
    fx = r24.load_fixture(str(c.R24_DIR / "sol.json"), str(c.R24_DIR / "model.json"))
    direct = r24.compute(sc4, fx)
    off_out = c.compose_sol_civ(sc4, composition_mode="off")
    d_match = (c.sha256_obj(direct) == c.sha256_obj(off_out))
    rows.append({
        "study": "C4",
        "compat_sha256_match": d_match,
        "pass": d_match,
    })

    assert all(r["pass"] for r in rows), rows
    doc = {"schema": "public.world-systems.r30.doe-composition.v1", "studies": rows}
    doc["digest"] = hashlib.sha256(c.canon(rows).encode("utf-8")).hexdigest()
    out_path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return doc


def main() -> int:
    ap = argparse.ArgumentParser(description="Run R30 acceptance DOE (C1-C4).")
    ap.add_argument("--out", default=str(HERE / "results-composition.json"))
    args = ap.parse_args()
    doc = run(Path(args.out))
    print(f"R30_DOE_PASS: {len(doc['studies'])} studies, digest={doc['digest'][:16]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
