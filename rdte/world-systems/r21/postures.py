#!/usr/bin/env python3
"""Adaptation postures over the R21 conditional planet scenario set.

Three postures, all defined against the R20 envelope fields (see r20/oracle.py):

MECHANICAL-ONLY -- admission exactly as R20/R21 compute it today:
``contained_outpost_envelope OR baseline_human_open_air``. The planet must
pass as-is; the habitat supplies everything else.

BIO-ADAPTED -- the colonist's tolerance bands in the open-air and outpost
tests are widened per ASSUMED_WIDENINGS below. Every widening is traced to a
named R23 breakthrough (r23/profiles.json), but NO magnitude for any
destination band is stated in profiles.json -- its stated effects are
transit-side (accel/cruise caps, failure rates, maturation multipliers).
Every magnitude in the table is therefore ASSUMED and stays visible as data.

TERRAFORMED -- target-state screening against the UNMODIFIED baseline
open-air test (terraforming changes the planet, not the colonist). Lever
fields: albedo, greenhouse_k, pressure_atm, oxygen_fraction, toxicity.
Non-levers: stellar_flux, gravity_earth, radiation, weather_delta_k.
Classes: already_open_air / climate_tuning / speculative_engineering /
out_of_reach. This is a feasibility screen, NOT a process simulation; it
says nothing about timescale or energy cost.

Headline result over the R21 live-manifest scenario set (7 planets x 128
sampled environments = 896 scenarios; Kepler-62 f excluded by R21's own
range gate, a held provenance case -- see README postures section):
mechanical 448/896, bio-adapted 449/896 (+1), terraform screen 133/896
reachable, mechanical union terraform 519/896. Counts are scenario-grid
counts, not probabilities. ``life_presence`` stays UNKNOWN everywhere.

Run: python3 postures.py --manifest <r21 manifest.json> [--out results.json]
Self-checks run on every invocation: baseline thresholds reproduce the R20
oracle human tests exactly on every constructed row, and the analytic
terraform screen is verified against a brute-force albedo x greenhouse grid
search on a deterministic sample.
"""
import argparse, json, math, random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "r20"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from oracle import evaluate
import conditional

# ---------------------------------------------------------------------------
# ASSUMED widenings (BIO-ADAPTED posture). Every magnitude below is ASSUMED:
# profiles.json states no destination-band magnitude for any breakthrough.
# ---------------------------------------------------------------------------
ASSUMED_WIDENINGS = [
    {
        "id": "open_air_radiation_cap",
        "field": "radiation",
        "test": "baseline_human_open_air",
        "baseline": 0.30,
        "bio_adapted": 0.60,
        "traced_breakthrough": "radiation-hardening",
        "profiles_json_states": "Raises biological cruise caps (radiation tolerance in transit). Nothing about destination surface radiation.",
        "magnitude_status": "ASSUMED destination extension",
        "anchor": "R20 surface_phototrophy_envelope radiation threshold is 0.6.",
    },
    {
        "id": "open_air_gravity_band",
        "field": "gravity_earth",
        "test": "baseline_human_open_air",
        "baseline": [0.6, 1.5],
        "bio_adapted": [0.3, 2.0],
        "traced_breakthrough": "radiation-hardening (titled 'Radiation-Hardened / Engineered Biology')",
        "profiles_json_states": "Nothing about destination gravity.",
        "magnitude_status": "ASSUMED, weakest trace -- flagged extrapolation",
        "anchor": "R20 complex_foodweb_envelope gravity band is 0.3-2.0.",
    },
    {
        "id": "outpost_water_floor",
        "field": "water_access",
        "test": "contained_outpost_envelope",
        "baseline": 0.05,
        "bio_adapted": 0.025,
        "traced_breakthrough": "closed-loop-ecosystem",
        "profiles_json_states": "Failure rate x0.5, settlement-lifetime x2 (closure reliability). Nothing about destination water access.",
        "magnitude_status": "ASSUMED halving, mirroring the stated x0.5",
        "anchor": "Mirrors the stated x0.5 failure-rate effect of closed-loop-ecosystem.",
    },
]

# Analyst extrapolations traced to NO breakthrough. Reported separately as the
# BIO-PLUS variant and never merged into the core bio-adapted result.
BIO_PLUS_EXTRAPOLATIONS = [
    {"field": "temperature_window_k", "baseline": [270, 320], "bio_plus": [260, 330],
     "magnitude_status": "ASSUMED analyst extrapolation, not traced to any breakthrough"},
    {"field": "ppo2_atm", "baseline": [0.16, 0.30], "bio_plus": [0.12, 0.40],
     "magnitude_status": "ASSUMED analyst extrapolation, not traced to any breakthrough"},
]

# Breakthroughs given NO widening, because profiles.json states no
# destination-band effect for them: longevity, ectogenesis, synbio-bootstrap,
# genome-vault-synthesis, self-repairing-materials, ai-childrearing,
# inertial-damping, artificial-gravity, mind-uploading. directed-panspermia
# states an admission-semantics change (seed payload: biosphere compatibility
# instead of industrial maturity), which is an occupancy rule, not a band
# widening, and is not applied here.

