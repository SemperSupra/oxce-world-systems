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
