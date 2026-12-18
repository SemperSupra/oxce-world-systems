# R25 civilization layer (resources + drift) — implementation results

Status: **R25_DOE_PASS** — 18 cells / 36 parity executions, Go == Python on
every cell, `results.json` byte-reproducible across repeated runs.
Implemented: design §2 (resources + population) and §3 (drift + relations).
NOT_RUN by design of this slice: §4 belief arm (waits on the R23
meme-payload implementation) and its 4 DOE cells; warfare (§10 seam only).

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

- §4 belief arm entire (meme packages as belief systems, BELIEF_FORK,
  issuer-drift variants) and Arm D's 4 DOE cells — blocked on the R23
  meme-payload implementation, itself NOT_RUN.
- Meme payload and its TRANSMIT/RECEIVE/ADOPT/REJECTED ledger.
- Warfare (design §10): seam only — the relations hostile band exists
  in the output data; no combat mechanics, events, or DOE.
- In-system application: civ is implemented on the interstellar fixture
  only; R24's Sol fixture does not consume civ.json in this slice.
- Viewer / chronicle (story-sifting) integration.
- `local_cost_modifiers` and the propellant feedstock-minimum override
  (see interpretations).
