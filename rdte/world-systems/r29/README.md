# R29 — Scenario Feasibility Workcell

**Status: DESIGN ONLY — not implemented.** Specifies a read-only study
workcell over the landed world-systems engines: an owner writes a
scenario (natural language plus a formal target pattern over the ledger
vocabulary), the workcell searches the landed parameter space for runs
whose ledgers match the pattern, and reports a verdict, the feasible
region, the gaps that block the nearest misses — each traced to a named
blocking event — and, where the baseline space cannot close a gap,
breakthrough candidates in the landed catalog formats, tested only in a
sandboxed catalog copy.

Commissioned by Mark, 2026-12-19: *"I want to be able to run some
scenarios that I've built that have certain events in them to see if
they are feasible and to identify gaps in technology, culture, religion,
politics, etc. that would need to be filled to make them feasible …
give you descriptions of the scenarios and then you run the feasibility
studies and identify gaps — including those that would [need]
technological breakthroughs that are hypothetical or even imaginary."*

Host substrate: the landed engines and catalogs of R23 (expansion +
technology), R24 (Sol), R25 (civilization), R26 (two-carrier diffusion),
R27 (multi-polity), and the landed R28 design (regression and recovery),
whose vocabulary this design uses and whose implementation is a separate
in-flight slice. The workcell changes no engine and no catalog.

## 0. Why this exists, and the test every part had to pass

Every prior workcell runs forward: fix parameters, execute, read the
ledger. The owner's question runs backward: *here is a history I care
about — can this model produce it, and if not, what exactly stops it?*
That is an inverse problem over machinery that already exists, and it is
the second job of the story-sifting formalism (research note,
2026-12-18): a sifter finds patterns in runs that happened; a
feasibility study searches for runs that match a pattern. One pattern
language, two directions.

The admission test for every component of this design, mirroring R25 §0
and R28 §0: **name the ledger fact it reads.** A verdict reads verified
ledger matches. A gap reads a blocking event (or a named precondition
that never held). A breakthrough candidate reads a catalog delta. Any
proposed component that cannot name its ledger fact — a plausibility
score, a narrative assessment, a surrogate's opinion — is not part of
the evidence path. It may guide sampling (§4.4); it may never appear in
a report as a finding.

Three disciplines are inherited unchanged and are not renegotiated here:

- **Assertion tier = evidence tier.** Only dual-engine ledger matches
  are evidence. Everything else is labelled with what it is.
- **Dual implementation.** A cell counts only when the Go engine and
  the independent Python oracle produce byte-identical ledgers for it,
  as in every landed DOE.
- **Read-only.** A study reads engines and catalogs and writes only its
  own study directory (§11). Baseline state is unreachable from a study
  by construction, not by convention.

## 1. Vocabulary and global rules

### 1.1 The pattern vocabulary is the landed ledger vocabulary

A scenario pattern may reference only events the landed engines emit,
plus the R28 design's events, which are marked `design-only` wherever
they appear (a study that needs them cannot yet be run; §5.4). The
complete union, with sources, is catalogued in `feasibility.json`
(`vocabulary[]`):

- R23 expansion engine: `SETTLE`, `SHIP_LOST`, `FLYBY`, `EXPIRE`,
  `TECH_UNLOCK`, `TECH_SEND`, `TECH_RECEIVE`, `TRANSMIT`, `RECEIVE`,
  `ADOPT`, `REJECTED`.
- R25 civ engine (civ.json `events[]`): `EXPIRE`, `DECLINE`, `RECOVER`,
  `DEPEND`, `DEPEND_LOST`, `SCHISM`, `SECEDE`, `REFUSE`, `BELIEF_FORK`,
  `TRANSMIT`, `RECEIVE`, `ADOPT`, `REJECTED`.
- R26 carrier classes, emitted by the R23 engine slices 2–3:
  `GENE_CARRY`, `GENE_SEND`, `GENE_RECEIVE`, `GENE_INTEGRATE`,
  `DESIGN_CARRY`, `DESIGN_SEND`, `DESIGN_RECEIVE`, `DESIGN_INTEGRATE`,
  `DESIGN_FORK`, `DESIGN_MERGE` (plus `TECH_*`, `ADOPT`, `BELIEF_FORK`,
  `REFUSE` above).
- R27 Sol engine: `POLITY_FOUNDED`, `MEMBERSHIP_GAINED`,
  `MEMBERSHIP_LOST`, `SCHISM`, `SECEDE`, `REFUSE`.
