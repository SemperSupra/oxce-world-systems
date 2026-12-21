# R26 — Two-Carrier Diffusion: How Knowledge, Memes, Genes, Designs, and Norms Actually Travel

> **Status: DESIGN RECORD — slices 1–3 IMPLEMENTED.** This document is
> the design record for the two-carrier layer, but implementations have
> landed: slice 1 (knowledge carriers), slice 2 (genes), and slice 3
> (design packages) are implemented, with DOE results committed in
> `results-carriers.json`, `results-genes.json`, and
> `results-designs.json` in this directory and registered in the report
> explorer (`R26_SLICE1_DOE_PASS`, `R26_SLICE2_DOE_PASS`,
> `R26_SLICE3_DOE_PASS`); slice 4 (normative packages) landed in the
> R25 civ engine. What remains design-only is the catalog itself.
> Where a number is ASSUMED it is labelled
> ASSUMED; where a mechanism is a design proposal with no published
> settlement-model counterpart it is labelled NOVEL. Assertion tier
> discipline is the portfolio's: a design is a proposal, not a result.

## 0. Why this exists

R23 §10 gave the portfolio light-speed technology diffusion: a colony
that gains a breakthrough broadcasts it (`TECH_SEND`), neighbours
receive it one light-lag later (`TECH_RECEIVE`), and a receiver that
cannot yet use it holds it **latent**. That is knowledge as
*information*. It is not how most knowledge has ever actually moved.
Technology, beliefs, genes, and law move on **two carriers**:

- on signals, at light speed, to receivers who may lack the capacity
  to absorb what arrives — and may refuse it; and
- inside hulls, at ship speed, embodied in people, practitioners,
  embryos, and archives — arriving *with* the capacity to use it,
  because the carriers are that capacity.

Mark's commissioning questions (2026-12-18) were exactly these: won't
memes also arrive with the ships, cargo, and people? Won't knowledge
diffuse the same way? Aren't genes knowledge in their spread? And
(16:06–16:07 CET) what about machine genomes, and the spread of
morals, ethics, law, and culture? This design answers by defining the
two carriers **once**, generally, and then mapping every spreadable
class onto them: knowledge (§2), memes and beliefs (§3), genes (§4),
machine design packages (§5), and normative packages (§6). One
vocabulary, five classes, two carriers. No class gets a bespoke
spread engine.

**Grounding and honesty.** The two-carrier *unification* is NOVEL as
a settlement-model layer — the 2026-12-18 survey found no published
settlement model with endogenous technological change at all, let
alone a carrier model. The components, however, are anchored in real
published fields, and the design borrows their vocabulary rather than
inventing its own:

- **Absorptive capacity** (Cohen & Levinthal 1990): a receiver's
  ability to use incoming knowledge depends on its prior related
  knowledge. This is the published anchor for the transmission gate
  and for latent holding — and for why carriage differs: the
  practitioners *are* prior related knowledge, delivered.
- **Innovation diffusion** (Bass 1969; Rogers): adoption dynamics for
  transmitted innovations; already R23 §10's anchor.
- **Population genetics**: the founder effect (Mayr 1942) and gene
  flow are the literal, published mechanics of §4 — genetic packages
  are the one class where "knowledge spread" is not a metaphor.
- **Legal transplants** (Watson 1974): law demonstrably spreads by
  wholesale textual adoption across unrelated cultures — the anchor
  for §6's codification asymmetry — and the transplant literature's
  reception/adherence gap (the decoupling of formal adoption from
  practice, Meyer & Rowan 1977 and the reception scholarship after
  Watson) is the anchor for the adherence state.
- **Self-reproducing automata** (von Neumann): a design package is
  inert without a constructor of sufficient generality — §5's
  fabricator gate is von Neumann's point restated as a receiver gate.

## 1. The two carriers, defined once

### 1.1 `transmission`

A spreadable item is encoded and sent as signal.

- **Speed:** exactly c, under every propulsion profile, including
  `legacy-ftl` (R23 §3.6's rule, generalized: FTL communication would
  be a separate fictional toggle; it is not in this design).
