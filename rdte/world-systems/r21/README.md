# R21 — observed physical parameters and conditional environment tests

Existing World Systems #39 science work, not new simulation. Composes exact public R17 NASA target-list parsing, actual NASA PSCompPars physical parameters, and R20 independently qualified Go/Python environmental-envelope model. Public original/sanitized science only.

**Data contract**: For 8 previously selected known planetary candidates, query pl_name, hostname, best-mass and provenance, radius, insolation, equilibrium temperature, eccentricity, stellar effective temperature and luminosity, semimajor axis. Missing measurements stay null. Compute a **nominal gravity** in Earth units only when both best mass and radius are present, retaining best-mass provenance; a mass derived from Msin(i) is NOT necessarily true mass. Where insolation is absent, optionally derive a circular-orbit approximation from luminosity and semimajor axis, with distinct provenance. NASA composite fields may combine references. No star systems without detectable planets are represented.

**Conditional, not predictive**: Fix available nominal flux and gravity within model range. For unknown values use clearly labeled assumptions. Generate 128 reproducible hypothetical environments + three counterfactual controls per planet. Vary atmospheric pressure and oxygen, greenhouse forcing, albedo, access to water, geothermal heat, nutrient availability, radiation exposure, weather severity, industrial resources, infrastructure, toxicity and planetary protection. Go and Python independently verify all scenario outputs; no actual exoplanet atmospheric composition, weather, indigenous life or resource discovery is asserted. `life_presence` stays UNKNOWN in every case.

**Public CI**: pinned read-only checkout, exact anonymous bounded NASA TAP GET, initial fictional negative controls, standard Ubuntu runner, eight-minute/12-minute job caps, compact three-day evidence. NASA properties raw CSV, SHA, query, timestamp, missing values and assumption provenance survive in the receipt. The repository and world-bible/canon acceptance remain in their existing DLE owners; R21 does not modify stock OXCE.

Follow-on: complete Gaia/stars cross-match; model radiative climate using published tools (ExoPlaSim, NASA ROCKE-3D) on select scenarios and screen resource-dependent colony maturation as a separate DOE. No automatic life, geography, civilization or art promotion.

## Adaptation postures (postures.py)

`postures.py` layers three adaptation postures over the scenario set above, all defined against the R20 envelope fields. **Mechanical-only**: admission exactly as R20/R21 compute it (`contained_outpost_envelope OR baseline_human_open_air`); the planet must pass as-is. **Bio-adapted**: the colonist's tolerance bands are widened per the `ASSUMED_WIDENINGS` table inside `postures.py` — every widening is traced to a named R23 breakthrough (`radiation-hardening`, `closed-loop-ecosystem`), but `profiles.json` states no destination-band magnitude for any of them, so **every magnitude is ASSUMED and stays visible as data in the file**. **Terraforming screen**: a target-state feasibility screen against the *unmodified* baseline open-air test (lever fields albedo, greenhouse, pressure, oxygen fraction, toxicity; gravity, radiation and weather amplitude are non-levers) — a screening classification, **not** a process simulation, and silent on timescale and energy cost.

Results over the live-manifest scenario set (7 planets × 128 sampled environments = 896 scenarios; NASA source SHA-256 `e7d4bbe1…`):

| Posture | Colonizable scenarios |
|---|---|
| Mechanical-only | **448 / 896** (445 contained-outpost, only 3 open-air) |
| Bio-adapted | **449 / 896** (+1) |
| Terraforming screen → open-air reachable | **133 / 896** (3 already, 8 climate-tuning, 122 speculative-engineering) |
| Mechanical ∪ terraforming | **519 / 896** |

**Bio-resolution caveat**: the entire bio-adapted gain is one scenario (LHS 1140 b-case-097, flipped by the gravity-band widening). The best-traced widening — radiation tolerance from `radiation-hardening` — flips **zero** scenarios, because R21's radiation draws are only {0.2, 0.85} and the widened cap (0.6) falls in the empty gap between them: the scenario grid has no resolution in the band where radiation-hardening would matter. That is a property of the draw grid, not a finding about biology; at this resolution the honest bio-adapted answer is "no measurable difference." Terraforming is a complement to containment, not a stronger version of it: 71 of its 133 reachable scenarios are ones mechanical containment cannot admit, while 386 mechanically colonizable scenarios can never become open-air (blocked by non-lever fields). Counts are scenario-grid counts, not probabilities; `life_presence` stays UNKNOWN in every posture output.

Per-planet representative screen (one fixed R21 baseline environment per planet at its NASA flux/gravity):

| Planet | Representative outcome |
|---|---|
| Ross 128 b | already open-air |
| TOI-700 d | already open-air |
| Kepler-186 f | climate-tuning only |
| Kepler-442 b | climate-tuning only |
| Proxima Cen b | climate-tuning only |
| TRAPPIST-1 e | climate-tuning only |
| LHS 1140 b | out of reach — gravity 1.87 g (non-lever) |
| Kepler-62 f | **excluded, no number reported** — catalogued nominal gravity 17.6 g from a disputed-mass provenance case (flagged in R22); excluded by R21's own range gate before any posture runs |

Full analysis (method, occupancy matrix by payload × envelope class × posture, per-scenario results): research notes `adaptation-postures-20261218/report.md` in workspace custody, pointer in the owning DLE (oxce-mods-private #39). Verification: `python3 -m unittest test_postures` plus `python3 postures.py --manifest <manifest.json>` — the baseline posture self-checks against the R20 oracle on every constructed row, and the run reproduces the counts above exactly from the analysis manifest.