- R28 design (not yet emitted by any landed engine): `TECH_LOST`,
  `REMNANT_LOST`, and `TECH_UNLOCK` with `cause = recovery`.

Field filters use the landed field sets: `EXPIRE` carries
`cause ∈ {lifetime, starvation, overshoot, supplier-loss}` (civ.json
`expire_causes[]`); `REFUSE` carries
`reason ∈ {relations, drift, belief, normative}` (civ.json reason enum)
plus the R27 design-reference additions `{political, export-control}`;
`TECH_LOST` carries `cause ∈ {upkeep, population, vault, fab}` and
`remnant ∈ {true, false}` (R28 §3.1). A filter naming a value outside
the landed enums fails spec validation (§2.3), it does not silently
match nothing.

### 1.2 Engines are oracles; catalogs are inputs

The workcell treats each engine pair (Go + Python) as a deterministic
oracle: same scenario input and same catalog bytes in, same ledger
bytes out. A study names exactly one host engine family and one fixture
family per run — the landed engines do not compose across families
(the R27 slice-4 determination stands: the Sol engine carries no R25
§2 resource laws, and the civ engine carries no polity memberships).
Cross-engine scenarios are split into one study per engine, linked by
`study_group` in the report (§9); the workcell does not pretend a
composition exists.

### 1.3 Determinism of the study itself

A study is a function of (spec bytes, engine head, baseline catalog
digests). The search order, the refinement choices, and the surrogate's
proposals are all derived from those inputs under fixed seeds recorded
in the report. Re-running a study on the same inputs must propose the
same cells in the same order and reach the same verdict; a study that
cannot be re-run to the same verdict is a defect, reported as such.

## 2. The scenario spec

A scenario is one JSON document validated against the spec schema in
`feasibility.json` (`spec_schema`). The fields, in the order an owner
meets them:

### 2.1 Identity and description

- `id` — study-stable scenario id (kebab-case).
- `title` — one line.
- `description` — the owner's natural-language scenario, carried
  verbatim. The formal target below is a translation of this text; where
  the two disagree, the formal target governs the verdict and the
  disagreement is itself a reportable finding (§9, `spec_notes`).
- `engine` — host engine family: `r23-expansion`, `r25-civ`, or
  `r24-sol`, with the fixture named (e.g. the R25 Arm C hub-and-spoke
  fixture, the R18 8-site fixture, the R24 Sol fixture).

### 2.2 The formal target: pattern clauses

`pattern` is a list of clauses. Each clause:

- `event` — one event id from §1.1.
- `bind` — field constraints over the event's landed fields. Values are
  literals, sets (`cause_in: [...]`), or variables (`?colony`) that
  bind across clauses; the distinguished variable `?subject` is the
  scenario's protagonist colony/system/polity, declared once in
  `subject` (a selector: a system id, a founding description the
  matcher resolves against the ledger, or `any`).
- `when` — temporal constraint, at most one of: `by_year`,
  `after_year`, `between: [y0, y1]`, `within_years_of: <clause-id>`
  plus a duration. Years are model years in the host engine's clock.
- `count` — `{min, max}` occurrences of matching events (default
  exactly the bound witnesses; `min` is the feasibility-relevant side).
- `after` — optional clause id that must be witnessed earlier in the
  same ledger (sequence constraint). A pattern with no `after` edges is
  unordered; the sifter's ordered-join semantics apply unchanged.

`forbidden` is a list of `{event, bind, when}` clauses with the
opposite polarity: a single witness anywhere in the ledger fails the
match. Forbidden clauses are how an owner says "without dying", "no
secession", "never loses a ship" — the negative space of the scenario
is stated, not implied.

`aggregates` are quantitative constraints over the run summary, from a
fixed metric registry (the matcher computes exactly these, nothing
else): `settled_count`, `matured_count`, `expire_count`,
`schism_count`, `secede_count`, `tech_lost_count`,
`regression.max_depth`, `regression.duration_years`,
`recovery_time_years` (R28 §6 definitions; horizon-censored values fail
a `<=` constraint and pass a `>=` one only when the censoring bound
itself satisfies it — censoring is reported, never silently treated as
a value). Each aggregate: `{metric, subject, op, value}` with
`op ∈ {>=, <=, ==}`.

### 2.3 Spec validation (stage 0, before any execution)

A spec is rejected, with no runs spent, when: an event id is outside
§1.1; a filter value is outside its landed enum; a variable is used
before it can bind; an `after` edge cycles; a temporal constraint is
unsatisfiable against the fixture horizon; or a forbidden clause and a
required clause can witness the same event. Rejection is a spec defect,
not a verdict. Separately, stage 0 records which pattern events the
named host engine does not emit at all — the study may still be
well-formed and yet unrunnable today (§5.4).

