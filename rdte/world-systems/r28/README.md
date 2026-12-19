# R28 — Regression and Recovery: Technology Loss in a Living Colony, and the Climb Back

Design workcell under World Systems #39 (authority: `SemperSupra/oxce-mods-private`
issue #39). It specifies a regression layer for the R23–R27 lineage: a
colony that is cut off, **loses technology while surviving**, lives at a
lower tech level, and climbs back. Commissioned by Mark 2026-12-19 from
his question: *"are we able to model a colony/world that is cut off and
loses its technology then has to recover?"* — to which the honest answer
against the landed engines was "the pieces, not the arc." This design is
the arc. **Design only; no engine changes.**

> **Status:** DESIGN. Nothing in this directory is implemented. The
> layer is specified against the R25 civ engine (the engine that carries
> the R23 tech tree plus R25 resources, drift, belief, and the R26 §6
> normative extension), because sustainment is priced in R25 quantities.
> Application to the R24/R27 Sol engine — which carries no §2 resource
> laws (established in R27 slice 4's scope determination) — is a named
> follow-on (§11), not a silence.

## 0. Why this exists, and the test every system here had to pass

The landed model has three of the four beats of a dark age, each in a
different layer, none connected:

- **Cut off** exists. R25 §2.6's supplier cascade severs dependency
  edges with a stock-grace decline; R25 §3.1's drift accrues under
  isolation; R27's embargoes refuse transfers.
- **Loss** exists only at death. R23 §10.3: on `EXPIRE` a colony's
  unlocked set, accrual, and latent holdings die with it. A living
  colony's tech set is monotonically non-decreasing — it can gain nodes
  and hold them forever at zero cost, which no historical technology
  has ever done.
- **Recovery** exists only by replacement. A re-settled site starts
  from its new launcher's set (R23 §10.3) — the phoenix pattern of the
  story-sifting note is a *new* colony on an old grave, generation + 1.

The missing beat is the one the owner asked for: **regression in a
living colony** — a colony that sheds nodes it can no longer sustain,
survives at the lower level, and later climbs back. The admission test
is R25 §0's, unchanged: **what new event types and siftable patterns
does the mechanism unlock?** What survived the test:

- **Sustainment** (§2) — held technology has an upkeep, priced in
  landed quantities. New state, no new events by itself; it earns its
  place only because it makes the next item possible.
- **Lapse** (§3) — a living colony loses a node, in a defined order,
  for a recorded cause. New events: `TECH_LOST`, `REMNANT_LOST`;
  `TECH_UNLOCK` gains a cause (`recovery`).
- **Remnants and recovery** (§§5–6) — the climb back is faster than
  the first climb where records survive, and measurably not where they
  do not. New readout: dark-age depth, duration, and **recovery time**
  as first-class outputs (§6.3).

Cut by the same test: a general "infrastructure decay" simulation, a
second decline law (R25 §2.6's is the only population law; §4 keeps it
that way), and any lapse of envelope physics (§4.2: a colony cannot
forget its way below its site's local production fraction — regression
sheds knowledge, not geology).

Grounding rule, as in R23–R27: every mechanism carries a published or
historical anchor or an explicit NOVEL / ASSUMED label (§9). The
population-dependence of skill retention is published (Henrich 2004);
the specific upkeep law is **NOVEL**.

## 1. Vocabulary and global rules

- **Regression mode.** The civ input gains `regression_mode`
  (`off | on`; default `off` when omitted). It requires `civ_mode`
  `full` (it prices sustainment in §2-of-R25 quantities and reads
  belief/normative holdings); declaring it under any other civ mode
  fails validation, closed. Legacy inputs are unaffected (§7).
- **Host engine.** The R25 civ engine: R23 tech tree (§10 of R23),
  R25 resources/drift/belief, R26 §6 normative packages as landed in
  that engine. Where a quantity lives in the R23 engine's R26 slices
  instead (fab class, design packages), §2.4 states the interaction
  conditionally — the rule applies where that state is in play.
- **Determinism.** Regression adds **no random draws**. Sustainment,
  lapse, remnant formation, and recovery are deterministic functions
  of scenario inputs and prior state, under R25 §1's rule (the civ
  layer adds no draws) and R23 §6.3's integer specification remains
  the only stochastic machinery. All regression quantities are
  IEEE-754 doubles advanced at scheduler steps, printed at 6dp,
  exactly as R25 §1 fixes for civ state.
