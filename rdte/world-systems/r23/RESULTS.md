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
  transmission semantics for TECH_SEND/TECH_RECEIVE. **Superseded by
  slice 3 below.**
- Viewer integration (§8) and data bundle v2.
- NASA geometry for the technology layer (R17/R19 lineage).
- `local_cost_modifiers` — fails closed (the R18 fixture geometry
  carries no R20/R21 envelope fields to key conditions on).
- Relativistic-cruise, sleeper and cyborg DOE cells (profiles and
  tech interactions implemented and unit-tested; no DOE cells yet).

---

# Slice 3 — the meme payload (§3.6) and ship-borne carriage (2026-12-18)

Implements §3.6 in both engines (Go + Python oracle, byte-identical
ledgers) plus a second carrier directed by the owner mid-slice
("Won't memes also arrive with the ships/cargo/people?"). DOE:
`doe3.py`, 11 cells / 22 parity executions, committed as
`results-meme.json` (schema `public.world-systems.r23-doe.v3`,
status R23_DOE_V3_PASS).

## The two-carrier model (stated explicitly)

- **Transmission** = light-speed (exactly c), capability-gated,
  rejection possible: a colony broadcasts a package to a target; the
  signal arrives after distance/c years; the receiver adopts iff the
  deterministic receiver-capability draw passes
  (`capability_u(seed, receiver) < receiver_capability`), else the
  pair is REJECTED with the gate named and never retried by that
  transmitter. Adoption completes `maturation_years` after arrival —
  the design's adoption lag; in meme-as-payload mode the ADOPT *is*
  the founding (the colony record is created at adoption, arrived =
  receive year, mature = adopt year, parent = transmitter).
- **Carriage** = ship-speed, intrinsic adoption, drift-stamped at
  founding: on every physical SETTLE, the daughter colony inherits
  the launching colony's currently held meme set — no capability
  gate, no ADOPT/REJECTED; the founders ARE the carriers. Carriage
  is recorded in the SETTLE event's fields (`meme_package`,
  `meme_variant`) and in the colony's `memes[]` holding, whose
  variant id and issuer stamp follow R25 §4's model (root variant
  `<package>@<origin-system-id>`; the issuer stamp names the colony
  that issued the *variant* — the origin system for the root variant —
  and carriage preserves the variant, and with it the issuer stamp,
  rather than re-stamping at each founding) so the R25 belief arm can
  consume it without rework.
  Data/genome-vault-style physical carriage is the same mechanism —
  carriage is carriage, whether the carrier is people or media — and
  has no separate mechanics.

New scenario inputs (all optional; absent = machinery fully inert):
`meme_package` (package id; defaults to `"meme"` for the meme
payload; declaring it beside a physical payload activates the
overlay), `meme_carriers` (subset of `transmission`/`carriage`;
defaults: transmission only for the meme payload, both for the
overlay), `receiver_capability` (float in [0,1], default 1.0).

## Hard gates (all PASS, re-run at this head)