### 2.4 Search space and budget (owner-declared, part of the spec)

- `search_space.axes[]` — each axis: `{parameter, values}` for a
  categorical knob or `{parameter, range: [lo, hi], coarse_step}` for a
  numeric one. `parameter` is a dotted path into the host engine's
  landed scenario input or catalog inputs (profile ids, tier sets,
  breakthrough toggles, drift-rate multipliers, resource settings,
  posture values, polity template fields — the knobs the landed DOEs
  already vary). An axis over a knob the host engine does not read
  fails stage 0.
- `budget` — `{max_cells, max_executions}`. A cell is one parameter
  combination; an execution is one engine run, and dual-engine parity
  means a verified cell costs two executions plus two more at
  verification (§4.3). Budgets are hard: the search stops mid-stage if
  it must, and the verdict records which (§5).

## 3. The pattern language (shared with story sifting)

The matcher is the sifting note's matcher, reused without change of
semantics: normalize the ledger (R18-style untyped records gain
`type: "SETTLE"`, exactly as the note's adapter specifies), then
evaluate clauses as ordered event-sequence joins with variable binding
and `unless`-style negation — forbidden clauses are the note's
negation windows read at whole-ledger scope. Three consequences are
worth stating because feasibility depends on them:

1. **A match is a witness set, not a score.** Every matched clause
   names the ledger events that witness it (indices into the canonical
   ledger, whose SHA-256 digest the report carries). A verdict of
   FEASIBLE is therefore checkable by a third party with nothing but
   the ledger and the spec.
2. **A near-match is a clause vector.** For each cell, the matcher
   returns per-clause matched/failed plus, for failed temporal clauses,
   the slack of the nearest witness (how many years the closest
   candidate event missed its window). This vector is the raw material
   of gap attribution (§6) and of the surrogate (§4.4).
3. **Patterns are data.** A scenario spec is a file an owner can keep,
   diff, and re-run — the same discipline as the sifter's pattern
   files. The workcell ships no built-in scenarios; §10's examples are
   specimens, not a library.

## 4. Inverse search

### 4.1 Stage 1 — coarse grid

The full factorial of the declared axes at their declared values /
coarse steps, executed in both engines. Any cell whose two ledgers
differ by one byte is a parity failure: the study halts and reports
`ABORTED-PARITY` (§5.5) — a parity failure is an engine finding, and a
feasibility verdict built on divergent ledgers would be worthless.
Stage 1 output: the clause vector of every executed cell.

### 4.2 Stage 2 — adaptive refinement at the boundary

The feasibility boundary is where the verdict flips between adjacent
cells. Refinement spends the remaining budget there:

- A cell is **boundary-adjacent** if an executed neighbour (one axis
  step away) has a different clause vector. Refinement bisects numeric
  axes between boundary-adjacent cells and splits categorical axes by
  enumerating the untested values of the axis that most changes the
  clause vector across the boundary.
- A cell is **boundary-unresolved** if it is unexecuted and adjacent
  to an executed cell whose clause vector is a strict partial match
  (at least one clause matched, at least one failed). These cells are
  where a match could still be hiding; §5's verdicts are defined in
  terms of whether any remain when the budget ends.
- Refinement order is deterministic (§1.3): boundary cells are taken
  in axis-lexicographic order unless the surrogate (§4.4) reorders
  them; every reordering is logged with its reason.

### 4.3 Stage 3 — exact verification

Every cell the search believes matches is re-executed from a clean
state in both engines, and the pattern is matched against the two
fresh ledgers. Only a cell that matches twice, on byte-identical
ledgers, is a feasible cell. The **feasible region** reported is the
set of verified cells, described as per-axis ranges over that set —
never as a surrogate-interpolated volume (§4.4). If stage 3 empties
the candidate set (a stage-1/2 match that does not reproduce), the
study reports the fact and continues searching; a non-reproducing
match is treated as an engine defect sighting and named in the report.

### 4.4 The surrogate: sampler, never witness

A surrogate model (gradient-boosted trees over cell features → the
clause vector, or any regressor the implementation slice justifies)
is trained on the study's own completed cells and proposes which
boundary-unresolved cells to execute next. Its rules are absolute:

- Surrogate output influences **sampling order only**. It is never
  evidence, never appears in a report as a probability of feasibility,
  and never substitutes for an execution.
- A region the surrogate calls hopeless still owes the verdict its
  boundary-unresolved accounting (§5.3): cells are only discharged by
  execution or by budget exhaustion, not by prediction.
- Training data is the study's own runs. Cross-study learning lives
  in the gap registry (§7), where it is human-readable, not in a
  model that silently carries one scenario's biases into another's.

This is the percolation lesson from the research survey applied as
method: the interesting structure of a parameter space is its
threshold, and the budget belongs at the threshold — the surrogate is
how the search finds the threshold cheaply, the engines are how it
proves anything there.

## 5. Verdicts

A study ends in exactly one verdict. Assertion tier = evidence tier:
each verdict names the evidence that entitles it.

### 5.1 FEASIBLE

At least one cell verified under §4.3 against the **baseline**
catalogs. The report names the cell(s), the feasible region, and the
witness sets. This is the only verdict that says "the model, as
landed, produces your history."

### 5.2 FEASIBLE-WITH-BREAKTHROUGHS

No baseline cell matches, but at least one cell verifies against a
sandboxed catalog (§8) whose delta from baseline is exactly the
candidate set. The verdict is inseparable from its candidate list:
remove the candidates and the verdict reverts to whatever the
baseline search found. Candidates are never reported as findings
about the baseline model.

### 5.3 INFEASIBLE-IN-SPACE

The declared search space was exhausted at the declared resolution:
every cell of the final (post-refinement) grid executed, no verified
match, and no boundary-unresolved cell remains. Nearest misses are
mandatory (§6) — this verdict without its nearest misses is
non-conformant, because "infeasible" that cannot show how close it
came is an assertion, not a result. The verdict is always scoped: it
says the scenario is infeasible **in the declared space at the
declared resolution under the landed engines**, and says so in those
words in the report.

### 5.4 UNDECIDED

The study cannot honestly reach another verdict. Enumerated reasons,
exactly one of which is named:

- `budget-boundary` — budget exhausted with boundary-unresolved cells
  remaining.
- `no-gradient` — budget exhausted, no strict partial match anywhere,
  grid not fully executed: the space gave the search nothing to climb.
- `vocabulary-pending` — the pattern references events no landed
  engine emits (today: the R28 design's `TECH_LOST` /
  `REMNANT_LOST` / recovery-cause vocabulary, pending the R28
  implementation). Stage 0 detects this before any execution; the
  study is well-formed and becomes runnable when the layer lands.
- `sandbox-unavailable` — the breakthrough loop (§8) needs a catalog
  the host engine cannot be pointed at (§8.2), so closure cannot be
  tested.
- `parity-halt` — see §5.5.

### 5.5 ABORTED-PARITY (a halt, not a verdict)

If any cell's Go and Python ledgers diverge, the study stops, reports
the divergent cell and both digests, and ends without a verdict. The
report's verdict field reads UNDECIDED with reason `parity-halt`, and
the study may not resume until the divergence is resolved upstream —
the workcell does not route around an engine disagreement.

## 6. Gap attribution

### 6.1 Nearest misses

For every executed cell the matcher yields a clause vector (§3).
Distance from the target is lexicographic: (number of failed required
clauses, number of violated forbidden clauses, total temporal slack
of nearest witnesses, aggregate shortfall). The **nearest-miss set**
is the Pareto frontier of executed cells under that ordering,
reported up to five cells, each with its full clause vector. Gap
attribution is performed on the nearest-miss set, not on the average
cell: the gaps that matter are the ones standing between the owner
and the closest almost-histories.

### 6.2 Blocking facts: two kinds, honestly distinguished

For each failed clause in a nearest-miss cell, attribution names one
of:

- **EVENT** — a ledger event that terminated the possibility: the
  subject's `EXPIRE` (with its `cause`), a `REFUSE` (with its
  `reason`), a `DEPEND_LOST` that began the cascade, a `TECH_LOST`
  that removed the needed node. Cited by ledger digest and event
  index. This is the strong form: the ledger itself shows the door
  closing.