- **Vocabulary.** A node is **sustained** while its §2 tests pass,
  **lapsed** when `TECH_LOST` removes it from `tech_unlocked[]`, and
  **remembered** while it sits in the colony's `tech_remnants[]` (§5).
  A **dark age** is the interval from a colony's first `TECH_LOST` of
  an episode to its restoration (§6.3) or the horizon. A colony at the
  **floor** holds no lapsable nodes and is alive (§4.2).
- Colony records gain, when regression is on: `tech_remnants[]`,
  `tech_lapsed[]` (nodes lapsed and not yet recovered), and a
  `regression` summary (§6.3). With regression off, none of these
  fields exist (§7).

## 2. Sustainment: held technology is not free

### 2.1 The upkeep law

Every unlocked node carries an **upkeep**: an annual claim on the
colony's industrial throughput, declared per node in `regression.json`
(`upkeep_industry_per_year`, ASSUMED; the register's
`upkeep_rule_of_thumb` is research cost ÷ 100 per year, with per-node
overrides stated in the catalog — maintenance is cheaper than
discovery, and the ratio is a design value, not a measurement).

A colony's **sustainment rate** is a derived quantity, not a new
resource:

```
sustainment_rate = P × 0.05 × local_fraction_industry
```

— R25 §2.5's industry production formula *without* the population
gate. The distinction is deliberate and stated once: §2.5's gate
governs **surplus** (what stocks); sustainment is **subsistence
maintenance** (what keeps the lights on), and a colony below the
launch gate still maintains what it holds — it just accumulates
nothing. §2.5's stock law is untouched: upkeep is a claim on
throughput, stocking is a claim on surplus, and the two never
double-count because upkeep never debits stock except as §2.3's
grace.

### 2.2 The basis test

Upkeep fit is necessary but not sufficient. Each node also declares
exactly one **basis** — the landed quantity its continued operation
stands on (`regression.json`, `nodes[].basis`):

| basis | test (evaluated at each civ step) | nodes |
|---|---|---|
| `industry` | the upkeep fit of §2.3 itself; no second test | artificial-gravity, ectogenesis, ai-childrearing, directed-panspermia, synbio-bootstrap, inertial-damping |
| `population` | `P ≥ min_population` (catalog, per node) — the specialist base the node needs | hibernation-torpor, closed-loop-ecosystem, radiation-hardening, longevity |
| `vault` | the colony's gene pool ∪ held (unintegrated) sequence data is non-empty — the synthesizer is sustained by there being something to synthesize and a living library to serve | genome-vault-synthesis |
| `fab` | the colony's fab class (§5.2 of R26) ≥ the node's `requires_fab` — **where fab state is in play** (§2.4) | self-repairing-materials (F2), mind-uploading (F3) |

The population basis is the Henrich mechanism (§9): skills embodied
in specialists are lost when the population carrying them falls below
the size that reproduces them. The thresholds are ASSUMED multiples
of R25's `P_min` (50): 500 (10×) for the T1 life-science nodes, 2000
(40×) for the population-scale programmes (radiation-hardening,
longevity).

### 2.3 Sustainment deficit and the stock grace

At each civ step (order in §8), for each mature colony with regression
on:

1. Compute `upkeep_total` = Σ upkeep over `tech_unlocked[]`.
2. If `upkeep_total ≤ sustainment_rate` and every basis test passes:
   sustained. Nothing happens; nothing is emitted.
3. If `upkeep_total > sustainment_rate`: the colony is in
   **sustainment deficit**. The shortfall is drawn from `industry`
   stock at `deficit × Δt` per step — the same stock-grace shape as
   R25 §2.6's life-support grace (`stock ÷ consumption`), no new
   constant. While stock lasts, no lapse: a rich colony rides out a
   bad decade on its warehouses.
4. When stock reaches zero and the deficit persists, **lapse
   evaluation** (§3) sheds nodes until `upkeep_total ≤
   sustainment_rate` again.
5. A failed basis test triggers lapse evaluation for the failing
   node(s) immediately at that step — basis failure has no stock
   grace, because stock cannot substitute for the missing specialists
   or the empty vault. (Industry stock *can* substitute for industry
   throughput; that asymmetry is the reason the two tests are
   separate.)

A colony in sustainment deficit that is also in R25 decline is in
both states; neither law is suspended for the other (§4.1).