- **Receiver gate:** arrival is not adoption. The receiver must pass
  the class's capability/prerequisite gate (§§2–6 name each class's
  gate). A gate failure has exactly two class-defined outcomes:
  **latent holding** (the item is kept, inert, and re-checked at
  every scheduler step (1) — R23 §10.3's mechanism) or **rejection**
  (the item is refused or inadmissible and does not take root;
  `REJECTED` / `REFUSE` bookkeeping per class).
- **What it carries well:** anything fully encodable — texts,
  sequences, specifications, codified law. **What it cannot carry:**
  absorptive capacity itself. A blueprint is not a practitioner.

### 1.2 `carriage`

A spreadable item travels embodied in a hull: in founders, in crew,
in embryos and seed stock, in practitioners and their tooling, in
archives and vaults riding as cargo.

- **Speed:** ship speed — the carrying leg's profile travel time
  (§6.2 of R23), with the carrying ship's own failure exposure. A
  lost ship loses everything it carried (the §6.3 draw already
  decides this; carriage adds no second draw for the hull).
- **Adoption:** intrinsic. There is no receiver-capability gate and
  no ADOPT/REJECTED test, because the receivers are the carriers'
  own continuation — a founding population does not vote on whether
  to have its own knowledge, genes, or upbringing. (A colony can
  later *lose* or *fork* what it carried; that is §§3–6, not a gate
  at arrival.)
- **Absorptive capacity arrives with the item.** Carried knowledge
  is usable on arrival subject only to the prerequisite-closure
  rule of §2.2 — the practitioners who embody it are the capacity
  transmission cannot send.
- **Stamping and sampling at founding.** Carriage is not a perfect
  copy. What a founding actually carries is stamped (memes/beliefs:
  the issuer's drift stamp, R25 §4) and *sampled* (genes and design
  packages: the founding carries a subset of the parent's pool,
  §4.2 / §5.4). The stamp and the sample are decided at departure,
  fixed at arrival, and recorded in the ledger.

### 1.3 Stored carriage (cargo and media)

A vault, archive, or genome library riding as cargo is carriage in
storage: it moves at ship speed, but it is **inert until unpacked**.
Unpacking is a **maturation lag, not a gate**: the item becomes
available to the receiving colony when the colony's maturation
completes (for a founding) or after the package's stated unpack lag
(for a delivery to an established colony). No capability test is
applied — the capacity to unpack is part of what a maturation
*means* in the payload profiles (a seed colony that has matured has,
by definition, raised its first generation and opened its vaults).
Stored carriage is not a third carrier; it is carriage with its
adoption deferred to a stated time, and it is recorded with
`carrier: carriage` and `stored: true` wherever the class vocabulary
distinguishes it.

### 1.4 The carrier table

| property | transmission | carriage |
|---|---|---|
| speed | exactly c | ship profile travel time |
| receiver gate | yes — class gate; latent or rejected on failure | none at arrival |
| absorptive capacity | not carried | carried (practitioners/founders) |
| failure exposure | none in transit (photons do not break down, R23 §3.6) | the hull's §6.3 draw |
| fidelity | class-dependent (§6: scales with codification) | high for content; *sampled* for pools (§§4–5) |
| stamp | sender + send year | issuer drift stamp / founder sample, fixed at departure |

One hull, many classes: a single `SETTLE` can carry a technology
set, a meme set, a gene sample, design packages, and normative
packages simultaneously. Each class is stamped and sampled
**independently** (§7.2's class-segmented draws); no class's
carriage implies another's.

## 2. Knowledge (technology): the §10 retrofit

This section is a *retrofit specification* against R23 §10 as
implemented in slice 2. It changes the semantics of diffusion; it
does not change the tree, the accrual model, or any node's effects.

### 2.1 What exists today (slice-2 semantics, stated for reference)

- Inheritance at founding: a daughter starts with its launcher's
  unlocked set at departure (`TECH_UNLOCK`, cause=inheritance).
- Diffusion: any gain (emergent, scheduled, latent activation)
  emits `TECH_SEND` to settled-route neighbours; arrival is
  `TECH_RECEIVE` at send + distance/c; a receiver that is immature
  or lacks prerequisites holds the node **latent**; latent nodes
  re-check at step (1) and activate as `TECH_UNLOCK`
  (cause=transfer).
- Tech loss on EXPIRE: the unlocked set, accrual, and latent
  holdings die with the colony; sends in transit survive.

In this design's vocabulary, slice 2 already has **carriage at
founding** (inheritance) and **transmission diffusion** — it simply
never named them as carriers, and it has no carriage channel
between colonies that already exist. The retrofit is therefore
smaller than it looks: name the founding channel, add the
established-colony carriage channel, and state the latency rule
that distinguishes the carriers.

### 2.2 The latency rule (the one real semantic decision)

Latent holding in §10.3 has two causes: the receiver is **immature**,
or the node's **prerequisites are unmet**. The carriers treat them
differently:

- **Transmission waives neither cause.** Unchanged slice-2
  behaviour. A broadcast arriving at an immature or unprepared
  colony waits, exactly as Cohen & Levinthal predict: the capacity
  to use it is not in the signal.
- **Carriage waives the maturity cause, and no other.** A carried
  node arrives with practitioners, so an immature receiving colony
  holds it *active*, not latent — this is already the founding
  precedent (an immature daughter holds its inherited set active
  today). But carriage cannot waive prerequisites: a colony
  cannot operate a node whose prerequisite chain it does not
  hold, however many practitioners arrive — because the
  practitioners for the *prerequisite* are what is missing. Nor
  does carriage waive the **drift cause** R25 §6 adds (a receiver
  beyond `diffusion_tolerance` of the sender holds transfers
  latent, and a hostile-band receiver REFUSEs them): who the
  carriers are does not change who the receiver has become, and
  R25's refusal of a transfer applies to a carried transfer on a
  dependency edge exactly as to a transmitted one. The waiver is
  exactly one cause wide.
- **Closure is a rule, not a property.** Carriage *usually*
  transfers a prerequisite-closed set, because the sender's
  emergent/research active set is closed under prerequisites —
  but not always: a §10.4 **scheduled** unlock ignores
  prerequisites, and a flat-tree pre-unlock can do the same, so a
  sender can hold an active node whose prerequisites it does not
  hold. The rule is therefore stated at arrival, for every
  carriage: a carried node whose prerequisites are not all
  active at the receiver (counting the rest of the same carried
  set) is held latent with cause=prerequisite, exactly as a
  transmitted node would be, and activates at the next step-(1)
  re-check after its last prerequisite activates by any path.
  Carriage fabricates no prerequisites. For the
  established-colony channel (§2.3) the same rule applies, and a
  carried node that arrives latent **converts** any identical
  latent holding the receiver already had from a transmission:
  the holding's cause narrows to prerequisite-only (the maturity
  cause is discharged by the arrival of practitioners), which is
  recorded by the `TECH_RECEIVE` of §2.4 carrying
  `carrier: carriage`.

The rejected alternative — carriage *shortening* latency by some
factor — would need a new free parameter with no anchor in any of
the grounding fields, and would make the founding precedent (full
waiver) a special case of a knob. The binary rule is the one the
existing engine already implements at founding; this design extends
it, it does not invent it.

### 2.3 The established-colony carriage channel: dependency edges

After founding, the model's only inter-colony physical traffic is
the R25 dependency graph: `DEPEND` edges are recurring shipments on
a cadence. R26 designates DEPEND edges as **recurring carriage
channels** for every spreadable class:

- While a DEPEND edge lives, a node the supplier gains is carried
  to the dependent, arriving at gain + the edge's route travel time
  (ship speed, not light speed), in addition to — not instead of —
  its `TECH_SEND` transmission. The dependent therefore typically
  holds the node twice over: a transmission arriving early into
  latency, and a carriage arriving later that discharges the
  maturity cause (§2.2). Which arrival activates the node is a
  ledger fact, not an implementation detail: activation cause
  records it (§2.4).
- Carriage on an edge is exposed to the edge's own continuity: if
  the supplier expires, in-flight carriage is lost with the hulls
  (unlike transmissions in flight, which survive their sender,
  §10.3) — a supplier-loss cascade (R25 §2.6) is therefore also a
  knowledge-supply event, and the dependent's subsequent history
  shows it. No new mechanics: the cascade already kills the edge;
  this design only states that carriage dies with it.
- Re-settlement is the other established channel and needs no new
  rule: a re-founded colony is a founding, and §2.1 inheritance
  applies with the new launcher as sender.

### 2.4 Event deltas (ledger stability decision)

**No new TECH_\* event types.** The event-type vocabulary stays
closed; patterns written against slice-2 ledgers (the story-sifting
note's catalog) keep matching. The carrier is an attribute of an
arrival, not a new kind of happening:

- `TECH_SEND` gains `carrier: transmission` (the only way a
  TECH_SEND is ever emitted; the field is stated, not defaulted,
  so ledgers are self-describing).
- `TECH_RECEIVE` gains `carrier ∈ {transmission, carriage}`.
  `carrier: carriage` receipts occur **only** on the dependency
  channel (§2.3): founding carriage emits no `TECH_RECEIVE` —
  inheritance remains exactly the slice-2 bookkeeping
  (`TECH_UNLOCK`, cause=inheritance, and §10.3's send-rule
  exception is untouched). This keeps §7.3's field-only delta
  true: with no DEPEND edges, two-carrier mode adds no events to
  the TECH stream at all, only the stated fields.
- `TECH_UNLOCK` gains the cause value `carriage`: an activation
  produced by a carriage arrival (dependency channel, or the
  conversion of a latent holding under §2.2). Founding activations
  keep cause=inheritance — it is the same physics, and the existing
  cause value already names it; transfer keeps meaning
  transmission-activated. The three causes keep the carriers
  distinguishable in every receipt, which is the point of the
  retrofit.

### 2.5 What does not change

Accrual, costs, tiers, exclusivity (longevity ⊕ mind-uploading —
an excluded node cannot be carried into a committed colony either;
carriage is not a smuggling route), scheduled unlocks, jitter, tech
loss on EXPIRE (carried and transmitted holdings die alike), and
the step-(1) latent re-check. A scenario that enables no DEPEND
edges and no gene/design/normative layers reproduces slice-2
diffusion exactly (§7.3).

## 3. Memes and beliefs: mapping, not redesign

The meme payload is being implemented in r23/ under its own claim
(mods-private #39, claim 7844232787, plus the owner's 16:03 CET
carriage addition), to the commissioned spec: `TRANSMIT` /
`RECEIVE` / `ADOPT` / `REJECTED` at exactly c with a
receiver-capability admission gate and adoption lag =
`maturation_years`, inter-colony re-transmission, and **carriage at
founding** — a daughter inherits its launcher's held meme set at
`SETTLE`, intrinsically, with R25 §4's issuer-drift stamps. This
design does not redesign any of that. It records the mapping onto
§1's carriers, because the mapping is not perfectly clean, and the
dirt in it is information:

| meme-slice mechanism | carrier reading |
|---|---|
| `TRANSMIT` → `RECEIVE` at depart + distance/c | transmission (§1.1), verbatim |
| admission test at the receiver (receiver capability) | the §1.1 receiver gate |
| `ADOPT` after adoption lag | gate passed; lag is the class's adoption lag |
| `REJECTED` | gate failed — rejection outcome (no latency for memes) |
| inheritance of the held set at `SETTLE` | carriage at founding (§1.2) |
| re-transmission after adoption lag | the adopted colony becomes a sender; lag = its readiness to re-send |

**Reconciliation items** (explicit; these are the points where the
general model and the meme slice differ, recorded so the
implementation slices reconcile them deliberately rather than
discovering them):

- **R-1 — Latency is class-specific, not universal.** §1.1 states
  the transmission gate's failure outcomes as "latent holding or
  rejection, per class." Knowledge holds latent; memes reject
  (after the lag, the receiver either adopts or the package does
  not take root — there is no dormant meme waiting for a maturity
  it cannot define, because meme admission is capability, not a
  prerequisite chain). The general model therefore promises a
  *gate*, never a specific gate mechanics. Any future class must
  declare its failure outcome in its own section, as §§4–6 do.
- **R-2 — The carriage record's shape is the meme slice's
  decision.** The commissioned spec leaves the implementer to
  record founding carriage in the `SETTLE` event's fields or as a
  dedicated event, with the choice recorded in their receipt. R26
  assumes held-set inheritance at `SETTLE` either way and adopts
  the meme slice's chosen shape by reference when it lands; this
  design does not pre-empt it. (For the classes R26 *does* define
  vocabularies for — genes, designs — carriage gets a dedicated
  event, §§4–5, because no prior shape exists to stay stable
  against.)
- **R-3 — Re-transmission lag has no knowledge analog.** A meme's
  adoption lag (its holder must mature into readiness to re-send)
  resembles stored carriage's unpack lag (§1.3) more than anything
  in §10: transmitted knowledge re-sends immediately on gain
  (`TECH_SEND` on activation). Recorded as a class property of
  memes, not an inconsistency: a meme is *held by a culture*, and
  cultures re-broadcast at their own maturation pace.

Belief packages (R25 §4) ride the meme mapping unchanged: variants,
issuer-drift stamps, `BELIEF_FORK`, the 0.4 fork threshold and the
0.8 transplant ceiling are all meme-class mechanics with drift
gates, and carriage of a belief variant at founding is §1.2
carriage with the stamp doing exactly the work R25 designed it
for. §6 adds the normative subclass on top of this same mapping.

## 4. Genes: knowledge whose carrier is a body

Mark's extension (16:06 CET): "genes are knowledge in their
spread." This section takes that literally, because population
genetics already did: a genome *is* information — a specification
that a suitable reader (a cell, a womb, a synthesizer) can
instantiate as an organism — and its spread has the same two
carriers, with the founder effect as carriage's sampling error and
gene flow as its recurring channel. All state in this section is
**population-level**: a colony's gene state is a *pool* of named
genetic packages. Individual-level genetics is out of scope (§9).

### 4.1 Genetic packages and pools

- A **genetic package** is a named, inheritable trait bundle
  (`gene:<name>`): an engineered adaptation (the trait-level
  content of breakthroughs like `radiation-hardening`), a stored
  genome (a species or founder-line genome held in a vault), or a
  designed organism's specification. Packages are content-free
  bookkeeping, like belief variants: the model records that a pool
  holds a package, never what the trait "does" beyond the effects
  other layers already assign it.
- A colony's **gene pool** is the set of packages it holds.
  Packages enter a pool only by the events of §4.4; they leave
  only by the colony's EXPIRE (the pool dies with the colony, the
  gene-layer instance of tech loss) — packages are never
  un-learned, forgotten, or drifted away within a living colony
  (see §4.5 for why).

### 4.2 Carriage: founders, embryos, vaults — and the founder effect

Genetic carriage is the oldest carriage there is: the founders'
own genomes. It is also stored carriage (embryo banks, genome
vaults riding as cargo, §1.3) and, for `seed` payloads, the whole
point of the ship.

**Founder sampling.** A founding does not carry the parent's pool
whole. The founding population is a *sample* — this is the founder
effect (Mayr 1942), and at package granularity it is a subset
draw: each package in the parent's pool is carried independently
with probability `founder_carry_p` (per-payload, ASSUMED —
`carriers.json`: generation 1.0, sleeper 1.0, cyborg 0.9,
seed 0.5; robotic and meme carry no biological pool). A package
not sampled is **absent** from the daughter's pool: not latent,
not delayed — absent, until gene flow (§4.3) or transmission +
synthesis (§4.3) supplies it. A whole-population ship
(`generation`, `sleeper`) samples at p = 1.0 and loses nothing,
which is the honest statement of why founder effects bite
embryo-and-seed foundings and not ark foundings. The draw
discipline is §6.3's integer construction with a class-segmented
key (§7.2), taken once per (leg, package) at departure; the
ledger records the outcome as `packages_carried / packages_total`
on the `GENE_CARRY` event, so every founding's sampling loss is a
receipt, not an inference.

**Integration timing.** A crewed founding's sampled pool
integrates at **arrival** (`GENE_INTEGRATE`, cause=carriage,
emitted in the arrival step): the founders' genomes are present
because the founders are. A `seed` founding's pool is **stored
carriage** (§1.3): the vault opens at maturation, so its
`GENE_INTEGRATE` records land at the maturation step, and a seed
colony that never matures never integrates its pool — the
packages were aboard, and aboard is all they ever were.

A missing package can be a missing *capability*: if a layer above
this one has made a package load-bearing (a colony plan that
assumes a radiation-tolerance package its founders did not
sample), the consequence belongs to that layer; the gene layer's
job is to make the absence a ledger fact at founding, in time for
the chronicle — and for a rescue shipment — to matter.

### 4.3 Transmission: sequence data, and the synthesis gate

A genetic package is encodable, so it transmits: as sequence data,
at exactly c, under the same `GENE_SEND`-on-gain rule as
`TECH_SEND`. But a received sequence is not an organism. The
receiver gate for genetic transmission is **synthesis**: the
receiver integrates the package into its pool only if it holds
`genome-vault-synthesis` (§4 of R23) unlocked **and active** —
where *active* means present in the receiver's own unlocked set
(§10.3 state), as opposed to merely received and held latent by
the receiver: a colony that has only *heard of* synthesis cannot
print. The breakthrough stops being only a seed-payload
convenience and becomes the named receiver gate for the whole
gene layer, which is what its own anchor text (on-demand genome
synthesis) always implied.

- Gate passes: `GENE_INTEGRATE` (cause=transmission) at receipt.
- Gate fails: the sequence is **held as data** — the gene layer's
  latent holding, recorded on `GENE_RECEIVE` with
  `outcome: held-no-synthesis`, re-checked at every step (1)
  alongside latent tech, and integrated at the first step where
  the gate is satisfied. Held sequence data is inert: it confers
  nothing, and it dies with the colony if the colony expires
  first (data in a dead colony's vault is lost like everything
  else it held).
- There is no rejection outcome for genes: a biosphere or a
  population does not refuse a sequence; it either prints it or
  keeps it on file. (Refusal of a *directed* genetic act on
  normative grounds is real — and it is §6's REFUSE, not a gene
  gate.)

**Gene flow.** Established colonies exchange packages through the
same recurring carriage channel as §2.3: while a DEPEND edge
lives, packages present in the supplier's pool and absent from
the dependent's are subject to a carriage draw per shipment
cycle (the §4.2 discipline, keyed on the edge and cycle), with
probability `gene_founder_carry_p` **of the dependent colony's
payload** — it is the dependent's intake that is being sampled:
each cycle, the edge offers the supplier's pool and the
dependent's population takes up a founder-style sample of what
it lacks. A successful draw lands as `GENE_CARRY`
(via=dependency) + `GENE_INTEGRATE` (cause=gene-flow). Migration in the
population-genetics sense *is* this: recurrent, partial,
edge-bound. One successful gene-flow integration per package per
edge is absorbing — once the dependent holds the package, the
edge stops drawing for it.

### 4.4 Gene events

| event | fields (beyond the R23 common style) | meaning |
|---|---|---|
| `GENE_CARRY` | from, to, depart, arrive, via ∈ {founding, dependency, probe}, packages_carried, packages_total | a sample of a pool arrives embodied |
| `GENE_SEND` | from, to, package, depart | a sequence is transmitted (on gain, §4.3) |
| `GENE_RECEIVE` | from, to, package, arrive, outcome ∈ {integrated, held-no-synthesis} | a sequence arrives; the synthesis gate decides |
| `GENE_INTEGRATE` | colony, package, at, cause ∈ {carriage, transmission, gene-flow, directed-edit} | a package enters a pool |

### 4.5 Genetic drift is not cultural drift (a warning label)

The two drifts share a name and a mathematical *shape* — both are
isolation-dependent divergence between related populations — and
**no mechanism**. This design states the verdict plainly so no
implementer imports the wrong parameters:

- **State:** R25 drift is a continuous scalar D ∈ [0, 1] per
  colony. The gene layer's state is a *set* per colony. There is
  no scalar "genetic D" in this design, and none may be
  synthesized from pool differences without a future design
  saying so (a pool-distance measure is a named deferral, §9).
- **Dynamics:** cultural drift accrues continuously
  (`dD/dt = drift_rate × I`) and is *pulled back* by contact.
  Genetic change in this model is **event-sampled**: pools change
  at foundings (sampling), at integrations, and at expiries
  (loss) — never by accrual. There is no per-year genetic drift
  rate, because the model has no within-colony generation
  turnover for a rate to act on, and inventing one would be a
  number with no anchor.
- **Reversibility:** a culturally drifted colony cannot un-drift
  by delivery; a genetically *missing* package can be re-supplied
  whole, by name, in one shipment. The gene layer's losses are
  enumerable; culture's are not. That asymmetry is exactly why
  the founder effect belongs in the ledger and drift belongs in
  a scalar.

Directed change is kept distinct from both: an **engineered**
package (radiation-hardening's traits, engineered-biology
bundles) enters a pool only by `GENE_INTEGRATE`
(cause=directed-edit) when the corresponding breakthrough
activates at that colony — a deliberate act with an author, never
a sampling outcome. Drift never creates packages; sampling only
subsets existing ones; the creation of *novel* packages is
research, and belongs to the tech tree, not the gene layer (§9).

### 4.6 Directed panspermia, located

Directed panspermia (R23 §4, Crick & Orgel 1973) is genetic
carriage by **probe**: an uncrewed carrier delivers a package to
a system with no colony, where the "receiver" is a biosphere.
Its adoption test is therefore not receiver capability but
**biosphere compatibility** — the R20/R21 envelope pass, exactly
as R23's panspermia entry already specifies — and its
integration is ecological-timescale, flagged as such on the
`GENE_CARRY` (via=probe) and any resulting `GENE_INTEGRATE`. It
is the one gene-layer path whose gate is a property of a planet
rather than of a civilization, and the design keeps it that way.

## 5. Machine genomes: the design package

For machine lineages — the `robotic` payload, self-replicating
probes, the machine half of `cyborg` — the thing that is copied,
carried, transmitted, and mutated is not a genome of nucleotides.
It is the **design package**, and this section treats it with the
same two carriers and deliberately *different* inheritance rules,
because machines differ from biology in ways the model should
state rather than smooth over.

### 5.1 Definition

A **design package** (`design:<name>@<version>`) is the complete,
versioned specification of a machine lineage, as one unit:

- the build specification (geometry, materials, tolerances);
- the fabrication instructions (process plans a fabricator
  executes);
- the control software and firmware;
- the learned parameters (model weights, calibration tables,
  accumulated operational tuning).

The package is the genotype. The **phenotype** is the instantiated
machine — a probe, a fabricator line, a colony's robotic capacity —
*in an environment*: the same package instantiated at two systems
is two phenotypes, and layers above this one (R23 maturation, R25
industry) already price the difference. Packages are versioned as
a unit: any change to any component is a new version, with its
parent named. Nothing in this section models sub-package genetics;
the package is the atom, as the genetic package is in §4.

### 5.2 The fabricator gate (von Neumann's point)

A design package is **inert without a fabricator**: build
instructions for a machine no local equipment can execute are a
sequence in a vault, exactly as a genome without synthesis is
data in a file. The receiver gate for machine transmission is
therefore **fabricator generality**, on an ASSUMED ladder:

| fab class | meaning |
|---|---|
| `F0` | no fabrication capability |
| `F1` | parts assembly from supplied components |
| `F2` | general fabrication from feedstock (the industrial base R23's robotic maturation builds) |
| `F3` | self-replication-capable fabrication (can build fabricators of its own class) |

A package declares `requires_fab` (the minimum class that can
instantiate it). Transmission of a package to a receiver whose
fab class is below the requirement is **held-no-fabricator** —
the machine instance of §4.3's held-no-synthesis, re-checked at
step (1), integrated when the receiver's fab class rises. This
parallel is deliberate: `genome-vault-synthesis` is biology's F-
gate and the fab ladder is machinery's, and an implementation
should be able to share the holding machinery while keeping the
gates distinct in the ledger.

### 5.3 Where the carriers collapse — and where they don't

With a fabricator of sufficient class at the receiver,
**transmission ≈ instantiation**: a package sent at c plus a
fabrication lag (`fab_lag_years`, a package parameter, ASSUMED
defaults in `carriers.json`) becomes a working machine without
any hull moving. For machine lineages the two carriers partially
collapse, and the design says so rather than pretending symmetry:
what carriage still buys a machine lineage is (a) the fabricator
itself, when the receiver lacks one — the bootstrap problem: the
first F-class hardware at a system always arrives embodied, or
is built by something that did; (b) feedstock-independent
delivery — an instantiated machine carried whole needs no local
materials on arrival; and (c) learned parameters in their
*embodied* form (a tuned machine carries calibrations its
package nominally describes but a fresh instantiation must
re-derive — the design records this as the carriage copy being
the *current* version, §5.4's write-back source, while a
transmitted copy is the version as sent).

### 5.4 Lamarckian inheritance, forks, and merges

Machines are **Lamarckian**, and the design models the three
asymmetries this creates instead of deferring them:

1. **Write-back.** Acquired characteristics — in-lifetime
   learning, local design adaptation, operational tuning — *can*
   be written back into the copied package. A colony may emit a
   new version of a package it holds, incorporating what its
   instances have learned: `DESIGN_FORK` (the design-package
   instance of R25's fork pattern), naming the parent version and
   the forking colony. A fork is a **directed edit** — authored,
   dated, and in the ledger — never drift: §4.5's rule (drift
   creates nothing) holds for machines too, and the fork event is
   what keeps "the machines improved themselves locally" from
   being an invisible accrual.
2. **Horizontal transfer is unrestricted.** Two design packages
   held by one colony may be **merged** wholesale into a new
   version with both parents named (`DESIGN_MERGE`). There is no
   speciation barrier, no compatibility test, no analog of §4's
   set-only discipline: biology in this model cannot merge pools,
   machinery can merge packages, and the asymmetry is the
   finding, not a gap. (What a merged package *does* is its own
   catalog entry's business, as with breakthrough effects in
   R23: the merge event records lineage, never function.)
3. **Mutation sources are named and physical.** (i) *Radiation
   bit errors*: a transmitted or stored package can arrive
   corrupted — a draw under §7.2's discipline with probability
   `p = min(1, corruption_rate × radiation_index)`, where
   `radiation_index` is the R20 envelope radiation factor at
   the receiving system and `corruption_rate` = 0.05 per unit
   index (ASSUMED, in `carriers.json`) — the one place the gene
   layer's physics touches the design layer — producing
   `DESIGN_RECEIVE` with
   `outcome: held-corrupt`; a corrupt package cannot integrate
   until re-sent — corruption is a delivery failure, not a new
   version, and it never silently becomes one. (ii)
   *Fabrication defects*: an instantiation draw against the
   fabricator's class defect rate (ASSUMED per class in
   `carriers.json`); a defect produces a degraded instance —
   recorded against the phenotype, never written into the
   package (defects are not inherited; that is the one
   Lamarckian channel this design closes, because a defect that
   entered the package would be indistinguishable from a fork
   with no author). (iii) *Deliberate forks*: §5.4.1 — directed
   edits, distinct from drift and from both error channels.

### 5.5 Founder effect for machines: the lethal allele

A founding carries a **subset** of the parent's design packages
and tooling variants (the §4.2 sampling discipline, machine
probabilities in `carriers.json`: replication-critical elements
0.95, non-critical variants 0.7, ASSUMED). For machines the
founder effect has teeth biology's lacks: a missing element can
be a **lethal allele** — a subsystem the daughter can *never*
reproduce locally, because the package that specifies it is the
only copy and it did not board.

The connection to R23 is direct: the `robotic` payload's
maturation *is* industrial replication — a robotic colony matures
by fabricating its own capacity from its carried packages. This
design therefore names a package subset
`replication_critical[]`: a scenario's design-package catalog
declares it per package (a boolean `replication_critical` field
on the package's catalog entry, the same declaration style as
breakthrough effects in R23; `carriers.json` records the field's
existence and meaning). A robotic founding whose sample misses
a replication-critical element **never matures** — not delayed,
never — until the element is supplied by carriage or by
transmission to a fabricator that can print it (and if the
missing element *is* fabricator capability, only carriage can
rescue it: §5.3's bootstrap problem, now with a colony's life
riding on it). No new event is needed for the stall itself:
maturation simply never fires. But the absence must be a ledger
fact, not an inference from silence, so `DESIGN_CARRY` carries
`critical_missing[]` — the names of the replication-critical
elements the sample did not carry (empty when the sample is
complete) — and the chronicle pattern writes itself: the sifting
note's vocabulary would call this a stillborn frontier with the
cause named.

### 5.6 Machine events

Mirroring §4.4 field-for-field, with the machine outcomes and the
two events biology does not have:

| event | fields | meaning |
|---|---|---|
| `DESIGN_CARRY` | from, to, depart, arrive, via, packages_carried, packages_total, critical_missing[] | a sample of design packages arrives embodied; critical_missing names any replication-critical elements not carried |
| `DESIGN_SEND` | from, to, package, depart | a package is transmitted as data |
| `DESIGN_RECEIVE` | from, to, package, arrive, outcome ∈ {integrated, held-no-fabricator, held-corrupt} | the fab gate and the corruption draw decide |
| `DESIGN_INTEGRATE` | colony, package, at, cause ∈ {carriage, transmission, gene-flow, fork, merge} | a package becomes held-and-instantiable |
| `DESIGN_FORK` | colony, package, from_version, to_version, at | Lamarckian write-back: a new authored version |
| `DESIGN_MERGE` | colony, package, parents[], at | horizontal transfer: two packages merged, both parents named |

### 5.7 Cyborg: two genomes, two inheritance rules, one payload

A `cyborg` colony carries **both** genomes, and this design
represents the pair *without merging their rules*: the colony
record holds `gene_pool` (biological packages — §4's rules:
founder sampling at the cyborg probability, no merging, no
write-back, synthesis gate) and `design_packages` (machine
packages — §5's rules: fab gate, forks, merges, Lamarckian
write-back) as two fields under one colony. A cyborg founding
samples and carries both, with **independent** draws (class-
segmented keys, §7.2): the biological half cannot be rescued by
the machine half's completeness, nor the reverse. At the gates
there is **no second test**: §4.3's synthesis gate is
`genome-vault-synthesis` in the colony's unlocked set, full
stop — the synthesizer hardware is part of what that unlock
represents industrially, whether the colony is crewed, robotic,
or cyborg, and a cyborg colony satisfies or fails the gate
exactly as any other colony does. (That a cyborg's machine half
is the plausible *story* of its synthesizer is narration, not
mechanics, and the design keeps it that way.) Anything tighter
than that — designed symbiosis, packages that span the halves —
is a future design's business, and §9 says so.

## 6. Normative packages: morals, ethics, law, culture

Culture broadly is already covered: it is meme packages (§3) plus
drift (R25 §3). Mark's question (16:07 CET) names the subclass
with structure of its own: **normative packages** — meme packages
whose content is prescriptive: morals, ethics, law. They ride the
same two carriers (no new carrier, no culture engine), but they
differ from descriptive memes in three properties, and each
property is a mechanism, not a label.

### 6.1 The three distinguishing properties

A normative package is a meme package (`kind: normative`) with
three additional declared properties:

- **Codification** `codification ∈ [0, 1]`: how much of the
  package exists as explicit, transmissible text. Law is the high
  pole — a legal code is *written*, which is why legal systems
  demonstrably transplant wholesale by transmission: the Roman-law
  reception, the Napoleonic Code's spread, Meiji Japan's
  deliberate import of European codes (Watson 1974 and the
  transplant literature after him). Morals and ethics are the low
  pole: mostly uncodified, held as practice and upbringing.
  Charters and constitutions are the carriage-side mirror of the
  same fact: a founding document is a codified package that
  *rides the ship* — the founding's normative text is fixed at
  departure like any other stamp (§1.2).
- **Enforcement** `enforcement ∈ {institutional, social, none}`:
  what makes the package binding where it is held — institutions
  and sanction, informal social pressure, or nothing but
  profession. Enforcement is declared per package and is a
  property a fork can change (§6.3): the same text with different
  enforcement is a different normative fact, which is why the
  field exists separately from codification.
- **The adherence gap.** Nominal adoption is not practiced
  adherence. The transplant literature's central caution —
  received law is routinely decoupled from practice — is a state
  variable here, not a caveat: every (colony, normative package)
  holding carries `adherence ∈ [0, 1]`, and an `ADOPT` of a
  normative package is a holding with an adherence value, never
  a binary. What other layers may consume is adherence, not
  adoption: a colony that has adopted a protection ethic at
  adherence 0.2 has not, in any sense the ledger respects,
  adopted it (§6.4's gates test adherence).

### 6.2 Carriage-dominance at the low-codification pole

Transmission fidelity for normative packages scales with
codification, and the adoption arithmetic states the consequence
exactly (all constants ASSUMED, in `carriers.json`):

- **Adoption by transmission** sets initial adherence
  `a₀ = codification`. The written part is what a signal can
  carry; a code adopted by transmission starts at full adherence
  *for its text* and at the floor for everything uncodified in
  it — the single number is the honest summary of both facts.
- **Adoption by carriage** (founding) sets
  `a₀ = adherence of the parent at departure`. Practice rides
  with practitioners; a daughter founded by a colony that
  *lives* its ethic starts where the parent lives, whatever the
  package's codification.
- **Morals and ethics, specifically, are carriage-dominant**:
  at low codification the transmission path yields nominal
  holdings with adherence near the floor, and the channel that
  actually moves them is upbringing. For a `seed` founding the
  carriage rule above still supplies the number — a₀ is the
  launching colony's adherence at departure — but the *channel*
  is named, and the naming is a NOVEL design claim, not a
  catalogued effect of R23's profile (which makes
  `ai-childrearing` the seed payload's viability gate and
  maturation enabler, and says nothing about norms): a seed
  colony is raised by its **`ai-childrearing`** package, so the
  moral package is part of what the raising system transmits,
  and the adherence it delivers is exactly as good — and only as
  good — as the package the launchers wrote. Whoever writes the
  child-rearing package writes the colony's ethics; the design
  records this as a fact of the mechanism, and the chronicle is
  invited to notice.
- Adherence moves after adoption only on events, never by
  accrual (this design adds no second drift engine): a received
  transmission from a holder of the same variant steps the
  receiver's adherence toward the sender's by
  `sign(Δ) × min(adherence_contact_step, |Δ|)` — a step of 0.05
  (ASSUMED), never overshooting the sender's value; a fork
  (§6.3) gives the new variant the colony's adherence to the
  parent variant at the moment of the fork (the fork changes
  *whose* practice it is, not how practiced it is). Isolation
  therefore *does* erode practiced adherence relative to the
  issuer — but through R25's drift machinery acting on variants
  (§6.3), not through a decay term here.

### 6.3 Forks with a paper trail

A normative package forks exactly as a belief package does —
`BELIEF_FORK` at R25 §4's threshold, issuer restamped — with one
addition: for a package with `codification > 0`, the fork event
also records `text_version`, the identifier of the codified text
the fork revises. A belief fork is a schism; a normative fork is
**a schism with a paper trail** — the one class of cultural
divergence where the diverging parties can each produce a
document stating what they hold, and the ledger keeps both
version ids. Nothing else about §4 of R25 changes: the fork
still fires SCHISM with cause=belief at the fork, and the
relations belief term (§6.5) reads normative variants exactly as
it reads belief variants.

### 6.4 Normative packages gate behaviour

This is what normative packages are *for* in the model — three
gates, in increasing order of consequence:

1. **Planetary protection.** R20's planetary-protection factor —
   until now a scenario knob set by the author's hand — becomes
   a normative package's *effect*: a colony holding a protection
   package at adherence ≥ `normative_gate_threshold` (0.5,
   ASSUMED) will not launch seed or panspermia deliveries to
   biospheres the package protects. The knob becomes a cultural
   fact that can spread, fork, and be lost — and a scenario can
   now ask what happens to protected worlds when the ethic
   doesn't board the ship (§8, Arm E's readout includes this).
