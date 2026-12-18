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