- **ABSENCE** — the clause's event never occurred because an enabling
  precondition never held (a node never unlocked, a launch never
  attempted, a polity never founded). Attribution names the enabling
  rule from the host engine's landed design and cites the last state
  change bearing on it. ABSENCE attributions are labelled DERIVED:
  they are deductions from the engine's rules plus the ledger, not
  ledger quotations, and the report keeps the two kinds visibly
  distinct.

### 6.3 Classification

Every gap is classified into exactly one primary class (a cross-tag
is permitted where the mechanism genuinely straddles):

| Class | Blocking facts (primary) |
|---|---|
| `technology` | a node never unlocked (tier access, prerequisite, cost); `TECH_LOST` cause `upkeep` / `vault` / `fab`; a payload or profile capability gate (admission, viability) |
| `culture` | drift-driven divergence: `SCHISM` / `SECEDE` with drift cause; `REFUSE` reason `drift` or `relations`; `TECH_LOST` cause `population` (the Henrich mechanism: too few people to hold the knowledge — cross-tag `technology`) |
| `religion-belief` | `BELIEF_FORK`; `REFUSE` reason `belief`; `REJECTED` belief-incompatible; an adoption ceiling (R25 §4 transplant) never cleared |
| `politics` | `REFUSE` reason `political` or `export-control`; a secession that never fired (`POLITY_FOUNDED` ABSENCE); membership/turnover facts (R27 §3.4); authorization gates |
| `economics-resources` | `EXPIRE` cause `supplier-loss` or `starvation` or `overshoot`; `DEPEND_LOST` cascades; stock/capacity gates; launch stock-cost gates (R25 §2) |
| `physics-geometry` | `EXPIRE` cause `lifetime` (time itself); arrival after horizon; leg infeasibility (range, Δv in the Sol engine); travel time exceeding a temporal constraint |

