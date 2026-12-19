# R25 civilization layer (resources + drift) — implementation results

Status: **R25_DOE_PASS** — 18 cells / 36 parity executions, Go == Python on
every cell, `results.json` byte-reproducible across repeated runs.
Implemented: design §2 (resources + population) and §3 (drift + relations).
NOT_RUN by design of this slice: §4 belief arm (waits on the R23
meme-payload implementation) and its 4 DOE cells; warfare (§10 seam only).

Belief-arm extension (landed after the R23 meme-payload slice): design
§4 implemented in both engines; **R25_DOE_BELIEF_PASS** — Arm D's 4
cells / 8 parity executions in `results-belief.json` (a separate file;
the 18-cell `results.json` above is unchanged and is reproduced
byte-for-byte by the extension's harness as its hard gate). See the
belief-arm section at the end of this file.

## Hard gate — backward compatibility (PASS)

With `civ_mode` off the engines in this directory reproduce R23 slice-2
exactly:

- The §6.5 acceptance cell (legacy profile, branching, 11 ly, 2 c,
  maturation 15, interval 5, 2400–2470) reproduces settled 6, target G
  arrival 2445.5, canonical ledger digest identical to R18's own output.
- Regenerating slice-2's DOE with the r25 oracle/binary reproduces the
  committed `../r23/results-v2.json` **byte-for-byte** (all 29 cells, tech
  arms included). `doe.py` runs this regeneration as a gate before its own
  cells; EXPIRE carries no `cause` field in civ-off output.

## DOE design (design §8 minus Arm D)

18 cells: 2 mandatory controls + Arm A (resources on/off, 6) + Arm B
(drift ensemble, 6) + Arm C (constructed cascade, 4). Arm D (belief,
4 cells) is NOT_RUN; `results.json` records `belief_cells_not_run: 4`.

## Findings

### Controls

- `control-reference`: settled 6, G arrival 2445.5, digest == R18.
- `control-zero-range`: settled 0 (measured zero, as designed).

### Arm A — resources on/off (generation × fusion-torch, emergent [T1,T2])

- Resources bind. At 2900: settled 3 (off) → 2 (resources), matured −1.
  At 3400: settled 6 → 3, matured −3, colonies holding any unlock
  7 → 4, tech receives 23 → 16. The expansion is slower and sparser
  because a daughter must grow to the population gate (P ≥ 0.5K) and
  restock propellant + the 500-unit industry kit between launches.
- First successful founding departs at 2405 with resources off, at
  2604.750025 with resources on (+199.75 yr). Read carefully: the direct
  gate effect on the origin's first launch is a 0.0001-yr stock-sufficiency
  delay (see Arm C); the 199.75-yr figure is dominated by failure-draw
  re-keying — the §6.3 integer draw is keyed on (from, to, depart, arrive),
  fusion transits are ~205 yr at a per-year λ, so roughly a third of ships
  are lost, and shifted depart times re-key every draw (SHIP_LOST 5 → 7
  at 2900, 6 → 10 at 3400). The settled-count deficit is the combined
  effect of gated re-launch and draw re-keying; this DOE does not
  decompose the two.
- Nobody starves: EXPIRE causes are empty in every Arm A cell (measured
  zero). Branching colonies with fraction-1.0 life-support sites are
  self-sufficient; resources ration *expansion*, not survival, here.
- `A-res-seed-e3400` (seed payload, ai-childrearing pre-unlocked):
  settled 6 — the origin alone settles every in-range target (G is out of
  the origin's 25-ly reach), so the daughters' population gate never
  binds the count.
- `A-res-robotic-e3400`: settled 7 — the only Arm A cell to settle G.
  Robotic colonies are population-free (no population gate, no
  life-support consumption); only the stock gates apply, and branching
  chaining reaches G.

### Arm B — drift ensemble (civ full; Arm A base + drift rate)

- Political events have a rate threshold. At 2900: rates 0.5× and 1×
  produce **zero** SCHISM / SECEDE / REFUSE (measured zeros — maximum
  drift stays under the 0.6 schism threshold); 2× produces 2 / 2 / 2.
- At 3400: schisms 2 / 3 / 3 and secessions 2 / 3 / 3 for
  0.5× / 1× / 2×; refusals 0 / 5 / 13 — refusals scale superlinearly
  with drift rate (each secession and refusal worsens the relations
  field that gates further transfers and launches).
- Settlement is unchanged across rates (settled 3 everywhere, equal to
  Arm A resources at 3400): drift moves politics, not geometry.
- Unlock spread is identical across rates (419.49985 yr at 3400):
  research diffusion timing is set by geometry and inheritance in these
  cells, not by drift (drift gates transfer *activation* only past
  |ΔD| > 0.7, which binds on content, not on first-unlock years).

### Arm C — constructed cascade (central, legacy-ftl, spokes at LS 0.6)

- `C-ts300-cap2` and `C-ts300-cap5` (hub site lifetime 300 yr): the full
  constructed cascade fires. EXPIRE causes {lifetime: 2, supplier-loss: 7}
  — **cascade size 7: every spoke eventually dies naming supplier-loss**.
  The harness asserts structurally that every supplier-loss EXPIRE
  previously held a life-support DEPEND edge to the hub.
- The cascade is two-act, and the second act is emergent, not scripted:
  the origin expires at 2700 (lifetime); colony **A re-founds the hub
  site the same year** (SETTLE A→SOL, depart 2700, arrive 2705 — A's
  launch executes in step (6) of the very step whose step (2) expired
  the origin). The re-founded hub lives under the same per-site 300-yr
  lifetime and expires at 3005; the five remaining spokes then die of
  supplier-loss in a tight cluster (3085.5–3095.2). G and F die earlier
  (2749.99, 2792.09) — furthest out, their re-selection found no source
  (cap2 event detail: DEPEND_LOST causes supplier-expired 12,
  no-source 19; DECLINE causes supplier-loss 12, starvation 6;
  RECOVER 11 in cap2, 9 in cap5).
- Founding-stock size changes the path, not the outcome: cap5 shows
  fewer churn events (DEPEND_LOST 25 vs 31, DECLINE 16 vs 18) but the
  same cascade size 7 and the same two lifetime expiries.
- `C-tsNone-cap2` (no lifetime override): **zero expiries** (measured
  zero) but a living dependency market — DEPEND 21, DEPEND_LOST 21
  (all necessarily no-source: nothing expires), DECLINE 7, RECOVER 7.
  Without the guillotine, edges churn as surpluses fluctuate and every
  decline recovers.
- `C-tsNone-cap5`: the quiet cell — DEPEND 7 and nothing else (measured
  zeros for DECLINE, DEPEND_LOST, RECOVER, EXPIRE). Five-year founding
  stocks plus no lifetime limit make the network stable.
- First launch in every Arm C cell departs at 2400.0001, not 2400: the
  origin must first accumulate the propellant leg cost and the industry
  kit; the stock-sufficiency wake prices that at 0.0001 yr.

## Interpretations and integration fixes (recorded per DLE practice)

Design-level pins (fixed before implementation; both engines follow them):

- Origin colony founded at pop = K (the §2.4 P0 governs ship foundings;
  a P0 origin could never pass its own launch gate before the Arm C
  hub expiry — this pin is what makes Arm C constructible). Daughters
  at effP0 = min(P0_default, 0.1·P_launcher, P_launcher − p_min).
- Site defaults: origin site class `origin-scale`, others `substantial`;
  class `none` fractions are zeros. The civ.json propellant
  feedstock-minimum override is NOT applied (the fictional fixture has
  no envelope fields — same NOT_RUN character as R23's
  `local_cost_modifiers`, which remains fail-closed).
- (3b) import budget for a supplier is initialised lazily on its first
  dependent in the step, as max(0, prod − cons) × that dependent's dt +
  the supplier's post-(3a) stock; coverage is then drawn down in
  colony order.
- Relations kinship uses the §6(1) shared-parentage test (parent–child
  or shared parent), dropped when |ΔD| > 0.5. Contact pairs register on
  TECH_RECEIVE / SETTLE / TECH_SEND / DEPEND; a SETTLE contact's pair
  clock starts at the executing step time (== depart).
- §5's scheduled-unlock bloc rule is a no-op in this engine: scope
  `origin` already targets only the origin colony. Noted, not changed.
- Step (2) uses a per-site effective lifetime (civ site override when
  civ is on); the override is per **site**, so a re-founded colony at
  the hub site inherits it (Arm C's second lifetime EXPIRE at 3005).

Integration fixes (found by dual-implementation divergence during this
slice; both engines now implement the same rule):

- Step-time candidates with civ on include **all** civ-enumeration
  launch departs (not only the minimum — under force-advance the
  minimum can be filtered out and later departs were lost, skipping
  steps), the R23 best-launch depart, and future colony arrival times
  (a colony's first civ step is its arrival step; dependency formation
  at arrival depends on it).
- Wake knife-edge rule: a wake whose round6 value lands at or before
  the current ledger time fires one 6dp quantum (1e-6 yr) later; the
  decline-crossing wake (W3) is armed at P ≥ p_min, not only P > p_min.
- Coverage-scratch preservation: the (3b) coverage scratch is refreshed
  only on a step where the colony actually advances (dt > 0). Zeroing
  it on zero-dt repeat steps made the LS-exhaustion wake (W4) compute
  against zero coverage and fire a bump micro-step on every repeat —
  a Zeno churn that drove C-ts300-cap5 into the 1,000,000-iteration
  cap (Go truncated silently at year 2777) and polluted C-ts300-cap2
  (348 events pre-fix vs the correct 110 post-fix). Post-fix both
  cascade cells complete in well under a second with byte-identical
  ledgers. "Last step's coverage" in the W4 rule means the last
  advancing step's coverage.

## NOT_RUN

- ~~§4 belief arm and Arm D's 4 DOE cells~~ — landed as the extension
  below (it waited on the R23 meme-payload implementation, PR #13).
- R26 §6 normative-package mechanics (codification / enforcement /
  adherence states, REFUSE cause `normative`): R26 added those by
  design reference only; implementing them changes civ.json and is a
  separate slice.
- Meme payload in this engine: §4 uses §3.6 transmission semantics for
  belief packages; the meme *payload* (payload_profile "meme") still
  fails closed here as in R23.
- Warfare (design §10): seam only — the relations hostile band exists
  in the output data; no combat mechanics, events, or DOE.
- In-system application: civ is implemented on the interstellar fixture
  only; R24's Sol fixture does not consume civ.json in this slice.
- Viewer / chronicle (story-sifting) integration.
- `local_cost_modifiers` and the propellant feedstock-minimum override
  (see interpretations).

## Belief arm (§4) — extension results

Status: **R25_DOE_BELIEF_PASS** — 4 cells / 8 parity executions, Go ==
Python on every cell, `results-belief.json` byte-reproducible across
repeated runs. Implemented: design §4 entire — belief systems as meme
packages over the R23 §3.6 carrier semantics as landed in the meme
slice (PR #13): issuer-drift-stamped variants, per-colony holdings,
transmission + carriage spread, BELIEF_FORK at belief_schism (0.4)
carrying SCHISM cause `belief`, the §3.4 case 3 adoption gates, and
the §4 transplant ceiling at retention_drift_limit (0.8). All
thresholds come from civ.json; none were invented. No `r23/` files
were touched (this workcell carries its own engine copy), so the R23
meme results are unaffected by construction.

### Hard gates (PASS)

- Gate (a)+(b): `doe_belief.py` first re-runs the whole `doe.py`
  harness — which itself re-runs the R23 slice-2 byte-for-byte
  regeneration gate with civ off — and requires its output to equal
  the committed 18-cell `results.json` **byte-for-byte** with the
  belief machinery in place. Belief-off behavior is unchanged.
- Cross-check: the belief-off drift-on Arm D cell is scenario-identical
  to Arm B's B-r1-e3400; its ledger digest equals the committed one.
- The §6.5 acceptance cell and both controls are inside the doe.py
  gate above and still pass.

### DOE design (design §8 Arm D)

4 cells on the Arm A/B base (generation × fusion-torch, branching,
25 ly, emergent [T1,T2], civ full, 2400–3400): belief {off, on} ×
drift {drift_rate 0, drift_rate 0.002}. The on-cells declare one
package, `belief:aurora`, with retention defaults and both carriers.

### Findings

- **Drift is the fork switch.** Belief on + drift off: the package
  reaches all 4 settled systems by carriage and then nothing happens
  — BELIEF_FORK 0, SCHISM (belief) 0, REFUSE (adoption) 0, and
  TRANSMIT 0 (measured zero: carriage founds every colony already
  holding the root variant, so no transmission target ever exists).
  Issuer gaps stay 0 forever; the belief layer is exactly as quiet as
  the design predicts when cultures do not diverge.
- **Drift on: forks, schisms, secessions.** BELIEF_FORK 5: A, C and D
  each fork the root variant when their issuer gap reaches ≈0.4095;
  C and D fork a second time (`#2`) as the gap re-crosses 0.4 against
  the new stamp. SCHISM cause `belief` 3 — one per first fork, each
  fired at the fork because the issuer (SOL) still held the parent
  variant; the origin itself never forks (its root holding's gap is
  identically 0). SECEDE cause `belief` 2 (C, D): the belief schism
  crossed strictly earlier, then a secession condition fired — the
  §3.3 escalation path, exercised end to end.
- **Refusals.** REFUSE (adoption) reason `belief` 3 (§3.4 case 3a:
  colonies refusing each other's forked variants once sender gaps pass
  belief_tolerance 0.5), with 7 REJECTED gate `belief-incompatible`
  (the excess over 3 is in-flight signals, which are not recalled).
  Broadcast traffic is heavy — 413 TRANSMIT/RECEIVE pairs: holders of
  incompatible variants keep broadcasting on the §3.6 cadence until a
  pair refuses or the horizon ends. That volume is the cadence rule,
  not churn: no colony ever changes variant by broadcast (see
  interpretation 2).
- **Transplant ceiling: measured zero in Arm D.** No REFUSE reason
  `drift` from adoption and no REJECTED gate `retention-ceiling` in
  any cell. With carriage on, every colony is founded already holding
  a variant, so the ceiling's precondition (a non-holder receiving)
  never arises in this fixture. The ceiling path is exercised
  directly by the constructed probe in
  `test_oracle.py::test_transplant_ceiling` (transmission-only, fast
  drift: REFUSE reason `drift` once per pair, then REJECTED gate
  `retention-ceiling` for the in-flight remainder; the probe was
  parity-checked Go == Python during development).
- **Belief feeds back into tech and politics.** Settlement is
  unchanged (3 in both drift-on cells), but the drift-on belief-on
  ledger is not the belief-off ledger with belief events added: the
  §3.2 belief term moves relations targets (+0.2 same variant,
  −0.4 incompatible), which moves transfer refusals and contact
  dynamics — TECH_UNLOCK 18 vs 13, REFUSE (all causes) 11 vs 5,
  SECEDE 2 vs 3 against D-off-drift1. Belief is a coupled layer, not
  an annotation layer.

### Interpretations (belief arm)

1. Belief inputs are declared under the scenario `civ` object
   (`civ.belief_packages`, `civ.belief_carriers`), following the
   existing civ-override pattern; packages require civ_mode `full`.
   `receiver_capability` is the §3.6 input of the same name, top-level.
2. **No conversion by broadcast.** A held variant is never displaced
   by an incoming incompatible variant: §3.6's holding rule (adoption
   is for colonies holding no variant of the package) governs, and
   §3.4 case 3a specifies only the refusal branch — past
   belief_tolerance the colony refuses (REFUSE + REJECTED), below it
   the broadcast is received and not adopted. An early draft of this
   slice implemented conversion and produced variant ping-pong (100+
   forks, the root origin schisming at drift 0.0); the design's text
   does not support it, and the no-conversion reading reproduces the
   designed dynamics exactly.
3. The §4 transplant ceiling applies only to first rooting (receiver
   holds no variant of the package); holders are governed by case 3a
   alone (interpretation 2).
4. Gate order at adoption: (holders) case 3a → capability;
   (non-holders) ceiling → case 3b → capability. REFUSE is emitted
   before the REJECTED it rides alongside.
5. Rejected/refused pairs are terminal per (package, transmitter,
   receiver); REFUSE is emitted once per pair (the §3.4 case 2
   precedent), while REJECTED is recorded per signal — signals
   already in flight are not recalled (§3.6 bookkeeping).
6. "Origin" in §4's belief-SCHISM condition is read as the variant's
   **issuing colony**: the fork fires SCHISM cause `belief` iff the
   issuer of the parent variant is alive and still holds it. (In
   shallow chains the root-origin and founding-parent readings
   coincide; §4 defines everything in terms of the issuer.)
7. SECEDE cause: a belief schism crossed at a strictly earlier step
   takes the cause; same-step ties break drift, relations, belief
   (§3.3's stated order).
8. The §3.2 belief term is summed over packages (single-package
   scenarios, including all of Arm D, are unaffected by the choice).
9. New REJECTED gate strings for belief traffic: `retention-ceiling`
   (§4 ceiling), `belief-tolerance` (case 3b), `belief-incompatible`
   (case 3a); §3.6's `no-receiver` and `receiver-capability` are
   reused unchanged. Belief TRANSMIT/RECEIVE/ADOPT/REJECTED events
   carry `kind: "belief"` plus package/variant per §5.
10. Contact pull on a belief RECEIVE is applied before admission-gate
    evaluation (the receipt is the cause; gates evaluate the
    post-receipt state), mirroring the §3.1 tech-receive pull.
11. The fork rule is a state rule — difference ≥ belief_schism at
    (3g) evaluation time — not a latched crossing flag: a colony that
    adopts a variant whose issuer gap is already ≥ 0.4 (possible in
    (0.4, 0.8) via a re-broadcaster) forks at its first subsequent
    civ step; the transplant takes root only as a local fork. A W7
    wake (issuer-gap crossing, same isolation rate as W5) keeps the
    step grid honest for the crossing.
12. Belief transmissions depart at the end of step (6) launch
    selection, one per step; arrivals are processed in step (1)
    (§6 names belief processing at arrivals; the departure side
    follows the §3.6 cadence inside launch selection).
13. Carriage on SETTLE is recorded as a `belief` map field
    {package: variant} on the SETTLE event — the multi-package
    generalization of the meme slice's scalar meme_package /
    meme_variant fields; colony output `belief` records {variant,
    issuer, issuer_drift} per package (§1).

## Normative arm (R26 §6) — slice-4 extension results

Status: **R25_DOE_NORMATIVE_PASS** — 2 cells / 4 parity executions,
Go == Python on every cell, `results-normative.json`
byte-reproducible across repeated runs. Implemented: R26 §6 entire —
normative packages as the second meme subclass (`kind: normative`)
in this engine: declarations with codification / enforcement /
initial adherence / protects / forbids, the §6.2 adherence state
(transmission adoption at a₀ = codification, carriage inheritance,
the in-flight contact step), §6.3 forks with `text_version`, the
§6.4 gates (planetary protection; REFUSE reason `normative` over
§5's refused set {launch, transfer, adoption}), and the §6.5
relations reading. The §6.4.3 warfare restraint is a recorded seam
only — no mechanics, as designed. civ.json is amended exactly as
§6.4.2 lists (REFUSE `reason_enum` += `normative`, BELIEF_FORK
fields += `text_version`, ADOPT fields += `adherence`) plus the
`normative_model` record and the two §6 constants in `thresholds`,
cross-checked against r26/carriers.json by validate_civ.py check 8.
No `r23/` or `r26/` engine files were touched, so slices 1–3 are
unaffected by construction (and verified by regeneration, below).

### Placement (recorded)

§6's machinery touches two engines: the meme substrate lives in the
r23 engine (where R26 slices 1–3 landed), but §6.4.2's REFUSE
amendment names this workcell's civ.json, and BELIEF_FORK is this
engine's event. The slice is therefore implemented here, in the civ
engine, where the belief machinery §6 extends already runs with
byte-identical ledgers; the r23 engine's committed results are
untouched and regenerate byte-for-byte (gate (c) below). The
knowledge/gene/machine carriers of slices 1–3 remain r23-side; a
future unification of the two meme substrates is a design question,
not a slice-4 question.

### Hard gates (PASS)

- Gate (a): civ off reproduces the R23 slice-2 `results-v2.json`
  byte-for-byte — re-run inside `doe.py` on every DOE invocation
  (29 cells, R23_DOE_V2_PASS).
- Gate (b): `doe_normative.py` first re-runs `doe.py` and
  `doe_belief.py` and requires both outputs to equal the committed
  `results.json` (18 cells) and `results-belief.json` (4 cells)
  **byte-for-byte** with the normative machinery in place. No
  normative package declared ⇒ the machinery is inert.
- Gate (c): the R26 slices 1–3 DOEs regenerate byte-for-byte
  (`doe_carriers.py` 7 cells, `doe_genes.py` 28 cells,
  `doe_designs.py` 4 cells, all PASS against the r23 binary).

### DOE design (design §8 Arm E)

2 cells on a seed-payload scenario built for the §8 contrast: the
r16 geometry, branching, legacy-ftl at speed_c 2, emergent [T1,T2],
civ full with drift 0.002, every non-origin system `modest`
(K = 10000, so seed daughters clear the industry/launch gates), one
package — `norm:protection`, codification 0.3, enforcement
institutional, initial adherence 1.0, protecting **G**, the one
system reachable only from intermediate colonies (A at 21 ly, B at
11 ly; the origin is 31 ly away, past the 25 ly leg limit). Cells
differ only in the carrier mix: carriage-only vs transmission-only.

### Findings

- **The §8 contrast materializes exactly.** E-carriage: G is never
  settled (settled 6). A and B each refuse their own seed launch to
  G — REFUSE (launch, normative) 2, `from` = the refusing colony
  itself — because carriage founded them at adherence 1.0, at the
  gate threshold. E-transmission: G **is** settled (settled 7);
  REFUSE (launch, normative) is a measured zero, because no adopter
  ever reaches the threshold (below).
- **Carriage moves practice at full strength; transmission moves
  text at codification strength.** E-carriage adherence at horizon:
  1.0 at all 7 colonies; ADOPT events 0 and TRANSMIT (normative) 0
  — measured zeros: with carriage the only carrier, practice arrives
  by ship or not at all. E-transmission: 6 ADOPTs, every one at
  adherence exactly 0.3 = codification (the a₀ rule, no exceptions).
- **The contact step is visible in the ledger.** E-transmission
  adherence at horizon: A, C, D, E, F at 0.35 and B at 0.40 — a₀
  plus whole 0.05 steps (one in-flight duplicate for most adopters,
  two for B, whose extra step is the second signal that was already
  in flight when it adopted). 829 TRANSMIT/RECEIVE pairs carry the
  traffic; the step count is read off the final state, not fitted.
  Even fully stepped, adopters stay below the 0.5 gate — the design's
  point: a text alone, however often re-read, does not bind like a
  practiced norm does.
- **Forks carry the paper trail.** BELIEF_FORK 12 (carriage) / 6
  (transmission), every one with `text_version` = the parent variant
  id (codification 0.3 > 0). In E-carriage the second-generation
  forks record `text_version` values like `norm:protection@A` — the
  fork of a fork cites the local text it revises. Adherence survives
  forking unchanged (carriage cell: 1.0 everywhere after two fork
  generations).
- **Normative variants refuse like belief variants.** E-transmission
  REFUSE (adoption, belief) 8: after forks, colonies holding
  incompatible normative variants refuse each other's broadcasts past
  belief_tolerance (§3.4 case 3a over the normative holdings) — the
  §6.5 reading (a normative variant *is* a belief variant) exercised
  in the refusal path as well as the relations term.
- **The forbids paths are unit-probed, not DOE'd.** The Arm E
  package declares no `forbids` list, so the adoption/transfer
  content refusals are covered by constructed probes instead
  (`test_oracle.py::TestR26Normative`, mirrored in Go): a held
  `norm:guard` at adherence 1.0 forbidding `belief:aurora` produces
  REFUSE (adoption, normative) + REJECTED gate `normative-forbidden`
  and zero ADOPTs; forbidding a tech node produces REFUSE
  (transfer, normative) and the node never unlocks at the receiver.

### Interpretations (normative arm)

1. **Placement**: the whole §6 slice lives in the civ engine (see
   Placement above); scenario inputs are declared under the civ
   object (`civ.normative_packages`, `civ.normative_carriers`),
   following the belief-arm pattern (interpretation 1 there), and
   require civ_mode `full`.
2. **The contact step is a receive-side rule for in-flight signals.**
   §3.6 selection never targets a same-variant holder, so §6.2's
   "received transmission" step can only fire for a signal sent
   before the receiver adopted (or forked into) the sender's
   variant. The step target is the sender's adherence **at
   departure**, snapshotted on the signal — the transmission
   embodies the sender's practice as it was when sent.
3. **`text_version` = the parent variant id.** §6.3 names the field
   "the identifier of the codified text" without minting a separate
   text registry; the parent variant id is the only text identifier
   the ledger carries, and a fork's text is a revision of exactly
   that text.
4. **Planetary protection binds `seed` launches** — this engine's
   only panspermia delivery class (§6.4.1's "delivery (seed ships,
   panspermia packages)"). The gate is evaluated at launch
   selection, ahead of the population/stock gates, for any candidate
   whose destination is protected; the REFUSE is recorded once per
   (colony, destination) while the gate binds, and the marker clears
   if the gate stops applying (adherence below threshold or variant
   lost), mirroring the §3.4 case 1 flag lifecycle.
5. **The issuer's starting adherence is declared**
   (`initial_adherence`, default 1.0): §6.2's carriage rule reads a
   parent's adherence "at departure", and the origin is every root
   variant's first parent; the declaration supplies it rather than
   inventing a second constant.
6. **Forbids is checked ahead of the drift and relations gates** in
   both receive paths: a content refusal is a property of the
   receiver's commitments, not of the geometry — and it applies to
   normative adoptions through the same test as belief adoptions
   and tech transfers (one `norm_forbids` rule, three call sites).
   Standing mirrors the joined refusals: once per (package, sender)
   pair for adoptions (the belief pair rule), once per (node,
   sender) for transfers (the §3.4 case 2 rule).
7. **Enforcement mode is recorded, not mechanized.** §6.1 declares
   it; no §6 rule reads it. Its only named consumer is the §6.4.3
   warfare seam. Declarations fail closed without it (it is part of
   the declared package shape), but no behavior branches on it.
8. New REJECTED gate string for normative traffic:
   `normative-forbidden` (§6.4 content refusal); the drift gates
   reuse the belief arm's `retention-ceiling` / `belief-tolerance` /
   `belief-incompatible` unchanged. Normative TRANSMIT/RECEIVE/
   ADOPT/REJECTED events carry `kind: "normative"`; SETTLE gains a
   `normative` carriage map mirroring `belief`; colony output gains
   `normative` records {variant, issuer, issuer_drift, adherence}.

### NOT_RUN (normative arm)

- Adherence-weighted relations (§6.5's deferred weighting question,
  R26 §9): the term is unweighted, as designed for this slice.
- Encounters between a normative package and R27 polities (per-polity
  adherence, posture interactions): the Sol engine carries no
  normative machinery; unifying the two engines' meme substrates is
  undesigned.
- Viewer/chronicle integration of `results-normative.json`:
  NOT_RUN, as for the other arms.
