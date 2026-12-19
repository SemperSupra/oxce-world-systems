# R27 slice 4 — results: economic postures (Sol engine)

Status: **R27_SLICE4_DOE_PASS** — the in-system economic arm runs
8 cells / 16 parity executions (Go engine `r24/cmd/sol` +
independent Python oracle `r24/oracle.py`), every cell
Go == Python on the full parsed ledger. `results-economic.json`
is byte-reproducible (regenerated and compared twice locally; CI
replays and compares against the committed file). Harness:
`doe_economic.py` in this directory. Owner-authorized 2026-12-19
("Implement R27 slice 4: economic postures per polity"); claim
and authority: mods-private #39 (comment 7862240930).

## Scope determination (from the design text, recorded up front)

Design §5 defines `economic_posture` as a parameter set on R25
§2's laws — production-rate multipliers per resource, the
stock-cap multiplier, the life-support export margin, a
local-fraction bonus, and the §2.5 dependency supplier-selection
rule — plus exactly one disclosed exception: the **commons**
value also zeroes the R25 **§3.2** competition driver for pairs
whose primary polities both hold commons. The Sol engine carries
**no** §2 laws (no resources, stocks, or DEPEND edges; the r24
oracle header has recorded "Resources and belief remain NOT_RUN
in this engine" since slice 1), so the §2 parameters are
**NOT_RUN in this engine** rather than given invented
substitutes. The Sol engine **does** carry the §3.2 relations
law (competition = the launch clause in `relations_target`), so
slice 4 implements exactly the exception, plus validation:

- **Commons exception live** (both engines): when the launch
  clause sets the competition step to 0.3, it is zeroed if both
  colonies' **primary** polities hold the commons posture.
  Posture is read from the primary membership polity at each
  evaluation (§5 read via §3.4: a primary flip is a posture
  flip), so a turnover flip or a secession changes a colony's
  effective posture by construction, and an emergent polity's
  copied posture (slice 3 derivation) now has live effect.
- **`economic_posture` validated fail-closed** against the five
  designed values in polity mode (previously carried as
  unvalidated data); absent defaults to `neutral`, the §5
  identity element.

## Hard gates (all PASS, re-run at this head)

- (a) All committed prior results regenerate byte-for-byte with
  the exception live: `r24/results.json` (36 cells),
  `results-polities.json`, `results-memberships.json`,
  `results-emergent.json`. The exception is a measured zero in
  every committed fixture: no committed scenario has a
  commons–commons primary pair meeting the launch clause, and
  every committed fixture declares a valid posture.
- (b) Posture-free / default scenarios are identical to slice-3
  behavior (the r24 36-cell regeneration is exactly that check
  for the legacy surface; the DOE control cells below cover
  polity mode).

## Findings (in-system economic arm; founding fixture, horizon 2200)

The competition geometry is forced by ship failure
(`failure_rate_per_year` 0.25): losses free callisto for a
re-launch, and the helios seat / ganymede pair meets the launch
clause (67 evaluations in an instrumented probe run). The arm
varies only the helios-directorate posture:

- **The exception bites, on relations only.** Firing-pair
  relations: **0.869062** under planned / market / autarkic,
  **1.0** under commons (+0.130938, saturating). The change
  propagates through R_pol relaxation — 17 colony relations
  pairs and all 6 R_pol pairs move (helios–meridian R_pol
  0.811979 → 0.819275; helios–saffron 0.95706 → 0.964216;
  helios–kestrel 0.928225 → 0.93869) — and changes **zero
  events and zero colonies** in this horizon.
- **Headline answer: margins, not rank order — in this engine.**
  Settled count is 9 in every cell; no polity's outcome ordering
  changes. The postures that could change who thrives (planned's
  same-polity-first supplier order, autarkic's cross-polity
  dependency ban, the production multipliers) act on §2 laws
  this engine does not carry, so the honest in-system finding is
  that posture is a relations-margin effect here, and the
  outcome question stays open for the engine that carries §2.
- **Measured zeros:** planned == market == autarkic
  canon-identical at failure 0.25 (gate N in the harness); at
  failure 0.0 all four postures are canon-identical (gate C —
  the clause never fires and the exception is inert); in the
  committed slice 1–3 fixtures the exception never fires at all
  (gate (a) above).

## Interpretations recorded (slice 4)

1. The §3.2 competition driver in this engine is the launch
   clause only (recorded since slice 2: no dependency edges
   exist here). The commons exception therefore zeroes exactly
   that clause's 0.3 step — the design's "0.3 otherwise,
   unchanged" in `polities.json` names the same constant.
2. Posture composition for multi-membership colonies needs no
   new rule: §5 reads parameters "from the colony's primary
   membership polity", so the primary's posture governs, and
   slice 2's turnover rewriting the primary is the flip
   mechanism. No gap was found in the design on this point.
3. Validation defaults an absent `economic_posture` to
   `neutral` rather than rejecting it, matching how slice 3
   treated absent `secession_posture` / `establishment`, and
   because `neutral` is §5's identity element.

## NOT_RUN (slice 4, by scope)

- Arm E as designed (R25 Arm C cascade: cascade size, RECOVER
  counts, DEPEND polity composition) — §2 laws live in the R25
  engine, where polities are NOT_RUN; no landed engine carries
  both layers.
- All §5 parameters on §2 laws (production multipliers, stock
  cap, export margin, local-fraction bonus, supplier selection
  incl. planned's selection-order change and autarkic's
  cross-polity ban) in any engine.
- Primary-flip posture change as a DOE cell (live by
  construction — posture is read from the current primary at
  every evaluation; no committed fixture both flips a primary
  and meets the competition clause).
- Interstellar (R25-engine) posture application; reverse export
  control; belief / official-package parameters; warfare.

---

# R27 slice 3 — results: emergent polities (Sol engine)

Status: **R27_SLICE3_DOE_PASS** — Arm D (emergent polity) runs
3 cells / 6 parity executions (Go engine `r24/cmd/sol` + independent
Python oracle `r24/oracle.py`), every cell Go == Python on the full
parsed ledger. `results-emergent.json` is byte-reproducible
(regenerated and compared twice locally; CI replays and compares
against the committed file). Harness: `doe_emergent.py` in this
directory. Owner-authorized 2026-12-19 ("Implement R27 slice 3:
emergent polities (secession founds a polity)"); claim and
authority: mods-private #39 (comment 7858027972).

## What was implemented (slice 3)

Threshold evaluation and emergent polities in the R24 Sol engine,
both implementations, on top of slices 1–2:

- **Threshold evaluation** (design §7 over R25 §3.3, as the fifth
  sub-step of the polity sub-step, §10 order: POLITY_FOUNDED and
  the transfer are emitted immediately after their SECEDE). A
  colony whose drift **difference** from its primary polity's seat
  Δ = |D_colony − drift_offset(seat)| crosses the posture-modified
  thresholds fires SCHISM once (≥ 0.6 + posture schism_mod, cause
  drift; the colony's drift reference becomes itself) and SECEDE
  once (Δ ≥ 0.75 + posture secede_mod, or Δ ≥ 0.6 with relations
  to the parent seat ≤ −0.25 — cause drift, else relations). The
  R25 threshold constants (0.6 / 0.75 / −0.25) and the §4 posture
  table (tolerant / neutral / suppressive / confederal) are read
  from the design's own values; thresholds clamp to (0, 1].
- **POLITY_FOUNDED** (cause `secession`, §7): the seceding colony
  becomes the seat of a new polity `pol:<colony-id>` (a re-settled
  generation seceding again appends `#<n>`). Derivation per the §7
  table, recorded in the polity summary's trait readout:
  launch_authority `distributed`; secession_posture `tolerant`;
  diffusion_policy the parent's, with `closed` degraded to
  `guarded`; establishment `plural` (this engine holds no belief
  variants — the `established` branch is unreachable here, see
  NOT_RUN); membership_regime `dual`; economic_posture,
  accrual_rate_multiplier and tier access copied from the parent;
  drift_offset = the colony's D at secession; the founding tech
  state is the seceding colony's own unlocked set (carriage).
- **Membership transfer** (§3.4): the parent's weight moves in
  full to the new polity (MEMBERSHIP_LOST + MEMBERSHIP_GAINED,
  cause `secession`); other memberships are retained; the colony
  becomes an origin (capability breakaway rides the same act).
- **Initial R_pol** (§7): (new, parent) = the colony's relations
  to its origin at secession, floored by the parent posture's
  post-secession floor; (new, q) = the membership-weighted mean
  of the colony's relations to q's member colonies, or 0.0.
- **The emergent polity is a full polity thereafter**: its seat
  accrues and researches under the derived definition (its own
  multiplier, tier access, priority), colonies it founds carry
  its membership, and it participates in R_pol relaxation and the
  diffusion gate (export control included) as a peer — it is in
  the same registries the slices 1–2 code paths read.
- **Scenario input `drift_rate_multiplier`** (default 1.0): scales
  the drift accrual rate and the founding transit increment. This
  is the R25 Arm B / R27 Arm D cell parameter realised as an
  engine input (design §12's drift axis); ×1.0 is IEEE-exact, so
  every committed cell is untouched by its introduction. The two
  engines reject a non-positive value; `polities.json` is not
  edited.
- **Trait surface completed**: scenario polities now carry the
  remaining §4 traits (`launch_authority`, `secession_posture`,
  `establishment`, `economic_posture`) and
  `belief.official_package`, validated fail-closed; the posture
  must match the §4 table. All four remain inert as parameters
  except where slice 3 reads them (secession posture; the
  derivation table) — their behavioural slices are unchanged.

## Hard gates (all PASS, re-run at this head)

- (a1) `results-polities.json` (slice 1) regenerates
  **byte-for-byte** with the slice-3 engines.
- (a2) `results-memberships.json` (slice 2) regenerates
  **byte-for-byte**.
- (b) The 36-cell R24 `results.json` regenerates **byte-for-byte**
  (R24_DOE_PASS).
- (c) No-secession scenarios are inert: the harness's control cell
  (meridian, 2200, ×1) produces zero SCHISM / SECEDE /
  POLITY_FOUNDED, and gates (a)/(b) are the byte-level form of the
  same claim across every committed scenario.

## Findings (Arm D in-system realisation)

The §12 Arm D design runs on the R25 interstellar fixture at
1000 yr with a belief axis; this slice's engine is the Sol engine,
so the arm is realised in-system: meridian-compact founding,
horizon 2500, the drift axis as `drift_rate_multiplier`, the
belief axis NOT_RUN (below). Forcing, stated plainly: no scenario
surgery beyond the horizon and the design's own drift axis — at
×1 the longest in-system leg (Triton, founded 2110.8 with its
isolation factor saturated) accrues across the tolerant secede
threshold (0.65) on accrual alone inside 2500; at ×2 the same
crossing, plus Titan's, lands by 2335. The 2200 control crosses
nothing.

1. **×1: Triton secedes at 2485.000475 and founds `pol:triton`.**
   One SCHISM, one SECEDE (cause drift), one POLITY_FOUNDED, one
   transfer pair; Triton's membership at horizon is
   {pol:triton: 1.0} — no contact re-blends it (its only contact
   neighbourhood is the outer system, whose members hold no
   meridian weight to pull it back with). The derived readout
   equals the §7 table exactly (harness gate D): distributed /
   tolerant / open / plural / dual / market, multiplier 1.0,
   drift_offset = Triton's D at the step (0.779474).
2. **Divergence readout (the arm's headline metric).** On the one
   shared node whose unlock falls at/after the secession:
   radiation-shielding-scale — parent seat year **2110**
   (emergent research), emergent seat year **2485.000475**, spread
   **375.000475 yr**. The mechanism is carriage timing, not rates:
   Triton was founded in 2110.8, just after the parent's 2110
   diffusion wave, and no later send reached it, so the emergent
   seat researches the node itself — and does so in the very step
   it secedes (the threshold evaluation runs before accrual in
   §10 order, so the unlock is the new polity's first research
   act). The multiplier copies the parent's 1.0 exactly, as
   derived; a rate-driven divergence would need differing derived
   multipliers, which the table only produces from differing
   parents.
3. **×2: Titan and Triton both secede at 2335.0** (the parent
   seat's emergent fusion-propulsion step; both crossings happened
   in the long quiet interval before it and are detected at that
   step — interpretation 2). Fusion-propulsion then diverges by
   sub-year spreads only (Titan 0.000151, Triton 0.000475 — the
   emergent seats receive the parent's same-step unlock by
   transfer in the step they secede in; the founding act does not
   sever the diffusion edge).
4. **Secession is not sticky under contact (×2).** By the 2500
   horizon both seceded colonies' memberships have re-blended to
   {meridian-compact: 0.5, pol:<self>: 0.5} under the §3.4
   turnover law — they sit in dense contact neighbourhoods whose
   members still hold meridian weight, and the emergent polity's
   own weight relaxes toward the neighbourhood mean like any
   other. The polity, its tech line and its R_pol pairs persist;
   only the membership weights move. The primary can even flip
   back to the parent on the deterministic tie-break while the
   secession stands (interpretation 5).
5. **A drift ceiling for high-offset parents (measured in unit
   tests).** With a parent seat at drift_offset 0.45 (the
   fixture's kestrel), the root-scale clamp at D = 1.0 caps the
   drift difference at 0.55 — below even the suppressive schism
   threshold (0.65). A colony of such a parent can never secede
   by drift in this engine, at any multiplier; only the relations
   path (Δ ≥ 0.6 — also capped) — in fact neither path opens.
   Whether that is a finding about the model or an artefact of
   the shared root scale is the design's question to take up; the
   slice records it, it does not repair it.

## Interpretations recorded (slice 3)

1. **Drift difference, not absolute drift.** R25's thresholds are
   written against an origin at D = 0; Sol seats carry the
   founding polities' drift_offsets, so the tests read
   Δ = |D_colony − D_seat(primary)|. Single-membership colonies
   reduce exactly to R25's reading when the seat offset is 0.
2. **Step evaluation, no new wake candidates.** R25 wakes on
   drift-threshold crossing times (W5); adding wake candidates
   here would insert scheduler steps and perturb the rounding of
   every committed cell, breaking gates (a)/(b). Thresholds are
   therefore evaluated at the existing scheduler steps (the
   polity sub-step runs at every step), and a crossing is
   detected at the first step at or after it — R25 §6's own
   step-evaluation semantics for its threshold events. Finding 3
   shows the consequence plainly.
3. **Cause set {drift, relations}.** The belief cause requires a
   held belief variant (R25 §4); this engine has no belief layer,
   so SECEDE cause `belief` is NOT_RUN here, as is the
   establishment derivation's `established` branch (official
   package = the colony's dominant held variant — no variants
   exist to dominate). SCHISM likewise fires on the drift path
   only; the two schism *readings* of §7 (within-polity vs
   between-memberships) are readings over SCHISM / BELIEF_FORK
   records — the within-polity reading is the SCHISM record this
   slice emits; the between-memberships reading needs BELIEF_FORK
   and is NOT_RUN with the belief layer.
4. **Emergent seats are not founding seats.** The new polity's
   seat is the seceding colony record itself (registered in the
   seat registry, so blends, relations and the gate read it), but
   it is not added to the founding-seats list: origin-scope
   scheduled unlocks continue to target founding seats only, as
   in slices 1–2.
5. **Post-secession primary.** The colony's primary is recomputed
   by the usual rule after the transfer (largest weight, founding
   order tie-break); turnover may later move the primary back to
   the parent (finding 4) without un-founding the polity — §7
   defines no un-founding, and none is invented.
6. **A colony that already broke away by capability** (R24 §4)
   keeps its original origin year when it later secedes; the
   secession adds the polity, it does not rewrite the breakaway.
7. **`drift_rate_multiplier` placement.** The multiplier scales
   both drift terms (accrual and the founding transit increment),
   matching R25's single drift-rate parameter, which scales the
   same law. It is validated > 0 in both engines.
8. **R_pol initialisation reads live pairs only.** (new, q) uses
   the colony's relations pairs that exist at the secession step;
   a member colony with no pair contributes nothing (the mean is
   over existing pairs), and q with no member pairs at all starts
   at 0.0 — §7's "or 0.0" applied at pair granularity.

## NOT_RUN (slice 3, by scope)

- Arm D belief-on cells: the Sol engine carries no belief layer
  and the R25 engine carries no polities — no landed engine can
  run them.
- Arm D on the R25 interstellar fixture (polities on the
  interstellar engine); Arms C (embargo) and E (economic traits)
  remain designed, not run, as after slice 2.
- SECEDE / SCHISM cause `belief`; BELIEF_FORK and the
  between-memberships schism reading; the establishment
  derivation's `established` branch.
- Economic postures as their own slice (§5 behavioural
  parameters; slice 3 derives and copies the posture field only).
- Reverse export control (home-flow REFUSE, slice-1 finding F1);
  REFUSE case 4 (`political`); belief / official-package
  parameters (§8) beyond loading `belief.official_package`.
- A second-generation secession (an emergent polity's own colony
  seceding to found `pol:` of a `pol:`) is implemented by the same
  code path but exercised by no DOE cell — NOT_RUN as evidence.
- Warfare (no design commissioned; §10 seam only).

---

# R27 slice 2 — results: overlapping memberships + weight dynamics (Sol engine)

Status: **R27_SLICE2_DOE_PASS** — Arm B (overlap composition) runs
7 cells / 14 parity executions (Go engine `r24/cmd/sol` + independent
Python oracle `r24/oracle.py`), every cell Go == Python on the full
parsed ledger. `results-memberships.json` is byte-reproducible
(regenerated and compared twice locally; CI replays and compares
against the committed file). Harness: `doe_memberships.py` in this
directory. Owner-authorized 2026-12-19 ("Implement R27 slice 2:
overlapping memberships and weight dynamics"); claim and authority:
mods-private #39 (comment 7856911909).

## What was implemented (design §§3.1–3.4, 6, 9, 10)

In the R24 Sol engine, additive behind `polity_mode`:

- **Memberships.** Every colony record in polity mode carries
  `memberships[]` — {polity, weight} on the 6dp grid. Seats hold
  their own polity at 1.0 constitutively. A colony's `polity`
  attribution is its current primary (max weight, ties by polity
  id); trait-tier and accrual reads compose over the live vector.
- **Founding declarations** (`foundings[]`): {to, founded_by[]} —
  the declaration surface §1 names. Validation fails closed
  (unknown/origin body, duplicate destination, undeclared or
  duplicated polity, non-positive share, and the binding
  `membership_regime` cap of §4: a declaration larger than the
  minimum founder cap is rejected). A declaration binds at the
  destination's **first successful settle**, whoever launches it.
- **Composition (§3.2).** Carried set at a declared founding = the
  launching record's carriage ∪ each contributor seat's tech,
  snapshotted at departure; memberships = the declared shares;
  initial drift = Σ w_p × D_p(departure) + the R25 §3.1 transit
  increment. Undeclared foundings inherit the launcher's membership
  mix whole (departure snapshot). Accrual = Σ w_p × multiplier_p
  over current weights; tier access = the union over current
  memberships (§6's bound, re-checked as memberships move).
- **Drift (§3.1 of R25, §3.2 here).** Per-colony D on the root
  scale (seat D = `drift_offset`), accruing at
  drift_rate × I with the founding leg's
  I = min(1, (light-lag + transfer)/10); contact pull −0.01 at
  transfer activation from a lower-drift sender.
- **Relations (§3.3).** Colony-pair state at first contact (route
  settle or transmission counterpart), initialised +0.8 shared
  parentage / +0.4 otherwise (R25 §3.2, body-keyed parentage as
  R25 keys it), relaxing toward R25's target with the two R27
  changes: kinship = max(shared-parentage, shared-membership)
  under the Ω ≥ 0.5 + multi-membership + drift-decay conditions,
  and the +0.3 × R̄_pol affinity term. `R_pol` then relaxes toward
  the membership-weighted mean of the freshly relaxed colony-pair
  relations. Export control (REFUSE case 5) now reads **live**
  R_pol.
- **Turnover (§3.4).** At each scheduler step (the polity sub-step
  sits inside step 3, after expiries, before accrual — §10's
  order), each non-seat colony's weights relax toward its
  contact-neighbourhood mix (route-adjacent live records + itself,
  each weighted 1) by at most 0.01 × dt, floor 0.05 with
  MEMBERSHIP_LOST / MEMBERSHIP_GAINED (cause `turnover`); a joint
  founding emits MEMBERSHIP_GAINED (cause `founding`) for each
  member beyond the first-listed. No new draws.

## Hard gates — all PASS

- **(a) Slice-1 regeneration:** `doe_polities.py` output is
  byte-identical to the committed `results-polities.json`
  (reduction gates + Arm A). The slice-2 output surface
  (memberships/drift/relations) is emitted only when the membership
  layer is active in a run, so slice-1 cells keep their schema.
- **(b) R24 regeneration:** the 36-cell `r24/doe.py` output is
  byte-identical to the committed `r24/results.json`.
- **(c) Isolation invariant:** the turnover law is unit-tested
  directly in both engines (empty neighbourhood and same-mix
  neighbourhood are the identity for any dt, exactly), and the DOE
  carries the end-to-end case (finding 3).

## Arm B findings (in-system realisation; horizons 2100/2200)

1. **Union by carriage is worth exactly the partners' unique
   nodes.** The joint Mars founding arrives with 7 nodes against
   5 for each solo sibling; the advantage sets are precisely the
   other contributor's uniques — over meridian: {aerocapture-
   routine, spin-gravity}; over saffron: {isru-propellant,
   orbital-refuelling} — at both horizons.
2. **The joint founding is earlier, not just richer.** Mars
   arrives 2038.52 joint, against 2047.06 (meridian solo) and
   2042.79 (saffron solo), and matures 2053.52 against
   2062.06 / 2057.79: two seats' launch streams plus the union's
   feasibility. Settled/matured totals are otherwise the solo
   runs' (9 settled; 7 matured at 2100, 9 at 2200 in the joint
   run — matching meridian's 2200 line).
3. **Isolation preserves the founding mix, end-to-end.** The
   joint Mars colony's memberships at 2100 and 2200 are exactly
   {meridian 0.5, saffron 0.5} and zero turnover events touch it:
   its route contact is Earth, whose live records are exactly its
   two contributor seats, and their pure vectors average back to
   the founding shares. The symmetric-neighbourhood case of the
   §3.4 invariant, in a live run.
4. **Contact assimilates.** With all four seats on Earth
   (contact-2200), the same Mars founding converges to
   {meridian 0.250017, saffron 0.250017, helios 0.249983,
   kestrel 0.249983} — the metropolitan four-way mix, with the
   founding shares' fingerprint surviving as a 3.4e-5 asymmetry.
   Mars gains helios and kestrel memberships by turnover.
5. **Turnover is system-wide, not a joint-colony curiosity.**
   The joint cells record 6–7 turnover GAINED events run-wide
   (26 in the contact cell): single-membership colonies blend
   toward their contact mix too. Only the symmetric colony is
   protected (finding 3).
6. **Measured zero: no MEMBERSHIP_LOST anywhere.** All 7 cells:
   lost-by-turnover count 0. Weights in these fixtures converge
   toward neighbourhood averages and never collapse through the
   floor; the drop path is exercised by the unit tests in both
   engines instead.
7. **Embargoes now thaw (integration finding).** Slice 1's
   guarded-refusal test scenario, re-run under slice 2: the
   export-control REFUSE still fires at the seat receipt while
   R_pol ≤ −0.25, but frontier colonies' warm relations pull
   R_pol above the threshold within years and later colony
   receipts pass. R_pol is endogenous state now; the slice-1
   test was re-pinned to a sustained-hostility regime (drift
   offset 1.0) where the embargo holds, and its seat-receipt
   assertion is unchanged.
8. **Drift composes as designed.** Joint Mars D at 2200 is
   0.11662: founding blend 0.1 (offsets 0.0/0.2 at equal shares)
   + transit increment + accrual, net of contact pulls.

## Interpretations recorded (resolved against the design text)

1. **`foundings[]` is the declaration surface; slice 1's
   `founded_by` rejection stands** (it named a different, top-level
   shape). A declaration binds at the first successful settle;
   launch feasibility remains the launching record's own gates —
   §3.2 defines the founding's carried set, not a launch
   authorisation. A declaration for a body never settled is inert.
2. **Slice-1 interpretation 3 is superseded.** The engine now
   carries colony-relations state, so §3.3's relaxation law and
   affinity term are live and R_pol is no longer static.
3. **Seats are exempt from turnover** (their membership is
   constitutive — §1 makes the seat the polity's record) but
   count as neighbours in every other colony's mix.
4. **Tier access composes as the union over current memberships**
   (§3.2's union rule applied to §6's bound); research priority
   remains the founding read, as in slice 1 — §3.2 composes tech,
   accrual and drift, and names no priority rule.
5. **The floor is a turnover rule, not a founding rule:** declared
   shares are not floor-checked (a sub-floor share is a founding
   fact until the first contact step), the floor is applied to
   moved weights before renormalisation, and the maximum-weight
   entry is never dropped.
6. **Drift isolation is single-hop:** the founding leg's
   (light-lag + transfer)/10. The dependency halving of R25 §3.1
   has no referent here (no dependency edges in this engine).
7. **Competition is the launch clause only**, read off each
   record's LAST launch (R25's read) against the scenario launch
   interval; the shared-supplier clause has no referent here.
8. **Contact pull applies at transfer activation**, with the
   activating transfer's sender (the latent-sender read, as R25).
9. **Relations pairs freeze when a record expires** (relaxation
   skips them; R_pol's target reads live pairs only), and print
   at horizon regardless.

## NOT_RUN / not implemented in this slice

- Emergent polities and POLITY_FOUNDED (§7) — slice 3; SECEDE
  remains an R25 concept, and the §3.4 secession membership
  transfer is therefore also NOT_RUN.
- Economic postures (§5) and their §2.5/§3.2 parameter reads.
- REFUSE case 4 (authorization, reason `political`): no
  central/branching topology knob in this engine, as in slice 1.
- Reverse export control on home-flow (unchanged from slice 1).
- Belief / establishment parameters (§8); normative packages
  (R26); the §7 between-memberships schism reading (a query, not
  a mechanism — no state added for it).
- Arm B on the R18 interstellar fixture; Arms C (embargo,
  interstellar), D (emergent polity), E (economic traits) —
  designed, not run.
- Polities on the interstellar (R23) engine; warfare (§14 seam
  only); viewer / chronicle integration.

---

# R27 slice 1 — results: founding polities + per-polity tech (Sol engine)

Status: **R27_SLICE1_DOE_PASS** — the §11 reduction gates pass as cells
and Arm A (asymmetric starts) runs 6 cells / 12 parity executions (Go
engine `r24/cmd/sol` + independent Python oracle `r24/oracle.py`),
every cell Go == Python on the full parsed ledger.
`results-polities.json` is byte-reproducible (regenerated and compared
twice locally; CI replays and compares against the committed file).
Harness: `doe_polities.py` in this directory. Owner-authorized
2026-12-19 ("Implement R27's first slice: founding polities +
per-polity tech in the Sol engine"). Authority: mods-private #39.

## What was implemented (design §§2, 3.2, 6, 9 — founding-polity scope)

In the R24 Sol engine, additive behind `polity_mode` (default `off`):

- **Polity entities** loaded from a scenario polity set — a fixture
  reference (`"earth-start"`, resolved against this directory's
  `polities.json`) or an inline list of the same shape. Per polity:
  asymmetric `unlocked[]` tech set, `accrual_rate_multiplier`,
  `tier_access[]`, `research_priority[]`, seat launch interval from
  `launch_policy`, `diffusion_policy`. Validation fails closed
  (unknown node/tier, duplicate id, non-origin seat, non-positive
  multiplier or interval, bad relation pair).
- **Seats.** One seat per founding polity on the Earth body: an
  origin record that launches and researches with the polity's own
  tech state, accrual rate (homeworld factor × polity multiplier),
  tier access and research priority. Colonies carry their founding
  polity; their accrual multiplier, tier access and research priority
  are the founding polity's (§3.2/§6 single-membership read).
- **Carriage inheritance** unchanged in form: a ship carries the
  launching record's tech at departure, so a polity's colonies are
  founded holding their seat's current set (§3.2 union-by-carriage,
  degenerate at one member).
- **Diffusion.** Route-graph transmission as R24, plus seat-to-seat
  transmission on the shared Earth body (lag 0 — same step, per §6),
  and home-flow: a colony's gain reaches its own polity's seat over
  the route graph. The sender polity's `diffusion_policy` gates
  inter-polity transmission: `closed` suppresses the send entirely;
  `guarded` refuses at receipt when R_pol(sender, receiver) ≤ −0.25,
  emitting REFUSE case 5 (reason `export-control`, node dropped) with
  R25's exact REFUSE field shape. `tier_access` adds the §6 tier
  latent cause: an out-of-access transferred node is received and
  held latent, never activating while the access stands.
- **Attribution output** (multi-polity runs only): `polity` on
  colonies, SETTLE and TECH_UNLOCK records; `from_polity` /
  `to_polity` on TECH_SEND / TECH_RECEIVE / REFUSE; a `polities[]`
  seat summary. Single-polity runs keep the legacy schema exactly —
  see interpretation 2.

## Hard gate: the §11 reduction — PASS

Two committed R24 DOE cells re-run with the neutral single-polity
template (unlocked = `reusable-heavy-lift`, multiplier 1.0, full tier
access, no priority, no launch-policy override, diffusion open):

- `main-t123-best-2200` and `main-t1-chem-2200`: polity output ==
  plain output in both engines, and the ledger digest equals the
  committed `r24/results.json` row digest (recorded per cell in
  `results-polities.json` under `gate`).
- The full R24 DOE (36 cells, `polity_mode` omitted throughout)
  regenerates `r24/results.json` **byte-for-byte** with the slice's
  engine changes present (also enforced by the r24 workflow).

## Arm A findings (asymmetric starts, horizon 2200)

1. **The headline question answers yes.** All three polities settle
   the same 9 bodies by 2200; maturation and timing diverge
   materially: matured counts meridian 9, helios 9, saffron 7, and
   the shared-node divergence readout (the year the polity's seat
   holds the node; founding = 2025) is: `closed-loop-eclss` —
   meridian 2025, saffron 2025, helios **2045**; `isru-propellant` —
   meridian 2025, saffron **2050**, helios **2061**. Same star, same
   century, three different technological histories.
2. **Helios's trap is visible in the ledger, as designed.** It
   settles Mars first of the three (2029.18 — the propulsion line)
   but the expedition cannot mature until **2045.000024**, the exact
   step its seat's emergent `closed-loop-eclss` unlock diffuses out:
   it flew somewhere it could not yet live, and waited nearly 16
   years for life support. Titan repeats the shape (settled
   2046.51, matured 2061.51 on the same gate).
3. **Meridian is slow and ready.** Its Mars settles last of the
   three (2047.06 — the 5-year seat cadence and greedy
   earliest-arrival launch order spend its early slots elsewhere)
   but arrives settlement-complete; its Titan matures at 2185.0,
   bound by `fission-power-scale`, the late node in its line.
4. **Saffron's mirror trap is at Titan.** Settled 2075.55 — only
   after researching `orbital-refuelling` for the delta-v — and
   **never matured by 2200**: `fission-power-scale` is unreached at
   the 0.8 accrual multiplier, so Titan and Triton (the two
   fission-gated bodies) end the horizon as expeditions. Matured 7
   of 9.
5. **Carriage vs research.** Meridian's line never researches either
   tracked node (line research years null/null): both rode every
   founding by carriage from the seat's founding set. Helios
   researches both; saffron researches only the one it lacked.
6. **Measured zero (not a DOE cell; the four-archetype fixture run
   used during development):** all four polities together settle and
   mature 9/9 by 2200 with **zero REFUSE events** — at the fixture's
   static initial R_pol matrix (minimum pair −0.1) the guarded
   threshold (−0.25) never binds, and kestrel-autarky's `closed`
   policy shows as absence (its seat still reaches 10 nodes via
   carriage, home-flow and open senders; closed gates sends, not
   receipts). The guarded path itself is exercised by constructed
   unit tests in both engines (closed contrast, guarded refusal,
   tier-latent hold, reduction identity, fail-closed validation).

## Integration finding: a float-resolution Zeno, fixed in both engines

The first multi-polity run hit the iteration cap at a frozen clock:
with a 0.7 accrual multiplier, a seat's emergent candidate time
`base + need/rate` can collapse onto the current time at float
resolution (need ≈ 1e-13 at year ≈ 2000, below the ULP of the time
value), so time never advances and accrued never crosses the cost.
Pin, applied identically in both engines and recorded here: **an
emergent unlock fires when accrued is within 1e-9 points of the
cost** (the R25 wake knife-edge precedent). The legacy R24 DOE
regenerates byte-for-byte with the pin in place, so the pin is
observationally inert on every committed cell.

## Interpretations recorded (resolved against the design text)

1. **Arm A's destination axis is a metric focus**, not a scenario
   restriction: the Sol engine has no target-restriction input and
   slice 1 invents none. A polity's two cells share one ledger
   digest by construction; the row headlines the named destination.
2. **Attribution fields and the `polities[]` summary are emitted
   only when a run declares ≥ 2 founding polities.** §11 requires
   the reduction (polity_mode *on*, one neutral polity) to reproduce
   legacy output byte-for-byte; always-on attribution fields would
   make that impossible by construction. In a single-polity run,
   attribution is scenario context.
3. **R_pol is static at the fixture/scenario initials in this
   engine.** The §3.3 relaxation law reads colony-pair relations;
   the Sol engine carries no colony-relations state, so the law and
   its other consumer (the §3.3 affinity term) are NOT_RUN here.
   The export-control gate is R_pol's only consumer in this slice.
4. **Home-flow targets the founding polity's seat; reverse export
   control is NOT_RUN.** A colony whose polity differs from its
   seat's polity is a post-secession state, and emergent polities
   are out of slice scope.
5. **Scheduled unlocks:** scope `origin` in polity mode applies to
   every seat; scope `colony:<origin>` likewise. Scheduled unlocks
   ignore `tier_access`, as §6 states (they are scenario acts).
6. **Propulsion usability is unchanged** (scenario tier set +
   gating node held). §6's tier access bounds emergent unlocks and
   transfer activation only; a polity that *holds* a T3 node from
   founding (helios's `fusion-propulsion`) may fly its profile.
7. **Loaded but mechanically inert in this engine** (no referent
   laws exist here): `drift_offset`, `resources.initial_stocks`,
   `topology_preference`, `payload_preferences`, and the traits
   `launch_authority`, `secession_posture`, `establishment`,
   `membership_regime`, `economic_posture`. They parse as part of
   the fixture shape; their consumers are NOT_RUN (below).
8. **Seats follow the legacy Earth colony's lifetime rule** (a seat
   expires at start + Ts when a settlement lifetime is set). Ts is
   unset in both DOEs; the rule is stated for completeness.
9. **`founded_by` fails closed in this engine**: foundings here are
   emergent launches, not declarations, so the field has no surface;
   any scenario carrying it is rejected rather than silently
   misread. Multi-membership founding is NOT_RUN regardless.
10. **Launch tie-break**: two seats can tie on (depart, arrive,
    dest); the launching record's polity id is the final key. Empty
    outside polity mode, so legacy ordering is untouched.

## NOT_RUN / not implemented in this slice

- DOE Arms B (overlap), C (embargo, interstellar fixture), D
  (emergent polity), E (economic traits) — designed, not run.
- Overlapping/multiple memberships, membership weights and turnover,
  MEMBERSHIP_GAINED / MEMBERSHIP_LOST (§3.1, §3.4).
- Emergent polities and POLITY_FOUNDED (§7); SECEDE remains an R25
  concept — R24's capability breakaway (ORIGIN) is unchanged and
  polity-orthogonal, as §10 requires.
- REFUSE case 4 (authorization, reason `political`): this engine
  has no central/branching topology knob for `launch_authority` to
  compose with.
- Drift composition (§3.2), colony relations and R_pol relaxation,
  polity affinity (§3.3).
- Resource laws and economic postures (§5): the Sol engine carries
  no R25 §2 state.
- Belief / establishment parameters (§8); normative packages (R26).
- Polities on the interstellar (R23) engine, incl. `node_cognates`
  scenario authoring; warfare (§14 seam only).
- Viewer / chronicle integration.
