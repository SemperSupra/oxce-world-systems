# R27 — Multi-Polity World Systems: Founding Polities, Overlapping Memberships, Divergent Technology

Design workcell under World Systems #39 (authority: `SemperSupra/oxce-mods-private`
issue #39). It specifies a **polity layer** for the R23–R26 expansion lineage:
multiple founding polities on Earth with asymmetric technology (§2),
colonies that hold political memberships and cultural packages in
multiples (§3), political and economic systems as traits parameterizing
the existing R25 laws (§§4–5), per-polity technological divergence
including the flow of frontier discoveries home (§6), polities born
mid-run by secession (§7), and belief read through polity establishment
and tolerance (§8). Commissioned by Mark 2026-12-18: *"model this with
multiple political, economic, and belief systems starting from earth
where there's different progress on the techies in each one too —
cultures and nations can overlap."*

> **Implementation status: SLICES 1–4 LANDED (2026-12-19).**
> Founding polities + per-polity tech (slice 1), overlapping
> memberships with the §3.4 turnover law (slice 2), emergent
> polities (slice 3: SCHISM / SECEDE threshold evaluation and
> POLITY_FOUNDED with the §7 trait derivation, initial R_pol, and
> the secession membership transfer), and economic postures
> (slice 4: `economic_posture` validated, and the §5 commons
> exception to the §3.2 competition driver live — the §2-law
> parameters remain NOT_RUN in this engine, which carries no
> resource laws) are implemented in the R24
> Sol engine (`../r24/`, Go + Python oracle) behind `polity_mode`:
> polity seats on Earth with asymmetric tech states, carriage
> inheritance, the inter-polity diffusion gate (REFUSE case 5
> included, now reading live R_pol), `foundings[]` declarations
> with membership-weighted accrual/drift, the §3.3 relations
> composition, and the §11 single-polity reduction verified
> byte-for-byte as a gate. The §12 DOE's Arms A, B and D
> (in-system realisation; D's belief axis NOT_RUN) have run
> (6 + 7 + 2 cells plus a quiet control), and Arm E has run in
> the in-system realisation slice 4 defines (8 cells; the
> cascade form on the R25 engine remains NOT_RUN). Arm C and
> belief parameters (§8) remain designed, not implemented.
> See `RESULTS.md` in
> this directory for findings, interpretations, and the full
> NOT_RUN list. R26's implementation is a separate lane and is not
> disturbed by this design. Where this design extends an enum or
> a law of a landed layer (the REFUSE extensions of §9 are the
> main case), the extension is by design here and by edit only in
> an implementation slice — `civ.json` and `carriers.json` are not
> edited by this workcell.

## 0. Why this exists, and the test every system here had to pass

Every layer so far starts from a single Earth with a single technology
state. R23's tech tree is per-colony, but every colony descends from one
origin's set; R24's breakaway origins and R25's secessions create
difference only *after* maturation, drift, or estrangement have had
time to work. The founding condition of the actual space age is the
opposite: difference from day one. Several launch-capable polities sit
on one planet, holding different subsets of the technology, researching
at different rates under different rules, founding colonies that answer
to more than one of them — and the frontier's shape is downstream of
all of that.

The admission test is R25 §0's, inherited unchanged: **what new event
types and siftable patterns does it unlock?** A trait that changes no
event and no law is simulation weight and was cut. What survived:

- **Founding polities** (§2) — asymmetric starts make the *same star*
  a different scenario depending on who founded there. New state, no
  new events: the asymmetry is read off existing SETTLE / TECH_UNLOCK
  ledgers, now attributable to a polity line.
- **Overlapping memberships** (§3) — colonies hold polities the way
  R25 §4 colonies hold belief packages: in multiples, with weights.
  New events: `MEMBERSHIP_GAINED`, `MEMBERSHIP_LOST`.
- **Political traits** (§4) — parameters on existing laws, each naming
  the event or law it moves. New REFUSE cases (§9): authorization
  (reason `political`) and export control (reason `export-control`).
- **Economic traits** (§5) — parameter sets on R25 §2, with one
  disclosed §3.2 exception (§5). No new events; the dependency
  graph's *shape* changes, and DEPEND edges become
  polity-attributable.
- **Emergent polities** (§7) — secession founds a polity, not just an
  origin. New event: `POLITY_FOUNDED`.

Grounding rule, as in R23/R25: every mechanism carries a published or
institutional anchor or an explicit NOVEL / ASSUMED label (§13). The
survey behind §13 is proportionate — one section, not a report.

## 1. Vocabulary and global rules

- **Polity mode.** Input schema gains `polity_mode` (`off | on`;
  default `off` when omitted), layered on `civ_mode = full` (R25 §1).
  A scenario names its founding polity set in `polities` (a fixture
  reference or an inline list), and a founding declaration may carry
  `founded_by[]`: `{polity, weight}` shares, normalised to sum 1.
- **Polity.** A durable political-cultural identity that can found
  colonies, hold a technology state, and be held as a membership. A
  polity is **not a colony and not an origin**: it has a *seat*, which
  is a colony record — for a founding polity, an Earth origin node of
  the R24 fixture; for an emergent polity, the seceding colony (§7).
  R24 §4 / R25 §3.3 origin status (capability path, allegiance path)
  is unchanged and orthogonal: origins are where launches come from,
  polities are whose they are.
- **Membership.** A colony record gains `memberships[]`: `{polity,
  weight}` entries, weights in (0, 1] summing to 1 (6dp rounding per
  R25 §1). The **primary membership** is the maximum-weight entry,
  ties by polity id. Laws that need a single polity (trait lookup,
  posture parameters) read the primary; laws that are about overlap
  (relations, drift composition) read the whole vector.
- **Holdings are not memberships.** Belief packages (R25 §4) and
  normative packages (R26 §6) are *held*; polities are *joined*. The
  two overlap axes are independent by construction: a colony can hold
  three belief variants and one membership, or three memberships and
  no belief package. Membership regimes (§4) cap memberships only.
- **Determinism.** R27 adds **no random draws**: membership dynamics,
  polity relations, and trait effects are deterministic functions of
  scenario inputs and prior state. R23 §6.3's integer draw
  specification remains the only stochastic machinery in the engine,
  and the dual-implementation byte-parity requirement of R23 §6.6 /
  R25 §6 applies to every polity field and event unchanged.
- **ASSUMED** keeps its R23 §1 meaning. Every constant this design
  introduces is ASSUMED and is collected in `polities.json`
  (`constants`, the trait tables, the overlap model).

## 2. Founding polities

A founding polity is declared with (full schema in `polities.json`):

- **Tech state** — `unlocked[]` (node ids of the fixture's tree),
  `tier_access[]`, `accrual_rate_multiplier`, `research_priority[]`.
  Polities start at **different progress by construction**: the worked
  fixture (§2.1) gives one polity the settlement nodes and no
  propulsion lead, another the propulsion lead and no settlement
  nodes. A polity's tech state lives at its seat; what its colonies
  carry is decided at their founding (§3.2), and what reaches them
  afterwards is diffusion (§6) — there is no shared pool and no live
  synchronisation, exactly the R24 §4 "multiple civilizations"
  definition with the origins replaced by polities.
- **Resources** — `initial_stocks` over the R25 §2 resource set
  (`life-support`, `propellant`, `industry`), held at the seat and
  spent under R25 §2.4's gates by the seat's launches. Production at
  the seat follows R25 §2.5 with the polity's economic posture (§5).
  Per-polity stocks are the whole extension: R25's resource *laws*
  are not re-parameterized per polity beyond the posture parameters
  of §5.
- **Launch policy** — `topology_preference` (central | branching),
  `launch_interval_years`, `payload_preferences[]`. These are the
  polity's defaults for its seat's launches; a member colony's own
  launches follow its founding declaration and R25 §2.4, gated by the
  political traits of §4 where those apply.
- **Traits** — one value each of the five political traits (§4) and
  the economic posture (§5).
- **Belief** — `official_package`: a belief package id or null,
  consumed by the establishment trait (§8).
- **Drift offset** — `drift_offset`: the polity's distance from the
  reference polity (polity 0, offset 0) on R25 §3.1's root scale, at
  t=0. Founding polities are born already not-identical; §3.2's
  composition rule blends from these values.

### 2.1 The worked fixture: `earth-start`

`polities.json` carries a worked Earth-start fixture of **four
archetype polities**, all seated on Earth in the R24 Sol fixture
(tech states name R24 node ids; interstellar scenarios translate via
the fixture's `node_cognates` table). **Archetypes, stated plainly:
each polity is defined by its traits and tech state and is not a real
nation; no property in the fixture is a claim about any real nation,
bloc, or agency.**

| polity | shape (one line) | holds | lacks (the designed gap) |
|---|---|---|---|
| `meridian-compact` | federal, market, open, plural | `closed-loop-eclss`, `isru-propellant`, `orbital-refuelling`, `in-space-construction` | the propulsion line (`fusion-propulsion`, `nuclear-thermal-flight`, `fission-power-scale`) |
| `helios-directorate` | centralized, planned, guarded, established | `fusion-propulsion`, `nuclear-thermal-flight`, `fission-power-scale`, `radiation-shielding-scale` | `closed-loop-eclss`, `isru-propellant` — can fly anywhere, can live almost nowhere |
| `saffron-concord` | distributed, commons, open, secular | `spin-gravity`, `aerocapture-routine`, `in-space-construction`, `closed-loop-eclss` | `isru-propellant`, `orbital-refuelling`, the propulsion line |
| `kestrel-autarky` | distributed, autarkic, closed, established, exclusive | `radiation-shielding-scale` (beyond baseline lift) | nearly everything — the control case |

All four hold `reusable-heavy-lift` (the T1 baseline). Accrual
multipliers run 1.25 / 1.0 / 0.8 / 0.7 across the fixture; tier access
differs (helios and kestrel are T3-locked); initial polity relations
are fixture inputs (ASSUMED), listed in `polities.json`. The designed
tensions are recorded in the fixture itself: helios must research,
receive, or be refused the settlement nodes; meridian and saffron
hold `closed-loop-eclss` by different lines, so per-polity divergence
is measurable on a *shared* node; kestrel's closed policy makes its
line the experiment's control.

## 3. Overlap: holdings, not assignment

### 3.1 Memberships generalize the §4 holdings model

R25 §4 established the pattern this section generalizes: a colony
*holds* belief packages in multiples, each with an issuer stamp, and
the interesting behaviour lives in the set, not in a label. Political
membership in R27 works the same way. A colony founded by one polity
holds that polity at weight 1.0 — **the single-membership case is the
degenerate case of the general rule, not a separate mode** — and a
colony founded jointly, or settled by a mixed crew, holds several.

Joint founding and mixed-crew settlement are the same declaration at
this abstraction tier: `founded_by[]` shares, not rosters. (Who was
aboard is demographic microstructure; the shares are the aggregate
fact, at R25 §2.3's tier.) The binding cap on a joint founding is the
minimum of the founders' `membership_regime` caps (§4); a declaration
exceeding it fails validation, closed.

### 3.2 Composition rules

Three composition questions have exactly one answer each:

- **Technology: per-node union, by carriage.** A node is in a
  founding's carried set iff **at least one** founding contributor
  polity held it at departure — stamped at departure, fixed at
  arrival, prerequisite closure per R26 §2.2. The union is over
  *carried* sets (R26 carriage), never over the polities' live
  states: membership is not a subscription. After founding, the
  colony's tech state is its own (R23 §10.3). The rejected
  alternative, primary-only composition, is recorded because it was
  tempting: it would make joint founding strictly dominated (the
  joint colony would know less than its senior partner's solo
  colony), and it would erase precisely the overlap this layer
  exists to model.
- **Accrual: membership-weighted.** A colony's research accrual
  multiplier is `Σ_p w_p × accrual_rate_multiplier_p`, composed with
  R25 §6's civ multiplier. A half-meridian, half-saffron colony
  researches at the blend of its parents' rates — uneven development
  now has a *compositional* source as well as a temporal one.
- **Drift: membership-weighted blend.** A founding's initial drift is
  `D0 = Σ_p w_p × D_p(departure) + drift_rate × I_route ×
  travel_time_years` — R25 §3.1's transit increment with the parent
  value replaced by the blend of founders' values. The read rule for
  `D_p(departure)` is fixed, because two reads were possible: the
  blend is over **founding entities**. When a polity seat founds,
  each share reads that seat's D — for a founding polity, its
  `drift_offset`, since the seat is that polity's root-scale node.
  When a *colony* founds, there is one founding entity: every share
  reads the launching colony's D at departure, the blend collapses
  to the launcher's D, and the formula is R25's parent read exactly
  (the daughter's membership composition is a separate fact, §3.1 —
  it does not manufacture drift sources). At w = 1 from a seat this
  is likewise R25's formula character-for-character. After founding,
  drift accrues per R25 §3.1 unchanged, against the colony's drift
  reference.

### 3.3 Relations between multi-member colonies

Colony-pair relations keep R25 §3.2's scalar, initialisation, and
relaxation law, with two stated changes to the target `R*`:

- **Shared-membership kinship.** The kinship term becomes
  `max(shared-parentage value, shared-membership value)`, where the
  shared-membership value is +0.2 when **all** of: the overlap
  coefficient `Ω(a,b) = Σ_p min(w_ap, w_bp) ≥
  shared_membership_kinship_overlap` (0.5, ASSUMED); **at least one
  of the pair holds two or more memberships**; and the pair's drift
  difference does not exceed 0.5 (R25's kinship decay, applied to
  this value exactly as to the parentage value). Otherwise it is 0.
  Max, not sum: shared blood and shared flag are the same term read
  two ways, and double-counting them would let a joint colony's
  siblings start above the +0.8 initialisation ceiling's intent.
  The multi-membership condition is load-bearing, not decorative:
  without it, two single-membership colonies of one polity with no
  shared parentage would draw kinship R25 never gave them, and the
  §11 reduction would leak. With it, the shared-membership value
  can fire only where overlap actually exists.
- **Polity affinity.** The target gains
  `+ polity_affinity_coefficient × R̄_pol(a,b)` (coefficient 0.3,
  ASSUMED), where `R̄_pol(a,b) = Σ_{p,q} w_ap × w_bq ×
  R_pol(p,q)` is the membership-weighted polity-relations mean for
  the pair, with `R_pol` defined **only for distinct polity pairs**:
  terms with p = q contribute 0 (a polity has no relations with
  itself in this model, and the relaxation law of §3.3 never
  evaluates a self-pair). Two colonies whose polities are at odds
  start their relations under a headwind neither of them chose;
  two colonies of allied polities get the reverse. This is the
  channel by which Earth politics reaches a frontier neither
  capital has visited.

**Polity relations** `R_pol(p,q) ∈ [−1, +1]` are state of their own:
initialised from the fixture matrix (unlisted pairs 0.0), relaxed at
each civ step toward the membership-weighted mean of the colony-pair
relations of colonies holding p and q (weights `w_ap × w_bq`), under
R25 §3.2's linear-approach law at `relations_rate`. Evaluation order
is fixed to keep the loop honest: colony relations relax first,
reading `R_pol` from the previous step; `R_pol` then relaxes toward
its freshly computed target. A polity pair with no member colonies
in contact does not move. `R_pol` is consumed by exactly two things:
the affinity term above, and the export-control test of §6. It is
printed at horizon in a `polity_relations[]` summary beside R25's
`relations[]`.

### 3.4 Membership dynamics: turnover, not demography

Weights move by one continuous law and three event paths:

- **Turnover (continuous).** At each civ step, a colony's weight
  vector relaxes toward its **contact-neighbourhood mix**: the
  membership-weighted average over its route-graph neighbours, its
  dependency partners (§2.5 of R25), and itself (self and each
  contact weighted 1, ASSUMED), approached at `turnover_rate`
  (0.01/yr, ASSUMED) in R25 §3.2's linear-approach form and
  renormalised. Culture flows along contact, like everything else in
  this portfolio. The isolated colony's neighbourhood is itself, so
  **isolation preserves the founding mix exactly** — the membership
  analogue of R25 §3.1's isolation-driven drift, and the reason a
  cut-off joint colony stays joint while its connected sibling
  assimilates.
- **Floor.** A membership below `membership_floor` (0.05, ASSUMED)
  is dropped (`MEMBERSHIP_LOST`, cause `turnover`); a polity entering
  the neighbourhood mix at or above the floor is gained
  (`MEMBERSHIP_GAINED`, cause `turnover`).
- **Founding.** A joint founding emits `MEMBERSHIP_GAINED` (cause
  `founding`) for each member beyond the first-listed.
- **Secession transfer.** On a polity-founding secession (§7), the
  colony's weight in the parent polity transfers in full to the new
  polity (cause `secession` on both records); other memberships are
  retained. Overlap survives secession — a colony can leave a polity
  it partly remains.

A primary-membership change is not an event; it is read off the
weights, and it matters because trait and posture lookups (§§4–5)
follow the primary. A colony that assimilates across a primary
boundary changes its effective thresholds and production parameters
at the next civ step. That is a designed, siftable consequence, and
§12's Arm B exists to look for it.

## 4. Political systems as traits

Five traits, each an enumerated parameter set on an existing law.
There is no governance simulator (elections, parties, and policy
processes are §14 items): a trait earns its place by naming the
event or law it changes.

| trait | values | law / event it moves |
|---|---|---|
| `launch_authority` | centralized, federal, distributed | R25 §3.4 case 1 directives; R27 REFUSE case 4 (§9). Composition with the scenario topology knob is fixed: directives exist iff topology is central **and** authority is centralized or federal (refusable, reason `relations`); seat authorization exists iff topology is central **and** authority is centralized (refusal reason `political`). Under branching topology the trait's launch effects are inert under every value — there are no directives to refuse and no centre to authorize, exactly as R25's branching already behaved. Distributed under central topology: no directives, no authorization — member colonies launch on R25 §2.4's gates alone. |
| `secession_posture` | suppressive, neutral, tolerant, confederal | R25 §3.3 thresholds for colonies of this primary polity: modifiers on schism (0.6) and secede (0.75) thresholds, clamped to (0, 1]; confederal also floors post-secession `R_pol` at 0.0 instead of −0.25. Causes unchanged. |
| `diffusion_policy` | open, guarded, closed | R23 §10.3 / R26 transmission between polities: guarded refuses inter-polity transfers at `R_pol ≤ −0.25` (REFUSE case 5, reason `export-control`, node dropped); closed emits no inter-polity transmission at all. Carriage is never gated (§6). |
| `establishment` | established, plural, secular, none | R25 §3.4 case 3 / §4 belief gates via per-polity parameters (§8): `belief_tolerance_multiplier` (0.75 / 1.5 / 1.25 / 1.0) and, for established, doubled contact pull on the official package from same-polity issuers. |
| `membership_regime` | exclusive (cap 1), dual (cap 2), open (uncapped) | §3.1 founding composition: the binding cap on a joint founding is the founders' minimum. Caps memberships only, never package holdings. |

## 5. Economic systems as traits

One trait, `economic_posture`, with values **market, planned,
autarkic, commons, neutral** — each a parameter set on R25 §2's
existing laws (full values in `polities.json`): production-rate
multipliers per resource, the stock-cap multiplier, the life-support
export margin, a local-fraction bonus, and the dependency supplier-
selection rule. One disclosed exception to the §2-only rule, stated
here rather than discovered in review: the commons posture also
zeroes the R25 **§3.2** competition driver for commons–commons
pairs. It is the single cross-section parameter in the trait, it is
named in `polities.json`'s `target_law`, and it is inert under the
§11 reduction (the neutral posture does not touch §3.2). The
postures' distinguishing moves, stated against the laws they touch:

- **market** — industry ×1.25, lean stocks (cap ×0.6), R25 §2.5
  selection unchanged: surplus finds the nearest deficit, whatever
  flag either flies.
- **planned** — life-support favoured (×1.15 production, +0.05
  local fraction), deep stocks (cap ×1.5), and supplier selection
  re-ordered: **same-primary-polity suppliers first**, then nearest.
  The one posture that changes §2.5's selection *order*, recorded as
  such.
- **autarkic** — production ×0.9 on propellant/industry, and
  **cross-polity dependency is forbidden**: a deficit with no
  same-polity source stays local. In a cascade (§2.6 of R25), an
  autarkic colony cannot be saved by a foreign hub — and cannot be
  killed by one's death either.
- **commons** — life-support export margin 0.3 (vs 0.2), industry
  ×0.9, and the §3.2 competition driver is 0 for pairs whose
  primaries both hold the commons posture.
- **neutral** — every parameter at its R25 value; the identity
  element the reduction of §11 is built from.

Parameters are read from the colony's **primary** membership polity
(§3.4: a primary flip is a posture flip). **Not designed, with
reasons** (in `polities.json` as `not_designed_economics`):
price-mediated allocation (needs prices — excluded by R25 §2.1's
construction), credit and debt (needs currency and balance sheets),
labour mobility (demographic microstructure; §3.4's turnover is the
designed aggregate substitute), and corporate actors (joint founding
is a composition rule, not a chartered entity). If a future trait
cannot be expressed as parameters of R25 §2's laws, it belongs on
that list, not in the model.

## 6. Per-polity tech divergence

Divergence in R23 was temporal (colonies unlock at different times).
R27 adds the structural sources, all through machinery that exists:

- **Asymmetric starts** (§2): the founding sets differ, so two
  colonies at the same star, founded the same year by different
  polities, hold different technology from their first step. The
  sibling comparison the R23 paired-run protocol (§10.6 of R23)
  could not express — same everything, different *who* — is Arm A
  of §12.
- **Per-polity accrual and tier access.** Colony accrual carries the
  membership-weighted multiplier of §3.2. A polity's `tier_access`
  bounds what its seat and its member colonies may unlock emergently
  or receive by transfer *while the membership holds*: an
  out-of-access node is held **latent with cause `tier`** — a fourth
  latent cause beside R23 §10.3's immaturity/prerequisite and
  R25 §6's drift — re-checked as memberships move. Scheduled unlocks
  (R23 §10.4) ignore tier access, as they ignore cost: they are the
  scenario author's acts, not the polity's research.
- **Diffusion between polities.** The founding seats share one body,
  so Earth-internal light-lag is minutes — effectively the same
  scheduler step. **Distance is not the friction between founding
  polities; policy is.** Seat-to-seat transfer follows R26
  transmission rules plus the sender polity's `diffusion_policy`
  gate (§4): guarded refuses at `R_pol ≤ −0.25` (REFUSE case 5,
  reason `export-control`); closed sends nothing. This is the
  ITAR/Wassenaar mechanism at model scale (§13): transfer gated by
  regime relations, not by kilometres.
- **Polity → colony.** A polity's later unlocks reach member
  colonies only by diffusion — transmission at c over the
  settled-route graph, or carriage on a later founding from the
  seat. Membership confers the founding inheritance and nothing
  live; a colony does not silently share its polity's present.
- **Colony → polity: home-flow exists.** By **transmission,
  always**: a colony's gain emits `TECH_SEND` under R23 §10.3, its
  polity's seat is a route-graph node like any other, and frontier
  unlocks therefore arrive home at c — subject to the same latent
  holding and gates (R26 §2), and to export control *in reverse*: a
  frontier line with guarded or closed policy can refuse its own
  home. By **carriage, conditionally**: only along a DEPEND edge
  between colony and seat, the established-colony carriage channel
  of R26 §2.3. There are no return ships in the model, so no other
  carriage home-flow exists — stated, not omitted by accident.
  Home-flow is what makes a polity's tech state a *frontier-fed*
  quantity rather than a founding endowment, and it is the
  mechanism by which a seceded polity (§7) can out-research the
  parent that kept the universities.

## 7. Emergent polities: the founding set is not closed

R25 §3.3's SECEDE made a colony a breakaway origin. In R27 the same
event **founds a polity**, in the same civ step, immediately after
the SECEDE evaluation: `POLITY_FOUNDED{polity, parent_polity,
colony, at, cause: secession}` is emitted alongside it. (Founding
polities at t=0 are scenario inputs and emit no event.)

- **Identity.** `pol:<colony-id>`, deterministic; a re-settled
  generation seceding again appends its generation, as R25 §4's fork
  naming does.
- **Tech state.** The seceding colony's unlocked set at the
  secession step. Inheritance by carriage in R26's exact sense: the
  colony *is* the carrier of its new polity's founding technology.
- **Drift offset.** The colony's D at secession; its future colonies
  blend from it under §3.2.
- **Traits, derived by rule** (the table is in `polities.json`;
  the reasoning is the design): `launch_authority` becomes
  **distributed** — a seceded colony answers to no centre, by
  definition, not by preference. `secession_posture` becomes
  **tolerant**. `diffusion_policy` copies the parent's, except
  closed degrades to guarded — a polity born of departure does not
  start by forbidding signals. `establishment` becomes
  **established** on the package of the colony's dominant held
  belief variant if it holds one — a secession with a doctrine
  establishes the doctrine — else **plural**. `membership_regime`
  becomes **dual**. `economic_posture` **copies the parent's**:
  material conditions do not change at a flag-raising.
  `accrual_rate_multiplier` and `tier_access` likewise **copy the
  parent polity's values** — the new polity's research establishment
  is the seceding colony's, working at the parent's rates and
  access until its own history says otherwise; a derivation table
  that left these two unstated would leave the new polity's tech
  divergence (§6) undefined, so they are stated here and in
  `polities.json`.
- **Memberships.** The secession transfer of §3.4 applies: parent
  weight moves to the new polity; other memberships are retained.
- **Polity relations.** `R_pol(new, parent)` initialises at the
  colony's relations to its origin at secession, floored by the
  parent posture's post-secession floor (§4); `R_pol(new, q)`
  initialises at the membership-weighted mean of the colony's
  relations to q's member colonies, or 0.0 (ASSUMED).

**The two schisms, defined.** R25's SCHISM is a colony event and
does not change. R27 names its two readings over membership state:
a schism is **within a polity** when the schismed colony retains
membership in its primary polity — the polity now contains a bloc
whose drift reference is itself. A schism is **between
memberships** when a BELIEF_FORK (§4 of R25) fires in a
multi-membership colony on a package that is one membership
polity's official package while another membership polity's
establishment holds the parent variant: the colony's memberships
now point at incompatible variants. No new event fires in either
reading; both are queries over `memberships[]`, `drift_reference`,
and held variants — recorded here so the chronicle layer can ask
the questions without this design inventing machinery to answer
them.

## 8. Belief: establishment and tolerance, no new machinery

Belief systems remain R23 §3.6 / R25 §4 meme packages, full stop.
R27 adds exactly two polity-level parameters, both consumed by
§4's existing gates:

- **`official_package`** (per polity, nullable): the belief package
  the polity establishes. Its mechanical content is exhausted by the
  establishment trait (§4): doubled contact pull (R25 §3.1) on
  RECEIVEs of the official package from a same-polity issuer —
  the establishment's signal is louder at home — and nothing else.
  A polity's official package does not auto-adopt anywhere; it
  still travels by transmission and carriage and still forks.
- **`belief_tolerance_multiplier`** (from the establishment
  trait): scales R25's `belief_tolerance` (0.5) in §3.4 case 3's
  adoption tests at colonies whose primary membership is this
  polity. Established polities are *less* tolerant of foreign
  variants (×0.75); plural ones more (×1.5). The transplant ceiling
  (`retention_drift_limit`, 0.8) is **not** scaled: some gaps no
  tolerance bridges, and the ceiling is where the design says so.

Normative packages (R26 §6) interact unchanged: a normative variant
is a belief variant for relations purposes, and an official package
may be normative — a polity whose established package is a legal
code is the fixture's way of saying its law travels with its flag.

## 9. Event vocabulary (complete polity additions)

All events are ledger records in the R23 style; times are ledger
years, rounded per R25 §1. R25 §5's vocabulary is unchanged except
for the REFUSE extension noted in its row.

| event | fields | emitted when |
|---|---|---|
| `POLITY_FOUNDED` | `polity, parent_polity, colony, at, cause ∈ {secession}` | §7 secession founds a polity |
| `MEMBERSHIP_GAINED` | `colony, polity, weight, at, cause ∈ {founding, turnover, secession}` | §3.4: joint founding, turnover crossing, secession transfer |
| `MEMBERSHIP_LOST` | `colony, polity, at, cause ∈ {turnover, secession}` | §3.4: weight falls below the floor, or transfers at secession |
| `REFUSE` (extended) | R25 fields; `reason` gains `export-control, political` | R25 §3.4 cases 1–3 unchanged; R27 case 4 (authorization: centralized seat refuses a member launch past the drift limit, reason `political`) and case 5 (export control: guarded inter-polity transfer refused, reason `export-control`) |

Two design notes on the REFUSE extension. First, R25 §10 deferred
"a fourth REFUSE case" to its own design; cases 4 and 5 are that
design, and R26 §6.4's `normative` reason is a sibling extension —
an implementation applies all three together and amends `civ.json`
once. Second, the two new reasons are the first REFUSE reasons that
are *institutional* rather than relational: case 4's refusal is a
seat declining to spend authority (`authorization_drift_limit`
0.5, ASSUMED, in `polities.json` `constants`), case 5's is a regime declining to
share — both are facts about polities, which is why they could not
exist before polities did.

**Patterns this vocabulary makes writable** (sifting-note style):
*the-embargoed-leap* (a colony's frontier stalls at a named node,
joined to REFUSE reason `export-control` records against its
supplier polity); *born-again-nation* (POLITY_FOUNDED joined back
through the colony's SCHISM and SECEDE causes); *the-quiet-
assimilation* (a joint colony's MEMBERSHIP_LOST cause `turnover`
with no schism anywhere in its ledger — it did not break away, it
blended); *two-flags-one-harbour* (ensemble: joint vs single
foundings at the same target, §12 Arm B); *the-frontier-teaches-
home* (TECH_UNLOCK at a seat with cause `transfer` whose sender is
its own frontier colony).

## 10. Interactions and processing order

- **Polities → research (R23 §10):** §3.2's weighted accrual
  multiplier composes multiplicatively with R25 §6's civ multiplier.
  Tier access adds the `tier` latent cause (§6).
- **Polities → launches:** R25 §2.4's gates are unchanged; §4's
  directives and authorization sit inside launch selection exactly
  where R25 §3.4 case 1 already sits.
- **Polities → resources:** §5's posture parameters are read at the
  civ step from the primary membership; dependency selection and
  the cascade are R25 §2.5/§2.6 with the selection-order and
  eligibility changes §5 states, and no others.
- **Polities → drift/relations:** §§3.2–3.3 as stated; dependency
  contact still halves isolation (R25 §3.1), and membership
  turnover (§3.4) reads the same contact graph.
- **R24:** the Sol fixture supplies bodies, windows, and the
  in-system tree; polity seats are Earth origin nodes, and R24 §4's
  capability breakaway is untouched — a colony can be a breakaway
  origin of one polity, a seceded polity's seat, both, or neither,
  and `via` fields keep the paths distinct as R25 §3.3 required.

**Processing order.** R25 §6's order is extended inside its existing
steps, relative order of all R25 steps preserved: within step 3 (civ
update), after relations relaxation — polity-relations relaxation
(§3.3), then membership turnover with its GAINED/LOST emissions;
within step 6 (launch selection), directive and authorization tests
(§4) at directive evaluation, where R25 §3.4 case 1 already sits.
POLITY_FOUNDED and the secession membership transfer are emitted in
step 3's threshold evaluation immediately after their SECEDE. No
step is added; no draw is added; colony-id order governs throughout,
as R25 §6 fixes.

## 11. Backward compatibility: the single-polity reduction

**Reduction configuration:** exactly one founding polity, every
founding single-membership (`founded_by` omitted), and that polity's
parameters equal to the neutral template of `polities.json`
(`drift_offset` 0.0, accrual multiplier 1.0, full tier access,
`secession_posture` neutral, `diffusion_policy` open,
`establishment` none, `economic_posture` neutral, membership regime
open). `launch_authority` is topology-relative, because R25's
directives are a topology fact before they are a polity fact:
for a **branching** scenario the template sets `distributed`
(§4: the trait's launch effects are inert under branching at every
value, as R25's branching already had no directives or refusals);
for a **central** scenario the template sets `federal` (directives
on, authorization off — R25 §3.4 case 1's exact behaviour, neither
added to nor subtracted from).

Under the reduction the layer is the identity, term by term:
`memberships[]` is a single weight-1.0 entry whose neighbourhood mix
is itself, so turnover cannot move it; `R_pol` has no distinct
pairs and self-pair terms contribute 0 (§3.3), so the affinity term
is identically 0; the shared-membership kinship value requires a
pair holding two or more memberships (§3.3), which the reduction
never contains, so the kinship term is R25's shared-parentage term
alone, decay included; the drift blend reads the single founding
entity's value (§3.2), which is R25's parent read; every trait
parameter is an identity value; and REFUSE cases 4–5 are
unreachable (case 4 needs centralized authority, which the template
never sets; case 5 needs two polities).

**The reduction's boundary, stated exactly:** the reduction is a
property of a run that *remains* single-polity. A secession (§7)
creates a second polity by definition, and from that step the run
has left the reduction regime — POLITY_FOUNDED and the membership
transfer fire, and the emergent polity's derived traits are §7's,
not the neutral template's. The byte-for-byte claim below therefore
covers the acceptance set, whose cells keep the run single-polity;
for a seceding run, an implementation must instead show that its
output differs from the R25 control *only* by the §7/§9 additions
up to the secession step, and that every post-secession difference
is attributable to the named §7 derivations — a field-level diff,
not a byte claim. Stated here so the acceptance test is honest
about its own edge, in the README and in `polities.json` alike.

**Acceptance statement (for any future implementation):** under the
reduction configuration, the implementation must reproduce
byte-for-byte the R23 §6.5 acceptance cell, R23 slice-2
`results-v2.json`, R25 `results.json` (18 cells), and R25
`results-belief.json` (4 cells); with `polity_mode` omitted or
`off`, it must additionally satisfy all of R25 §7's civ-off
guarantees. Any implementation whose reduction output differs by
one byte is not R27-conformant, whatever else it does.

## 12. First DOE sketch (sized; Arm A run in slice 1, the rest NOT run)

Fixture per arm as noted; every cell Go/Python paired (×2
executions), per the portfolio rule. **24 DOE cells + 2 controls =
26 cells, 52 executions** (arm counts below; the full sketch is in
`polities.json`). Slice 1 (2026-12-19) ran the 2 controls as its
reduction gates and Arm A's 6 cells — `RESULTS.md`,
`results-polities.json`, harness `doe_polities.py`. Arms B–E remain
designed, not run.

- **Arm A — asymmetric starts (6 cells):** the earth-start fixture
  in-system (R24 Sol): polities {meridian-compact,
  helios-directorate, saffron-concord} × destinations {mars, titan},
  solo foundings, horizon 2200. Metrics: first settlement /
  maturation year per body per polity; unlock years for
  `closed-loop-eclss` and `isru-propellant` per polity (divergence
  on shared nodes).
- **Arm B — overlap composition (6 cells):** R18 interstellar
  fixture; one target founded by {meridian only, saffron only,
  joint 0.5/0.5} × horizons {500, 1000 yr}. Metrics: settled /
  matured counts, the joint colony's carried-set advantage (nodes
  it holds that each single founding lacks), membership weights at
  horizon, MEMBERSHIP_GAINED/LOST counts, primary-flip occurrences.
- **Arm C — embargo (4 cells):** interstellar fixture via
  `node_cognates`; a meridian-line colony needs a node only the
  helios line holds; helios `diffusion_policy` {open, closed} ×
  horizons {500, 1000 yr}. Metrics: REFUSE `export-control` counts
  (zero under closed, by construction — the sends never occur; the
  finding is the frontier delta, not the count), settled counts by
  polity line, first activation year of the needed node at the
  meridian colony (or never).
- **Arm D — emergent polity (4 cells):** drift_rate {1×, 2×} ×
  belief {off, on} at 1000 yr, meridian founding. Metrics:
  SECEDE / POLITY_FOUNDED counts, post-secession unlock divergence
  (per-polity unlock-year spread on shared nodes), the derived
  trait readout of §7 against the parent's.
- **Arm E — economic traits (4 cells):** R25 Arm C's constructed
  hub-and-spoke cascade (hub Ts 300) with the hub's primary polity
  posture set to {market, planned, autarkic, commons} in turn.
  Metrics: cascade size, RECOVER counts, DEPEND polity composition
  at horizon — autarkic must show zero cross-polity edges, and a
  nonzero count there is a design bug by definition.
- **Controls (2):** the §11 reduction checks run as cells (one R25
  Arm A reference cell, one belief-arm cell) — gates in an
  implementation, counted here so the total is inherited whole.

Expected qualitative results, to be tested not assumed: helios
settles late or never in Arm A without receiving the settlement
nodes; the joint colony of Arm B out-knows both single foundings
early and converges toward one parent late (turnover); Arm C's
closed cells show a measurably different frontier *shape* by polity
line, not merely a slower one; Arm D's belief-on cells found
polities whose establishment is the seceding colony's doctrine.

## 13. Grounding (survey, proportionate)

The 2026-12-18 survey's finding stands and strengthens: no published
settlement model carries culture as state (R25 §9); **none carries
polities at all**. The anchors below are therefore structural and
institutional, not calibrations — the same honesty tier as R25's
drift layer, one step further out.

| mechanism | anchor / status |
|---|---|
| Overlapping centres of authority as the default, not the defect | **Published (institutional science):** Ostrom, *Governing the Commons* (1990) and the polycentricity programme (Nobel lecture 2009) — nested, overlapping jurisdictions as a working form for governing commons; the polity layer's shape is polycentricity with light-lag |
| Cultures held in multiples, transmitted along two inheritance lines | **Published (theory):** Boyd & Richerson (1985; 2005), dual-inheritance theory; Henrich (2016) on cultural transmission and group-level variation. The weight arithmetic and turnover law built on them are **NOVEL** |
| One planet, several spacefaring authorities, overlapping programmes | **Historical precedent (methodology):** ESA's intergovernmental model with optional à-la-carte programmes (members hold overlapping subsets of one agency); the ISS Intergovernmental Agreement (1998) — one station, jurisdiction segmented by module; Artemis Accords (2020) layered bilaterally on the Outer Space Treaty, against the ILRS partnership — a two-bloc structure whose partners overlap. Cited as structure, never as archetype mappings |
| Diffusion friction by regime, not distance | **Institutional anchor:** ITAR / US Munitions List export controls; the Wassenaar Arrangement (1996) — transfer gated by membership and end-use. REFUSE case 5 is this mechanism at model scale |
| Core / periphery readouts of one expansion system | **Named lens only:** Wallerstein (1974) — cited because the workcell is called world-systems and because per-polity divergence will produce core/periphery patterns worth naming; it calibrates nothing |
| Membership turnover, polity-relations aggregation, trait values, emergent-polity derivation | **NOVEL**, all constants ASSUMED (collected in `polities.json`) |

Assertion tier: proposal. Nothing produced under this design may be
cited as literature-consistent except the qualitative claim that
overlapping, polycentric authority is a documented real-world
structure — which is Ostrom's finding, not this model's output.

## 14. NOT_IN_SCOPE / deferred

- **Warfare** — remains the R25 §10 seam: the *whether* is settled
  by owner direction; the *when* and the design are open. Polities,
  embargoes, and a polity-relations scalar make a future conflict
  layer more plausible, and R27 deliberately hands it better inputs
  (`R_pol`, export-control refusals, polity lines) — and no
  mechanics, events, or DOE. Nothing in R27 acts on the hostile
  band beyond R25's REFUSE.
- **Governance simulation** — elections, parties, legislatures,
  policy processes: not modelled (§4 is parameters, deliberately).
- **Markets, prices, currency** — excluded by R25 §2.1's
  construction (§5), not merely deferred.
- **Diplomacy as negotiation** — polities do not bargain, promise,
  defect, or sign. Relations are scalars with relaxation laws;
  treaties as objects are not modelled — postures are parameters,
  not agreements.
- **Demographic microstructure** — no age structure, households,
  or migration flows; §3.4's turnover is an aggregate law at
  R25's population tier.
- **Individual agents** — no persons, diplomats, or leaders at any
  layer.
- **Real-nation claims** — fixture polities are archetypes (§2.1);
  the historical material of §13 is structural precedent, never a
  mapping.
- **Membership conflict machinery** — §7's between-memberships
  schism is a defined reading, not a mechanism; a colony torn
  between its polities is a chronicle pattern, not a state machine.

## 15. polities.json — schema

`polities.json` (schema `public.world-systems.r27.polities.v1`) is
the machine-readable form of §§2–9; implementations consume it
instead of parsing this README. Top-level keys: `schema`, `title`,
`authority`, `status`, `commissioned`, and:

- `input_additions` — `polity_mode`, `polities`, `founded_by`.
- `polity_model` — the §1 definition and the no-new-draws rule.
- `political_traits[]` — §4's five traits: values, target law,
  event effect.
- `economic_traits[]` + `not_designed_economics[]` — §5's posture
  parameter sets and the excluded list with reasons.
- `founding_fixture` — §2.1: the four archetype polities in full,
  initial polity relations, designed tensions, `node_cognates`.
- `overlap_model` — §3: memberships, founding composition,
  tech-access composition, drift composition, relations aggregation,
  membership dynamics.
- `polity_relations_model` — §3.3's `R_pol` state, law, consumers.
- `diffusion_rules` — §6: between polities, polity→colony,
  home-flow, tier access.
- `emergent_polity_rules` — §7: trigger, derivation table, initial
  relations, the two schism readings.
- `refuse_extensions` — §9's cases 4–5 and reason additions.
- `events[]` — §9's vocabulary.
- `constants` — every ASSUMED constant this design introduces.
- `backward_compatibility` — §11's reduction, in machine form.
- `doe_sketch` — §12's arms and counts.
- `not_in_scope[]` — §14's list.
- `grounding[]` — §13's table.

Consistency rule (as R23 §9 / R25 §11): every polity, trait, event,
and constant named in this README appears in `polities.json` and
vice versa. `validate_polities.py` in this directory checks exactly
that, plus JSON validity, reference resolution (tech nodes against
`../r24/sol.json`, payloads against `../r23/profiles.json`, resources
against `../r25/civ.json`), threshold sanity (posture-modified
thresholds stay in (0, 1]), the reduction template's neutrality, and
DOE arithmetic. Any later edit to either file must re-run it.
