#!/usr/bin/env python3
"""R31 Qualification DOE: neutral cases KH1-KH8 (README §4 + knowledge.json)."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import knowledge as k  # noqa: E402


def run(out_path: Path) -> dict:
    led = k.ImmutableLedger({
        "events": [
            {"type": "SETTLE", "from": "SOL", "to": "A", "at": 2405.5},
            {"type": "EXPIRE", "colony": "B", "cause": "lifetime", "at": 2705.0},
        ]
    })
    rows = []

    # KH1: no-witness vs witness
    s1 = k.KnowledgeStore(led)
    o_miss = s1.observe("SOL", 1, 2705.0, in_horizon=False)
    o_hit = s1.observe("A", 0, 2405.5, in_horizon=True)
    a_hit = s1.record_assertion("a0", "A", 0, 2406.0, {"to": "A"})
    rows.append({"case": "KH1", "missed_obs": o_miss is None, "witness_status": a_hit.epistemic_status, "pass": (o_miss is None and o_hit is not None and a_hit.epistemic_status == "direct-witness")})

    # KH2: conflicting honest accounts without mutating ledger
    s2 = k.KnowledgeStore(led)
    dig0 = led.digest
    x1 = s2.record_assertion("x1", "A", 1, 2706.0, {"cause": "lifetime"}, epistemic_status="contested", issuer_drift=0.1)
    x2 = s2.record_assertion("x2", "C", 1, 2707.0, {"cause": "overshoot"}, epistemic_status="contested", issuer_drift=0.6)
    rows.append({"case": "KH2", "ledger_immutable": led.digest == dig0, "statuses": [x1.epistemic_status, x2.epistemic_status], "pass": (led.digest == dig0 and x1.epistemic_status == "contested" and x2.epistemic_status == "contested")})

    # KH3: isolation vs contact
    s3 = k.KnowledgeStore(led)
    s3.record_assertion("x1", "A", 0, 2406.0, {"to": "A"}, issuer_drift=0.0)
    tx3 = s3.transmit_assertion("tx3", "x1", "A", "D", 2410.0, leg_ly=10.0, speed_c=2.0, receiver_drift=0.5)
    rows.append({"case": "KH3", "receipt_time": tx3.transmission_receipt_time, "drifted": tx3.drifted, "pass": (tx3.transmission_receipt_time == 2415.0 and tx3.drifted)})

    # KH4: surviving vs lost archive
    s4 = k.KnowledgeStore(led)
    s4.record_assertion("x1", "A", 0, 2406.0, {"to": "A"})
    ar_a = s4.create_archive("arch-A", "pol:A", "public")
    ar_b = s4.create_archive("arch-B", "pol:B", "public")
    s4.store_in_archive("arch-A", "x1", 2406.0)
    s4.store_in_archive("arch-B", "x1", 2406.0)
    s4.lose_archive("arch-A", 2600.0, cause="vault")
    res_a = s4.retrieve("arch-A", "pol:A", 2650.0)
    res_b = s4.retrieve("arch-B", "pol:B", 2650.0)
    rows.append({"case": "KH4", "lost_count": len(res_a), "surviving_count": len(res_b), "pass": (len(res_a) == 0 and len(res_b) == 1)})

    # KH5: copies vs independent provenance
    s5 = k.KnowledgeStore(led)
    a1 = s5.record_assertion("a1", "A", 0, 2406.0, {"to": "A"})
    c1 = s5.transmit_assertion("c1", "a1", "A", "C", 2407.0, 4.0, 1.0)
    c2 = s5.transmit_assertion("c2", "a1", "A", "D", 2407.0, 6.0, 1.0)
    b1 = s5.record_assertion("b1", "SOL", 0, 2406.0, {"to": "A"})
    rows.append({"case": "KH5", "copies_indep": s5.independent_witness_count([a1, c1, c2]), "two_indep": s5.independent_witness_count([a1, c1, b1]), "pass": (s5.independent_witness_count([a1, c1, c2]) == 1 and s5.independent_witness_count([a1, c1, b1]) == 2)})

    # KH6: restricted access
    s6 = k.KnowledgeStore(led)
    s6.record_assertion("a1", "SOL", 0, 2406.0, {"to": "A"})
    s6.create_archive("arch-r", "pol:sol", "restricted")
    s6.store_in_archive("arch-r", "a1", 2406.0)
    denied = False
    try:
        s6.retrieve("arch-r", "pol:mars", 2410.0)
    except k.AccessDeniedError:
        denied = True
    rows.append({"case": "KH6", "access_denied": denied, "pass": denied})

    # KH7: discovery correcting prior view
    s7 = k.KnowledgeStore(led)
    old = s7.record_assertion("old", "B", 1, 2710.0, {"cause": "overshoot"}, epistemic_status="inferred")
    s7.retract_assertion("old", 2800.0)
    rows.append({"case": "KH7", "old_status": old.epistemic_status, "pass": (old.epistemic_status == "retracted")})

    # KH8: impossible knowledge before receipt (negative control)
    s8 = k.KnowledgeStore(led)
    s8.record_assertion("a1", "A", 1, 2705.0, {"colony": "B"})
    s8.transmit_assertion("tx", "a1", "A", "SOL", 2706.0, 10.0, 1.0)
    s8.create_archive("arch-sol", "pol:sol", "public")
    s8.store_in_archive("arch-sol", "tx", 2716.0)
    rejected = False
    try:
        s8.retrieve("arch-sol", "pol:sol", 2710.0)
    except k.CausalOrderError:
        rejected = True
    rows.append({"case": "KH8", "causal_rejected": rejected, "pass": rejected})

    assert all(r["pass"] for r in rows), rows
    doc = {"schema": "public.world-systems.r31.doe-knowledge.v1", "cases": rows}
    doc["digest"] = hashlib.sha256(k.canon(rows).encode("utf-8")).hexdigest()
    out_path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return doc


def main() -> int:
    ap = argparse.ArgumentParser(description="Run R31 qualification DOE (KH1-KH8).")
    ap.add_argument("--out", default=str(HERE / "results-knowledge.json"))
    args = ap.parse_args()
    doc = run(Path(args.out))
    print(f"R31_DOE_PASS: {len(doc['cases'])} cases, digest={doc['digest'][:16]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
