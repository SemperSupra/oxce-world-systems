# R23 — Technology Layer: Propulsion Profiles × Payload Profiles × Breakthrough Toggles

Design workcell under World Systems #39 (authority: `SemperSupra/oxce-mods-private`
issue #39). **This is a design, not an engine.** It specifies a technology layer
for the R18/R19/R22 expansion lineage; no code in this directory runs a
simulation. Implementation is a later slice gated on this design (DOE plan in
§7).

> **Implementation status (slices 1–3, 2026-12-18):** the engine exists —
> Go (`cmd/expansion`) + independent Python oracle (`oracle.py`)
> implementing §6 (profile-driven travel time, payload maturation
> semantics and viability gates, D0–D5, Ts, the §6.3 deterministic
> failure draw, SHIP_LOST/FLYBY/EXPIRE events), §10 (the tech tree:
> emergent and scheduled regimes, tier gating, per-colony accrual,
> light-speed diffusion with latent holding, tech loss on EXPIRE, the
> longevity/mind-uploading exclusivity, default-off seeded jitter) and
> §3.6 (the meme payload: TRANSMIT/RECEIVE/ADOPT/REJECTED at exactly c,
> the §6.3-style receiver-capability draw, adoption lag =
> maturation_years) plus ship-borne carriage of a declared meme package
> (slice 3: a physical payload may carry a package intrinsically on
> SETTLE and/or spread it by transmission to founded colonies; see
> RESULTS.md slice 3 for the two-carrier model and the interpretations
> recorded there).
> Horizon is a first-class scenario parameter (`end_year`) throughout
> the DOE harnesses. The §6.5 acceptance test passes (R18 reference
> cell reproduced exactly), the §7 slice-1 DOE (68 cells) still
> reproduces its committed `results.json` byte-for-byte with the tree
> off, the slice-2 DOE v2 (29 cells, 58 parity executions) and the
> slice-3 meme DOE (11 cells, 22 parity executions; `results-meme.json`)
> pass locally and in CI; see `RESULTS.md`. NOT_RUN:
> relativistic-cruise/sleeper/cyborg DOE cells, viewer integration
> (§8), NASA geometry for the technology layer, and
> `local_cost_modifiers` (no envelope fields in this geometry) — those
> inputs fail closed rather than improvise semantics.

## 0. Why this exists

The R18/R19/R22 engines treat propulsion as one number (`speed_c`) with travel
time = distance / speed, assume every ship and colony succeeds, never let a
colony die, and never say what a ship carries. Three consequences:

- The speed knob silently assumes instantaneous acceleration and deceleration,
  which is the single largest hidden assumption in the model (quantified in §2:
  at 0.3 g the accel phases of an 11 ly leg span 4.3 ly of the leg).
- The maturation knob has no stated meaning: 15 years of *what*? The answer
  depends entirely on whether the ship carries a crew, embryos, or a factory.
- Nothing can fail or end, so every run saturates — the exact behaviour the
  post-2019 literature (Carroll-Nellenback et al.) shows is an artefact of
  infinite settlement lifetime.

R23 fixes the semantics, not yet the code. It defines three catalogs —
**propulsion profiles** (§2), **payload profiles** (§3), **breakthrough
toggles** (§4) — an **interaction matrix** (§5), and an **engine change spec**
(§6) precise enough to implement twice (Go + Python oracle) with identical
ledgers, which is this portfolio's standing qualification rule.

Grounding rule: every profile carries either a published anchor or an explicit
FICTIONAL label, and every invented number is marked ASSUMED. The evidence base
is the 2026-12-18 multilingual research survey of expansion models and
simulators (kept with the Phase 5 research records; key findings are cited
inline below).

## 1. Vocabulary and global rules

