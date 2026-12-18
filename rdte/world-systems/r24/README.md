# R24 — Solar System Expansion: a measured fixture, a delta-v transport model, and an in-system tech tree

Status: DESIGN + FIRST IMPLEMENTATION SLICE LANDED (owner-commissioned 2026-12-18; implementation owner-authorized 2026-12-18, "Implement Sol first"). The engine (`cmd/sol`, Go + independent Python oracle `oracle.py`), pinned ASSUMED constants (`model.json`), and the 36-cell DOE (`doe.py`, `results.json`, `RESULTS.md`) implement §§2–5 below; the design text is unchanged. Implemented vs NOT_RUN is listed in RESULTS.md. Authority: SemperSupra/oxce-mods-private#39. Pattern: R23 (`rdte/world-systems/r23/`). Research basis: `~/workspace/research_notes/r24-solar-system-20261218/` (`transport-and-technology.md`, `bodies-and-resources.md`, `key-sources.md`). Machine-readable fixture: `sol.json` (schema `public.world-systems.r24.sol.v1`), consistency-checked by `validate_sol.py` and loaded directly by both engines. Every number below is either in `sol.json` with a research source or labelled ASSUMED. Assertion tier: measured where NASA/mission sources measure; ASSUMED where they do not — the design never upgrades an assumption by repeating it.

## 0. Why this exists

R18–R23 model interstellar expansion over a fictional 8-star fixture with light-year legs and a single cruise-speed number (R23 added profiles, payloads, breakthroughs, and a tech tree). Mark's question (2026-12-18): can the same analysis run *inside our actual solar system*, on today's science — and then per star system generally? R24 is that design. Three things change and one thing does not:

- The fixture is **measured, not invented**: real bodies, real environments, real delta-v budgets.
- The transport currency is **delta-v and orbital windows**, not light-years at cruise speed. In-system, *when* you may leave is set by orbital mechanics, not policy.
- Light lag shrinks from years to **minutes–hours**, so communication delay, tech diffusion, and meme spread operate inside one civilization's lifetime.
- Unchanged: the R23 machinery — profiles, payload maturation semantics, the deterministic failure draw, per-colony tech accrual/diffusion, and the dual-implementation parity rule.

## 1. Per-system fixture schema