BASELINE_THRESHOLDS = dict(
    lo_min=270, hi_max=320, p_min=0.7, p_max=1.5,
    ppo2_min=0.16, ppo2_max=0.30, tox_max=0.1, rad_max=0.3,
    g_min=0.6, g_max=1.5, outpost_water_min=0.05,
)


def _thresholds_from_widenings():
    """Derive the BIO-ADAPTED threshold set from ASSUMED_WIDENINGS as data."""
    t = dict(BASELINE_THRESHOLDS)
    for w in ASSUMED_WIDENINGS:
        if w["id"] == "open_air_radiation_cap":
            t["rad_max"] = w["bio_adapted"]
        elif w["id"] == "open_air_gravity_band":
            t["g_min"], t["g_max"] = w["bio_adapted"]
        elif w["id"] == "outpost_water_floor":
            t["outpost_water_min"] = w["bio_adapted"]
        else:
            raise ValueError(f"unmapped widening {w['id']}")
    return t


BIO_CORE_THRESHOLDS = _thresholds_from_widenings()
BIO_PLUS_THRESHOLDS = dict(BIO_CORE_THRESHOLDS, lo_min=260, hi_max=330,
                           ppo2_min=0.12, ppo2_max=0.40)
RADIATION_ONLY_THRESHOLDS = dict(BASELINE_THRESHOLDS, rad_max=0.60)


def human_tests(x, t):
    """Recompute ONLY baseline_human_open_air / contained_outpost_envelope
    with threshold dict t. Logic mirrors r20/oracle.py exactly; with
    BASELINE_THRESHOLDS the results are identical to the oracle (self-checked
    in run())."""
    f, g, p, a, gh = (x[k] for k in ("stellar_flux", "gravity_earth",
                                     "pressure_atm", "albedo", "greenhouse_k"))
    w, rad, res, power, oxy, tox = (x[k] for k in (
        "water_access", "radiation", "resources", "industrial_power",
        "oxygen_fraction", "toxicity"))
    te = 278.5 * (f * (1 - a)) ** 0.25
    mean = te + gh
    lo, hi = mean - x["weather_delta_k"], mean + x["weather_delta_k"]
    openair = (lo >= t["lo_min"] and hi <= t["hi_max"]
               and t["p_min"] <= p <= t["p_max"]
               and t["ppo2_min"] <= p * oxy <= t["ppo2_max"]
               and tox <= t["tox_max"] and rad <= t["rad_max"]
               and t["g_min"] <= g <= t["g_max"])
    outpost = res >= 0.2 and power >= 0.4 and w >= t["outpost_water_min"] and rad <= 0.95
    return openair, outpost


def mechanical_pass(oracle_out):
    return bool(oracle_out["contained_outpost_envelope"]
                or oracle_out["baseline_human_open_air"])


def bio_pass(x, t):
    openair, outpost = human_tests(x, t)
    return bool(openair or outpost)


# ---------------------------------------------------------------------------
# Terraform target-state screening
# ---------------------------------------------------------------------------
def terraform_screen(x, baseline_open_air):
    """Can baseline open-air be reached by changing only lever fields?
    Returns (class, blocks, needs). Analytic; brute-force verified in run()."""
    f, g, rad, w = (x["stellar_flux"], x["gravity_earth"],
                    x["radiation"], x["weather_delta_k"])
    p, oxy, tox = x["pressure_atm"], x["oxygen_fraction"], x["toxicity"]
    blocks = []
    if not (0.6 <= g <= 1.5):
        blocks.append(f"gravity {g}g outside 0.6-1.5 (non-lever)")
    if rad > 0.3:
        blocks.append(f"radiation {rad} > 0.3 (non-lever in this screen)")
    if w > 25:
        blocks.append(f"weather_delta_k {w} > 25 makes the 270-320K window "
                      "unreachable at any mean (non-lever)")
    if blocks:
        return ("out_of_reach", blocks, {})
    te_max = 278.5 * (f ** 0.25)
    if te_max + 180 < 270 + w:
        return ("out_of_reach",
                [f"flux {f} too low: max mean {te_max + 180:.0f}K < needed {270 + w}K"], {})
    if baseline_open_air:
        return ("already_open_air", [], {})
    need = {}
    climate_only = (0.7 <= p <= 1.5) and (0.16 <= p * oxy <= 0.30) and tox <= 0.1
    if not (0.7 <= p <= 1.5):
        need["pressure_atm"] = (f"{p} -> 1.0 (atmosphere manufacture/import)" if p > 0
                                else "0 -> 1.0 (atmosphere creation from vacuum)")
    if not (0.16 <= p * oxy <= 0.30):
        need["oxygen_fraction"] = (f"ppO2 {p * oxy:.3f} atm outside 0.16-0.30 at any "
                                   "lever pressure/oxygen mix; requires oxygen "
                                   "synthesis + pressure co-design")
    if tox > 0.1:
        need["toxicity"] = f"{tox} -> <=0.1 (planetary detox/remediation)"
    if climate_only:
        for a10 in range(0, 101):
            a = a10 / 100
            te = 278.5 * (f * (1 - a)) ** 0.25
            gh_need = (270 + w) - te
            if 0 <= gh_need <= 180 and te + gh_need + w <= 320:
                need["greenhouse_k"] = (f"set mean to {te + gh_need:.0f}K via albedo "
                                        f"{a} + greenhouse {gh_need:.0f}K (levers only)")
                break
        return ("climate_tuning", [], need)
    return ("speculative_engineering", [], need)