- **Ledger time** is coordinate-frame years (the frame of the star catalog;
  R18's `start_year`/`end_year` live in it). Crew proper time, where it
  differs, is a *derived event field*, never the scheduling time.
- **Rounding** follows R18 exactly: values are rounded to 6 decimal places at
  the points R18 rounds (arrival, colony next-launch, maturation).
- **Classes.** Propulsion profiles are REALISTIC / ADVANCED-SPECULATIVE /
  HYPOTHETICAL-FICTIONAL. Breakthroughs are NEAR-TERM / SPECULATIVE /
  FICTIONAL. Payloads are unclassed (they are cargoes, not technologies) but
  each carries its own anchor and ASSUMED values.
- **ASSUMED** means: a decisive design value chosen for this workcell, with
  rationale stated, *not* a published measurement. Scenarios must not cite
  ASSUMED values as findings.

## 2. Propulsion profiles

A propulsion profile replaces the bare `speed_c` with a piecewise trajectory:
accelerate at `a` to a cruise cap `v`, cruise, decelerate per the decel mode.
Travel time is a function `travel_time(distance, profile)` (§6.2), not a
division.

For profiles with `relativistic = false` and cruise ≤ 0.1 c, phases are
Newtonian: `t_a = v/a`, `d_a = v²/2a`. For `relativistic = true` profiles the
relativistic rocket equations apply, with rapidity `φ = atanh(β)`:

- accel coordinate time `t_a = (c/a)·sinh φ`
- accel distance `d_a = (c²/a)·(cosh φ − 1)`
- accel proper time `τ_a = (c/a)·φ`
- cruise proper time = cruise coordinate time / γ

If `2·d_a ≥ distance` there is no cruise phase: the ship flips at the midpoint.
With `φ_m = acosh(1 + (distance/2) / (c²/a))` the midpoint case is explicit:
total coordinate time `= 2·(c/a)·sinh φ_m`, total proper time `= 2·(c/a)·φ_m`,
peak `β = tanh φ_m` (below the cap by construction). Deceleration mirrors
acceleration for `propulsive-symmetric`.

| id | name | class | accel | cruise cap | decel |
|---|---|---|---|---|---|
| `chem-ion` | Chemical / Ion Near-Term | REALISTIC | ~0.001 g (negligible duration) | 0.0001 c | propulsive-budgeted |
| `fusion-torch` | Fusion Torch (Daedalus-class) | ADVANCED-SPECULATIVE | 0.1 m/s² (0.0102 g) | 0.05 c | propulsive-symmetric |
| `beam-sail` | Beamed Sail (Starshot-class) | ADVANCED-SPECULATIVE | 10,000 g, ~2×10⁻⁵ yr ≈ 10 min (ASSUMED) | 0.2 c | **none-flyby** |
| `one-g-flip` | 1 g Continuous, Cruise-Capped | ADVANCED-SPECULATIVE | 1 g proper | 0.5 c | propulsive-symmetric |
| `relativistic-cruise` | Relativistic High-Cruise | ADVANCED-SPECULATIVE | 0.3 g proper (ASSUMED) | 0.8 c | propulsive-symmetric |
| `legacy-ftl` | Legacy Instant-Accel FTL | HYPOTHETICAL-FICTIONAL | instant | scenario `speed_c` (1–50 c) | instant |

Per-profile delta-v / energy notes and anchors are in `profiles.json`
(`delta_v_note`, `energy_note`, `anchor`). Headlines:

- `chem-ion`: total Δv budget ASSUMED 60 km/s, the same order as the GTOC X
  settler budget (≤400 km/s total). Published models start at 10⁻⁵ c
  (Carroll-Nellenback's ~30 km/s case). This profile is the reality anchor.
- `fusion-torch`: cruise set to half the published optimistic ceiling
  (Prantzos calls 0.1 c optimistic; Daedalus targeted ~0.12 c). γ(0.05 c) =
  1.00125, so relativistic clock effects (<0.13%) are excluded by design
  decision in v1.
- `beam-sail`: carries no propellant and **cannot decelerate**. It is a flyby
  profile; it only delivers payloads whose interaction-matrix cell says so.
- `legacy-ftl`: **FICTIONAL.** The research survey found no published basis
  for superluminal settlement models. This profile exists for backward
  compatibility (§6.5) and to keep fictional scenarios labelled, never mixed
  with subluminal calibrations.

### 2.1 Worked travel-time examples (all values from `profiles.json`)

**Example A — 11 ly, `fusion-torch`, instant model vs profile.**
Instant model at 0.05 c: 220.00 yr. Profile: accel 4.75 yr over 0.1187 ly,
cruise 215.25 yr, decel 4.75 yr → **224.75 yr** (+2.2%). At low accel the
correction is small but not zero.

**Example B — 25 ly, `one-g-flip`.**
Instant model at 0.5 c: 50.00 yr. Profile: accel 0.559 yr over 0.1499 ly each
end, cruise 49.401 yr → **50.519 yr coordinate time; crew proper time
43.846 yr**. At 1 g the phases are brief — this profile's cost is energy, not
time. The ledger schedules on 50.519; the event record also carries
`crew_time_years = 43.846`.

**Example C — 11 ly, `relativistic-cruise`.**
Instant model at 0.8 c: 13.75 yr. Profile at 0.3 g: accel 4.305 yr over
2.1527 ly *each end* — 39% of the leg is spent accelerating or decelerating —
cruise only 8.368 yr → **16.979 yr** (+23.5%); crew proper time 12.116 yr.
Low-accel relativistic profiles are where the instant model lies most.

**Example D — 11 ly, `legacy-ftl` at 2 c: 5.50 yr**, identical to R18 by
construction (§6.5).

**Example E — 11 ly, `chem-ion`: 110,000 yr.** The instant treatment is honest
here; the leg is simply infeasible for biological payloads (§5). The
realistic profile empties the R18 fixture. That is the finding, not a bug.

## 3. Payload profiles

A payload profile says what a ship carries, and — critically — **what the
maturation knob means** when that thing arrives. `maturation_years` stays a
scenario knob; each payload defines how the effective lag is derived from it.

| id | carries | effective maturation (lag) derivation | accel cap (sustained) | cruise cap | max transit |
|---|---|---|---|---|---|
| `generation` | crew + descendants, closed habitat | lag = maturation (population + industry to launch threshold) | 1 g | 0.1 c | 500 yr |
| `sleeper` | colonists in torpor/cryo, automated ship | lag = 10 yr fixed (ASSUMED) + 0.5 × maturation | 1 g | 0.2 c | 500 yr |
| `seed` | embryo/genome vault, ecosystem bank, robotic raising | lag = maturation + 20 yr raising floor (ASSUMED) | 50 g | 0.99 c | 100,000 yr |
| `robotic` | industrial seed factory + AI | lag = 0.5 × maturation (ASSUMED), floor 2 yr | 100 g | 0.99 c | 1,000,000 yr |
| `cyborg` | posthuman crew, awake | lag = 0.75 × maturation (ASSUMED) | 5 g | 0.5 c | 5,000 yr |
| `meme` | nothing physical — a transmitted package | lag = maturation (adoption lag, admission-gated) | n/a | exactly 1 c | n/a |

Full per-payload text — failure modes, lifetime implications, viability
gates, anchors — is in `profiles.json`. Decisions worth surfacing here:

### 3.1 `generation`
Maturation is population + industry growth to the point a daughter ship can
be built and launched (Jones 1978; Newman & Sagan 1981: zero population
growth stretches colonisation to ~10¹⁰ yr — population *is* the launch
constraint). Sociology and knowledge-transfer risk follow Hein et al. (2012,
2020) world-ship work. Failure rate 0.002/yr is ASSUMED: the *mechanism* is
published, the *rate* is invented (the survey found no published calibration
for any failure rate; R23 implements mechanisms and labels rates).

### 3.2 `sleeper`
Requires the `hibernation-torpor` breakthrough toggle (§4); without it the
payload is NOT_VIABLE in scenario validation. Colonists arrive adult, hence
the halved population component and fixed revival/build-out component.

### 3.3 `seed` (biopunk)
Requires the `ai-childrearing` toggle; without it, seed maturation is
undefined — there is no pathway from embryos to a launching society — and
validation marks the payload NOT_VIABLE. The 20-year floor is raising time,
not gestation; `ectogenesis` removes the gestation *failure mode* but does
not shorten the floor. This is the payload the biopunk breakthrough cluster
(§4) mostly serves.

### 3.4 `robotic`
The Tipler (1980) case. Its distinctive failure mode is replication error
accumulation — the Sagan & Newman (1983) counterweight — so for this payload
the failure term is not decoration; it is the published objection, made a
parameter. With error accumulation enabled, effective settlement lifetime is
finite even though nothing biological dies.

### 3.5 `cyborg`
SPECULATIVE throughout: no fitted published parameter set exists. Values are
ASSUMED and the profile exists so scenarios can state their posthuman
assumptions explicitly instead of smuggling them into the speed knob.

### 3.6 `meme` — the ledger differs
There is no ship. The event vocabulary changes:

- `TRANSMIT` replaces `DEPART`: origin, target, depart year.
- `RECEIVE` at exactly `depart + distance / c` — propagation is 1 c under
  **every** propulsion profile, including `legacy-ftl` (FTL communication
  would be a separate fictional toggle; see §11).
- `ADOPT` at `RECEIVE + adoption lag`, **only if the admission test passes**:
  admission = receiver capability, the Landis motivation-P / settleable
  fraction *f* read in reverse. A failed admission produces a `REJECTED`
  record and no colony.
- An adopted system becomes a potential re-transmitter (branching applies to
  re-broadcast; central-only means only the origin transmits).
- No failure draw in transit (photons do not break down); failure lives
  entirely in admission and adoption.

The hostile variant — receivers who treat detection itself as a threat — is
the Dark Forest / chain-of-suspicion scenario (fiction; Liu Cixin 2008). It
is a scenario generator for admission rules, never evidence.

## 4. Breakthrough catalog

Breakthroughs are named toggles. Each states mechanically what it changes:
which constraint it relaxes, which parameter it introduces or scales, and
which interaction-matrix cells flip because of it. Full text in
`profiles.json` (`breakthroughs[]`).

| id | name | class | mechanical effect (summary) |
|---|---|---|---|
| `inertial-damping` | Inertial Damping | FICTIONAL | Biological accel caps 1 g → 100 g; cyborg 5 g → 100 g. Flips **no** current matrix cell (beam-sail's 10,000 g and missing decel still bind); enables future high-accel profiles. |
| `artificial-gravity` | Artificial Gravity | SPECULATIVE | Removes the ~0 g cruise failure penalty for `generation`. Flips generation × fusion-torch CONSTRAINED → OK. |
| `ectogenesis` | Ectogenesis / Artificial Wombs | SPECULATIVE | Seed: removes gestation failure mode. Generation: maturation × 0.75. |
| `closed-loop-ecosystem` | Engineered Closed-Loop Ecosystems | NEAR-TERM | Generation failure × 0.5, suggested Ts × 2. No cell flips (time binds first). |
| `radiation-hardening` | Radiation-Hardened Biology | SPECULATIVE | Cruise caps: generation 0.1 → 0.5 c, sleeper 0.2 → 0.8 c. Flips sleeper × relativistic-cruise and both biological × one-g-flip cells CONSTRAINED → OK; raises generation's derived cap on relativistic-cruise to 0.5 c. |
| `longevity` | Longevity / Anti-Aging | SPECULATIVE | Generation transit cap 500 → 5,000 yr, Ts default × 2, failure × 0.75. Does **not** flip generation × chem-ion (110,000 yr still binds). |
| `hibernation-torpor` | Hibernation / Torpor | NEAR-TERM | Viability gate for `sleeper`. Sleeper failure × 0.5. |
| `genome-vault-synthesis` | Genome Vaults + On-Demand Synthesis | SPECULATIVE | Seed carries data, not embryos: transit cap 100,000 yr → unbounded. Flips seed × chem-ion CONSTRAINED → OK. |
| `synbio-bootstrap` | Synthetic-Biology Industrial Bootstrapping | SPECULATIVE | Seed maturation × 0.6; robotic maturation × 0.75. |
| `self-repairing-materials` | Self-Repairing Biological Hulls/Materials | SPECULATIVE | All physical payloads: failure × 0.5; sleeper/cyborg transit caps × 2. |
| `ai-childrearing` | AI / Robotic Child-Rearing and Education | SPECULATIVE | Viability gate for `seed`: enables the maturation derivation of §3.3. |
| `mind-uploading` | Mind Uploading / Substrate-Independent Crews | SPECULATIVE | Cyborg tolerances → machine grade (accel 100 g, transit 1,000,000 yr). Flips cyborg × beam-sail INCOMPATIBLE → CONSTRAINED. |
| `directed-panspermia` | Directed Panspermia Delivery Mode | SPECULATIVE | Seed delivery without deceleration. Flips seed × beam-sail CONSTRAINED → OK; changes admission to biosphere compatibility and flags maturation as ecological-timescale. |

Anchors: MELiSSA / ISS life support (closed-loop); SpaceWorks torpor studies
under NASA NIAC (hibernation); Hein et al. world ships (artificial gravity as
rotation); *D. radiodurans* / tardigrade Dsup research (radiation hardening);
JCVI syn3.0 and DNA data storage (genome synthesis); Sandberg & Bostrom
(2008) whole-brain-emulation roadmap (mind uploading); Crick & Orgel (1973)
(directed panspermia). Inertial damping is FICTIONAL — a genre device,
labelled as such, included because fictional scenarios are in scope for this
portfolio as long as they are never mixed with calibrated ones.

**Open item (named, not filled):** Mark's own biopunk solar-system
breakthrough list is not in Paco's records. This catalog is the generic
scaffold; when Mark identifies the source, his breakthroughs merge in one by
one — each gets an id, a class, a mechanical effect, and matrix flips, or it
doesn't enter the catalog.

## 5. Interaction matrix

Verdicts: **OK** (no constraint binds), **CONSTRAINED** (runs, with a derived
constraint or penalty stated in the cell), **INCOMPATIBLE** (the pairing
cannot deliver a colony; the engine must refuse the leg, not silently clamp),
**NOT_APPLICABLE** (meme ignores propulsion). The derived-constraint rules,
applied in order:

- **D0 (nulls):** a null cap means unbounded / not applicable (legacy-ftl's
  accel and cruise, meme's accel and transit).
- **D1 (cruise):** effective cruise = min(profile cruise cap, payload cruise
  cap); if the payload cap binds, the cell is CONSTRAINED and the profile
  runs at the payload cap.
- **D2 (accel):** if profile accel > payload accel cap, the cell is
  INCOMPATIBLE — unless D4 applies.
- **D3 (transit):** a leg whose travel time exceeds the payload transit cap
  is infeasible (same status as exceeding max leg range in R18). Feasibility
  is computed **per leg** by the engine; matrix verdicts are stated for the
  reference band of legs (10–25 ly, the R18/R19 regime). This is why
  generation × chem-ion is INCOMPATIBLE (infeasible for every leg in band)
  while seed × chem-ion is CONSTRAINED (feasible below ~10 ly, infeasible at
  the 11 ly reference leg).
- **D4 (micro-payload exception):** a propulsion profile may declare
  `micro_payload_exceptions` (beam-sail declares seed and robotic): for
  those payloads the D2 accel check is waived in hardened micro-payload
  form. Other binding constraints (decel, mass) still apply, which is why
  those cells are CONSTRAINED rather than OK. Cyborg has no micro form and
  stays INCOMPATIBLE with beam-sail until mind-uploading (§4).
- **D5 (legacy waiver):** under `legacy-ftl`, payload accel/cruise/transit
  caps are suspended — fictional coherence is waived by the profile's label.
  Maturation derivations, failure and lifetime still apply. D5 does **not**
  create FTL communication: meme transmission stays at exactly 1 c (§3.6).

| payload ↓ / propulsion → | chem-ion | fusion-torch | beam-sail | one-g-flip | relativistic-cruise | legacy-ftl |
|---|---|---|---|---|---|---|
| generation | INCOMPATIBLE | CONSTRAINED → OK w/ artificial-gravity | INCOMPATIBLE | CONSTRAINED (derived 0.1 c) → OK w/ radiation-hardening | CONSTRAINED (derived 0.1 c; 0.5 c w/ radiation-hardening) | OK (fictional) |
| sleeper | INCOMPATIBLE | OK | INCOMPATIBLE | CONSTRAINED (derived 0.2 c) → OK w/ radiation-hardening | CONSTRAINED (derived 0.2 c) → OK w/ radiation-hardening | OK (fictional) |
| seed | CONSTRAINED → OK w/ genome-vault-synthesis | OK | CONSTRAINED → OK w/ directed-panspermia | OK | OK | OK (fictional) |
| robotic | OK | OK | CONSTRAINED (micro-variant only) | OK | OK | OK (fictional) |
| cyborg | INCOMPATIBLE | OK | INCOMPATIBLE → CONSTRAINED w/ mind-uploading | OK | CONSTRAINED (derived 0.5 c) | OK (fictional) |
| meme | NOT_APPLICABLE | NOT_APPLICABLE | NOT_APPLICABLE | NOT_APPLICABLE | NOT_APPLICABLE | NOT_APPLICABLE |

Cell-by-cell notes and `relaxed_by` fields are in `profiles.json`
(`interactions[]`, all 36 cells). Two honest non-flips are recorded there on
purpose: inertial damping flips nothing in the current matrix, and longevity
does not rescue generation × chem-ion. A toggle that changes no outcome is
documented as such rather than implied to matter.

## 6. Engine change spec

Target: an R23 engine that is a strict superset of R18's. R18's scheduler
(greedy earliest-departure, destination reserved at dispatch, deterministic
tie-breaks) is unchanged except where stated.

### 6.1 Input schema v2
R18's `Input` gains: `propulsion_profile`, `payload_profile`,
`breakthroughs[]`, `settlement_lifetime_years` (nullable), `failure_rate_per_year`
(nullable → payload default; 0 = off), `scenario_seed` (integer, default 0).
`speed_c` is read **only** by `legacy-ftl`. All R18 validation stays;
v2 adds: unknown profile/toggle ids fail closed; a payload whose
`viability_requires` toggles are absent fails closed with NOT_VIABLE;
INCOMPATIBLE matrix cells fail closed at scenario level. The compat-only
payload `legacy-unspecified` (defined in §6.5, catalogued in
`profiles.json`) is exempt from viability and matrix checks; it exists only
for the backward-compatibility acceptance test.

### 6.2 Travel time
`arrival = round(depart + round(travel_time(distance, profile, payload)))`,
mirroring R18's rounding structure. `travel_time` implements §2's piecewise
function with the derived-constraint rules of §5 applied first (effective
cruise/accel), and **includes** the accel and decel phase durations, with
two stated exceptions: for `chem-ion` the phase durations are inside the Δv
budget note and travel time is exactly distance / cruise cap; for
`beam-sail` the beamer phase happens before DEPART (ground preparation) and
is excluded. Decel mode `none-flyby` produces a `FLYBY` event and no colony
unless the payload's cell provides a delivery mode (directed panspermia).
Legs with travel time > payload `max_transit_years` are infeasible and are
skipped exactly as out-of-range legs are skipped in R18.

### 6.3 Failure (deterministic)
**λ pipeline (named steps, applied in order):**
`λ_eff = λ_payload × Π(breakthrough multipliers) × context multiplier`,
where the only context multiplier in v1 is the zero-g cruise penalty:
`generation` payload on a profile whose cruise phase is not 1 g, transit
> 10 yr → × 2, removed by `artificial-gravity`. Multipliers are taken from
the breakthrough entries in `profiles.json`.

**Survival:** per-leg survival probability `p = exp(−λ_eff × transit)`,
where `transit` is the **rounded** travel time of §6.2 (the same value that
produces the arrival year).

**Draw (fully specified; identical in Go and Python):**
1. Leg key string: `from + "|" + to + "|" + depart_str`, where `depart_str`
   is the rounded departure year formatted with exactly 6 fractional digits
   (e.g. `2445.500000`), encoded UTF-8.
2. `h = FNV-1a-64(key bytes)` (offset basis 14695981039346656037, prime
   1099511628211, arithmetic mod 2⁶⁴).
3. `z = splitmix64_finalizer(uint64(scenario_seed) XOR h)`, where the
   finalizer is exactly: `z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9`;
   `z = (z ^ (z >> 27)) * 0x94D049BB133111EB`; `z = z ^ (z >> 31)`
   (all arithmetic mod 2⁶⁴).
4. `u = (z >> 11) * 2^-53` (a double in [0, 1)). The ship survives iff
   `u < p`, compared in double precision.

**SHIP_LOST semantics:** a lost ship emits `SHIP_LOST` with the arrival
field = scheduled arrival (the earliest time the loss can be known without
FTL communication). The launching colony's `Next` was already advanced at
dispatch (R18 behaviour) and does not change. The destination reservation
is released at the scheduled arrival time; the leg becomes eligible again
at the colony's next launch opportunity under the unchanged greedy
scheduler. λ = 0 reproduces legacy behaviour exactly (no draws affect the
ledger: with λ = 0, `p = 1` and step 4 always survives, so implementations
may skip the draw — the ledger is identical either way).

### 6.4 Settlement lifetime Ts
A colony may launch only while `now − colony.arrived < Ts`. On expiry the
colony emits `EXPIRE`, stops launching, and its system reservation is
released; re-settlement is permitted and the new colony record carries
`generation = previous + 1`. `Ts = null` is legacy infinity. This is the
survey's critical missing parameter: finite Ts is what turns "the galaxy
fills" into a steady state 0 < X < 1 (Carroll-Nellenback et al. 2019;
Wright et al. 2021 use Ts = 100 Myr at galactic scale). Suggested per-payload
defaults are in `profiles.json` (`global_parameters`).

### 6.5 Backward compatibility (acceptance test)
Under `legacy-ftl` + payload `legacy-unspecified` (a compat-only payload id,
catalogued in `profiles.json` with null caps and λ = 0, not a scenario
payload) + λ = 0 + Ts = null, the engine must reproduce R18
ledgers **byte-for-byte**, including the reference cell: R18 fixture,
branching, max leg 11 ly, speed 2 c, maturation 15 yr, interval 5 yr,
2400–2470 → settled 6, target G arrival 2445.5 (R18 DOE harness result,
carried in the stellar-map viewer bundle). Any R23 implementation that fails
this test is not R23-conformant, whatever else it does.

### 6.6 Determinism and dual implementation
Go and Python implementations must produce byte-identical ledgers, as in
R18/R19/R22. Consequences: all arithmetic in IEEE-754 double with the
rounding points of §1; the failure draw of §6.3 is integer-specified;
tie-breaking is R18's (depart, arrive, from, to); no library transcendentals
whose results differ across implementations may enter a compared field —
`atanh/sinh/cosh` in §2 are compared only after the 6dp rounding, and the
DOE harness must include a relativistic-profile cell in its parity set so
any divergence is caught, not theorised about.

### 6.7 What stays, what is derived
Stays as scenario knobs: geometry, branching/central, max leg range,
maturation, launch interval, start/end, admission policy (R22).
Set by propulsion profile: accel, cruise cap, decel mode, relativistic
treatment. Set by payload profile: maturation derivation, accel/cruise caps,
transit cap, default λ, viability gates. Set by breakthroughs: the modifiers
of §4. New first-class scenario parameters: Ts, λ override, scenario seed.

**Maturation derivation pipeline (order is normative):** (1) apply the
payload's base derivation from §3's table, including its additive components
(seed's +20 yr floor, sleeper's +10 yr fixed); (2) apply breakthrough
multipliers to the result — multiple multipliers multiply together;
(3) apply the payload's floor last (robotic's 2 yr). Worked check: seed with
`synbio-bootstrap` at maturation 30 → (30 + 20) × 0.6 = 30 yr. Robotic with
`synbio-bootstrap` at maturation 15 → max(2, 15 × 0.5 × 0.75) = 5.625 yr.

## 7. DOE plan — first implementation slice (bounded)

Fixture: R18 fictional geometry (no NASA fetch; the slice tests the
technology layer, not the catalog). Topology branching, maturation 15 yr
throughout. All cells are Go/Python paired, as ever.

Counts below are distinct scenario cells; every cell is executed twice
(Go + Python) as a parity pair. Viability toggles are prerequisites, not
experimental variables: seed cells run with `ai-childrearing` on (§3.3).

- **Core grid (profile effect, λ = 0, Ts = ∞):** propulsion {legacy-ftl
  (control), fusion-torch, one-g-flip} × payload {generation, seed, robotic}
  × range {11, 25} × interval {5, 10} = 3 × 3 × 2 × 2 = **36 cells**.
- **Lifetime/failure overlay:** (fusion-torch, one-g-flip) × (generation,
  seed) × range {11, 25} × interval {5} = 8 base combinations × Ts {300, ∞}
  × λ {0, payload default} = 32 runs, of which the 8 with Ts = ∞ and λ = 0
  already appear in the core grid → **24 additional cells**.
- **Breakthrough arm:** seed × beam-sail × {no toggle, +directed-panspermia}
  × range {11, 25} = 4 cells; generation × fusion-torch × {no toggle,
  +artificial-gravity} × range {11} × interval {5} = 2 cells. **6 cells**,
  each testing a named matrix flip.
- **Controls:** the §6.5 reference cell (byte-exact) and a zero-range cell
  (settles 0), both mandatory. **2 cells.**

Total: 36 + 24 + 6 + 2 = **68 scenario cells** (136 executions as parity
pairs) — the same order as R19's 432 and well inside R22's 1,584 precedent.
Relativistic-cruise, sleeper, cyborg and meme enter in slice 2; meme in
particular needs the §3.6 event vocabulary implemented and reviewed
separately.

## 8. Viewer implications

The stellar map viewer (repo `viewer/`, R18 playback slice) gains the
technology layer as its knob layer, in progressive disclosure order:

1. **Profile selectors** join the existing factor controls: propulsion and
   payload dropdowns; breakthrough toggles as labelled chips. Selecting a
   CONSTRAINED cell shows the derived constraint in words ("cruise derived
   to 0.1 c by generation payload cap"); INCOMPATIBLE cells are not
   selectable and say why. The viewer never silently clamps.
2. **Phase-rendered routes:** each route is drawn in three segments whose
   proportions are the accel / cruise / decel fractions of that leg's travel
   time (carried in the data bundle per leg). Example C's leg looks nothing
   like Example B's, and that difference is the teaching surface.
3. **Dual time readout** on relativistic cells: ledger year and crew proper
   time, side by side.
4. **Failure and lifetime made visible:** `SHIP_LOST` routes fade at the
   scheduled arrival point with a ✕ marker; colonies dim on `EXPIRE` under
   finite Ts and re-light on re-settlement (generation counter shown).
5. **Meme mode** (slice 2): routes become light-speed transmissions — an
   expanding ring at exactly c from the transmitter, `RECEIVE` flashes,
   `ADOPT`/`REJECTED` states replace colony states. No ship glyph anywhere.
6. Data bundle v2 must therefore carry, per leg: phase fractions, crew time
   where applicable, event types including SHIP_LOST/EXPIRE, and the full
   profile/toggle identity of the cell — same provenance discipline as v1
   (per-cell ledger digest).

## 9. profiles.json — schema

`profiles.json` (schema `public.world-systems.r23.profiles.v1`) is the
machine-readable form of §§2–5; the viewer and any implementation consume it
instead of parsing this README. Top-level keys: `schema`, `title`,
`authority`, and:

- `constants` — c, g, ly (defined as c × 365.25 d exactly) and the
  ledger-time rule.
- `propulsion_profiles[]` — id, name, class, accel fields, `cruise_cap_c`,
  `decel_mode` ∈ {propulsive-symmetric, propulsive-budgeted, none-flyby,
  instant}, `relativistic`, delta-v/energy notes, anchor.
- `payload_profiles[]` — id, name, `carried`, `maturation_semantics`
  (derivation in words; the implementing formulas are §3's table),
  `accel_cap_g_sustained`, `cruise_cap_c`, `max_transit_years`,
  `failure_rate_per_year`, `failure_modes[]`, `lifetime_implication`,
  optional `viability_requires[]`, optional `ledger_variant` (`meme`).
- `breakthroughs[]` — id, name, class, `changes` (mechanical effect incl.
  every matrix flip), anchor.
- `interactions[]` — all 36 payload × propulsion cells (the six scenario
  payloads; `legacy-unspecified` has no matrix): `payload`, `propulsion`,
  `verdict` ∈ {OK, CONSTRAINED, INCOMPATIBLE, NOT_APPLICABLE}, `note`,
  `relaxed_by[]` (breakthrough ids that change the verdict **or** the
  derived constraint for that cell — e.g. radiation-hardening on
  generation × relativistic-cruise raises the derived cap without changing
  the CONSTRAINED verdict).
- `global_parameters` — Ts, λ, scenario seed: meaning, defaults, suggested
  per-payload Ts defaults.
- `worked_examples[]` — §2.1's examples in machine form (leg, profile,
  payload, instant vs profile years, phase breakdown).
- `backward_compatibility` — the §6.5 reference cell and expected result.
- `tech_tree` — the §10 model: tier definitions and the scenario tier
  switch, `nodes[]` (id, tier, class, prerequisites, cost — the DAG),
  research rate rule and per-payload multipliers, per-colony state rules
  (inheritance, diffusion, tech loss, divergence incl. the exclusivity
  pair), the EMERGENT and SCHEDULED regimes and the stochastic option,
  engine hooks (input additions, event types, processing order), and the
  paired-run measurement protocol.

Consistency rule: every profile or breakthrough named in this README appears
in `profiles.json` and vice versa. `validate_profiles.py` in this directory
checks exactly that, plus JSON validity, the 36-cell matrix coverage,
reference resolution, and the worked-example arithmetic; the PR that
introduces this design ran it, and any later edit to either file must re-run
it.

## 10. Tech tree — technology development over time, unevenly distributed

### 10.1 Status: a NOVEL extension, labelled as such
Everything in §§2–6 calibrates against, or is at least consistent with, the
published settlement literature. This section does not. The 2026-12-18
research survey found **no published settlement model with endogenous
technological change**: published models freeze technology at first launch
(Wright et al. 2014 state this explicitly as a conservatism). The tech tree
is therefore a **design proposal, not a published paradigm**. Its methodology
anchors are borrowed from outside settlement modelling: innovation-diffusion
models (Bass 1969; Rogers' diffusion of innovations — adoption accumulating
along S-curves through a population) and the game tech-tree precedent as a
genre (DAG-structured research trees in the Civilization lineage, where
prerequisites, costs and unlock effects are the whole vocabulary — the same
precedent-research method this portfolio's R7 workcell applied to game
mechanics). Assertion tier: proposal. Nothing produced with the tree on may
be cited as literature-consistent.

### 10.2 Structure: the breakthrough catalog becomes a DAG
Each breakthrough of §4 is a node. A node carries: its **tier** (T1 =
NEAR-TERM breakthroughs / REALISTIC propulsion, T2 = SPECULATIVE /
ADVANCED-SPECULATIVE, T3 = FICTIONAL / HYPOTHETICAL-FICTIONAL — one tier
vocabulary across all three catalogs), **prerequisites**, a **research cost**
in points (ASSUMED magnitudes: one point ≈ one mature colony-year of
research at the base rate), and **unlock effects**, which are exactly the
`changes` text of its §4 entry — the tree adds *when and where* a
breakthrough exists, never a second definition of what it does.

A scenario selects tiers with `tech_tiers_enabled[]`: realistic-only is
`[T1]`; admitting fictional breakthroughs is `[T1, T2, T3]`. Nodes in
disabled tiers cannot unlock, transfer, or be scheduled. One switch, whole
posture.

| node | tier | cost | prerequisites |
|---|---|---|---|
| hibernation-torpor | T1 | 100 | — |
| closed-loop-ecosystem | T1 | 150 | — |
| artificial-gravity | T2 | 200 | — |
| ectogenesis | T2 | 300 | — |
| ai-childrearing | T2 | 400 | — |
| genome-vault-synthesis | T2 | 500 | — |
| radiation-hardening | T2 | 600 | genome-vault-synthesis |
| directed-panspermia | T2 | 650 | genome-vault-synthesis |
| synbio-bootstrap | T2 | 700 | ectogenesis, genome-vault-synthesis |
| longevity | T2 | 800 | genome-vault-synthesis |
| self-repairing-materials | T2 | 900 | synbio-bootstrap |
| mind-uploading | T2 | 1,500 | ai-childrearing, longevity |
| inertial-damping | T3 | 5,000 | — (fictional root: deliberately not grown from the physical tree) |

### 10.3 Per-colony state: uneven development is the default
Technology is **per-colony state in the ledger**, not a scenario global.
Each colony record gains `tech_unlocked[]` and a research accrual account.

- **Accrual.** A colony accrues research only after maturation, and only
  while unexpired, at `base_rate (1.0 pt/yr, ASSUMED) × payload multiplier`
  (generation 1.0, sleeper 1.0, seed 0.5, robotic 2.0, cyborg 1.5 —
  ASSUMED; meme has no colonies and does not discover). The scheduler is
  event-driven, so accrual is evaluated in step (3) of each scheduler step
  (§10.5): the colony's account advances by `rate × (t − t_last)` in
  IEEE-754 double, where `t_last` is the previous step's time (or the
  colony's maturation time for its first step). Accrued points are never
  rounded internally; the ledger prints them rounded to 6dp, and the
  unlock test is the raw double comparison `accrued ≥ cost`. A colony
  researches one node at a time — the lowest-cost available node (ties by
  node id; `research_priority[]`, if given, is a preference list consulted
  first: the first available entry wins, and if none is available the
  default rule applies — the list never blocks research). On unlock,
  excess points are **discarded** and accrual toward the next target
  starts from zero; consequently a colony has at most one emergent unlock
  per scheduler step. Because colonies mature at different times and
  accrue at different rates, **they unlock at different times by
  construction** — uneven distribution needs no special mechanism;
  uniformity would.
- **Inheritance.** A ship carries its launching colony's unlocked set at
  departure; the daughter colony starts with it (`TECH_UNLOCK`,
  cause=inheritance). The frontier's tech state is the union of its
  parents' histories, not the origin's present.
- **Diffusion.** `TECH_SEND` is emitted whenever a colony **gains** a node
  it did not have — by emergent unlock, scheduled unlock, or latent
  activation — to every neighbour on the settled-route graph; the single
  exception is inheritance at founding (the set arrived by ship and is not
  re-broadcast). Transfer gains therefore cascade: each activation sends
  onward, one light-speed hop at a time. A send arrives at
  send + distance / c (`TECH_RECEIVE`) — knowledge travels at exactly
  light speed whatever the ships do, reusing the meme payload's
  transmission semantics (§3.6). If the receiving colony is immature, or
  its prerequisites for the node are unmet, the node is held **latent**
  (either cause). Latent nodes are re-checked in step (1) of every
  scheduler step (§10.5): a latent node activates at the first step where
  the colony is mature and prerequisites are met — which, for
  prerequisites completed in steps (3)/(4) of a step, is the *next* step,
  never the same one. Activation emits `TECH_UNLOCK` (cause=transfer) and
  `TECH_SEND` per the gain rule. Transfer costs the receiver nothing:
  diffusion is how a rich core lifts a poor frontier, at light-lag.
- **Tech loss.** On colony `EXPIRE` (finite Ts, §6.4) its unlocked set dies
  with it, and so do its in-progress research accrual and its latent
  holdings; accrual stops at expiry. `TECH_SEND`s already in transit still
  arrive and process normally — knowledge in flight survives its sender.
  Knowledge otherwise survives only where it was already transferred or
  carried. A system re-settled later starts from its new launcher's set —
  it can be re-settled *behind* where it died. Tech loss is what makes Ts
  bite twice.
- **Divergence.** Two mechanisms, both scenario-visible: (a) *mutual
  exclusion* — `longevity` and `mind-uploading` are a per-colony exclusive
  pair (ASSUMED design choice: biological-continuity vs substrate
  commitment; inherited by descendants; diffusion cannot transfer an
  excluded node into a committed colony); (b) *local adaptation* —
  scenario-declared `local_cost_modifiers[]` keyed on R20/R21 envelope
  fields (mechanism specified in `profiles.json`; no defaults — e.g. a
  scenario *may* halve radiation-hardening's cost at high-radiation
  worlds).

### 10.4 Two discovery regimes
- **EMERGENT:** accrual against cost, as above. Deterministic given rates
  and inputs; no draws in the default configuration.
- **SCHEDULED / SCENARIO:** `scheduled_unlocks[]` pins a node to a year and
  a scope (`origin`, `all-mature`, or one colony), ignoring cost and
  prerequisites — the author's "what if inertial damping arrives in 2450?"
  lever. Ledger `TECH_UNLOCK` carries `cause=scheduled`, so a receipt
  always shows which regime produced an unlock. Edge cases, decided:
  tier gating still applies (a disabled-tier node in the schedule fails
  validation, closed); a `colony:<id>` scope naming a nonexistent colony
  fails validation, closed; mutual exclusion is **not** bypassed (an entry
  conflicting with the colony's committed exclusive counterpart is void);
  `all-mature` is a snapshot at the pinned year (colonies maturing later
  do not receive the node retroactively); an entry whose target colony is
  immature at the pinned year is deferred and applies at the first step
  at/after its maturation; an entry whose target colony has expired by
  application time, or that is voided by exclusivity, produces no ledger
  event and is recorded as a `SCHEDULED_VOID` entry in the run's warnings
  list. A scheduled gain emits `TECH_SEND` under §10.3's gain rule.
- **Stochastic option (default OFF):** discovery jitter scales each
  colony-node effective cost by `(0.5 + u)`, with `u` produced by exactly
  §6.3's construction: key string `colony_id + "|" + node_id` (UTF-8),
  FNV-1a-64 over the key, splitmix64 finalizer over
  `uint64(scenario_seed) XOR h`, `u = (z >> 11) * 2^-53`. The seed enters
  once, through the XOR — it is not part of the key string. Deterministic
  across Go/Python by the same integer specification — seeded draws,
  exactly as R22's parameter draws are seeded. Off by default: this
  portfolio's DOE style prefers exact factorial semantics.

### 10.5 Engine hooks and backward compatibility
Input schema v2 gains `tech_mode` (`off | emergent | scheduled | both`;
**default `off` when omitted**, so legacy inputs are unaffected),
`tech_tiers_enabled[]`, `research_rate`, `scheduled_unlocks[]`, optional
`research_priority[]`. New ledger events: `TECH_UNLOCK` (cause ∈ emergent,
scheduled, transfer, inheritance), `TECH_SEND`, `TECH_RECEIVE`. Processing
order at each scheduler step is fixed: (1) arrivals — ship arrivals and
TECH_RECEIVE receipts, with latent activations re-checked here (§10.3) —
processed in (time, from, to, node) order; (2) EXPIRE; (3) accrual advance
and emergent unlocks; (4) scheduled unlocks due, in (year, node id, scope)
order; (5) R18 launch selection, unchanged. **Within every step, colonies
are processed in colony-id order** (lexicographic, as R18 sorts colony
records), and ledger events are emitted in processing order — together
with §6.6 this leaves no ordering freedom between implementations. A
launch therefore uses the tech state as of its departure step — an unlock
at step *t* affects ships departing at *t*, never ships already in flight
(their carried set was fixed at their departure).

**Backward compatibility holds:** with `tech_mode = off` the engine emits
no TECH_* events and no colony tech fields, and the §6.5 acceptance test is
unchanged. Authors who want fixed technology *with* the fields present use
a flat tree (all enabled nodes pre-unlocked at the origin at start_year).

### 10.6 Measuring impact: paired runs, and the viewer
The analysis method is the **paired run**: identical scenario (geometry,
factors, scenario seed) with the tree off vs on — or one node/tier subset
toggled — reporting deltas in settled and matured counts at horizon, front
speed (maximum origin distance settled over time; the series goes in the
data bundle, summarised as distance settled by horizon and the years the
front first reaches 10 and 25 ly), and milestone years (first daughter
launch, first EXPIRE, per-target arrival deltas). A node with no delta on
any metric is reported as no-effect, not omitted — a breakthrough that
changes nothing is a finding. §7's DOE gains a tech arm when the tree is
implemented: the core grid's generation × fusion-torch cells re-run with
the tree on (emergent, T1+T2) as the first paired comparison; sizing that
arm belongs to the implementation slice, not this design.

Viewer implication (extends §8): `TECH_UNLOCK` events appear in the event
feed with their cause, and playback is *stateful* — routes drawn after an
unlock use the new constraints from that year onward, so a breakthrough
visibly changes the map's subsequent behaviour mid-playback (a colony that
unlocks radiation-hardening starts launching longer legs in a different
colour state). The data bundle v2 must carry each colony's unlock timeline
so the viewer applies the right constraint set at the scrubber year.

## 11. NOT_COVERED / open questions

- **Biopunk source merge (open, Mark's):** the biopunk solar-system
  breakthrough list behind the seed-payload discussion is not in Paco's
  records. §4 is the scaffold it merges into; nothing in §4 claims to be it.
- **Energy and economics:** profiles carry energy *notes* only. There is no
  cost model (energy per launch, infrastructure amortisation, GTOC-style Δv
  scoring). Deliberately out of v1; the survey found no agreed costing model
  to adopt.
- **Relativistic implementation detail:** §2 covers special-relativistic
  rocket kinematics in the catalog frame. Not covered: gravitational time
  dilation, relativistic aberration/apparent positions, observability
  light-lag geometry (Olson/Grabby look-back), and interstellar-medium drag
  at high β.
- **Stellar motion and galactic rotation:** a survey-critical gap for slow
  profiles (front-speed floor ~100 km/s; Carroll-Nellenback, Wright 2021),
  but it changes the *geometry* layer, not the technology layer; it belongs
  to a separate workcell and must not be smuggled into R23's engine diff.
- **Population dynamics inside maturation:** maturation remains one derived
  lag per payload. No within-colony population model, no carrying capacity.
- **FTL communication for meme payloads:** meme under a fictional FTL-comms
  toggle is conceivable; not specified. v1 keeps transmission at exactly c
  under all profiles.
- **Person transmission via mind-uploading:** §4 notes the merge with meme;
  scenarios are not specified in v1.
- **Identity/continuity questions for cyborg/uploaded payloads:** recorded
  as unmodelled, not waved away.
- **Per-destination industrial capacity** (R22's own noted gap) and
  indigenous-ecosystem stewardship: unchanged by this design; admission
  policies remain R22's.
- **Tech change beyond the §10 tree:** the tree models *which breakthroughs
  a colony has*, with fixed profile parameters underneath. Not covered:
  continuous improvement of a profile's own numbers over time (a fusion
  drive getting faster across centuries), and economic or demographic
  drivers of the research rate itself (the rate is a scenario parameter
  with per-payload multipliers, not an outcome). §10 is labelled novel;
  these would be novel squared.