The mapping is part of this design, not of the implementation's
discretion: two studies that hit the same blocking fact must file
the same class, or the registry (§7) cannot accumulate.

## 7. The gap registry

Gaps recur across scenarios, and the recurrence is the owner's
research agenda in embryo. The registry is a single append-only JSON
document (format in `feasibility.json`, `gap_registry`) with one
entry per distinct gap signature:

- `signature` — the tuple (class, blocking event, cause/reason,
  target node/package/polity fact) that makes two gaps "the same
  gap". Signatures are computed from the attribution, never assigned
  by hand.
- `studies[]` — every study that filed this signature, with its
  scenario id and verdict.
- `count` — derived: `len(studies)`.
- `status` — `open`, `closed-by-region` (a later study found the gap
  was a parameter-region artefact), or `closed-by-breakthrough`
  (names the candidate, its tier, and the study that verified
  closure — in a sandbox; closure in the registry never implies the
  baseline catalog changed, §8.4).
- `first_seen` / `last_seen` — study ids, in filing order.

A study files its gaps at closeout, whether or not its verdict was
FEASIBLE: a feasible study files the gaps of its nearest misses too,
because the boundary it found is where the next scenario will press.
The registry lives with the workcell (in-repo, under `r29/` when
implemented) — it is a research artifact, public-safe by construction
(it contains ledger facts and catalog ids, never scenario
`description` text unless the owner files it).

## 8. The breakthrough loop

### 8.1 Candidates are catalog entries, in the landed formats

For each gap the loop may propose candidates — and only in these
forms, which are the forms the engines already read:

- **Technology** — a tech-tree node in `profiles.json` format
  (`id`, `tier` T1/T2/T3, `class`, `prerequisites`,
  `cost_research_points`, `effects`), or a breakthrough toggle in
  `breakthroughs[]` format (`id`, `name`, `class`, `changes`,
  `anchor`). Plausibility uses R23's landed `class` labels exactly:
  `NEAR-TERM`, `SPECULATIVE`, `FICTIONAL` — the owner's "hypothetical
  or even imaginary" is `SPECULATIVE` and `FICTIONAL` respectively,
  and `FICTIONAL` is a respectable label here, not an apology:
  `legacy-ftl` and `inertial-damping` already carry it.
- **Culture** — a meme package declaration (R25 §4 form) or a
  drift-model parameter variant.
- **Religion-belief** — a belief or normative package declaration
  (civ.json belief/normative form, R26 §6 semantics).
- **Politics** — a polity trait value or trait in `polities.json`
  form, or a posture variant.
- **Economics-resources** — a resource entry or production parameter
  in civ.json form, or an economic-posture variant.
- **Physics-geometry** — a propulsion profile in `profiles.json`
  format. This is the most suspect class and the design says so in
  the report template: a physics candidate asserts the universe
  works differently, and only `FICTIONAL`-labelled candidates may do
  so silently — a `NEAR-TERM` or `SPECULATIVE` physics candidate
  must carry an `anchor` to published work, as landed breakthroughs
  do.

Every candidate also carries the ASSUMED/NOVEL discipline of the
landed catalogs: constants it invents are marked ASSUMED, mechanisms
without published anchors are marked NOVEL. A candidate that cannot
be expressed in a landed format is not a candidate; it is a design
question, and it is filed as one (to the owning workcell's design
process, not into the study).