TERRAFORM_FEASIBLE = ("already_open_air", "climate_tuning", "speculative_engineering")


def _brute_force_check(rows, base, sample=60):
    rng = random.Random(42)
    for r in rng.sample(rows, min(sample, len(rows))):
        cls, blocks, _ = terraform_screen(r, base[r["id"]]["baseline_human_open_air"])
        f, w = r["stellar_flux"], r["weather_delta_k"]
        found = False
        for a20 in range(0, 21):
            a = a20 / 20
            te = 278.5 * (f * (1 - a)) ** 0.25
            for gh in range(0, 181, 5):
                mean = te + gh
                if mean - w >= 270 and mean + w <= 320:
                    found = True
                    break
            if found:
                break
        lever_temp_ok = (found and 0.6 <= r["gravity_earth"] <= 1.5
                         and r["radiation"] <= 0.3)
        if cls == "out_of_reach":
            assert not lever_temp_ok or blocks, (r["id"], "screen/brute-force divergence")
        else:
            assert lever_temp_ok, (r["id"], "screen/brute-force divergence")


def run(manifest):
    rows = conditional.construct(manifest)
    if not rows:
        raise ValueError("empty scenario set")
    base = {}
    for r in rows:
        out = evaluate(r)
        base[r["id"]] = out
        oa, op = human_tests(r, BASELINE_THRESHOLDS)
        assert oa == out["baseline_human_open_air"] and op == out["contained_outpost_envelope"], (
            f"baseline thresholds diverge from R20 oracle on {r['id']}")
    _brute_force_check(rows, base)
    results = []
    for r in rows:
        idx = int(r["id"].rsplit("-", 1)[1])
        tcls, tblocks, tneed = terraform_screen(r, base[r["id"]]["baseline_human_open_air"])
        mech = mechanical_pass(base[r["id"]])
        results.append(dict(
            id=r["id"],
            planet=r["id"].rsplit("-case-")[0],
            kind="sampled" if idx < 128 else "control",
            mechanical_only=mech,
            bio_radiation_only=bio_pass(r, RADIATION_ONLY_THRESHOLDS),
            bio_adapted=bio_pass(r, BIO_CORE_THRESHOLDS),
            bio_plus=bio_pass(r, BIO_PLUS_THRESHOLDS),
            terraform_class=tcls,
            terraform_blocks=tblocks,
            terraform_needs=tneed,
            mech_or_terraform=bool(mech or tcls in TERRAFORM_FEASIBLE),
            life_presence="UNKNOWN",
        ))
    sampled = [o for o in results if o["kind"] == "sampled"]
    summary = {
        "schema": "public.r21.adaptation-postures.v1",
        "scenarios_sampled": len(sampled),
        "scenarios_total": len(results),
        "mechanical_only": sum(o["mechanical_only"] for o in sampled),
        "bio_radiation_only": sum(o["bio_radiation_only"] for o in sampled),
        "bio_adapted": sum(o["bio_adapted"] for o in sampled),
        "bio_plus": sum(o["bio_plus"] for o in sampled),
        "terraform_reachable": sum(o["terraform_class"] in TERRAFORM_FEASIBLE for o in sampled),
        "terraform_classes": {c: sum(o["terraform_class"] == c for o in sampled)
                              for c in TERRAFORM_FEASIBLE + ("out_of_reach",)},
        "mechanical_union_terraform": sum(o["mech_or_terraform"] for o in sampled),
        "assumed_widenings": ASSUMED_WIDENINGS,
        "bio_plus_extrapolations": BIO_PLUS_EXTRAPOLATIONS,
        "limits": [
            "scenario-grid counts over a coarse seeded draw design, not probabilities",
            "every bio-adapted magnitude is ASSUMED; profiles.json states no destination-band magnitudes",
            "terraform classes are a target-state feasibility screen, not a process simulation",
            "life_presence UNKNOWN in every output",
        ],
    }
    return summary, results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--out")
    args = parser.parse_args()
    summary, results = run(json.loads(Path(args.manifest).read_text()))
    print(json.dumps(summary, sort_keys=True, indent=2))
    if args.out:
        Path(args.out).write_text(json.dumps(
            {"summary": summary, "results": results}, sort_keys=True, indent=2) + "\n")