### 2.4 The fab condition, stated conditionally

Fab class is landed state in the R23 engine's design-package
machinery (R26 §5.2), not in the civ engine. The rule is therefore
conditional, in the style of R26 §5.2's own gates: **where a host
carries fab class, a `fab`-basis node lapses when the colony's class
falls below `requires_fab`; where no fab state is in play, the fab
test is vacuous and the node's upkeep fit is its whole sustainment.**
The first implementation slice (§10) is in the civ engine, so the
fab test is specified-but-inert there and the two fab-basis nodes are
sustained on upkeep alone; giving the civ engine a fab class of its
own is a future design's business, not an implementation freedom.

### 2.5 What sustainment does not touch

Accrual (R23 §10.3, with R25 §6's civ multiplier) is unchanged:
sustainment is evaluated on *held* nodes, research targets the
*unheld*. A colony may research a node it could not yet sustain; if
it unlocks into deficit, §2.3 applies from the next step — the model
permits overreach and prices it, in that order.

## 3. Lapse: losing a node while alive

### 3.1 The event

```
TECH_LOST{colony, node, at, cause, remnant}
cause ∈ {upkeep, population, vault, fab}
```

`cause` names the failed test (for `upkeep`, the §2.3 step-4 deficit;
for the others, the §2.2 basis). `remnant` records whether a §5
remnant was laid down at the lapse. The node is removed from
`tech_unlocked[]` at the step the event fires, with every consequence
§3.3 lists — and **no other consequence**: lapse is not expiry. The
colony keeps its population trajectory, stocks, drift, holdings, and
allegiance (§3.4). R23 §10.3's tech-loss-on-EXPIRE is untouched: death
still takes the whole set at once; lapse is how a *living* colony
loses it piece by piece.

### 3.2 Lapse order: dependents first

Lapse evaluation sheds one node at a time, re-testing after each,
until the deficit clears or no lapsable node remains:

1. **Eligibility:** a node is lapsable only if no *sustained* node
   lists it as a prerequisite (the DAG is shed from the leaves
   inward — a colony forgets the application before the foundation
   it stands on; shedding a prerequisite out from under a dependent
   is the one order this design forbids).
2. **Selection:** among lapsable nodes, shed the **highest upkeep**
   first (the colony drops its most expensive commitment, not its
   cheapest); ties break by node id, lexicographic ascending, per
   the portfolio's ordering convention.
3. **Basis failures** shed in the same order discipline: if several
   nodes fail their basis at one step, they lapse in the order the
   rule above produces when run repeatedly (dependents among the
   failing set first, then upkeep, then id).

One consequence, stated plainly: a basis failure on a node whose
dependent is sustained forces the dependent's lapse first (rule 1).
The dependent lapses with `cause = upkeep` unless it independently
fails its own basis test at the same step, in which case its own
cause is recorded. No `cascade` value is added to the enum: every
lapse's cause is a test the lapsed node itself failed or the deficit
that selected it, and the chronicle recovers the chain from the
ledger order.

### 3.3 Consequences of a lapse

- **Effects withdraw.** The node's §4-of-R23 effects stop applying
  from the lapse step: a colony that lapses `genome-vault-synthesis`
  fails R26 §4.3's synthesis gate from that step (received sequences
  are held-no-synthesis again); a colony that lapses
  `closed-loop-ecosystem` loses whatever maturation/viability gates
  read it, exactly as if it had never unlocked it — because, in the
  ledger's present tense, it does not hold it.
- **Latent holdings persist but freeze.** Nodes held latent
  (received, unactivated) are records, not capabilities; they do not
  lapse (there is nothing to sustain) and they do not activate while
  a prerequisite is lapsed-and-unrecovered — R23 §10.3's latent
  re-check simply keeps failing its prerequisite test.