### 8.2 The sandbox

Candidates are inserted only into a **sandboxed catalog copy**: the
baseline catalog bytes plus the candidate delta, content-addressed
(SHA-256 of the sandbox catalog recorded in the report next to the
baseline digest). Baseline catalogs are never written by a study
(§11). The host engine is invoked against the sandbox copy; the
implementation slice must confirm, per engine, that the engine can
be pointed at an alternate catalog path (the R24 engine loads
`sol.json` at runtime; each engine's mechanism is an implementation
fact to verify, not an assumption of this design). Where no override
exists, the loop reports UNDECIDED `sandbox-unavailable` rather than
improvising one.

### 8.3 Closure and ablation

A candidate set **closes** a gap when a cell verifies (§4.3) against
the sandbox catalog and the previously failing clause is witnessed
in that cell's ledger. Closure is then ablated: the search re-runs
with each candidate removed singly, and the report names which
candidates are **load-bearing** (removal loses the match) and which
are passengers. A breakthrough that is not load-bearing is not
reported as needed — the owner's question is what would *need* to be
filled.

### 8.4 Side effects, and the road back to baseline

Closure is not the whole report. The sandbox catalog is also run
against a **reference DOE panel** — a named committed DOE (its
results file and digest recorded) — and every panel cell whose
headline outcomes change (settled/matured counts, EXPIRE-cause
histogram, pattern-relevant event counts) is listed as a side
effect. A breakthrough that fixes one scenario by quietly rewriting
twenty others is a different proposal than one that touches nothing
else, and the owner sees the difference. Promotion of a candidate
from a sandbox into a baseline catalog is **not** a workcell action:
it is a separate owner-gated catalog change through the normal
workcell process. The registry (§7) remembers the candidate; the
baseline does not move.

## 9. The study report

The report is the deliverable the owner reads, one JSON document plus
its rendering, with these fields (format in `feasibility.json`,
`report`):

- `study_id`, `scenario_id`, `spec_digest` (SHA-256 of the spec).
- `verdict` (+ `reason` when UNDECIDED) — §5's words, verbatim.
- `provenance` — repo head, engine identifiers, baseline catalog
  digests, sandbox digest if any, budget consumed
  (`cells_executed`, `executions`), wall-clock as information only.
- `feasible_region` — verified cells and per-axis ranges (§4.3);
  empty unless FEASIBLE / FEASIBLE-WITH-BREAKTHROUGHS.
- `binding_constraints` — ranked: the axes whose variation flips
  clause matches across the boundary, ranked by how many clause
  vectors they change. This is the answer to "what does this
  scenario actually turn on?"
- `gaps[]` — per §6: class, clause, blocking fact (kind EVENT /
  ABSENCE, event, cause/reason, ledger digest + index or enabling
  rule), nearest-miss cell.
- `breakthroughs[]` — per §8: candidate (full catalog entry), tier
  labels, load-bearing or passenger, side effects against the named
  reference panel.
- `nearest_misses[]` — up to five cells with clause vectors (§6.1).
- `registry_updates[]` — signatures filed or advanced by this study.
- `spec_notes` — disagreements between the owner's `description` and
  the formal target, and any stage-0 observations.
- `not_run[]` — everything the study did not do, named (axes held
  fixed, panels skipped, candidate classes disallowed by policy).

## 10. Worked examples

Two specimens: one executed by hand against committed results (the
format proven on real evidence), one specified end-to-end whose
honest verdict today demonstrates the verdict discipline.

### 10.1 By hand: "A seed ship that cannot land" — FEASIBLE-WITH-BREAKTHROUGHS

**Description (owner-style):** *A beam-sail seed ship reaches its
target system but cannot slow down. Does the colony ever exist?*

**Formal target (r23-expansion, R18 8-site fixture):**
`SETTLE{from: SOL, to: ?d}` with `count.min = 1`, in a cell with
payload `seed` and propulsion `beam-sail`; no forbidden clauses;
aggregates: none. Search space: the single axis that matters —
`breakthroughs.direct-panspermia ∈ {off, on}` — over the R23 slice-1
breakthrough arm's committed cells; budget trivially sufficient.

**Evidence (committed, R23 slice-1 DOE, `results.json` + RESULTS.md
"Breakthrough arm"):** without `directed-panspermia`, every seed ×
beam-sail delivery is a `FLYBY` — settled 0 (one ship additionally
lost to the failure draw). With it, settled **2** at both ranges
(3 delivery attempts: 2 settled, 1 `SHIP_LOST`); the paired delta
+2 is recorded in `results.json`.

