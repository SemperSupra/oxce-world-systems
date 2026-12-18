# R23 first-slice DOE — results

Executed per README §7: **68 scenario cells, 136 parity executions**
(Go engine `cmd/expansion` + independent Python oracle `oracle.py`).
Every cell: Go == Python (parsed-JSON equality). Full per-cell rows,
ledger digests and paired deltas are in `results.json`
(schema `public.world-systems.r23-doe.v1`, status `R23_DOE_PASS`);
`doe.py` regenerates it and fails closed on any parity or acceptance
failure. Fixture: R18 fictional geometry; branching; maturation 15 yr;
2400–2470.

## Acceptance (README §6.5) — PASS

The control-reference cell (legacy-ftl + legacy-unspecified, 2 c, 11 ly,
interval 5) reproduces the R18 ledger exactly: settled **6**, target G
arrival **2445.5**, canonical ledger digest identical to the R18 oracle's
output for the same scenario. Zero-range control settles 0.

## What the DOE shows

**The horizon is the story.** The fixture's shortest leg is 10 ly and the
window is 70 years, so subluminal profiles mostly cannot arrive at all:

- `legacy-ftl` (2 c, control): settles 5–7 per cell depending on payload
  (seed's +20 yr raising floor costs matured counts: 3–5).
- `fusion-torch` (0.05 c): settles **0 in all 12 core cells** — an 11 ly
  leg takes 224.75 yr, far past the horizon. This is worked example E at
  DOE scale: at realistic-speculative cruise speeds, this star field is
  empty within a human lifetime.
- `one-g-flip` (0.5 c cap): works only where the payload cruise cap does
  not bind it down. Seed and robotic (cap 0.99 c) ride at the full 0.5 c
  and settle 3–6; **generation is D1-derived to 0.1 c and settles 0** —
  the payload, not the drive, is the binding constraint.

**Lifetime/failure overlay (24 cells): all paired deltas are 0**, and the
receipts show why, cell by cell: Ts = 300 yr cannot bind inside a 70 yr
horizon (no colony reaches age 300), and in the only λ-live cells
(one-g-flip × seed, λ = 0.001, transits 20–43 yr) all six deterministic
draws survive (worst case u = 0.962 vs p = 0.980; draws recomputed
from `oracle.py` for that cell's ledger). The mechanisms are
proven separately by unit tests (EXPIRE + re-settlement to generation 3
at Ts = 25; SHIP_LOST with reservation release and retry at λ = 1.0;
the zero-g context multiplier flipping a discriminating draw). Zero
delta here is a measured outcome, not an untested path.

**Breakthrough arm (6 cells):**

- seed × beam-sail: without `directed-panspermia` every delivery is a
  FLYBY (settled 0; one ship additionally lost to the λ draw). With it,
  settled **2** at both ranges (3 delivery attempts: 2 settled, 1 lost) —
  the named matrix flip, observed (paired delta +2 in `results.json`).
- generation × fusion-torch ± `artificial-gravity`: delta 0, but
  **unobservable in this fixture** — both cells are empty because no
  fusion leg arrives within the horizon, so the zero-g λ multiplier
  never engages. The flip is proven by the discriminating-draw unit
  test, not by this arm; recorded as a DOE-design limitation, not a
  no-effect finding.

## Interpretations recorded (resolved against the design text)

1. Core-grid legacy-ftl cells run at speed_c = 2 (the §6.5 reference
   speed); §7 does not restate a speed for the control.
2. Breakthrough-arm cells use λ = payload default (null), not 0: §7
   scopes "λ = 0" to the core grid explicitly. This is what makes the
   beam-sail arm's SHIP_LOST and the panspermia delta observable.
3. A causal clock is enforced: a launch never departs before the last
   processed happening (reservation release or EXPIRE). Without it, a
   colony could dispatch to a destination before a lost ship's
   scheduled arrival — i.e. before the loss could be known (§6.3).
   Legacy mode is unaffected (no happenings exist).
4. The failure draw is applied before flyby determination: a beam-sail
   ship lost en route emits SHIP_LOST, not FLYBY.
5. Robotic × beam-sail delivers via the ASSUMED magnetic-sail
   micro-variant (profiles.json beam-sail note); cyborg × beam-sail
   with mind-uploading is CONSTRAINED but has no delivery mode in the
   catalog, so it flies by.
6. Meme payload and tech-tree modes (`tech_mode != off`) fail closed
   as NOT_RUN in this slice (§7: slice 2, reviewed separately).

## NOT_RUN / not implemented in this slice

- Tech tree (§10): emergent/scheduled regimes, diffusion, jitter —
  `tech_mode=off` path only.
- Meme payload (§3.6) and its TRANSMIT/RECEIVE/ADOPT/REJECTED ledger.
- Relativistic-cruise, sleeper, cyborg propulsion/payload cells (engine
  supports the profiles; no DOE cells until slice 2). The travel-time
  function and worked examples A–E are unit-tested for all profiles.
- Viewer integration (§8) and data bundle v2.
- NASA geometry (R17/R19 lineage): this slice tests the technology
  layer on the fictional fixture only, per §7.

---

# R23 slice-2 DOE v2 — longer horizon + tech-tree modes

Executed per README §10 (tech tree) and the §10.6 paired-run protocol:
**29 scenario cells, 58 parity executions** (Go + Python, parsed-JSON
equality on every cell). Full rows, ledger digests, paired deltas and
readouts are in `results-v2.json` (schema
`public.world-systems.r23-doe.v2`, status `R23_DOE_V2_PASS`); `doe2.py`
regenerates it byte-for-byte and fails closed on any parity failure.
Slice-1 regression gate: `doe.py` still reproduces the committed
`results.json` exactly with `tech_mode=off`, and the §6.5 acceptance
cell still reproduces the R18 ledger (settled 6, G arrival 2445.5).
Fixture: R18 fictional geometry; branching; maturation 15 yr;
interval 5 yr; range 25 ly; start 2400; horizons 500 and 1000 yr
(`end_year` is a first-class cell parameter in both harnesses).

## Long horizon (arm A, 12 cells): realistic profiles now settle

- `fusion-torch` (0.05 c): settles **6 of 7 at 500 yr and all 7 at
  1000 yr** for every payload — target G (31 ly) arrives 3037–3064
  depending on payload. Slice 1's zero was a horizon artefact, as
  suspected: the 224.75 yr shortest leg simply needed a longer clock.
- `one-g-flip`: settles all 7 by 500 yr for every payload (G arrives
  2471–2725). The 1000 yr horizon changes nothing further (deltas 0):
  this fixture saturates.

## Lifetime/failure overlay at 1000 yr (arm B, 8 cells): both now bind

- λ (payload default) vs 0 for generation × fusion-torch: **−4 settled
  at Ts=100, −3 at Ts=300** (zero-g context multiplier included). The
  mechanism slice 1 could not observe is now the largest single effect
  in the DOE.
- Ts 100 vs 300 binds only when λ is live (−1 settled): with λ=0 the
  re-settlement machinery fully recovers within 1000 yr (delta 0).
- one-g-flip × seed: all deltas 0 — seed's default λ over 20–50 yr
  transits loses no ship in the deterministic draw stream, at either
  Ts. A measured zero, recorded as such.

## Paired tech (arm C, §10.6 protocol)

- **Emergent [T1,T2] vs off** (generation × fusion-torch, λ default):
  **+1 settled, front +10 ly** — the tree-on run reaches G (3254.25);
  the tree-off run never does. The emergent arm unlocks
  artificial-gravity itself en route, removing the zero-g λ penalty.
- **Scheduled artificial-gravity@2600 (origin) vs off**: identical
  headline outcome (+1 settled, front +10 ly, G at 3254.25) — pinning
  the one binding breakthrough by hand matches what emergence finds.
- **Scheduled ectogenesis@2600 vs off: −1 settled.** Ectogenesis only
  shortens maturation (×0.75); earlier launches shift the deterministic
  failure-draw stream (draws key on departure year) and the shifted
  stream loses one more ship. Recorded as a draw-coupling artefact of
  this fixture, not as evidence that ectogenesis harms expansion — the
  paired protocol reports the delta either way.
- **Tier comparison** (Ts=250): emergent [T1], [T1,T2] and [T1,T2,T3]
  all land at +1 settled vs off, with no further delta between tiers.
  In this fixture the T1 unlocks (closed-loop-ecosystem's λ halving)
  carry the whole effect; T2 additions and the T3 node
  (inertial-damping — the design's documented non-flip) change no
  outcome. A no-effect result for the higher tiers, reported per
  protocol, not omitted.

## Uneven development (arm D readout)

Robotic × one-g-flip, emergent [T1,T2], Ts=250, 1000 yr: 69
TECH_UNLOCK events and 32 diffusion (TECH_SEND/TECH_RECEIVE) events in
one ledger (`results-v2.json` readouts). Per-colony unlock years for
hibernation-torpor spread across emergent, transfer and inheritance
causes and across colony generations — e.g. in the tier-arm readout,
SOL unlocks it emergently at 2604.75, C receives it by transfer at
2625.75, F not until 3059.50. Two structural properties are visible:

- **Unlock times cluster at churn steps.** Accrual is evaluated only
  at scheduler steps (§10.3); when step activity pauses (all systems
  founded, no losses), research time effectively pauses with it, and
  the next step (here the Ts=250 expiry wave at 2650) releases a
  backlog of unlocks at a single timestamp.
- **Expiry pre-empts accrual at the same instant.** Processing order
  (§10.5) runs EXPIRE (step 2) before accrual (step 3): in arm D the
  origin's first colony reaches its 250-year expiry holding enough
  accrued points for an unlock and dies with them unspent. Per design,
  recorded as a finding about the step semantics.

## Interpretations recorded (resolved against the design text)

1. With `tech_mode` on, scenario `breakthroughs[]` are the origin
   colony's pre-unlocked set at `start_year` (the §10.5 flat-tree
   reading): no TECH_UNLOCK event is emitted for them, daughters
   inherit them, and all §6 derivations (viability, matrix, lag, λ)
   are evaluated **per colony** against that colony's own unlocked
   set. With the tree off, slice-1 scenario-global semantics are
   unchanged (regression-proven).
2. A "scheduler step" is one pass of the §10.5 order at the earliest
   pending happening time (ship release, TECH_RECEIVE arrival, EXPIRE,
   launch departure, or a future scheduled year). All arrivals at a
   step time are processed in (from, to, node) order before EXPIRE at
   that time; this reproduces slice-1's observable ordering exactly.
3. TECH_RECEIVE arrival = round6(send + distance / c), following the
   ledger's 6dp rounding discipline. A transfer addressed to a system
   with no unexpired colony at arrival is dropped with no event;
   TECH_SEND is emitted only to neighbours with an unexpired colony
   at send time.
4. Scheduled-scope decisions: `colony:<id>` validates against geometry
   site ids (a colony need not exist yet); an entry whose target is
   unsettled defers, whose target colony has expired voids with a
   SCHEDULED_VOID warning; `all-mature` snapshot eligibility is
   evaluated against the pinned year, and members expired or
   exclusivity-conflicted at application are skipped without warnings.
   Entries past `end_year` never apply.
5. `research_rate` overrides the §10.3 base rate (profiles.json
   engine_hooks: "override of base_rate"); the payload multiplier
   still applies. Jitter's `colony_id` is the colony's system id.
   Latent nodes are not research targets. `tech_tiers_enabled`
   omitted means all tiers enabled; an explicitly empty list enables
   none.
6. Colony records in tech-mode output carry `tech_unlocked[]` (sorted)
   and `research_accrued` (6dp); an expired colony's set, latents and
   accrual are cleared at EXPIRE, so its record shows the loss.
7. Validation tightening from the slice-2 independent review
   (LAND-WITH-FIXES, both items applied): a pre-unlocked
   `breakthroughs[]` set containing both members of the exclusive pair
   (longevity + mind-uploading) fails validation with the tree on —
   the flat-tree path may not bypass §10.3 exclusivity either; and
   non-empty `scheduled_unlocks` fail closed under every mode that
   does not consume them, including `tech_mode=off`, instead of being
   silently ignored.

## NOT_RUN / not implemented after slice 2

- Meme payload (§3.6) and its TRANSMIT/RECEIVE/ADOPT/REJECTED ledger —
  still fails closed. §10 diffusion reuses only its light-speed
  transmission semantics for TECH_SEND/TECH_RECEIVE.
- Viewer integration (§8) and data bundle v2.
- NASA geometry for the technology layer (R17/R19 lineage).
- `local_cost_modifiers` — fails closed (the R18 fixture geometry
  carries no R20/R21 envelope fields to key conditions on).
- Relativistic-cruise, sleeper and cyborg DOE cells (profiles and
  tech interactions implemented and unit-tested; no DOE cells yet).
