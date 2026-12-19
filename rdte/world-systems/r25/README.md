# R25 — Civilization Layer: Resources, Population, Drift, and Belief

Design workcell under World Systems #39 (authority: `SemperSupra/oxce-mods-private`
issue #39). It specifies a civilization
layer for the R18–R24 expansion lineage: per-colony resources and population
(§2), cultural/political drift and relations (§3), and belief carried by the
R23 meme machinery (§4). The implementation has landed in this
directory in two slices (see the status note below and `RESULTS.md`).
Commissioned by Mark 2026-12-18 on Paco's recommendation:
resources first, drift second, belief via memes, no bespoke religion engine.

> **Implementation status:** §§2–3 IMPLEMENTED (2026-12-18) — Go engine
> (`cmd/expansion`) + independent Python oracle (`oracle.py`) under this
> directory, byte-identical ledgers, DOE `R25_DOE_PASS` (18 cells,
> `results.json`, findings in `RESULTS.md`). §4 (belief) IMPLEMENTED as
> the follow-on extension once the R23 meme payload landed: DOE Arm D
> `R25_DOE_BELIEF_PASS` (4 cells, `results-belief.json`, findings and
> interpretations in the belief-arm section of `RESULTS.md`). With the
> civ layer off, behaviour is R23 slice-2 behaviour exactly (§7) —
> verified by byte-for-byte regeneration of slice-2's committed
> `results-v2.json`; with belief off, the 18-cell `results.json`
> reproduces byte-for-byte.

## 0. Why this exists, and the test every system here had to pass

R23/R24 colonies are immortal-or-Ts-limited foundings with no insides: nothing
is consumed, nobody is born, a colony that expires does so for exactly one
reason (its clock ran out), and two colonies founded a century apart are
culturally identical because the model has no variable in which they could
differ. The story-sifting note (workspace research, 2026-12-18) made the cost
concrete: its pattern catalog runs on four event types, and the patterns a
reader actually wants — *the colony that starved when its supplier died*,
*the daughter that broke away* — are inexpressible because the events and
causes do not exist.

The admission test for every mechanism in this design, set by the
commissioning recommendation, is: **what new event types and siftable
patterns does it unlock?** A mechanism that produces no new events is
simulation weight and was cut. What survived the test:

- **Resources + population** (§2) — gives EXPIRE a *cause*, makes launches
  earned rather than scheduled, and creates dependency edges whose failure
  cascades. New events: `DECLINE`, `RECOVER`, `DEPEND`, `DEPEND_LOST`;
  `EXPIRE` gains a mandatory `cause`.
- **Drift + relations** (§3) — gives colonies an inside that changes over
  time and a between-colony state that can cross thresholds. New events:
  `SCHISM`, `SECEDE`, `REFUSE`.
- **Belief via memes** (§4) — religion/ideology as meme packages with
  variants that fork, reusing R23 §3.6 wholesale. New event: `BELIEF_FORK`;
  the rest is TRANSMIT/RECEIVE/ADOPT/REJECTED with `kind: belief`.

Grounding rule, as in R23: every mechanism carries a published anchor or an
explicit NOVEL / ASSUMED label (§9). The population layer is anchored
(Newman & Sagan 1981; Jones 1978). The drift and relations layers are
**NOVEL** — the 2026-12-18 research survey found no published settlement
model with endogenous culture or politics; Landis (1998) *assumes* cultural
independence from light-lag but never evolves it as a state variable.
Azgaar's Fantasy Map Generator and Ryan's Talk of the Town are cited as
**methodology precedent only** (state-and-chronicle presentation; social
state as simulation substrate), never as calibration.

## 1. Vocabulary and global rules

- **Civ mode.** Input schema gains `civ_mode` (`off | resources | full`;
  default `off` when omitted). `resources` enables §2 only; `full` enables
  §§2–4. Legacy inputs are unaffected (§7).
- **Ledger time, rounding, determinism** are R23 §1/§6.6 unchanged. All civ
  state (population, stocks, drift, relations) is held in IEEE-754 double,
  advanced only at scheduler steps, and rounded to 6 decimal places wherever
  it is printed to the ledger or compared across implementations. Civ adds
  **no random draws**: every civ quantity is a deterministic function of
  scenario inputs and prior state, so §6.3's integer draw specification
  remains the only stochastic machinery in the engine, untouched.
- **ASSUMED** has its R23 §1 meaning: a decisive design value chosen for
  this workcell, rationale stated, not a published measurement. Civ defaults
  are starting points for the DOE (§8), not findings.
- Colony records gain, when civ is on: `population`, `capacity`,
  `stocks{}` (§2), `drift`, `drift_reference` (§3), `belief` (§4).
  Colony-pair relations (§3.2) are run state, printed in a `relations[]`
  summary at horizon, not per-step ledger traffic.

## 2. Resource layer (first priority)

### 2.1 The resource set — three, each earning its place

| id | consumed by | produced by | what breaks without it |
|---|---|---|---|
| `life-support` | every colony, per population-year (closed-loop throughput: food, water, air regeneration) | the colony itself, up to an envelope-scaled local fraction; the remainder must be imported or the colony declines | no starvation, no overshoot — EXPIRE has no material cause |
| `propellant` | every launch (per leg, scaled by leg distance / in-system Δv class) | colonies at sites with a propellant feedstock (R20 `resources` factor; R24 `isru[]`: water/CO₂ bodies), rate scaled by the `isru-propellant` node in-system | launches are free; the R24 ISRU economics finding cannot be expressed |
| `industry` | founding a colony (the colony kit) and constructing each ship | mature colonies, per capita, scaled by industrial envelope (R20 `power infrastructure` factor; R24 industrial role) | founding is free; a rich core and a poor frontier are indistinguishable |

Nothing else is a resource. Energy, minerals, and labour are folded into
`industry`; food, water, and air into `life-support`. There are **no prices,
no currency, no markets** (§10): exchange is the dependency abstraction of
§2.5, full stop. A candidate fourth resource must pass the §0 test — name
the event it creates — before it enters `civ.json`.

### 2.2 Carrying capacity

Each settleable site has a carrying capacity `K` (population units, ASSUMED
scale: an Earth-class origin sits at 10⁸; the number is a modelling unit,
not a census claim):