**Verdict: FEASIBLE-WITH-BREAKTHROUGHS.** Baseline nearest miss: the
no-panspermia cell — failed clauses: the single SETTLE clause;
blocking fact: ABSENCE (the delivery mode never engages; enabling
rule: beam-sail has no deceleration and seed admission requires the
panspermia semantics change, R23 design §3/§7) — classified
`technology`. Candidate: `directed-panspermia`, landed breakthrough
format, class `SPECULATIVE`, tier T2-lineage — load-bearing by the
paired-cell ablation the DOE itself already is (the two cells differ
only in the toggle). Side effects on the reference panel (the same
DOE): confined to the seed × beam-sail cells; no other cell's
headline outcome changes. This study is acceptance case K1 (§13):
the implementation must reproduce this verdict from the spec alone.

### 10.2 Specified end-to-end: "The Long Silence" — UNDECIDED (vocabulary-pending)

**Description (owner-style):** *A colony at the end of a supply line
is cut off when its hub dies. It forgets much of what it knew, lives
small for centuries, and when contact resumes it climbs back —
recovering at least part of what it lost. It never dies.*

**Formal target (r25-civ, R25 Arm C hub-and-spoke fixture):**
subject `?s` = a spoke colony. Ordered clauses:

1. `DEPEND_LOST{colony: ?s, cause: supplier-expired}` — the severing.
2. `TECH_LOST{colony: ?s}` with `count.min = 2`, after clause 1 —
   the forgetting (aggregate cross-check:
   `regression.max_depth >= 2`).
3. `TECH_UNLOCK{colony: ?s, cause: recovery}`, after clause 2 —
   the climb back.

