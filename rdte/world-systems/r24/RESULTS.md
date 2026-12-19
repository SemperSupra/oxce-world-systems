# R24 first slice — results

Status: **R24_DOE_PASS** — 36 cells, 72 parity executions (Go engine
`cmd/sol` + independent Python oracle `oracle.py`), every cell Go == Python
on the full parsed ledger. `results.json` is byte-reproducible
(SHA-256 `2b42c98b4dc2a2bd80ee23629b6361a826f09c3b847cf81153a7631c2b85d1bc`,
regenerated and compared twice locally; CI replays and compares against the
committed file). Control gate: the T1/chem cell settles exactly
{moon, mars} with Mars never matured.

All runs: payload `generation`, start 2025, seed 0, tech_mode emergent
unless the cell says otherwise. Implementation-pinned ASSUMED constants
(node costs, accrual rates, profile delta-v capabilities, aerocapture
penalty, leg overrides) live in `model.json`, each with its basis.

## Findings

1. **Tier posture is the story.** T1-only settles 2 bodies (Moon, Mars) at
   every horizon and matures 1 — Mars is an expedition that never becomes a
   settlement, exactly the design's expected T1 stall. T1+T2 settles
   6 / 8 / 9 bodies by 2100 / 2150 / 2200 and matures 6 by 2150. **T3 changes
   nothing by 2200** (T1+T2+T3 ≡ T1+T2 in all 18 main cells): at the pinned
   accrual rates `fusion-propulsion` unlocks at Earth around 2265, after
   every horizon. Reported as a no-effect finding, not omitted
   (R23 §10.6 discipline).
2. **The 2130 maturation wave.** Earth's emergent unlock sequence —
   orbital-refuelling 2040, in-space-construction 2060, isru-propellant
   2080, aerocapture-routine 2105, closed-loop-eclss 2130 — ends with eclss
   diffusing at light-lag (minutes) to every settled colony, maturing all
   beyond-Moon colonies the same year. Mars and the Moon satisfy their
   breakaway sets and become origins in 2130.
3. **The outer system is reached early and matures late.** Callisto
   (2043), Ganymede (2045), Ceres (2048) and Titan (2050) are settled as
   expeditions decades before they can mature; Titan and Triton never
   mature by 2200 because `fission-power-scale` lands at Earth around
   2225. First-settlement years flatter the expansion; maturation is the
   binding constraint, and it is technological, not propulsive.
4. **Mars windows: strict beats relaxed at the first opportunity.** The
   window-relaxed Mars arrival (2028.064) is 0.219 yr *later* than strict
   (2027.845) in all three tier sets: the window wait from the 2027
   readiness point is ~0.14 yr, the ASSUMED off-window transfer penalty
   costs ~0.35 yr. Windows bind cadence, not first arrival — the
   sensitivity arm's expected direction was wrong, which is what the arm
   was for.
5. **Breakaway origins found nothing in this DOE — a no-effect result.**
   All breakaway first-settlement deltas are 0. Earth saturates every
   settleable target (outer system 2043–2050, Venus-cloud 2130, Triton
   2135) before the first breakaway origin exists (2130), so Mars and
   Moon origins — mechanically live, with ORIGIN events, their own
   accrual and unlocks — launch to an already-settled fixture and found
   zero colonies. Under the pinned constants, breakaway is a governance
   fact (divergent origins exist from 2130) but not an expansion
   accelerant at these horizons.
6. **Diffusion moves breadth, not the spread.** Colonies holding
   `isru-propellant` at 2200: 9 with diffusion on, 4 with it off
   (inheritance only). The unlock-year *spread* is identical in both arms
   (110.25 yr) because its extremes are Earth's emergent unlock (2080)
   and a late inheritance at free-space founding (2190) — in this
   fixture the spread metric is inheritance-dominated; the holder count
   is the diffusion signal. Recorded as a DOE-design note for the next
   slice.
7. **The propulsion axis is degenerate in this DOE.** `best` ≡ `chem` in
   all 18 main cells: for the crewed generation payload, sep-ion and nep
   are cargo-only classes, and NTP's gating node
   (`nuclear-thermal-flight`) unlocks around 2225 — after every horizon.
   The chem-vs-best axis separates only at longer horizons, which bears
   directly on the owner's open 2200-vs-2300 horizon question (§7).

## Interpretations recorded (resolved against the design text)

- **Maturation-gate nodes vs §10.3 latent holding.** R23 §10.3 holds a
  transferred node latent while the receiver is immature; applied
  literally to a maturation-gate node (closed-loop-eclss) that deadlocks
  — the node is the maturation mechanism. Pinned R24 rule: a node in the
  receiver's maturation gate activates on receipt (prerequisites still
  required); all other nodes follow §10.3 holding. Latent activations
  cascade within step (1) only, never into steps (3)/(4) of the same
  step, per §10.3's next-step rule for later steps.
- **In-flight target reservation.** A launched ship reserves its target
  until arrival for every outcome (settle or lost), so two origins
  cannot race the same body. (R23 slice 1 reserved only lost/flyby
  targets; R24's multi-origin fixture makes the race routine, and the
  design's §5 transport additions leave the rule to the slice.)
- **Breakaway launch rule.** Only origins launch; a matured colony that
  has not satisfied its breakaway set is a settlement, not a launcher
  (design §4's mechanical meaning of becoming an origin).
- **Non-Earth-origin legs.** Windows and transfer times are keyed to the
  destination body's Earth-pair table for every origin (the fixture
  tables no other pairs); light-lag between two non-Earth bodies is the
  absolute difference of their Earth-referenced lag midpoints. Both
  labelled ASSUMED in `model.json`.

## Later slices on this engine

- **R27 slice 1 (2026-12-19)** — founding polities + per-polity tech
  (design in `../r27/`): seats for multiple Earth polities with
  asymmetric tech states in this engine, behind `polity_mode`
  (default off). The R24 DOE above regenerates byte-for-byte with
  the changes present, and the design's single-polity reduction was
  verified against this file's committed digests as a gate. Results,
  findings and the slice's NOT_RUN list: `../r27/RESULTS.md`.
- **R27 slices 2–4 (2026-12-19)** — overlapping memberships +
  weight dynamics (slice 2), emergent polities (slice 3), and
  economic postures (slice 4: `economic_posture` validated; the
  §5 commons exception to the §3.2 competition driver live in
  `relationsTarget` / `relations_target`; the §2-law posture
  parameters NOT_RUN in this engine). The R24 DOE above still
  regenerates byte-for-byte. Results: `../r27/RESULTS.md`.

## Owner-open defaults used (design §7, overridable)

- Venus-cloud stayed **in the main grid** (settled 2130.9, matured
  2145.9 in T1+T2/T3 cells) rather than moving to a sensitivity arm.
- Outer horizon **2200** as sketched; findings 1, 3 and 7 all indicate
  the 2300 extension would change results materially.

## NOT_RUN / not implemented in this slice

- Exoplanet arrival-seeded fixture (design §1 generalization) — design
  only, no code.
- Viewer / chronicle integration — no R24 data bundle.
- Terraforming as a process — the node exists and can unlock (flag only,
  per design §6); it changes no rule.
- Scheduled-regime DOE cells — the scheduled mode is implemented and
  unit-tested (unlock, deferred colony scope, SCHEDULED_VOID warnings,
  disabled-tier rejection) but the 36-cell grid as sketched is
  emergent-only.
- Discovery jitter — implemented (R23 §10.4 integer draw), default off,
  not exercised by the DOE grid.
- Belt per-object fixtures — `belt-general` remains a class node,
  excluded from settlement targets.