- **In-flight traffic is unaffected.** `TECH_SEND`s already in
  transit arrive and process normally (R23 §10.3's rule, unchanged);
  a regressed colony can receive a node it once held — §5.3 prices
  that case.
- **The research account persists.** Accrued points toward the
  current target are not confiscated by a lapse; the civ accrual
  multiplier (×0.5 in decline, R25 §6) is the whole interaction.
- **Exclusivity releases.** The `longevity` ⊕ `mind-uploading`
  commitment (R23 §10.3) is a property of *holding* one of the pair.
  If the held member lapses, the commitment lapses with it: the
  colony may later unlock the other. A dark age can change a
  civilization's answer to the substrate question — recorded here as
  a deliberate interpretation, flagged for review, because the
  alternative (a forgotten commitment binding forever) makes lapse
  partly irreversible in a way no other part of this design is.

### 3.4 What persists through regression

Everything that is not the tech set, each under its own landed rules:

- **Population and stocks** — governed by R25 §§2.3/2.5/2.6 exactly;
  regression neither feeds nor starves anyone (§4).
- **Drift and allegiance** — `D`, `drift_reference`, SCHISM/SECEDE
  state: untouched by lapse. A seceded origin that regresses to the
  floor remains an origin (R25 §3.3 already separates allegiance
  from capability: "origin status is allegiance and policy, launches
  are still gated").
- **Belief and normative holdings** — variants, forks, and adherence
  persist (§6.4 answers the adherence question in full).
- **Gene pool** — packages leave a pool only at EXPIRE (R26 §4.1's
  landed rule); regression does not remove packages. What regression
  can remove is the *synthesizer* (§3.3): a regressed colony's pool
  becomes read-only heritage — held, inheritable by founders,
  replenishable by carriage and gene flow, but not by transmission
  until the gate node is recovered.
- **Design packages** — holdings persist, held-corrupt stays corrupt;
  packages are not tree nodes and do not lapse. Where fab state is in
  play, fab class itself persists: it is embodied infrastructure
  (phenotype), not knowledge, and this design does not degrade it —
  recorded as a decision, with the counter-consideration in §11.
- **Polity membership** (R27) — memberships are holdings under §3.4
  of R27's turnover law, untouched by lapse; a regressed colony's
  weights keep evolving by contact. (Sol-engine application is §11's
  follow-on; the statement here is about the model's semantics, not
  an engine claim.)

## 4. The floor and the death boundary

### 4.1 Two laws, no merger

Regression does not amend R25 §2.6. The decline law remains the only
path from life to `EXPIRE` (besides `lifetime` Ts), with its causes,
its δ rates, and its post-step test order. Lapse evaluation runs
*after* decline evaluation in the civ step (§8), so at any step where
both would act, **death pre-empts forgetting**: a colony that crosses
`P_min` under an active driver expires whole (tech loss by §10.3 of
R23) and never lapses on the way down in the same step. In earlier
steps of the same decline, it may well have lapsed — the ledger will
show a colony shedding its tree while it starves, and then dying
anyway. That ordering is the honest one.

### 4.2 When shedding stabilizes, and when it cannot

- **Stabilization.** A colony whose problem is *affordability* —
  upkeep above its sustainment rate, basis failures from a shrunken
  population — sheds until §2's tests pass, and then it is simply a
  poorer colony: alive, at a lower plateau, accruing (§6). Shedding
  load is a complete remedy for exactly the failures lapse can see.
- **The hard floor is life-support.** Lapse changes no life-support
  quantity: local fractions are envelope facts (R25 §2.2), imports
  are dependency edges (§2.5 of R25), consumption is `P × 1.0`. A
  colony in life-support decline (`starvation` / `supplier-loss`)
  therefore declines on the landed law **no matter how much it
  forgets** — forgetting does not grow food. If its balance clears
  (a new supplier, a smaller P), it RECOVERs per §2.6 of R25, keeping
  whatever tech the dark age cost it. If it does not clear, it
  expires with the recorded cause. This asymmetry is the design's
  central claim about collapse: **a colony that can breathe but
  cannot afford its technology forgets until it can; a colony that
  cannot breathe dies on the existing law.** The floor state — no
  lapsable nodes held, life-support balanced, `P ≥ P_min` — is
  survivable indefinitely: a pre-technological colony is a colony.
- **Overshoot interplay.** The overshoot driver (R25 §2.6) shrinks P
  toward K; as P falls, the sustainment rate falls with it, so an
  overshooting colony typically lapses *during* its decline and
  RECOVERs (driver cleared at `P ≤ 2K`) already regressed — the
  self-inflicted dark age of §10's Arm C, produced by composition of
  landed laws, not by a special case here.

## 5. Remnants: remembered is not held

### 5.1 Remnant formation

When a node lapses, a **remnant** — the node's entry in
`tech_remnants[]` — is laid down iff at lapse time at least one
remnant channel is open:

- **Records:** the colony's population is at or above
  `remnant_min_population` (ASSUMED 200 = 4 × `P_min`): a colony
  that sheds load while still populous keeps its libraries,
  curricula, and plant documentation. Below that size, what lapses
  is gone — the Henrich floor again, at the archive's scale.
- **Vault:** the colony holds a living archive at lapse time — a
  non-empty gene pool or held sequence data, or (where design state
  is in play) any held design package. This is the channel that
  saves `genome-vault-synthesis` itself when it lapses by `upkeep`
  with its library intact: the vault *is* the remnant.

A scenario may declare `remnants_enabled: false` (default `true`) —
the true-dark-age control the DOE (§10) needs.

### 5.2 Forgetting

A remnant is **forgotten** — removed from `tech_remnants[]`, event
`REMNANT_LOST{colony, node, at, cause}` — when:

- `cause: population` — the colony's P falls below
  `remnant_min_population` at a civ step (records rot in a dying
  colony, evaluated every step, not only at lapse time); or
- the colony EXPIREs — no event (the whole record closes under
  R23 §10.3; a REMNANT_LOST per node would be noise on a death
  certificate).

Forgetting is what makes the remnant discount (§5.3) a *timed*
resource: the climb back is cheap while the library stands.

### 5.3 What a remnant buys

- **Discounted re-unlock.** Emergent accrual toward a remembered
  node costs `remnant_cost_fraction × research cost` (ASSUMED
  0.25): re-derivation from records is cheaper than discovery.
  Scheduled unlocks ignore cost already (R23 §10.4) and are
  unaffected.
- **Prerequisite credit.** A remembered node satisfies the
  prerequisite test for *re-unlock of its dependents by the
  recovery path only*: a colony may re-unlock a remembered
  dependent once its prerequisites are unlocked **or remembered**.
  New (never-held) nodes still require unlocked prerequisites —
  records let you rebuild *your own* tree, not skip someone else's.
- **Diffusion re-delivery.** A `TECH_RECEIVE` of a remembered node
  activates at the next step-(1) re-check if its prerequisites are
  unlocked-or-remembered, emitting `TECH_UNLOCK` with
  `cause = recovery` (§6.1) rather than `transfer`: delivered
  knowledge meeting local records is reactivation, not first
  contact. A received node that is *not* remembered follows R23
  §10.3 / R25 §6 latent rules exactly, including the drift gate.
- **Absorptive capacity after regression** is therefore precisely
  located: it is reduced exactly where the lapsed node *was* a gate
  (synthesis for genes, §3.3; the drift tolerance is cultural state
  and does not move with tech), and it is *raised* for remembered
  nodes by the credit above. Nowhere else. Regression does not make
  a colony generally harder to teach.

## 6. Recovery: the climb back

### 6.1 Re-unlock and the `recovery` cause

A lapsed node returns by the two landed paths, with the ledger
keeping the receipt:

- **Emergent re-accrual** at the §5.3 discounted cost (if
  remembered) or full cost (if forgotten), under R23 §10.3's accrual
  law and priority rule — discounted costs are what the priority
  rule compares, so recovery naturally re-climbs foundations before
  applications where the DAG forces the order anyway.
- **Transfer activation** per §5.3.

Either path emits `TECH_UNLOCK` with `cause = recovery` when the
node was in `tech_lapsed[]` at the moment of return (a first-time
unlock of a never-held node keeps its landed cause). On return, the
node leaves `tech_lapsed[]` and `tech_remnants[]`. Sustainment
applies from the next step (§2.5): a colony can recover itself back
into deficit, and the ledger will show the oscillation rather than
the design forbidding it.

### 6.2 Overshoot, renaissance, and coming back different

No renaissance multiplier is introduced. What the design *predicts*
— as a DOE readout, not a mechanism — is that a remembered recovery
is faster in wall-clock years than the first climb (discount +
prerequisite credit + possible re-delivery), and that a recovery may
land on a **different tree**: exclusivity released (§3.3), research
priorities re-read against a drifted culture, diffusion gates moved
by years of drift. The chronicle patterns (§8) name this
*came-back-different*. If the DOE shows systematic overshoot (a
recovered colony out-researching an unregressed peer), that is a
finding about the discount, reported as such — not a knob this
design pre-turns.

### 6.3 Recovery time as a first-class output

Per colony, the `regression` horizon summary records:
`episodes` (count of dark ages), `first_lapse_year`,
`max_depth` (the largest number of nodes simultaneously in
`tech_lapsed[]`), `total_lost` (lapse events), and
`recovered_year` — the year the colony's unlocked set first again
**covers its pre-episode set** (the set held at the episode's first
lapse), or absent if it never does (censored at horizon, stated as
such). **Recovery time** = `recovered_year − first_lapse_year` of
the episode. These are computed from state the ledger already
carries plus the summary fields; the DOE metrics (§10) are
dark-age **depth** (max_depth), **duration** (episode length, or
horizon-censored), and **recovery time**, per colony and as ensemble
distributions. A regression with no output column would fail §0's
test; these are the columns.

### 6.4 Interactions: drift, secession, carriers, adherence

- **Drift/secession.** Isolation drives both drift (R25 §3.1) and
  regression (§2): the model therefore *correlates* dark ages with
  schisms without either causing the other by fiat — both are
  children of the severed edge. A colony may SCHISM or SECEDE
  mid-dark-age; neither event reads its tech set. A regressed
  colony's relations move only through the landed drivers (drift
  difference growing in isolation is the big one).
- **Genes.** §3.4: the pool persists; the synthesizer may not.
  Gene flow (R26 §4.3) is carriage and continues; transmission
  integrations wait on the gate. A dark age is thus *asymmetric by
  class*: biology rides it out in the vault, knowledge does not —
  which is R26 §4.5's asymmetry (enumerable losses vs scalar drift)
  meeting its third case.
- **Designs.** Packages persist; corrupt stays corrupt; a held
  package whose instantiation depended on lapsed infrastructure is
  still *held* — instantiation is gated by fab (R26 §5.2), not by
  the tree — unless the host's fab story says otherwise (§11).
- **Normative adherence — the owner's question, answered.** Does
  adherence survive a dark age? **Yes, formally and completely.**
  Adherence moves only on events (R26 §6.2: contact steps and
  forks; "isolation erodes adherence only through drift acting on
  variants, not through a decay term"), and regression adds no
  adherence event. A colony can forget how to build a starship and
  keep, at full adherence, the ethic that forbids seeding a
  protected world — and §3.4-of-R25's normative REFUSE will still
  fire for it, adherence ≥ gate, on the day it can launch again.
  What a dark age *does* change culturally is the variant: drift
  accrues in isolation, BELIEF_FORK restamps issuers, and the
  colony that recovers may hold its ethic under its own name. The
  practice survives; the attribution diverges. This design
  considers that the correct answer, and §10's Arm D measures the
  fork side of it.

## 7. Backward compatibility (reduction statement)

With `regression_mode` omitted or `off`: no upkeep is debited, no
sustainment or lapse evaluation runs, no `TECH_LOST` /
`REMNANT_LOST` events exist, `TECH_UNLOCK` never carries
`cause = recovery`, and colony records carry no regression fields.
**Acceptance test for the future implementation, stated now:** with
regression off, the implementation must regenerate, byte-for-byte,
the R25 civ engine's committed result sets — `r25/results.json`
(18 cells), `r25/results-belief.json` (4 cells),
`r25/results-normative.json` — and, through them, the R23 slice-2
regeneration those harnesses already enforce. Any implementation
whose regression-off output differs by one byte is not
R28-conformant, whatever else it does. Regression-on runs are new
outputs, comparable to their controls only through the paired-run
protocol (§10), never by field-stripping.

## 8. Event vocabulary (complete regression additions) and processing order

| event | fields | emitted when |
|---|---|---|
| `TECH_LOST` (new) | `colony, node, at, cause ∈ {upkeep, population, vault, fab}, remnant ∈ {true, false}` | §3 lapse evaluation |
| `REMNANT_LOST` (new) | `colony, node, at, cause = population` | §5.2 remnant rot |
| `TECH_UNLOCK` (extended) | cause gains `recovery` | §6.1 return of a lapsed node |
| `EXPIRE` (unchanged) | R25 fields | death still takes the whole set (R23 §10.3) |

**Patterns this vocabulary makes writable** (sifting-note style):
*the-long-forgetting* (TECH_LOST sequence ordered leaves-inward
under one severed edge); *the-library-world* (deep lapse, all
remnants intact, short recovery time); *came-back-different*
(recovery whose final set differs from the pre-episode set —
exclusivity flip is the tell); *second-founding-without-a-ship*
(recovery time shorter than any leg to the colony — it rebuilt
itself); *the-ethic-outlived-the-engine* (normative REFUSE fired
by a colony whose `tech_lapsed[]` is non-empty).

**Processing order.** R25 §6's civ step gains one sub-step, inserted
after decline evaluation and before drift accrual, with all other
relative order preserved:

1. Arrivals / latent re-checks (R23 §10.5 step 1, R25 §6 step 1) —
   including §5.3 recovery activations.
2. EXPIRE by lifetime.
3. Civ update (R25): population advance; production/stocks;
   dependency re-selection; decline evaluation (DECLINE / RECOVER /
   civ EXPIRE, cascades resolved); **regression evaluation (new):
   sustainment tests (§2), stock-grace debit, lapse evaluation (§3),
   remnant rot (§5.2)**; drift accrual and contact pull; relations
   relaxation; threshold evaluation (BELIEF_FORK, SCHISM, SECEDE,
   REFUSE flags).
4. Research accrual and emergent unlocks (recovery-priced per §5.3).
5. Scheduled unlocks (bloc rule unchanged).
6. Launch selection (gates unchanged).

Within the regression sub-step, colonies process in colony-id order;
within a colony, §3.2's order. Together with §1's no-new-draws rule,
no ordering or arithmetic freedom is left between implementations:
R23 §6.6's byte-parity requirement applies to every regression field
and event unchanged.

## 9. Grounding

| mechanism | anchor / status |
|---|---|
| Population size governs skill retention; small isolated populations lose techniques | **Published:** Henrich 2004, "Demography and Cultural Evolution" (Tasmanian toolkit simplification); the per-node thresholds are ASSUMED |
| Writing lost and regained by re-delivery: Linear B forgotten in the Greek Dark Ages (~400 yr); alphabetic writing re-arrives by diffusion from Phoenicia | **Historical:** standard Bronze Age collapse scholarship — the §5.3 re-delivery path is this case, mechanized |
| Complexity shedding as an adaptive response to stress, not only a failure | **Published:** Tainter 1988, *The Collapse of Complex Societies* — §4.2's stabilization is Tainter's move, priced |
| Post-Roman Britain: wheel-thrown pottery, coinage, and masonry lapse while population and settlement persist | **Historical:** archaeological consensus, magnitudes debated — the floor state (§4.2) is this case |
| Knowledge surviving in stores while practice lapses (monastic preservation of texts through the early medieval period) | **Historical (qualitative):** the §5 remnant — records outlive practitioners; the discount fraction is ASSUMED |
| Upkeep as a rate against industrial throughput; lapse order; remnant credit; recovery cause | **NOVEL** — no published settlement model has endogenous tech *loss* in living colonies (the survey behind R23 §10.1 found none even for tech *change*); all constants ASSUMED |
| Adherence surviving regression | **Derived, not assumed:** a consequence of R26 §6.2's landed no-decay rule, stated in §6.4 |

Assertion tier: proposal. Nothing produced with regression on may be
cited as literature-consistent beyond the qualitative claim that
population loss and isolation can cost a surviving society techniques
it later re-derives or re-imports — which is the historical record
the layer was built to be able to express.

## 10. First DOE sketch (sized, NOT run)

Fixture: R18 fictional geometry unless an arm says otherwise; every
cell Go/Python paired (×2 executions); paired-run protocol per R23
§10.6, each arm against its regression-off control. Metrics for every
cell: TECH_LOST count and max depth, dark-age duration,
**recovery time** (§6.3, censored stated), EXPIRE cause histogram,
settled/matured deltas vs control.

- **Arm A — severed spoke (constructed):** R25 Arm C's hub-and-spoke
  fixture with the tree on (T1+T2, emergent): hub Ts {300} × spoke
  industry stock_cap {2 yr, 5 yr} × spoke local industry fraction
  {low, high} = **4 cells**. Question: does the spoke lapse-and-
  stabilize (the design's claim) or expire — and does the stock grace
  show in lapse timing?
- **Arm B — isolated frontier:** one distant colony, no diffusion
  partners, slow population growth: upkeep scale {0.5×, 1×, 2×} ×
  horizon {1000, 3400} = **6 cells**. Question: depth/duration of
  self-inflicted regression as a function of upkeep strictness;
  expect the 0.5× cells to be measured zeros (no lapse) — reported,
  not omitted.
- **Arm C — overshoot (self-inflicted):** born-too-big founding at a
  marginal-K site (R25 §2.6's overshoot case) with tree on:
  `remnants_enabled` {true, false} × founding size {2.5K, 4K} =
  **4 cells**. Question: lapse during decline, RECOVER already
  regressed (§4.2), and the remnant channel's effect on recovery
  time.
- **Arm D — reconnection:** a colony regressed in isolation is
  re-connected (new dependency edge + diffusion from an advanced
  neighbour): prior state {remembered, forgotten} × diffusion
  {on, off} = **4 cells**. Question: recovery-time ordering across
  the four — the design predicts remembered+diffusion < remembered
  < forgotten+diffusion < forgotten, and Arm D exists to falsify
  that ordering. Belief/normative holdings ride along; BELIEF_FORK
  count during the dark age is a reported metric (§6.4).
- **Controls:** the §7 byte-exactness regenerations are gates, not
  cells; plus the two mandatory R23 controls re-run regression-off.
  **Total: 18 DOE cells + 2 controls = 20 cells / 40 executions.**

## 11. NOT_IN_SCOPE / deferred / open questions

- **Sol-engine (R24/R27) application.** Sustainment priced in R25
  quantities has no host there (no resource laws); a Sol form would
  need its own sustainment basis argued from `sol.json` quantities.
  Named follow-on, as R25's in-system civ application was.
- **Fab-class degradation.** §3.4 keeps fab class through regression
  (infrastructure, not knowledge). The counter-consideration — a
  colony that forgets self-repairing-materials plausibly *loses*
  effective fab class over time — is real, and is a change to R26
  §5.2's state, so it belongs to a design that amends R26, not to
  this one's interpretation.
- **Lapse of meme packages themselves.** Holdings (§3.4) persist by
  their own layers' rules; a "forgotten language" mechanism (a meme
  analogue of TECH_LOST) was cut by §0's test for this slice — the
  patterns it would unlock are a future design's argument to make.
- **Inter-colony divergence *within* a site (R27 composition).**
  §3.4 states the semantics (membership persists); the union-by-
  carriage composition rule's behaviour when one member-polity's
  colonies regress is unexamined and belongs with the Sol follow-on.
- **Open question for the owner:** the exclusivity-release
  interpretation (§3.3) — lapse of `longevity` releasing the
  `mind-uploading` exclusion is this design's deliberate choice;
  it is the one place regression is *liberating* rather than
  costly, and it is flagged rather than buried.
- **Open question (design-level):** whether `closed-loop-ecosystem`
  should additionally gate the life-support *local fraction* (making
  its lapse a survival event, not a knowledge event). This design
  says no (§4.2: fractions are envelope facts), but the question is
  the sharpest form of "how hard is the floor," and the owner may
  want it argued again at implementation time.

## 12. regression.json — schema

`regression.json` (schema `public.world-systems.r28.regression.v1`)
is the machine-readable form of §§2–6; implementations consume it
instead of parsing this README. Top-level keys: `schema`, `title`,
`authority`, `status`, and:

- `nodes[]` — one entry per R23 tech-tree node: `id` (resolving
  against `../r23/profiles.json` `tech_tree.nodes[]`), `basis`,
  `upkeep_industry_per_year`, and the basis parameter
  (`min_population` / `requires_fab`) where applicable.
- `parameters[]` — every ASSUMED constant with value, unit, and the
  section that spends it: `sustainment_rate_formula` (§2.1, derived
  from R25 §2.5), `remnant_min_population` (§5.1),
  `remnant_cost_fraction` (§5.3), `p_min_reference` (R25's, cited).
- `events[]` — the §8 additions with status ∈ {new, modified} and
  base event where modified; `base_events[]` lists the unmodified
  events the design relies on.
- `lapse_order` — §3.2 as data (eligibility, selection, tie-break).
- `floor` — §4.2's statement as data.
- `persistence[]` — §3.4's per-class persistence verdicts.
- `backward_compatibility` — §7's acceptance statement as data.
- `doe` — §10's arms with cell counts summing to the stated total
  and executions = 2 × total_with_controls.
- `grounding[]` — §9's rows as data, tier-labelled.

Validated by `validate_regression.py`, which cross-checks this
README against the catalog, the catalog against
`../r23/profiles.json` (every tree node has exactly one sustainment
entry; tiers and prerequisites agree), and the catalog against
`../r25/civ.json` (resource and P_min references resolve).