Forbidden: `EXPIRE{colony: ?s}` at any time. Aggregates:
`regression.duration_years >= 100`. Search space (per the R28
design's Arm A): spoke industry `stock_cap ∈ {2 yr, 5 yr}`, spoke
local industry fraction `{low, high}`, hub `Ts = 300`. Budget:
`max_cells 40, max_executions 200` (ample for a 4-cell grid plus
refinement; stated so the verdict's accounting is checkable).

**Stage 0 outcome today:** the pattern references `TECH_LOST` and
`cause = recovery`, which no landed engine emits — the R28 design
specifies them and its implementation is a separate in-flight
slice. Verdict: **UNDECIDED, reason `vocabulary-pending`**, reached
before any execution, exactly as §5.4 requires. The study is filed,
spec and all, and becomes runnable the day the R28 implementation
lands; nothing about the spec needs to change.

**Nearest-miss attribution against committed results (by hand):**
the closest landed history is R25 Arm C at Ts = 300: the severing
prefix exists in committed ledgers (hub expiry; cascade
`DEPEND_LOST` facts), but every spoke's story ends at
`EXPIRE{cause: supplier-loss}` — cascade size 7 of 7, EXPIRE causes
`{lifetime: 2, supplier-loss: 7}` in the committed RESULTS. Against
the target: clause 1's precondition occurs, clauses 2–3 are
inexpressible, and the forbidden clause is *violated* by the
subject's death. Blocking fact: EVENT — `EXPIRE{cause:
supplier-loss}`, classified `economics-resources` (the spoke's
life-support was import-dependent; R28's sustainment floor is
precisely the mechanism that could let a spoke shed load instead of
dying, which is why this study and that design belong to the same
question). Candidate exploration is correctly deferred: proposing a
breakthrough against a vocabulary that does not yet exist would be
assertion without evidence. When R28 lands, this study's search
space is R28's Arm A grid, and its verdict — whichever of FEASIBLE /
INFEASIBLE-IN-SPACE / FEASIBLE-WITH-BREAKTHROUGHS it earns — will be
the first real measurement of whether the model's colonies can
survive their dark ages.

## 11. Safety and reduction

- The workcell **only reads** engines and baseline catalogs. Its
  writes are confined to its study directory: spec copies, run
  ledgers, the report, sandbox catalogs, registry filings.
- A study can never mutate baseline state: there is no code path in
  this design from a study artifact to a baseline catalog write;
  promotion is a separate owner-gated process (§8.4).
- Reduction statement: with no study running, nothing in the landed
  repos changes — this design adds files under `r29/` only, and the
  future implementation must likewise leave every landed results
  file byte-identical (its acceptance includes re-running one
  committed DOE per host engine and matching digests).
- Execution venue: public free GitHub Actions runners, per standing
  RDTE policy; no agent dispatch for direct runs; private repos run
  zero Actions for this workcell.
- Public-metadata rule: study artifacts that enter the public repo
  carry no private coordination coordinates; provenance (§9) names
  public heads and digests only.

## 12. Grounding

| Mechanism | Tier | Anchor |
|---|---|---|
| Inverse problem over a forward simulator; staged DOE | PUBLISHED | classical design of experiments (Box et al.); every landed workcell's DOE practice |
| Feasibility boundary / threshold as the object of search | PUBLISHED | percolation framing, Landis 1998; Carroll-Nellenback et al. 2019 (research survey, 2026-12-18) |
| Surrogate/emulator-guided sampling | PUBLISHED | Sacks et al. 1989, design of computer experiments; emulator practice since |
| Gap analysis as "which clause blocked the match" | PUBLISHED | Felt/Winnow *whyNot* debugging; Fabula `why_not` (sifting note §1 — methodology only, licences as recorded there) |
| Ablation to name load-bearing candidates | PUBLISHED | standard ablation practice in model analysis |
| Pattern formalism shared with sifting | DERIVED | the sifting note's formalism, read in the inverse direction |
| Nearest-miss Pareto over clause vectors | DERIVED | the landed DOEs' paired-delta practice, generalized from pairs to a frontier |
| Verdict algebra (§5), gap classes (§6.3), registry signatures (§7) | NOVEL | no published settlement model ships a feasibility workcell; stated as this project's extension |

## 13. Acceptance DOE for the implementation (known-answer studies)

The future implementation slice proves itself against four studies
whose answers are already known by hand (sized in `feasibility.json`,
`doe`):

- **K1** — §10.1's panspermia study, from its spec alone, must
  return FEASIBLE-WITH-BREAKTHROUGHS with `directed-panspermia`
  load-bearing.
- **K2** — a trivially feasible study (the R18 reference cell:
  branching / 11 ly / 2 c / maturation 15 / interval 5, target
  `settled_count >= 6` by 2470 — the §6.5 acceptance cell of R23)
  must return FEASIBLE naming that cell.
- **K3** — an impossible study (target `SETTLE` at any site by 2401
  under `chem-ion` on the R18 fixture — 11 ly at 10⁻⁴ c is 110,000
  years; full grid at declared budget) must return
  INFEASIBLE-IN-SPACE with nearest misses reported.
- **K4** — §10.2's Long Silence spec must return UNDECIDED
  `vocabulary-pending` while the R28 implementation is unlanded,
  and must become runnable, unchanged, once it lands.

## 14. NOT_IN_SCOPE / deferred / open questions

NOT_IN_SCOPE: engine changes of any kind; catalog promotion (§8.4);
cross-engine composed scenarios (§1.2); narrative rendering of
reports (the report is data; rendering belongs to the viewer line);
learning across studies except through the registry (§4.4);
scenarios whose target is another scenario's report (meta-studies).

Open questions for the owner:

1. **Registry custody.** In-repo under `r29/` (public, research
   artifact) as designed, or accumulated privately and projected?
   The design recommends in-repo: signatures contain no owner text.
2. **Re-run on landing.** Should `vocabulary-pending` studies
   auto-queue for execution when the missing layer lands (the
   pattern this project already uses for pre-authorized work), or
   wait for an owner tap per study? §10.2 is the test case.
3. **Physics candidates.** §8.1 permits a `FICTIONAL` propulsion
   profile to close a physics-geometry gap. If the owner would
   rather physics gaps be reported but never closed by candidate,
   the loop's `classes_allowed` policy field already expresses that;
   the default in this design is to allow, labelled.
4. **Ablation depth.** Single-candidate ablation is specified;
   pairwise ablation (which *pairs* are jointly load-bearing) costs
   quadratically more executions. Deferred unless a study shows
   single ablation misleading.

## 15. feasibility.json — schema

`feasibility.json` (schema `public.world-systems.r29.feasibility.v1`)
is the machine-readable half of this design: the pattern vocabulary
with sources, the spec schema, the verdict and gap-class tables, the
search and surrogate rules, the registry and report formats, the two
worked-example specs, and the acceptance DOE. `validate_feasibility.py`
checks the catalog against this README and against the landed
catalogs it cites (R23 `profiles.json`, R25 `civ.json`, R26
`carriers.json`, R27 `polities.json`, R28 `regression.json`): every
vocabulary event resolves to a landed source, every filter enum
matches its landed enum, the worked examples validate against the
spec schema, and the acceptance arithmetic holds.