- **Interstellar (R20 envelope):** `K` is derived from the site's R20
  envelope outputs — the contained-outpost/industrial envelope class and
  the `resources` + `power infrastructure` factors map to a capacity class
  in `civ.json` (`capacity_model.envelope_classes`): `marginal` 10²,
  `modest` 10⁴, `substantial` 10⁶, `origin-scale` 10⁸ (all ASSUMED
  magnitudes; the *ordering* is the envelope's, the scale is ours). A site
  whose envelope admits no contained outpost has K = 0 and is not
  settleable under civ — the envelope finally binds settlement, not just
  screening.
- **In-system (R24 fixture):** `K` per body is tabled in `civ.json`
  (`capacity_model.sol_bodies`) from `sol.json` roles, ISRU feedstocks, and
  hazards — e.g. Mars `substantial`, Moon `modest`, Ceres `modest`,
  Europa-surface 0 (radiation exclusion, R24 §1.1), free-space
  `modest`-conditional on `spin-gravity`. The table is a design mapping,
  reviewed against the R24 research files; it does not edit `sol.json`.

Local production fractions come from the same sources: a body's `isru[]`
entries set which resources it can produce locally and at what fraction of
consumption (ASSUMED fractions in `civ.json`, per resource per capacity
class interstellar, per body in-system).

### 2.3 Population

Each colony carries `population P`, initialised at founding to the founding
party `P0` (§2.4). Between scheduler steps, P follows the **logistic**
toward K:

```
P(t+Δ) = K / (1 + (K/P − 1) · e^(−r·Δ))        (P < K: growth)
P(t+Δ) = K + (P − K) · e^(−r·Δ)                (P > K: decline toward K)
```

The two branches above are the *no-driver* dynamics. While a decline
driver is active (§2.6), the logistic is suspended for that colony and
the decline law of §2.6 governs instead — the two never apply in the
same step to the same colony.

with growth rate `r` per payload (ASSUMED defaults in `civ.json`:
generation 0.020/yr, sleeper 0.020, cyborg 0.015, seed 0.010 — seed's
raising floor (§3.3 of R23) makes its early growth the slowest — robotic
n/a: a robotic colony's "population" is industrial units and uses
`industry` stock directly, stated here so the exception is designed, not
discovered). The anchors are the published ones: Jones (1976/1978) —
only well-populated systems launch, the front moves at ~6% of ship speed
because population, not propulsion, is rate-limiting; Newman & Sagan
(1981) — as growth → 0, colonisation time → ~10¹⁰ yr. A scenario with
`r = 0` must reproduce that qualitative result: founding parties arrive
and nothing ever launches again. Logistic (rather than exponential)
saturation is also the published shape of colonised-count growth in
Alinea & Jadrin (2023).

`e^x` enters compared state only through the 6dp rounding rule of §1 —
the same treatment R23 §6.6 gives the relativistic transcendentals, and
the DOE harness (§8) must include a population-bearing cell in its parity
set so any divergence is caught, not theorised about.

**Viability floor.** `P_min` (ASSUMED 50 units) is the smallest population
that remains a colony. Crossing below it — by any decline path of §2.6 —
is an EXPIRE. The floor is also the generation-ship literature's
minimum-viable-population concern (Hein et al. 2012/2020) reduced to one
number and labelled ASSUMED.

### 2.4 Launch policy: launches are earned

R23's scheduler launches on interval from maturation. Civ adds two gates,
both evaluated at launch selection (step order, §6):

1. **Population gate (Jones):** the launching colony must hold
   `P ≥ launch_fraction × K` (default `launch_fraction = 0.5`, ASSUMED —
   a colony launches daughters from surplus, not from subsistence).
2. **Cost gate:** the launch debits `propellant` (per-leg amount from
   `civ.json`, scaled by leg) and the founding debits `industry`
   (colony-kit cost) from the launcher's stocks. Insufficient stock ⇒ no
   launch this step; no debt, no partial launches. The per-leg scaling
   rule is stated in `civ.json` at reference-leg precision; the exact
   per-profile / per-Δv-class coefficient table is an implementation-
   slice pin, and **byte-parity claims for civ-on runs apply only to
   the pinned table** — the design does not pretend a precision it has
   not fixed.

A successful launch **emigrates**: the founding party
`P0 = min(P0_default, 0.1 × P)` (P0_default ASSUMED per payload in
`civ.json`; the 10% cap is the Newman & Sagan emigration term made
mechanical) is subtracted from the launcher's P and becomes the daughter's
initial P. Expansion now visibly costs the parent — a fast-launching
colony can emigrate itself back below the population gate, which is the
Jones brake, endogenous.

Central topology gains a third consideration: a launch *directive* from
the origin can be refused (§3.4, REFUSE). Branching topology has no
directives and therefore no launch refusals.

### 2.5 Production, stocks, dependency

Per colony, evaluated at civ steps over the elapsed Δt (step order §6).
Production and consumption are **rates per year**, defined per resource
with no free terms:

- **`life-support`:** consumption rate `= P × per_capita_need` (1.0 by
  unit definition). Production rate `= local_fraction × consumption
  rate`, plus an **export margin**: a colony at full local closure
  (`local_fraction = 1.0`) produces at `1.2 ×` its consumption rate
  (ASSUMED margin 0.2) — fully closed colonies are the only life-support
  exporters, which is what makes closure a strategic fact in R24 terms.
- **`propellant`:** consumption is event-driven only (launch debits,
  §2.4); the standing consumption rate is 0. Production rate
  `= P × propellant_yield × local_fraction_propellant`
  (`propellant_yield = 0.02` units per population unit per year,
  ASSUMED; the local fraction already encodes feedstock presence —
  0.0 at a siteless body, §2.2 overrides).
- **`industry`:** consumption is event-driven only (founding/ship
  debits, §2.4). Production rate `= P × 0.05 × local_fraction_industry`
  (ASSUMED, `civ.json` — the §2.1 envelope scaling is this fraction)
  **only while** `P ≥ launch_fraction × K`; below the gate, production
  is 0 — a colony at subsistence produces no surplus industry, which is
  what makes the gate a gate.

Stock update per resource per step:
`stock ← clamp(stock + (production − consumption) × Δt, 0, cap)`, with
`cap = stock_cap_years × annual consumption` (ASSUMED 5 years; for
propellant/industry, whose standing consumption is 0, the cap is
`stock_cap_years × production rate` at the current P — no infinite
hoarding either way, so cascades (§2.6) cannot be saved away by an
early glut).

**Surplus source** (for dependency selection): a colony is a surplus
source for a resource iff its production rate strictly exceeds its
consumption rate **and** its stock is positive. Imports are accounted,
not free: a dependent's deficit is covered at
`min(deficit rate, supplier surplus rate)`, drawn from the supplier's
production surplus first and its stock second; multiple dependents of
one supplier are served in colony-id order, and an uncovered remainder
stays a deficit. Shipments remain abstract (§2.5's DEPEND paragraph) —
the *accounting* is exact even though no ship is drawn.

**Dependency.** If a colony's local production of a resource is below its
consumption and another colony on the settled-route graph holds a surplus
of it, the colony forms a dependency edge to the **nearest surplus colony**
(deterministic selection: smallest route distance, ties by colony id) —
event `DEPEND{colony, supplier, resource, at}`. Shipments are abstract
(no transit events, no shipment failure draws — stated, not omitted by
accident); the edge's existence is the model. A colony holds at most one
supplier per resource. Edges are re-evaluated at every step: a nearer or
new surplus source re-points the edge (`DEPEND` re-emitted with the new
supplier); loss of all sources emits `DEPEND_LOST{…, cause:
no-source}` and the deficit becomes local.

Dependency is also contact: a dependent and its supplier count as in
contact for drift purposes (§3.1) — trade is a cultural brake as well as
a material one, which is why the cascade of §2.6 has a cultural shadow
in §3.

### 2.6 Cause-coded EXPIRE and the supplier cascade

R23's `EXPIRE{colony, at}` gains a mandatory field under civ:
`cause ∈ {lifetime, starvation, overshoot, supplier-loss}`.

- `lifetime` — the R23 §6.4 Ts expiry, unchanged in timing and semantics.
- A colony is **in decline** when its population is falling toward a
  crossing of `P_min`. Decline begins (event
  `DECLINE{colony, at, cause}`) at the first step where a decline driver
  is active, and ends (`RECOVER{colony, at}`) if the driver clears before
  `P < P_min`.

  **Decline dynamics (the population law while a driver is active).**
  The §2.3 logistic is suspended and, over the step's Δt,
  `P ← P · e^(−δ·Δt)` with δ set by the active driver (all ASSUMED):
  `starvation` δ = 0.10/yr; `supplier-loss` δ = 0.10/yr — **only when
  the lost resource is `life-support`** (loss of a propellant or
  industry supplier causes no population decline and cannot expire a
  colony; it blocks launches and foundings, which is consequence
  enough); `overshoot` δ = 0.10 × (P/K − 1), evaluated at step start,
  and the overshoot driver is active only while `P > 2 × K` (ASSUMED
  factor 2 — moderate overshoot self-corrects through §2.3's downward
  logistic branch; extreme overshoot, the born-too-big founding, is the
  decline case). Post-step tests, in this fixed order: (1) if
  `P < P_min`, EXPIRE with the recorded cause; (2) else if the driver
  has cleared (balance non-negative with stock positive, a replacement
  supplier found, or `P ≤ 2 × K` for overshoot), RECOVER and the
  logistic resumes next step. Because consumption falls with P, a
  starving colony can stabilise and RECOVER — decline is a state with
  an exit, not a countdown. One Δt consequence, stated plainly: the
  overshoot decline can cross `P_min` only as a single-step jump (a
  step long enough for `P·e^(−δ·Δt)` to pass both `2 × K` and `P_min`);
  at fine step granularity an overshooting colony instead falls back
  under `2 × K`, RECOVERs, and self-corrects through §2.3. Overshoot
  lethality is therefore step-size dependent by construction — the
  scheduler's event-driven steps are the same in both implementations,
  so the parity rule is untouched, but a scenario author should know
  the cause is coarse-step-only. The cause recorded at decline onset, by priority:
  1. `supplier-loss` — the colony's life-support supplier expired
     (`DEPEND_LOST`, cause `supplier-expired`), no replacement source
     was found, and the colony's stock has now exhausted (the §2.6
     cascade grace) with the balance still negative and local
     production insufficient;
  2. `starvation` — `life-support` stock is zero and net life-support
     balance is negative (no supplier event involved);
  3. `overshoot` — `P > 2 × K` (the §2.6 activation rule; e.g. a
     founding party far larger than a marginal site's K). Below that
     factor, overshoot is not a decline cause at all — §2.3's downward
     logistic branch handles it silently.
- If decline carries P below `P_min`, the colony emits
  `EXPIRE{colony, at, cause}` with the recorded decline cause, plus R23's
  existing consequences (tech loss §10.3 of R23, reservation release,
  generation increment on re-settlement).

**Cascade rule.** When a colony expires (any cause), every dependent's
edge to it emits `DEPEND_LOST{colony, supplier, resource, at,
cause: supplier-expired}` at the same step; each dependent immediately
re-runs supplier selection (§2.5). A dependent with no new source draws
down its stock; when the stock empties and the balance stays negative it
enters decline with cause `supplier-loss` (priority 1 above) — the grace
period is exactly `stock ÷ consumption`, no extra constant. Cascades are
therefore finite, ordered (colony-id order within the step, §6), and
fully caused in the ledger: every cascade death names the expiry that
killed it, two hops of sifting away at most. This is the pattern the
sifting note could not write; §5 lists it.

## 3. Drift layer (second priority) — NOVEL

Everything in this section is a **NOVEL extension**, labelled as in R23
§10.1: no published settlement model evolves culture or politics as state
(survey, §9). The methodology anchors are innovation-diffusion modelling
(Bass 1969; Rogers) for accrual-along-contact, and game precedent (Azgaar's
state formation; Talk of the Town's social state) for presentation. Rates
are ASSUMED throughout.

### 3.1 Drift state

Each colony carries `drift D ∈ [0, 1]`: cultural/political distance
from the **scenario root origin** (origin 0), on that one common scale,
for the whole run. The root origin's D is 0. A daughter is founded at
`D = D_parent + drift_rate × I_route × travel_time_years` (the transit
increment; `I_route` is §3.1's isolation factor for that leg) — it is
born already slightly not-home. Drift is **never re-based**: §3.3's
SCHISM changes a colony's `drift_reference` (its allegiance bloc), not
the value of D, precisely so that the pairwise difference
`|D_a − D_b|` used by §3.2, §3.4, and §4 is defined for every pair at
every time. After every modification, `D ← clamp(D, 0, 1)`.

Accrual per year: `dD/dt = drift_rate × I`, where `drift_rate` is a
scenario parameter (ASSUMED default 0.002/yr — at full isolation a colony
reaches the schism threshold of §3.3 in ~300 years) and `I ∈ [0, 1]` is
the **isolation factor** of the colony's route to its drift reference:

```
I = min(1, (light_lag_years + travel_time_years) / isolation_reference_years)
```

with `isolation_reference_years = 10` (ASSUMED). One formula, both
regimes: interstellar legs (lag years + travel decades) saturate at
I = 1; in-system, the same formula runs on R24's lags and transfers —
Earth–Moon (one-way lag ~1.3 s ≈ 4×10⁻⁸ yr, transfer ~3 days ≈
0.008 yr) sits at I ≈ 0.001 and barely drifts, Earth–Titan (lag
67–92 min ≈ 1.5×10⁻⁴ yr, transfer ~6 yr) at I ≈ 0.6 — in-system the
*transfer* term does the work and the lag term is negligible, which is
the honest version of R24 §2's "command latency argues for local
autonomy," made quantitative with the same constant, not a second one.

**Contact pull.** Drift is not one-way. Each received transmission from a
colony of lower drift against the same reference — a `TECH_RECEIVE`
activation or a belief `RECEIVE` (§4) — reduces D by `contact_pull`
(ASSUMED 0.01 per receipt, floor 0). Dependency edges (§2.5) count as
continuous contact: a dependent's effective I is halved (ASSUMED) while
the edge lives. Connected colonies converge; cut-off colonies diverge;
both directions are in the ledger because every pull is an event that
already existed for other reasons.

### 3.2 Relations

For each unordered colony pair {a, b} that has ever been in contact
(route-graph neighbours, dependency partners, or transmission
counterparts — pairs never in contact have no relations entry, which is
itself the honest state), a scalar `R(a,b) ∈ [−1, +1]`:

- **Initialisation** at first contact: `+0.8` for shared parentage
  (siblings or parent–child), `+0.4` otherwise (ASSUMED).
- **Target** the scalar relaxes toward, with the relaxation law stated
  exactly (no free interpretation): at each civ step with elapsed Δt,
  `R ← R + clamp(R* − R, −relations_rate × Δt, +relations_rate × Δt)`,
  then `R ← clamp(R, −1, +1)` — a linear approach at
  `relations_rate` (ASSUMED 0.05/yr) with no overshoot. The target is
  `R* = 0.8 − 1.6 × |D_a − D_b| − competition + kinship + belief_term`,
  clamped to [−1, +1] before use. **Every coefficient in this section
  (0.8, 1.6, 0.3, 0.2, −0.4, the initialisation values) is ASSUMED**;
  the named drivers are:
  - **drift difference** `|D_a − D_b|` — the −1.6 coefficient makes
    maximal drift difference alone sufficient for hostility (below);
  - **resource competition** `competition ∈ {0, 0.3}` (ASSUMED step): 0.3
    while both colonies hold a dependency on the same supplier for the
    same resource, or both have launched toward the same destination
    within one launch interval;
  - **shared parentage/history** `kinship ∈ {0, +0.2}`: +0.2 while the
    pair shares a parent or one is the other's ancestor (decays out of
    the formula when drift difference exceeds 0.5 — ancestry stops
    counting once the cultures no longer recognise each other, stated as
    a rule, not discovered as a bug);
  - **belief term** (§4): +0.2 for the same belief variant, −0.4 for
    incompatible variants of the same package, 0 otherwise.
- **Bands** (named, because thresholds and the §10 seam refer to them):
  `R ≥ +0.25` cooperative · `−0.25 < R < +0.25` distant ·
  `−0.5 < R ≤ −0.25` estranged · `R ≤ −0.5` **hostile**. The negative
  range is hostility with named drivers — drift difference and resource
  competition are what push a pair there, and §10 records what a future
  layer would read from it. Nothing in R25 acts on the hostile band
  except REFUSE (§3.4) and the secession path (§3.3).

### 3.3 Threshold events: SCHISM and SECEDE

- **`SCHISM{colony, at, cause, drift}`** — fires once per colony when its
  drift crosses `schism_threshold = 0.6` (ASSUMED), or at the
  belief-triggered lower threshold of §4. Mechanical effect: the colony
  becomes its own drift reference (`drift_reference = self`) — its
  **allegiance bloc** changes; the value of D does **not** change (§3.1:
  D lives on the root scale permanently, and the event's `drift` field
  records D at crossing). After a schism the colony's accrual target
  and bloc membership are its own line's, while pairwise drift
  differences stay comparable across the whole map.
  `cause ∈ {drift, belief}`.
- **`SECEDE{colony, new_origin, at, cause}`** — the political form.
  Fires when drift crosses `secede_threshold = 0.75` (ASSUMED) **or**
  relations to the origin fall to the estranged band or below
  (`secede_relations`: `R ≤ −0.25`), whichever first; `cause ∈ {drift, relations, belief}`
  (belief via §4's schism path escalating: a belief-schismed colony that
  then crosses either secession condition secedes with cause `belief` if
  its schism was belief-caused and no other condition fired earlier —
  precedence is first-crossing, ties broken in the order drift,
  relations, belief; §6 fixes evaluation order). Mechanical effect,
  integrating R24 §4: the colony becomes a **breakaway origin** — it
  gains its own `origin_id` (carried on its subsequent LAUNCH/SETTLE
  events, `via: secession`), its own research accrual and launch policy,
  and leaves the origin's allegiance bloc (§6, interaction with scheduled
  unlocks). **Explicit deviation from R24 §4, stated rather than
  smoothed over:** R24's breakaway requires (a) maturation and (b) the
  launch-enabling tech set; R25 secession requires *neither* — it is an
  additional, political path to origin status that operates alongside
  R24's capability path, and where the two definitions differ, both
  stand in their own layer (R24 origin status by capability, R25 origin
  status by allegiance; a colony holding either carries an origin_id,
  with `via` recording which path granted it). Secession does not waive
  capability: a seceded colony without the tech or stocks to launch
  simply launches nothing — origin status is allegiance and policy,
  launches are still gated by §2.4 and the R23 matrix. A colony secedes
  at most once; a schismed colony that has not seceded is still in the
  bloc.

### 3.4 REFUSE

`REFUSE{colony, refused, from, at, reason}` — a colony declines something
named, and the declined thing does not happen. `reason ∈ {relations,
drift, belief, normative}` is the driver that failed the test. Exactly
three cases in R25 proper; a fourth — the normative case — arrives with
the R26 §6 extension (§4.1). (§10's deferred dependency-refusal is a
separate, still-open item, not this case.)

1. **Launch directive** (`refused: launch`, central topology only): the
   origin's directive to launch toward a named destination is refused
   when `R(colony, origin) ≤ refuse_launch_relations (−0.25)` (reason
   `relations`) — the launch is
   skipped this step and the directive is not retried until relations
   recover above the threshold. Branching colonies cannot refuse; there
   is no one to refuse.
2. **Tech transfer** (`refused: transfer`): a `TECH_RECEIVE` whose
   activation test (§6) fails on relations —
   `R(receiver, sender) ≤ refuse_transfer_relations (−0.5)` — is refused
   outright (event emitted once per (node, sender)
   pair; the node is dropped, not held latent). Estranged-but-not-hostile
   receivers hold transfers latent instead (§6) — refusal is the hostile
   band acting, not mere distance.
3. **Belief adoption** (`refused: adoption`), two sub-cases: (a) the
   receiver already holds a variant of the same package, the incoming
   variant is incompatible with it, and `|ΔD| > belief_tolerance` →
   REFUSE with reason `belief`; (b) the receiver holds no variant of
   the package but its drift difference to the sender exceeds
   `belief_tolerance` → REFUSE with reason `drift` (this is the case
   that makes `drift` a live value of the `reason` enum). Both ride
   alongside §3.6's REJECTED bookkeeping — the package was understood
   and declined, which is a different ledger fact from never being
   admissible.
4. **Normative content** (`reason: normative`, R26 §6.4 — the §4.1
   extension): a colony holding a normative package at adherence
   ≥ `normative_gate_threshold` declines on stated ethical grounds:
   (a) `refused: launch` — it will not launch a seed delivery (this
   engine's panspermia delivery class) to a biosphere the package
   protects; the refusal is the colony's own act (`from` = the colony
   itself), recorded once per destination while the gate binds, in
   branching and central topologies alike — there is no directive to
   refuse; the colony refuses its own launch; (b) `refused: adoption`
   — it refuses adoption of any package named in the held package's
   `forbids` list, ahead of the drift gates of case 3; (c) `refused:
   transfer` — it refuses transfer of any tech node named in the
   `forbids` list, ahead of the relations band of case 2, with the
   same once-per-(node, sender) standing.

## 4. Belief via memes — no bespoke religion engine

**Design statement, plainly:** religion and ideology are **not modelled**
in R25. What is modelled is the *carrier*: belief systems are **meme
packages** over R23 §3.6's vocabulary, and everything a reader would call
religious or ideological behaviour in the output — conversion, heresy,
schism over doctrine — is an emergent reading of package transmission,
variant forking, and the relations term. If a future design wants doctrine
content, it will have to argue for it against this paragraph.

- A **belief package** is a meme (§3.6 of R23) with `kind: belief`, an id
  (`belief:<name>`), and a **variant** id. A variant records its issuing
  colony and that colony's drift at issue (`issuer_drift`), so every
  drift difference in this section is `|D_holder − issuer_drift|` on
  §3.1's root scale. Transmission is §3.6 unchanged: TRANSMIT at exactly
  c under every profile, RECEIVE at depart + distance/c, ADOPT after the
  adoption lag if admission passes, REJECTED if it does not. (Status
  honesty: §3.6's vocabulary is R23 *design*; the meme payload is
  NOT_RUN in R23 slices 1–2, so §4 specifies belief traffic against that
  design vocabulary, to be implemented with it, not after it.)
  R25 extends §3.6 admission with the drift gates of §3.4 case 3.
- A colony holds **at most one dominant variant per package** (ASSUMED
  simplification, stated so its cost is visible: no syncretism, no
  minorities — both are §10 items if ever wanted).
- **Retention has no probability and spends no draw** (§1). Two
  thresholds govern a variant's life, and they are different events:
  - **Forking comes first.** When a holding colony's drift difference
    to its variant's issuer crosses `belief_schism = 0.4` (ASSUMED),
    the variant **forks** (BELIEF_FORK, below) — doctrine splits
    cultures sooner than language does, which is the one substantive
    claim this section makes, and it is labelled ASSUMED. A forked
    variant's issuer becomes the forking colony, so the fork resets
    the difference that triggered it.
  - **Transplant ceiling.** A variant cannot take root in a colony
    whose drift difference to the variant's issuer is already at or
    past `retention_drift_limit = 0.8` (ASSUMED): adoption at such a
    receiver is REJECTED (with REFUSE, reason `drift`, per §3.4 case
    3b). Retention is therefore a property of the *gap*, never a dice
    roll against the holder.
- **`BELIEF_FORK{colony, package, from_variant, to_variant, at}`** — when
  a holding colony's drift difference to its variant's issuer crosses
  `belief_schism` (0.4), its variant forks: the new variant id is
  `<package>@<colony-id>` (deterministic naming; a second fork from
  the same colony appends its generation of the fork, `@<colony-id>#2`,
  counted in colony state), and the new variant's issuer is the forking
  colony with `issuer_drift` = its current D. The colony now holds its
  own variant. This is the heresy event, and it is pure bookkeeping —
  the *content* of the fork is never represented.
- **Consequences, all through existing machinery:** two colonies holding
  different variants of one package are **incompatible** for §3.2's belief
  term (−0.4); a fork in a colony whose origin still holds the parent
  variant fires SCHISM with `cause: belief` **at the fork** — the fork
  crossing (0.4) precedes the general schism threshold (0.6) by
  construction, so the belief path is reachable and the ordering
  `belief_schism < schism` is load-bearing, not decorative; a forked
  colony is a new transmission source for its own variant (branching
  applies to re-broadcast exactly as §3.6).

### 4.1 Normative packages — the R26 §6 extension

R26 §6 defines a second meme subclass — **normative packages** (laws,
treaties, taboos, professional codes) — and assigns its civ-side
machinery to this engine, because the two load-bearing pieces already
live here: the fork (§4) and the refusal (§3.4). A normative package
rides §4's machinery exactly — same carriers, same drift gates, same
fork law — with the §6 additions below. The design authority is R26
§6 (r26/README.md) and the carriers.json parameter block; this section
is the civ.json `normative_model` record in prose.

- **Declaration.** The scenario civ object gains `normative_packages`:
  a list of `{id: norm:<name>, codification ∈ [0,1] (required),
  enforcement ∈ {institutional, social, none} (required),
  initial_adherence ∈ [0,1] (optional, default 1.0 — the origin
  issuer's starting adherence), protects (optional list of site ids),
  forbids (optional list of package or node ids)}`, and
  `normative_carriers`: an optional non-empty subset of
  {transmission, carriage} (default both). Both require civ_mode
  `full` and fail closed on malformed declarations, mirroring the
  belief declarations. Enforcement mode is recorded metadata in this
  slice: §6.1 assigns it no mechanical role (its only named consumer
  is the §6.4.3 warfare seam, unbuilt).
- **Adherence.** Each holding carries `adherence ∈ [0,1]` — how
  strongly the receiving culture practices the package. Adoption by
  transmission sets **a₀ = codification** (the written part is what a
  signal can carry; the ADOPT event gains the `adherence` field).
  Carriage inherits the launcher's adherence at departure — practice
  rides with practitioners (the SETTLE event gains the `normative`
  carriage map, mirroring `belief`). A reception by a same-variant
  holder — an in-flight signal sent before the receiver adopted —
  steps the receiver's adherence toward the sender's departure
  adherence by `adherence_contact_step` (0.05), never overshooting:
  contact with practitioners moves practice. Selection never targets
  a same-variant holder (§3.6's rule, unchanged), so the contact step
  is exactly the in-flight case. No draws are added (§7.2 of R26).
- **Forks.** A normative package forks exactly as §4 specifies; for
  `codification > 0` the BELIEF_FORK event gains `text_version`, the
  identifier of the codified text the fork revises — recorded
  interpretation: the parent variant id, the only text identifier the
  ledger carries. The forked holding keeps the colony's adherence.
- **Gates (§3.4 case 4).** At adherence ≥ `normative_gate_threshold`
  (0.5): planetary protection (the package's `protects` list binds
  seed launches) and content refusal (the `forbids` list binds
  adoptions and tech transfers), both as REFUSE with reason
  `normative`.
- **Relations.** A normative variant **is** a belief variant for
  §3.2's belief term (§6.5 of R26): +0.2 same variant / −0.4
  incompatible, summed over normative packages, unweighted by
  adherence (weighting is the design's deferred §9 question).
- **Warfare restraint** is a recorded seam only (§6.4.3 of R26): no
  mechanics in this slice.

Colony records gain a `normative` map (variant, issuer, issuer_drift,
adherence) whenever normative packages are in play, mirroring
`belief`. With no normative package declared, every behavior in this
section is inert and the committed results reproduce byte-for-byte
(the doe_normative.py hard gates).

## 5. Event vocabulary (complete civ additions)

All events are ledger records in the R23 style; times are ledger years,
rounded per §1. Fields beyond R23's existing events are new only where
marked. The sifting note's GAP list is the checklist this section closes:
its pattern 10 (UNLOCK/DIFFUSE) was closed by R23 slice 2; pattern 11
(the meme chain) remains open — §3.6 is design-only in R23 — and §4 of
this design is the specification that would close it; the patterns
§2.6 and §3 make writable are listed after the table.

| event | fields | emitted when |
|---|---|---|
| `EXPIRE` (extended) | `colony, at, cause ∈ {lifetime, starvation, overshoot, supplier-loss}` | §2.6 / R23 §6.4. With civ off, the `cause` field is **absent** (§7). |
| `DECLINE` | `colony, at, cause ∈ {starvation, overshoot, supplier-loss}` | decline onset (§2.6) |
| `RECOVER` | `colony, at` | decline driver clears before P_min crossing |
| `DEPEND` | `colony, supplier, resource, at` | dependency edge forms or re-points (§2.5) |
| `DEPEND_LOST` | `colony, supplier, resource, at, cause ∈ {supplier-expired, no-source}` | edge breaks (§§2.5–2.6) |
| `SCHISM` | `colony, at, cause ∈ {drift, belief}, drift` | §3.3 / §4 threshold crossing |
| `SECEDE` | `colony, new_origin, at, cause ∈ {drift, relations, belief}` | §3.3 threshold crossing |
| `REFUSE` | `colony, refused ∈ {launch, transfer, adoption}, from, at, reason ∈ {relations, drift, belief, normative}` | §3.4 cases (case 4: §4.1) |
| `BELIEF_FORK` | `colony, package, from_variant, to_variant, at` (+ `text_version` on normative forks of codified packages, §4.1) | §4 drift crossing |
| `TRANSMIT/RECEIVE/ADOPT/REJECTED` (reused) | R23 §3.6 fields + `kind: belief`, `variant` on belief traffic; `kind: normative`, `variant` on normative traffic (§4.1), whose ADOPT gains `adherence` | §4 (vocabulary is R23 §3.6 *design*; meme implementation is NOT_RUN in R23 slices 1–2) |

Colony state additions (§1) make the non-event facts siftable too:
population/capacity trajectories (a colony's P at horizon is in its
record), drift and drift_reference, held belief variants, held
normative variants with their adherence (§4.1), dependency
edges at horizon in `relations[]`'s companion `dependencies[]` summary.

**Patterns this vocabulary makes writable** (against the sifting note's
catalog style): *starved-by-cascade* (EXPIRE cause=supplier-loss, joined
to the supplier's EXPIRE ≤ grace years earlier); *the-grateful-and-the-
starved* (same supplier expiry, one dependent RECOVERs, one EXPIREs);
*born-too-big* (EXPIRE cause=overshoot at a marginal-K site);
*the-long-divergence* (SCHISM → SECEDE same colony, years apart, causes
recorded); *refused-the-order* (REFUSE refused=launch under central
topology — inexpressible in any prior workcell, since directives were
never disobeyed); *heresy-at-the-frontier* (BELIEF_FORK at the
maximum-distance holding colony); *two-churches* (ensemble: paired cells
differing only in belief on/off, SCHISM count delta). None of these needs
an event R25 does not specify.

## 6. Interactions with R23/R24, and processing order

- **Resources → research (R23 §10):** the §10.3 accrual rate gains a civ
  multiplier: ×1.25 while all three balances are non-negative and
  P ≥ 0.75 × K; ×0.5 while in decline; ×1.0 otherwise (ASSUMED). A
  starving colony does less science; a comfortable one does more; the
  multiplier is the whole mechanism.
- **Population → launches:** §2.4's gates sit inside R23's launch
  selection; maturation (§3 of R23) is unchanged — a matured colony
  below the population gate is ready and waiting, which the ledger shows
  as the gap between `mature` and its first DEPART.
- **Drift → diffusion (R23 §10.3):** TECH transfer activation gains a
  drift test. A received node whose sender–receiver drift difference
  exceeds `diffusion_tolerance = 0.7` (ASSUMED) is held **latent with
  cause drift** (re-checked each step as drift moves, alongside the
  existing immaturity/prerequisite causes); in the hostile band
  (`R ≤ −0.5`) it is refused instead (§3.4 case 2). Knowledge still
  travels at c; whether it *lands* is now partly a cultural fact.
- **Drift → tech divergence:** a schismed or seceded colony leaves the
  origin's allegiance bloc: `origin`-scoped scheduled unlocks (§10.4 of
  R23) no longer apply to it, and its emergent research proceeds on its
  own accrual and priority list. Divergence of *possession* was already
  R23's; divergence of *direction* is R25's addition, and it is exactly
  this bloc rule plus the diffusion gate — no cost-modifier table is
  introduced (R23 §10.3's `local_cost_modifiers` hook stays empty by
  default in R25).
- **Resources → drift:** dependency contact halves isolation (§3.1);
  a cascade that severs edges therefore also accelerates the survivors'
  divergence — recorded here so the DOE (§8) can look for it.
- **R24:** capacity/ISRU mappings (§2.2) and the breakaway integration
  (§3.3) are the seams; windowed launch epochs (R24 §2) compose with
  §2.4's gates by conjunction — a colony must be gated-in *and* in-window.

**Processing order.** R23 §10.5's order is extended, with the relative
order of all R23 steps preserved:

1. Arrivals — ship arrivals, TECH_RECEIVE receipts, belief RECEIVE/ADOPT
   processing, latent activations re-checked (§10.3 of R23, §6 above).
2. EXPIRE by lifetime (R23 §6.4; cause `lifetime` recorded under civ).
3. **Civ update (new):** population advance (§2.3); resource production,
   consumption, stock update; dependency re-selection and DEPEND /
   DEPEND_LOST emission; decline evaluation (DECLINE / RECOVER /
   civ-caused EXPIRE, in colony-id order, cascades resolved within this
   step); drift accrual and contact pull; relations relaxation;
   threshold evaluation (BELIEF_FORK, then SCHISM, then SECEDE, then
   REFUSE flags for step 6 — in that fixed order, per colony, colonies
   in colony-id order).
4. Research accrual advance and emergent unlocks (R23 §10.5 step 3,
   civ multiplier applied).
5. Scheduled unlocks due (R23 §10.5 step 4; bloc rule of this §6
   applies to `origin` scope).
6. Launch selection (R23 §10.5 step 5) with §2.4's gates and §3.4's
   launch-refusal test applied at directive evaluation.

Within every step, colonies are processed in colony-id order, as R23
§10.5 already fixes. Together with §1's no-new-draws rule, no ordering
or arithmetic freedom is left between the Go and Python implementations:
**the dual-implementation byte-parity requirement of R23 §6.6 applies to
every civ field and event unchanged.**

## 7. Backward compatibility (acceptance statement)

With `civ_mode` omitted or `off`: the engine emits no civ state fields,
no civ events, and `EXPIRE` **without** a `cause` field; the R23 §6.5
acceptance test is unchanged; and the slice-1 (68-cell) and slice-2
(29-cell) DOE results must reproduce **byte-for-byte**, exactly as the
§10.5 statement required of the tech tree. Civ-on runs are new outputs,
never reinterpretations of old ones: a civ cell's ledger is comparable to
its civ-off control only through the paired-run protocol (§8), not by
field-stripping. Any implementation whose civ-off output differs from
slice-2 output by one byte is not R25-conformant, whatever else it does.

## 8. First DOE sketch (sized, NOT run)

Fixture: R18 fictional geometry; propulsion/payload per arm; every cell
Go/Python paired (×2 executions), per the portfolio rule. Sizing follows
R23 §7's precedent (68 cells) and slice 2's (29): **20 DOE cells + 2
mandatory controls = 22 cells, 44 executions** (arm counts below).

- **Arm A — resources on/off (the §0 test, quantified):** the slice-2
  DOE-v2 reference pairing (generation × fusion-torch, horizons 500 and
  1000 yr, tree on T1+T2) re-run as {civ off, resources-only} × {500,
  1000} = 4 cells, plus seed and robotic variants at 1000 yr = 2 cells.
  **6 cells.** Metrics: settled/matured deltas vs the civ-off control,
  EXPIRE cause histogram (the control's expiries are all `lifetime`;
  any other cause is the layer working), first-launch delay from the
  population gate.
- **Arm B — drift ensemble:** resources on; drift_rate {0.5×, 1×, 2×} ×
  horizons {500, 1000} × tier sets {T1+T2} with belief off = **6 cells**;
  metrics: SCHISM/SECEDE counts per cell, per-colony unlock-year spread
  (does drift widen the uneven-development readout?), REFUSE counts
  (expect 0 under branching — a null result here validates §3.4's
  topology restriction rather than embarrassing it).
- **Arm C — supplier cascade (constructed):** a hub-and-spoke scenario
  on the R18 fixture (central topology; spokes' `life-support` local
  fraction set below consumption, hub surplus) × hub Ts {300, null} ×
  spoke stock_cap {2 yr, 5 yr} = **4 cells**; metric: cascade size
  (dependents expiring with cause `supplier-loss`) and RECOVER count —
  the arm exists to prove the cascade rule fires, is finite, and is
  fully caused; a cascade that reaches a colony with no DEPEND path to
  the hub is a design bug by definition.
- **Arm D — belief:** belief package (one package, retention defaults)
  {off, on} × drift {off-equivalent (drift_rate 0), on} at 1000 yr =
  **4 cells**; metrics: BELIEF_FORK count, belief-caused SCHISM count,
  adoption reach (colonies holding any variant at horizon).
- **Controls:** the §7 byte-exactness checks (civ off) are gates, not
  cells; in addition the two mandatory R23 controls (reference cell +
  zero-range cell) re-run under civ-off. **Total: 6 + 6 + 4 + 4 = 20
  DOE cells, + 2 controls = 22 cells / 44 executions** — one number for
  the implementation slice to inherit. (If that slice finds an arm
  under-specified, it sizes up in the open and records why, per
  portfolio practice.)

Expected qualitative results, to be tested not assumed: resources-on
settles *fewer* colonies later but expires some for named reasons (the
layer's value is the causes, not the count); drift at 2× produces
secessions inside 1000 yr and none at 0.5×; the cascade arm's Ts=300
cells show supplier-loss expiries and the Ts=null cells show none.

## 9. Grounding

| mechanism | anchor / status |
|---|---|
| Population as the launch constraint; emigration cost | **Published:** Jones 1976/1978; Newman & Sagan 1981 (*Icarus* 46:293) |
| Logistic saturation of growth | **Published form:** Verhulst logistic; colonised-count logistic in Alinea & Jadrin 2023 (preprint) |
| Carrying capacity / sustainability ceiling | **Published (qualitative):** Haqq-Misra & Baum 2009 (sustainability solution); R20 envelope as the local derivation source |
| Minimum viable population | **Published (adjacent):** Hein et al. 2012/2020 generation-ship MVP work; the single number `P_min` is ASSUMED |
| Finite lifetime converts saturation to steady state | **Published:** Carroll-Nellenback et al. 2019; Wright et al. 2021 (inherited from R23 §6.4; R25 only adds causes) |
| Cultural independence from light-lag | **Assumption in the literature:** Landis 1998 — R25's drift *state variable* built on it is **NOVEL** |
| Drift accrual, isolation factor, contact pull | **NOVEL** (methodology: Bass/Rogers diffusion); all rates ASSUMED |
| Relations scalar, bands, threshold events | **NOVEL** (methodology precedent: Azgaar state chronicle; Talk of the Town social state — presentation/substrate precedent, not calibration) |
| Belief as meme package; variant forking | **Extension of R23 §3.6** (itself anchored in Landis admission read in reverse); fork mechanics **NOVEL**, thresholds ASSUMED |
| Supplier dependency & cascade | **NOVEL** as a settlement-model mechanism (dependency graphs are standard elsewhere); rules are this design's |

Assertion tier: proposal. Nothing produced with civ on may be cited as
literature-consistent except the population layer's qualitative behaviour
(growth-gated expansion, zero-growth stall), which is the published
result the layer was built to reproduce.

## 10. NOT_IN_SCOPE / deferred

- **Governance simulation** — elections, parties, policy instruments,
  constitutions: not modelled. SECEDE and SCHISM are threshold crossings
  of continuous state, not decisions by simulated politicians; that is
  the design's deliberate ceiling for "politics."
- **Markets, prices, currency** — excluded by §2.1's construction, not
  merely deferred: the dependency abstraction is the economic model.
- **Warfare — an acknowledged future layer (owner direction, Mark,
  2026-12-18: "We will eventually want warfare also — it's such a human
  thing").** The *whether* is settled; only the *when* and the design
  are open, and R25 contains no combat mechanics, events, or DOE for it.
  The seam is left deliberately: §3.2's relations scalar has a hostile
  band (R ≤ −0.5) with named drivers (drift difference, resource
  competition), and a future conflict layer (an R26 candidate) would
  consume exactly those quantities — relations, resource competition
  over sites and suppliers, drift difference — plus the dependency graph
  of §2.5, without needing R25's state redesigned. What warfare would
  change, stated once: colonies could be ended by each other, not only
  by clocks and deficits, and EXPIRE would gain causes that are *acts* —
  which is precisely why it gets its own design and its own review
  rather than a paragraph of mechanics here.
- **Demographic microstructure** — age structure, households, genetics:
  population is one scalar per colony (§2.3); the generation-ship MVP
  literature is cited, not simulated.
- **Individual agents** — no persons exist in this model at any layer;
  Talk of the Town's per-resident simulation is a different genre and is
  cited for method only.
- **Syncretism / belief minorities** — one dominant variant per package
  per colony (§4); a colony's internal pluralism is out of scope.
- **A fourth REFUSE case** (refusing a dependency, refusing
  re-settlement) — each needs its own semantics and its own §0-test
  argument; not smuggled in as a field value.
- **Continuous within-colony inequality / class** — no variable carries
  it; not a deferred design, an absent one, recorded so the absence is
  a decision.

## 11. civ.json — schema

`civ.json` (schema `public.world-systems.r25.civ.v1`) is the
machine-readable form of §§2–6; implementations and the viewer consume
it instead of parsing this README. Top-level keys: `schema`, `title`,
`authority`, `status`, and:

- `resources[]` — id, name, consumed_by, produced_by, per_capita_need,
  stock_cap_years.
- `capacity_model` — envelope class table (interstellar), per-body table
  (Sol), local production fractions per resource.
- `population_model` — logistic form, per-payload growth rates, P_min,
  founding-party rule.
- `launch_policy` — launch_fraction, per-leg propellant cost rule,
  colony-kit industry cost, emigration rule.
- `dependency_model` — supplier selection rule, cascade rule, grace rule.
- `expire_causes[]` — the four causes with definitions and priority.
- `drift_model` — isolation formula and constants, contact pull,
  dependency contact rule.
- `relations_model` — initialisation, target formula with named drivers
  and coefficients, bands.
- `thresholds` — schism, secede, belief schism/fork, diffusion tolerance,
  belief tolerance, refusal thresholds.
- `belief_model` — package semantics, retention rule, fork naming.
- `events[]` — §5's vocabulary: id, fields, emitted_when.
- `interactions` — §6's rules in summary form, incl. the processing
  order.
- `backward_compatibility` — §7's statement in machine form.
- `doe_sketch` — §8's arms and counts.
- `not_in_scope[]` — §10's list, incl. the warfare deferred item with
  its owner-direction wording.

Consistency rule (as R23 §9): every resource, event, cause, and
threshold named in this README appears in `civ.json` and vice versa.
`validate_civ.py` in this directory checks exactly that, plus JSON
validity, reference resolution (event causes ⊆ expire_causes and the
per-event cause enums; resources referenced by dependency/launch rules
exist), and threshold ordering (belief_schism < schism < secede;
retention_drift_limit > secede). Any later edit to either file must
re-run it.
