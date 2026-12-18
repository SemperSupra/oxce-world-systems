# R23 — Technology Layer: Propulsion Profiles × Payload Profiles × Breakthrough Toggles

Design workcell under World Systems #39 (authority: `SemperSupra/oxce-mods-private`
issue #39). **This is a design, not an engine.** It specifies a technology layer
for the R18/R19/R22 expansion lineage; no code in this directory runs a
simulation. Implementation is a later slice gated on this design (DOE plan in
§7).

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

If `2·d_a ≥ distance` there is no cruise phase: the ship flips at the midpoint
and the formulas are solved for the midpoint distance instead (peak β is then
below the cap). Deceleration mirrors acceleration for
`propulsive-symmetric`.

| id | name | class | accel | cruise cap | decel |
|---|---|---|---|---|---|
| `chem-ion` | Chemical / Ion Near-Term | REALISTIC | ~0.001 g (negligible duration) | 0.0001 c | propulsive-budgeted |
| `fusion-torch` | Fusion Torch (Daedalus-class) | ADVANCED-SPECULATIVE | 0.1 m/s² (0.0102 g) | 0.05 c | propulsive-symmetric |
| `beam-sail` | Beamed Sail (Starshot-class) | ADVANCED-SPECULATIVE | 10,000 g, ~0.002 yr (ASSUMED) | 0.2 c | **none-flyby** |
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
  would be a separate fictional toggle; see §8).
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
| `radiation-hardening` | Radiation-Hardened Biology | SPECULATIVE | Cruise caps: generation 0.1 → 0.5 c, sleeper 0.2 → 0.8 c. Flips sleeper × relativistic-cruise CONSTRAINED → OK; raises generation's derived cap on relativistic-cruise to 0.5 c. |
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
**NOT_APPLICABLE** (meme ignores propulsion). The derived-constraint rule:
effective cruise = min(profile cruise cap, payload cruise cap); effective
accel = profile accel if ≤ payload accel cap, else INCOMPATIBLE; a leg whose
travel time exceeds the payload transit cap is infeasible (same status as
exceeding max leg range in R18).

| payload ↓ / propulsion → | chem-ion | fusion-torch | beam-sail | one-g-flip | relativistic-cruise | legacy-ftl |
|---|---|---|---|---|---|---|
| generation | INCOMPATIBLE | CONSTRAINED → OK w/ artificial-gravity | INCOMPATIBLE | OK | CONSTRAINED (derived 0.1 c; 0.5 c w/ radiation-hardening) | OK (fictional) |
| sleeper | INCOMPATIBLE | OK | INCOMPATIBLE | OK | CONSTRAINED (derived 0.2 c) → OK w/ radiation-hardening | OK (fictional) |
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
INCOMPATIBLE matrix cells fail closed at scenario level.

### 6.2 Travel time
`arrival = round(depart + round(travel_time(distance, profile, payload)))`,
mirroring R18's rounding structure. `travel_time` implements §2's piecewise
function with the derived-constraint rule of §5 applied first (effective
cruise/accel). Decel mode `none-flyby` produces a `FLYBY` event and no colony
unless the payload's cell provides a delivery mode (directed panspermia).
Legs with travel time > payload `max_transit_years` are infeasible and are
skipped exactly as out-of-range legs are skipped in R18.

### 6.3 Failure (deterministic)
Per-leg survival probability `p = exp(−λ × transit_years)`, λ from the
payload (after breakthrough multipliers), transit years from §6.2. The draw
must be identical in Go and Python, so it is specified, not library-dependent:
`u = splitmix64(scenario_seed XOR splitmix64(hash of canonical leg key)) / 2^64`,
leg key = `from|to|depart(rounded, 6dp)` in UTF-8; the ship survives iff
`u < p`. A lost ship emits `SHIP_LOST` (arrival field = scheduled arrival,
the earliest time the loss can be known without FTL communication), and the
destination reservation is released at that time, so the leg can be retried
on a later interval. λ = 0 reproduces legacy behaviour exactly.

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
not a scenario payload) + λ = 0 + Ts = null, the engine must reproduce R18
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

## 7. DOE plan — first implementation slice (bounded)

Fixture: R18 fictional geometry (no NASA fetch; the slice tests the
technology layer, not the catalog). Topology branching, maturation 15 yr
throughout. All cells are Go/Python paired, as ever.

- **Core grid (profile effect, λ = 0, Ts = ∞):** propulsion {legacy-ftl
  (control), fusion-torch, one-g-flip} × payload {generation, seed, robotic}
  × range {11, 25} × interval {5, 10} = **72 cells**.
- **Lifetime/failure overlay:** (fusion-torch, one-g-flip) × (generation,
  seed) × range {11, 25} × interval {5} × Ts {300, ∞} × λ {0, payload
  default}, minus the 8 already in the core grid = **≤ 56 additional cells**,
  hard cap; trim Ts = ∞/λ = 0 duplicates first.
- **Breakthrough arm:** seed × beam-sail × {no toggle, +directed-panspermia}
  × range {11, 25} = 4 cells; generation × fusion-torch × {no toggle,
  +artificial-gravity} × range {11} = 2 cells. **6 cells**, each testing a
  named matrix flip.
- **Controls:** the §6.5 reference cell (byte-exact) and a zero-range cell
  (settles 0), both mandatory.

Total ≤ 134 paired cells plus 2 controls — the same order as R19's 432 and
well inside R22's 1,584 precedent. Relativistic-cruise, sleeper, cyborg and
meme enter in slice 2; meme in particular needs the §3.6 event vocabulary
implemented and reviewed separately.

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
instead of parsing this README. Top-level keys:

- `constants` — c, g, ly and the ledger-time rule.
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
- `interactions[]` — all 36 payload × propulsion cells: `payload`,
  `propulsion`, `verdict` ∈ {OK, CONSTRAINED, INCOMPATIBLE,
  NOT_APPLICABLE}, `note`, `relaxed_by[]` (breakthrough ids that change the
  verdict).
- `global_parameters` — Ts, λ, scenario seed: meaning, defaults, suggested
  per-payload Ts defaults.
- `worked_examples[]` — §2.1's examples in machine form (leg, profile,
  payload, instant vs profile years, phase breakdown).
- `backward_compatibility` — the §6.5 reference cell and expected result.

Consistency rule: every profile or breakthrough named in this README appears
in `profiles.json` and vice versa; the PR that introduces this design
includes a validation script run that checks exactly that, plus JSON
validity and the worked-example arithmetic.

## 10. NOT_COVERED / open questions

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
- **Tech change over time:** the survey found no published model with
  endogenous technological improvement, and R23 does not invent one:
  profiles are fixed per scenario in v1. A tech-growth axis would be
  novel, labelled as such, and is not in this design.