A fixture is `{star, bodies[]}`. Each body carries: `id`, `name`, measured environment (gravity, temperature, atmosphere, radiation), `isru[]` feedstocks, `hazards[]`, an R20-style envelope/admission mapping (which payload profiles may be admitted, gated by hazards — e.g. Europa's radiation excludes unshielded surface admission outright), `roles[]` drawn from {origin, waystation, industrial, settlement, science-only, excluded} with reasons, and a one-way light-lag range to the fixture's reference origin.

**Generalization.** The Sol fixture in `sol.json` is the worked instance. Any star system becomes a fixture of the same shape: an interstellar arrival (an R23 SETTLE event at a star) *seeds* a fixture — the arriving payload's origin becomes the fixture's local origin, bodies are populated from survey data (measured for Sol; for exoplanet systems, drawn from the R19/R21 NASA-parameter machinery and labelled ASSUMED), and in-system expansion then runs under this design's transport model. Free-space nodes (Lagrange points, rotating stations) are bodies with `gravity = null` and habitat-internal atmosphere.

### 1.1 The Sol body catalog (from `sol.json`; roles with reasons)

| Body | g (m/s²) | Defining facts | Roles |
|---|---|---|---|
| earth | 9.81 | origin; LEO is the delta-v reference node | origin |
| moon | 1.62 | polar ice 5.6±2.9 wt% (LCROSS); dust hazard; 3-day transfer | waystation, industrial, settlement |
| mars | 3.71 | 0.67 mSv/day surface; perchlorates 0.4–0.6 wt%; MOXIE O₂ proven at gram scale | settlement, industrial, breakaway-origin candidate |
| venus-cloud | 8.73 | ~50 km: 30–75 °C, ~1 atm (HAVOC); acid corrosion; no surface | settlement (aerial only), science |
| mercury | 3.70 | polar ice; costliest orbit in fixture (13.1 km/s) | industrial (ASSUMED), science |
| ceres | 0.28 | water 17–27% of mass (models); brines; belt hub geometry | waystation, industrial, settlement |
| belt-general | — | C ~75% / S ~17% / M ~8% classes; per-object fixtures needed to implement | industrial |
| europa | 1.314 | **~5.4 Sv/day surface radiation** — surface settlement excluded by physics, not policy | science-only (surface) |
| ganymede | 1.43 | own magnetosphere (benefit unquantified); ocean under ~130–150 km ice | settlement, industrial, outer-origin candidate |
| callisto | 1.24 | outside main Jovian belts; NASA HOPE 2003 crewed-study choice | settlement, Jovian waystation, outer-origin candidate |
| enceladus | 0.113 | plumes ~200 kg/s sampleable water; hydrothermal H₂ | science, industrial (ASSUMED) |
| titan | 1.352 | 1.45 atm N₂/CH₄; hydrocarbon seas; ~1% Earth solar flux | settlement, industrial, outer-origin candidate |
| triton | 0.779 | 38 K, coldest measured; one flyby of knowledge (1989) | science, far-future settlement |
| free-space | — | Lagrange stability known; spin gravity never crewed; shielding mass is the variable | settlement (conditional), waystation |

## 2. In-system transport model

**Currency: delta-v from LEO (km/s)**, tabled in `sol.json` in two honest columns — departure-to-transfer and end-to-end — because mixing them is the classic error (the research file warns against it explicitly). Headline budgets: Moon surface 5.9 (all propulsive); Mars surface ~4.9 aerobraked; Mercury orbit 13.1 (the fixture's most expensive planetary destination); Ceres orbit 9.4–9.6; Titan 7.3 and Triton 10.5 *only with aerocapture credited* — hence the `aerocapture-routine` tech node below.

**Windows.** Departure epochs are orbital: Hohmann transfer + synodic period per pair (`sol.json: windows`) — Mars 259 d transfer, windows every 780 d (~26 months); Venus 146/584; Mercury 105/116; Ceres 473/467; Jupiter 2.73 yr/399 d; Saturn 6.05 yr/378 d; Neptune 30.6 yr Hohmann (never flown; Voyager 2 took ~12 yr with a Jupiter assist). In engine terms, R23's `launch_interval` policy knob is *replaced* on windowed legs by the synodic clock: a colony may be ready and still wait.

**Propulsion profiles** (R23 profile semantics, in-system classes; full data in `sol.json`): `chem` (T1; Isp 350–465 s; impulsive budgets as tabled), `sep-ion` (T1 uncrewed; Dawn/NSTAR 3,100 s, 92 mN, ~11.5 km/s mission delta-v; low-thrust budgets differ from impulsive — LEO→LLO ~8.0 electric vs ~4.0 impulsive — and windows soften at time cost, ASSUMED rule), `ntp` (T2; 825–850 s demonstrated on the ground by NERVA, never flown; activates only with `nuclear-thermal-flight`), `nep` (T2/T3; concepts above Kilopower's 1 kWe ground demo), `fusion-in-system` (T3; TRL 1–3, no operating hardware ever; windows largely irrelevant, ASSUMED).

**Light lag.** One-way minutes per body in `sol.json` (Moon ~1.3; Mars 3–22; Jupiter system 33–53; Saturn system 67–92; Triton ~240–260; all ASSUMED from geometry). Diffusion and meme transmission in R23 §10 run at c over routes; in-system the same machinery runs at minute scale, so a breakthrough on Mars reaches Earth inside a policy cycle, while Earth–Titan coordination carries a 2–3 hour round trip — command latency becomes a real constraint on centralized control, and a mechanical argument for local autonomy (breakaway pressure) that the interstellar model gets for free from distance.

## 3. In-system tech tree (R23 §10 schema)

Tiers: **T1 flown/demonstrated, T2 in-development/plausible (no new physics), T3 speculative/fictional.** `tech_tiers_enabled[]` gating identical in spirit to R23: T1-only vs T1+T2 vs all-tiers is one scenario switch. Nodes (prereqs and full effects in `sol.json`):

- `reusable-heavy-lift` (T1) — baseline departures. Falcon 9 reuse operational; Starship in flight test.
- `orbital-refuelling` (T2) — unlocks full departure budgets for crewed Mars/Venus legs; cost shape >10 tankers per HLS-class landing (NASA OIG). Ship-to-ship transfer not yet attempted.
- `isru-propellant` (T2) — Mars return/ascent without landed return propellant; the node that turns Mars from expedition to settlement economics. MOXIE anchor is gram-scale O₂ only; end-to-end propellant is NOT demonstrated and the design does not pretend otherwise.
- `closed-loop-eclss` (T2) — settlement role anywhere beyond the Moon requires it; ISS water recovery 93–94% (98% with Brine Processor, NASA 2023) is the measured state, full closure unachieved.
- `in-space-construction` (T2) ← `reusable-heavy-lift` — stations, orbital assembly; OSAM-1 cancelled, Archinaut unflown: this tier label is "plausible", not "underway".
- `spin-gravity` (T2) ← `in-space-construction` — unlocks the free-space settlement role. Never flown as a habitat; Gemini 11's tether demo (~0.00015 g, 1966) is the entire flight heritage.
- `radiation-shielding-scale` (T2) — unlocks Mars transit/surface within dose limits; explicitly does *not* unlock Europa's surface (5.4 Sv/day).
- `nuclear-thermal-flight` (T2) — activates `ntp`. NERVA ground heritage; DRACO cancelled 2025, no funded flight programme at research date.
- `fission-power-scale` (T2) — outer-system surface power (Titan at ~1% solar flux makes this load-bearing, not optional) and useful `nep`.
- `aerocapture-routine` (T2) — credits the aerocapture-dependent budgets (Titan, Triton).
- `fusion-propulsion` (T3) ← `fission-power-scale` — activates `fusion-in-system`; outer system becomes routine.
- `terraforming` (T3) ← `closed-loop-eclss`, `fusion-propulsion` — a flag only, per §6: not a modelled process in this design.

Research accrual, diffusion, loss-on-EXPIRE, exclusivity, emergent/scheduled regimes: inherited from R23 §10 unchanged, with accrual rates and costs per node to be set by the implementation slice (ASSUMED until then — the design fixes structure and anchors, not invented rate constants).

## 4. Multi-origin model

Earth is origin 0. A settled node becomes a **breakaway origin** when (a) its settlement matures (R23 maturation semantics for its payload mix), and (b) it holds the launch-enabling tech set for its local legs (e.g. Mars needs `isru-propellant` + `closed-loop-eclss` to originate return-capable traffic; Callisto needs `fission-power-scale` for outer-system legs). From that event it carries its own `origin_id` on LAUNCH/SETTLE ledger events, its own accrual, cadence, and tech state. **"Multiple civilizations" mechanically** = multiple origins whose tech states and launch policies diverge — no shared accrual pool — coupled only by diffusion at light-lag speed over routes actually flown. Divergence is therefore measurable (per-origin unlock years for the same node), exactly the uneven-development readout R23 slice 2 specified, now at solar-system scale. Breakaway candidates in the fixture: mars, moon, callisto, ganymede, titan.

## 5. Engine delta spec (vs R23)

**Reused unchanged:** propulsion/payload profile semantics (§2–3 of R23), payload maturation meanings, the §6.3 integer failure draw, settlement lifetime Ts, tech accrual/diffusion/loss machinery (§10), ledger event vocabulary, dual-implementation parity requirement, paired-run impact protocol.

**New:** (1) fixture input (`sol.json` schema) selected by `fixture=sol`; fixture-free scenarios untouched. (2) Leg feasibility = delta-v budget check per propulsion profile (impulsive vs low-thrust budget tables), replacing distance/speed. (3) Launch epochs on windowed legs = next synodic window at/after readiness (deterministic; both implementations compute from the same window table). (4) Travel time = transfer duration from the window table (Hohmann-class) or profile function for low-thrust/fusion (ASSUMED forms, to be pinned by the implementation slice). (5) Diffusion/meme delay = light-lag table instead of ly/c.

**Backward compatibility (hard requirement):** every R23 result — the §6.5 acceptance cell and both DOE results files — must reproduce exactly with the R24 engine changes present but no fixture named. The fixture is additive; it may not perturb the interstellar path.

## 6. First DOE sketch (design only — sized, NOT run)

36 cells: tier sets {T1} × {T1+T2} × {all tiers} × horizons {2100, 2150, 2200} × propulsion {chem, best-available-per-tier} (18 cells, Earth origin, metric: nodes settled/matured + first-settlement year per body); Mars-window sensitivity: chem Mars settlement at window-strict vs window-relaxed (ASSUMED off-window penalty) × 3 tier sets (6 cells); breakaway: Mars-origin enabled vs disabled × 2 tier sets × 2 horizons (8 cells, metric: outer-system first-settlement years with/without a Mars origin); light-lag governance probe: diffusion on/off × 2 (4 cells, metric: per-origin unlock-year spread for `isru-propellant`). Expected qualitative result to be tested, not assumed: T1-only stalls at the Moon/Mars with expedition economics; `isru-propellant` + `orbital-refuelling` (T2) is where settlement (vs visitation) begins; outer-system settlement before 2150 requires T3 or a breakaway origin. Implementation slice sizes the final grid.

## 7. NOT_COVERED / open questions for Mark

- **Implementation was a separate slice** — authorized 2026-12-18 and landed with this workcell (engine §5 + DOE §6 executed; see RESULTS.md). The exoplanet-fixture and viewer items below remain unauthorized.
- **Terraforming is a T3 node/flag only**, not a modelled process; modelling it is a future design question, not a parameter.
- **Economics and politics are out of scope**: no cost curves, no governance model beyond the mechanical origin/divergence definitions of §4. The research surfaced no load-bearing exception that forces economics into the physics layer; if Mark wants a cost axis, it should be its own workcell.
- Per-object belt fixtures (named asteroids) deferred; `belt-general` is a class node only.
- Accrual rates/costs for in-system tech nodes are structural here, numeric in the implementation slice (ASSUMED until set against the research anchors).
- Open for Mark: (a) should Venus-cloud settlement stay in the main grid or move to a sensitivity arm? (b) is 2200 the right outer horizon, or should the DOE extend to 2300 for the T1-only case? (c) does he want the arrival-seeded exoplanet fixture (TRAPPIST-1 / Alpha Centauri) designed next, or Sol implemented first?