2. **REFUSE gains a normative cause.** R25's `REFUSE` reason enum
   {relations, drift, belief} is extended, **by design reference
   only** — this design does not edit `civ.json`; the
   implementation slice that builds normative packages extends
   the enum — with `reason: normative`: a colony refuses, on
   stated ethical grounds, an act in R25 §5's existing refused
   set {launch, transfer, adoption} — a panspermia delivery is
   refused as the `launch` it is; a transfer of a forbidden
   package is refused as a `transfer` — because it holds a
   package whose content forbids the act, at adherence at or
   above the gate threshold (§6.4.1's operator; all normative
   gates in this design test ≥). Refusing a *weapon* is not in
   the current refused set and is not claimed here: it arrives
   with the warfare layer's own extension of that set (§6.4.3).
   A normative refusal is the first REFUSE in the portfolio
   whose reason is a *text the colony can cite*.
3. **Contact and warfare restraint (seam only).** The future
   warfare layer (R25 §10: the whether is settled) will need
   rules-of-engagement inputs. This design records, and does no
   more than record, that normative packages are that input: a
   conflict layer reads holdings and adherence the way §6.4.1
   reads them for protection. No mechanics here.

### 6.5 Interaction with drift and relations

Normative distance is **a component of drift, not a second
drift**: R25's pairwise `|D_a − D_b|` is untouched, and normative
packages contribute to relations through the existing belief term
(same variant +0.2, incompatible variants −0.4) — a normative
variant *is* a belief-variant for relations purposes, with
adherence weighting deferred (named in §9; the unweighted term
keeps R25's law closed-form and already reviewed). The one new
interaction is directional: because normative forks restamp the
issuer (R25 §4), a colony's normative divergence from the root
origin is *visible in its variant ids* in a way its scalar drift
is not — the paper trail again.

## 7. Interactions, invariants, and determinism

### 7.1 One hull, five classes

A single launch can carry every class at once, and the classes
neither imply nor block one another: the technology set rides as
§2 inheritance, the meme/belief set as §3 carriage, the gene pool
as a §4.2 sample, the design packages as a §5.5 sample, the
normative packages with §6.2's adherence inheritance. A founding
can arrive technologically complete and genetically bottlenecked,
or genetically whole and normatively hollow (its founders sampled
the packages and not the practice — adherence is inherited from
the parent's *practice*, §6.2, and a parent can profess what it
does not practice). The ledger records each class's carriage
separately, so these compound states are receipts, not prose.

### 7.2 Determinism: §6.3 draws, class-segmented keys

Every draw this design introduces — founder sampling (§§4.2,
5.5), gene-flow draws (§4.3), corruption draws (§5.4), fabrication
defect draws (§5.4) — uses exactly R23 §6.3's construction
(FNV-1a-64 over a UTF-8 key; splitmix64 finalizer over
`uint64(scenario_seed) XOR h`; `u = (z >> 11) * 2^-53`), with the
key carrying a **class segment** so no two classes can ever draw
the same number for the same leg. Each segment has exactly one
template (these are also `carriers.json`'s `draw_keys[]`, and
the two must not diverge):

```
gene|<from>|<to>|<package>|<time_str>
design|<from>|<to>|<package>|<time_str>
geneflow|<from>|<to>|<package>|<cycle>|<time_str>
corrupt|<from>|<to>|<package>|<time_str>
fab|<colony>|<package>|<time_str>

<time_str> = the rounded year of the event that takes the draw,
             formatted with exactly 6 fractional digits, as §6.3:
             the departure year (gene, design, geneflow), the
             arrival year (corrupt), the instantiation year (fab)
<cycle>    = the DEPEND edge's shipment-cycle index for this
             package, a zero-based integer in plain decimal,
             counting cycles on that edge since its formation
<package>  = the package id; <from>/<to>/<colony> are system and
             colony ids as the ledger already spells them
```

A draw is taken once per (leg, item) — per (edge, cycle, item)
for geneflow — at the moment the design specifies (departure for
founding samples; shipment dispatch for gene flow; receipt for
corruption; instantiation for defects) and compared against the
class probability in double precision, as §6.3 compares
survival. Every segment's probability source is named in
`carriers.json` (`draw_probability_sources`): gene and geneflow
draw against `gene_founder_carry_p`, design against
`design_founder_carry_p`, corrupt against `corruption_rate`,
fab against `fab_defect_rate`. A draw with no named source does
not exist in this design. No other randomness exists in this
design: adherence, drift interaction, and gate tests are
arithmetic on state, and R25's rule — the civ layer adds no draws
— is preserved for everything except the sampling and error draws
this section enumerates, each of which is a *physical* sampling
(founder pools and bit errors are samplings in the world, not
conveniences of the model).

### 7.3 Processing order and backward compatibility

No new scheduler step. Carriage resolves inside the existing
§10.5 order, as amended by R25 §6:

- Step (1) arrivals: dependency-carriage receipts
  (`TECH_RECEIVE` carrier=carriage, `GENE_RECEIVE` outcomes,
  `DESIGN_RECEIVE` outcomes, held-item re-checks for latent tech,
  held sequences, and held packages) are processed in the
  existing sort, extended by (time, from, to, class, item) so the
  order is total across classes.
- Founding carriage resolves where founding already resolves:
  inheritance and the §3/§4/§5/§6 carriage records are emitted
  with the `SETTLE` they ride, in the launch/arrival machinery's
  existing position. A launch uses the sender's state as of its
  departure step for every class (the §10.5 rule, generalized).
- R25's civ step is unchanged and unextended by this design;
  normative REFUSE (§6.4) is evaluated where R25 evaluates
  REFUSE, with the extended reason enum.

**Backward compatibility.** Input gains `spread_mode`
(`legacy | two-carrier`; **default `legacy` when omitted**). In
`legacy` mode: no carrier fields are emitted, no GENE_\* or
DESIGN_\* events exist, dependency carriage does not occur, and
founding inheritance behaves exactly as slice 2 — the §6.5
acceptance test and the slice-1/slice-2 DOE regenerations are
the acceptance gate for any implementation of this design,
byte-for-byte, as they were for R25. `two-carrier` with the
gene, design, and normative layers disabled and no DEPEND edges
is *also* slice-2-equivalent in its TECH_\* stream apart from the
stated `carrier` fields — the design names this the
**field-only delta**, so a reviewer can separate "the retrofit
changed behaviour" from "the retrofit labelled behaviour."

### 7.4 Dual implementation

As everywhere in this portfolio: Go and Python implementations
must produce byte-identical ledgers (§6.6 of R23). The
class-segmented integer draws exist precisely so that sampling —
the one place this design could have gone soft — is as pinned as
§6.3's survival draw. Any implementation whose two-carrier DOE
cells (§8) do not agree between implementations has failed the
design, whatever its single-implementation output looks like.

## 8. First DOE sketch (sized, NOT run)

Paired-run protocol per R23 §10.6: identical scenario, one
carrier variable toggled, deltas reported including measured
zeros. All arms on the R18 fixture unless stated; horizons are
arm parameters, not afterthoughts (slice 2's lesson: a 70-year
window cannot see a 225-year leg, and a founder effect cannot be
seen in a single founding).

| arm | question | cells |
|---|---|---|
| **A — knowledge carriers** | generation × fusion-torch, emergent T1+T2, horizon 3400 (the slice-2 paired arm's settings): carrier mode {transmission-only, carriage-only, both} × dependency carriage {off, on} — settled/matured deltas, per-node activation causes | 6 |
| **B — founder effect** | seed payloads across an R22-style ensemble of 11 seeded draws × `founder_carry_p` {0.5, 0.9}: distribution of packages carried, maturation stalls attributable to named missing packages; + 2 gene-layer-off controls | 24 |
| **C — synthesis gate** | one genetic package, four colonies: {gate held, gate absent} × {package sent by transmission, by carriage}: integration years, held-no-synthesis durations | 4 |
| **D — machine founder** | robotic founding: {replication-critical element missing, present} × {rescue fabricator reachable by transmission, unreachable}: maturation or named stall, rescue year where it exists | 4 |
| **E — normative spread** | one protection package (§6.4): {transmission-adopted colonies, carriage-founded colonies}: adherence at horizon, protected-biosphere launches refused vs made | 2 |

**Total: 40 cells / 80 parity executions** (Go + Python per cell,
as costed throughout this portfolio). Designed, not run; sizing
an implementation slice is a separate authorization. Arm B is
the ensemble arm and the one whose result is a *distribution* —
the founder effect is a variance claim, and a single cell cannot
falsify it.

## 9. NOT_COVERED / deferred

- **Implementation.** Absent by commission; a separate slice,
  separately authorized, against §§7.3–7.4's gates.
- **Any change to the in-flight meme slice.** §3 maps it and
  flags reconciliations R-1..R-3; it does not reach into r23/.
- **The R25 belief-arm build.** This design feeds it (carriage
  semantics for variants, §6's normative subclass); building it
  remains its own slice.
- **Warfare.** The §6.4.3 seam is a statement of what a conflict
  layer would read. No mechanics, per R25 §10's deferral.
- **Individual-level genetics.** Pools are population-level
  sets. Allele frequencies, within-colony selection, and
  generation turnover are not modelled; §4.5's no-accrual rule
  is the price, stated rather than hidden.
- **Novel-package creation by mutation.** Sampling subsets;
  forks author; nothing in this design *originates* a genetic
  package. Origination is research (the tech tree's business).
- **A genetic distance scalar.** Pool-difference measures and
  any wiring of them into R25 relations are deferred; §4.5
  explains why the scalar is not synthesized here.
- **Adherence weighting in relations.** §6.5 uses R25's
  unweighted belief term; weighting it is a change to a reviewed
  law and needs its own design moment.
- **In-system (R24) application.** The carrier model is
  scale-free and Sol's minute-scale lags make carriage dominant
  there — arguably the more interesting regime — but no R24
  cells are sketched in §8. A follow-on design or slice, not a
  silence.
- **FTL transmission.** R23 §3.6's fictional toggle remains
  R23 §11's open item; this design's carriers are both
  light-bound or hull-bound, deliberately.

## 10. carriers.json — schema

`carriers.json` (schema `public.world-systems.r26.carriers.v1`)
is the machine-readable half of this design, validated by
`validate_carriers.py` (run it; it cross-checks this README
against the catalog and the catalog against `../r23/profiles.json`):

- `carriers[]` — the two carriers and the stored-carriage variant,
  with the §1 properties as fields.
- `classes[]` — the five spreadable classes (knowledge, meme,
  gene, machine-design, normative), each with its gate, its
  latent/rejection failure outcome, and its sections.
- `events[]` — every event this design creates or modifies, with
  `status ∈ {new, modified}` and, for modified events, the base
  event it extends. Unmodified base events the design relies on
  are listed in `base_events[]`.
- `parameters[]` — every ASSUMED constant, with its value, unit,
  and the section that spends it. If a number is in this README,
  it is in this list or it is R23/R25's number cited as theirs.
  The register: `gene_founder_carry_p` (§4.2: generation 1.0,
  sleeper 1.0, cyborg 0.9, seed 0.5), `design_founder_carry_p`
  (§5.5: replication-critical 0.95, non-critical 0.7),
  `fab_classes` (§5.2: F0–F3), `fab_lag_years_default` (§5.3:
  1.0 yr), `fab_defect_rate` (§5.4: F1 0.05, F2 0.02, F3 0.005),
  `adherence_contact_step` (§6.2: 0.05),
  `normative_gate_threshold` (§6.4: 0.5), and
  `normative_transmission_adherence_rule` (§6.2: a₀ =
  codification), and `corruption_rate` (§5.4: 0.05 per unit
  radiation index). The catalog also carries `declarations[]`:
  `replication_critical`, the scenario-catalog boolean of §5.5.
- `draw_keys[]` — the §7.2 key templates, one per segment.
- `doe` — the §8 arms, with cell counts that must sum to the
  stated total and executions = 2 × total.
- `reconciliation_items[]` — R-1..R-3 of §3, as data.
- `backward_compatibility` — the §7.3 statement, as data.