- §6.5 acceptance cell byte-exact; slice-1 `results.json` and
  slice-2 `results-v2.json` regenerate byte-for-byte with the meme
  machinery unused (carriage with no package declared emits no new
  fields — the acceptance cell's SETTLE events are unchanged).
- R25 gate: nothing under `r25/` changed. R25 carries its own engine
  copy; its harness (`r25/doe.py`, run at this head) still reproduces
  `r23/results-v2.json` through its civ-off path byte-for-byte and
  its own `r25/results.json` byte-for-byte (R25_DOE_PASS).

## DOE cells and findings

Meme-only cells (branching, maturation 15, interval 5, start 2400):

| cell | settled | ADOPT | REJECTED | full spread |
|---|---|---|---|---|
| meme-r11-e2470-fdefault | 6 | 6 | 0 | 2476 |
| meme-r25-e2470-f1 | 7 | 7 | 0 | 2461 |
| meme-r25-e2900-f1 | 7 | 7 | 0 | 2461 |
| meme-r25-e2900-f0 | 0 | 0 | 6 | — |
| meme-r25-e2900-f05 | 4 | 4 | 10 | 2461 |
| meme-r25-e2900-central-f1 | 6 | 6 | 0 | 2461 |

1. **Paired speed comparison (same fixture, range 25, end 2900).**
   Meme (f = 1) and robotic × legacy-ftl 2c both settle all 7
   systems. The broadcast finishes *later*: meme full spread 2461 vs
   physical full settlement 2428; at G, meme RECEIVE 2446 / ready
   2461 vs ship arrival 2428 / ready 2435.5. At the paired cell's
   fictional 2c each meme hop pays distance/c + a 15 yr adoption lag
   while the ship pays distance/2c + 7.5 yr — transmission's edge is
   not raw speed under FTL ships; it is that no ship, no failure
   draw and no physical maturation at the destination are needed,
   and in meme mode the adoption itself founds the colony.
2. **The capability gate is a property of the receiver.** The draw is
   keyed by receiver system (seeded per §6.3/§10.4 construction), so
   a system that rejects one transmitter rejects all — re-transmission
   never re-rolls the gate. Measured: f = 0 settles 0 from 6
   transmissions, 6 REJECTED, zero retries (a rejected pair is
   terminal for that transmitter). At f = 0.5, seed 0: B, C, E, F
   adopt; A, D, G never settle despite 14 transmissions (10
   REJECTED) — a measured zero, not a sampling gap.
3. **Topology binds the broadcast exactly as it binds ships.** At
   range 11 the default-capability cell settles 6: E is unreachable
   (nearest settled neighbour 22.36 ly away). Central-only
   (branching off) at range 25 settles 6 vs branching's 7 — G, 31 ly
   from the origin, needs a relay colony.
4. **Re-transmission chains exist and are required for the frontier.**
   The branching f = 1 ledger contains second-generation adoptions
   (transmitter ≠ origin), e.g. A→G ADOPT at 2461 (A itself adopted
   at 2425): the full event list is committed in `results-meme.json`
   as `chain_ledger`.
5. **Adoption can complete after the horizon.** The ADOPT is emitted
   at the RECEIVE step with its completion year; in the range-11 /
   end-2470 cell, G's adoption completes at 2476 — the same
   convention as physical SETTLE (founding recorded at departure,
   maturation may exceed `end_year`; the colony counts settled,
   matured only when its mature year ≤ end).

Two-carrier arms (robotic × legacy-ftl 2c, range 25, end 2900,
package `meme`; all arms settle the identical 7 systems as the
physical comparison cell):

| arm | holding | full spread | TRANSMIT | carriage foundings |
|---|---|---|---|---|
| carriage-only | 8/8 | 2428 | 0 | 7 |
| transmission-only | 8/8 | 2471 | 26 | 0 |
| both | 8/8 | 2428 | 0 | 7 |

6. **Carriage outruns transmission on this fixture** (2428 = the
   last ship arrival; adoption is intrinsic), while transmission-only
   still completes full spread (2471) — G converts last, via A's
   re-broadcast (A transmits to G five times from 2435 before the
   first signal arrives at 2456; adoption at 2471). Repeat broadcasts
   to a not-yet-holding colony are the transmission carrier's normal
   state (26 TRANSMITs for 7 adoptions).
7. **With both carriers on, transmission is structurally idle**
   (0 TRANSMITs): every founder already carries the package, so no
   transmission target ever exists. A measured zero with a cause,
   not an assumption — the second carrier only does work when
   carriage is off or a colony is founded by a non-holder.

## Chronicle unblocking check (story-sifting pattern 11)

The story-sifting note marked "the-message-that-founded-a-colony"
GAP because no TRANSMIT/RECEIVE/ADOPT/REJECTED events existed. On
the committed `chain_ledger` (cell meme-r25-e2900-f1) the pattern's
prerequisites now all exist; worked match for colony A — founded by
a message, with no SETTLE or ship event anywhere in its history:

```json
{"type":"TRANSMIT","from":"SOL","to":"A","depart":2400,"package":"meme","variant":"meme@SOL"}
{"type":"RECEIVE","from":"SOL","to":"A","depart":2400,"arrive":2410,"package":"meme","variant":"meme@SOL"}
{"type":"ADOPT","from":"SOL","to":"A","depart":2400,"arrive":2410,"at":2425,"package":"meme","variant":"meme@SOL"}
```

and the REJECTED prerequisite is witnessed in cell
meme-r25-e2900-f0 (6 REJECTED events, gate `receiver-capability`).
No sifter is implemented in this slice — only the event vocabulary
the patterns consume.

## Interpretations recorded (design left these open; chosen, named)

1. **Capability draw keying:** one draw per receiver system,
   `capability_u(seed, receiver)` — capability is a property of the
   receiving culture/system, matching §3.6's "receiver capability";
   a consequence is finding 2 (rejection is unanimous across
   transmitters). Draw construction reuses the §6.3/§10.4
   FNV-1a-64 + splitmix64 family with key suffix `|receiver`.
2. **Rejection finality:** a (transmitter, target) pair that draws
   REJECTED is never retried by that transmitter (mirrors §3.6's
   per-pair reading); other transmitters may still try.
3. **ADOPT emission:** the ADOPT event is emitted in the RECEIVE
   step carrying its future completion year (`at`); the colony is
   created at adoption with arrived = receive year (mirrors SETTLE's
   depart-step emission with a future mature year).
4. **Target reservation:** a system with a transmission in flight is
   reserved against other transmitters until the signal resolves
   (mirrors ship reservation); the target set excludes systems
   already holding or already founded (meme mode).
5. **Variant model:** exactly one variant per package in this slice,
   the root `<package>@<origin-system-id>`; holdings record
   `{package, variant, issuer}` per R25 §4. BELIEF_FORK (drift-keyed
   variant creation) is R25 §4's, not implemented here.
6. **Carriage visibility:** carriage rides in the SETTLE event's
   fields rather than a dedicated event type (the founding IS the
   carriage act; a separate event would double-count foundings for
   the sifter patterns).
7. **Transmission targeting (overlay):** only existing, living,
   non-holding colonies are targeted — a signal cannot found a
   colony at an uncolonised system in overlay mode (that is the meme
   payload's own mode). Arrival at a since-expired target is
   REJECTED with gate `no-receiver`; arrival at an already-holding
   target is a bare RECEIVE.
8. **Shared clock (overlay):** a colony's ship launches and meme
   transmissions share the step-(5) greedy candidate order
   (depart, arrive, from, to; ship wins an exact tie) — one
   candidate executes per colony per step iteration, so a
   transmission can delay a ship by one scheduler iteration, never
   reorder settled outcomes (carrier arms settle identically to the
   physical control cell — gated in doe3).
9. **Fail-closed set (named, not improvised):** meme payload ×
   tech tree (any `tech_mode` ≠ off, or any `breakthroughs[]` —
   incl. the mind-uploading toggle: the §4 "person transmission"
   merge is a scenario the design leaves unspecified) → NOT_RUN;
   meme payload × Ts / λ overlays → NOT_RUN; `meme_package` beside
   the compat-only `legacy-unspecified` payload → error;
   `meme_carriers` with no package in play → error;
   `receiver_capability` outside [0,1] → error. The tech-off legacy
   path with the meme machinery unused is untouched.

## NOT_RUN / not implemented after slice 3

- R25 §4 belief arm (drift-stamped variants in anger, BELIEF_FORK,
  transplant ceiling) — **unblocked by this slice, not implemented**;
  it is the next slice.
- Meme × technology-tree composition and meme overlays (Ts, λ) —
  fail closed NOT_RUN per interpretation 9.
- Viewer integration (§8), chronicle/sifter implementation (the
  event prerequisites exist; the sifter itself is separate work).
- Relativistic-cruise, sleeper and cyborg DOE cells; NASA geometry
  for the technology layer; `local_cost_modifiers` — unchanged from
  slice 2.
