# R30 — Sol-Civ Composition & Versioned Interstellar Handoff

**Status: DESIGN ONLY — not implemented.** Specifies the generic, reusable composition of the R24/R27 Sol engine (orbital Δv, launch windows, multi-polity memberships, economic postures) with the R25/R28 Civilization engine (material stocks, population/dependency cascades, drift/belief/normative dynamics, regression and recovery), plus a versioned Sol-to-expansion state/ledger handoff contract.

Host substrates: landed engines and catalogs of R24 (`sol.json`, `model.json`), R25 (`civ.json`), R26 (`carriers.json`), R27 (`polities.json`), R28 (`regression.json`), and R29 (`feasibility.json`). This design changes no engine and no baseline catalog.

## 0. Why this exists, and the admission test

Today, R24/R27 Sol models inner- and outer-system settlement (`2025..2500`) with Δv budgets and polity memberships, while R25/R28 Civ models material resource stocks, `DEPEND`/`DEPEND_LOST` cascades, and `TECH_LOST`/`recovery` dark ages on interstellar geometries (`2400+`). As documented in R27 slice 4 and R29 §1.2, the two engine families do not compose: Sol carries no R25 material stocks or dependency laws, and Civ carries no polity memberships or orbital Δv windows.

Every mechanism in this design must pass the standing admission test: **name the ledger fact or conservation invariant it produces.**

## 1. Body-to-Site Resource & Capacity Mapping

`sol.json` bodies map deterministically onto R25 `capacity_class` and `local_fractions` (`life-support`, `propellant`, `industry`) using landed `civ.json` `sol_bodies` defaults and `sol.json` `isru[]` / `hazards[]` fields:

| Body Class | `capacity_class` | Default `local_fractions` (`life-support` / `propellant` / `industry`) | Rule |
|---|---|---|---|
| `earth` | `origin-scale` | `1.0 / 1.0 / 1.0` | Origin surplus exporter (`1.2×` life-support margin) |
| `mars` | `substantial` | `1.0 / 0.7 / 0.9` | Water ice + CO₂ feedstocks; radiation/perchlorate reflected in industry `0.9` |
| `ceres`, `callisto`, `ganymede`, `free-space` | `modest` | `0.85 / 0.3 / 0.6` | ISRU feedstock override raises propellant floor to `0.7` |
| `mercury`, `enceladus`, `belt-general` | `marginal` | `0.6 / 0.0 / 0.3` | Polar/plume water ISRU override raises propellant to `0.7` where present |
| `europa` | `none` | `0.0 / 0.0 / 0.0` | Surface settlement excluded (`K = 0`) by ~5.4 Sv/day radiation hazard |

## 2. Material Stocks, Dependency, and Regression in Sol

When `composition_mode = "full"`:
1. **Launch Debits:** Every Sol launch debits `propellant` and `industry` stocks per R25 §2 (`launch_policy`), gated by `P >= launch_fraction * K` and `isru-propellant` unlock status.
2. **Dependency Cascades:** Any Sol colony with `local_fractions["life-support"] < 1.0` or `local_fractions["industry"] < 1.0` forms a `DEPEND` edge to a surplus-producing supplier within reachable Δv/leg range; loss of that supplier emits `DEPEND_LOST` and can trigger `EXPIRE{cause: supplier-loss}` or `starvation`.
3. **Regression & Recovery:** Sol colonies experiencing population collapse or upkeep/vault/fab shortfalls emit `TECH_LOST` / `REMNANT_LOST` and recover via `TECH_UNLOCK{cause: recovery}` under R28 §3–§6 laws.

## 3. Polity & Economic Posture Bridge

R27 `economic_posture` (`autarky`, `mercantile`, `extractive`, `federated`) and `REFUSE{reason: export-control | political}` govern R25 surplus-sharing edges:
- `autarky`: colony refuses outbound `DEPEND` supply (`REFUSE{reason: export-control}`) and maximizes local stock retention.
- `mercantile` / `federated`: permits `DEPEND` supply lines across polity boundaries when `R_pol` is above the hostility threshold.
- `extractive`: prioritizes outbound `industry` / `propellant` transfers to the parent polity hub.
- An `export-control` refusal targeting an existing dependent severs the edge (`DEPEND_LOST{cause: export-control}`).

## 4. Versioned Sol-to-Expansion Handoff (`public.world-systems.r30.handoff.v1`)

To continue a Solar System history into interstellar expansion without losing state, `r24-sol` exports an immutable handoff snapshot at `handoff_year` (e.g., `2400.0` or `2500.0`), consumed by `r25-civ` / `r23-expansion`:

### 4.1 Snapshot Schema
Required fields: `schema`, `source_engine`, `source_head`, `handoff_year`, `event_ledger_digest`, `conservation_totals`, `origins`, `colonies`, `relations`, `polities`.
Each colony record carries: `id`, `system`, `population`, `stocks` (`life-support`, `propellant`, `industry`), `tech`, `latent`, `remnants`, `drift`, `drift_ref`, `belief_variants`, `normative_variants`, `polity_memberships`.

### 4.2 Round-Trip & Conservation Checks
Exporting and re-importing a handoff snapshot must satisfy exact conservation invariants:
- `abs(sum(colony.population) - conservation_totals.population) <= 1e-9`
- For each resource `r` in `{life-support, propellant, industry}`: `abs(sum(colony.stocks[r]) - conservation_totals.stocks[r]) <= 1e-9`
- `sum(len(colony.tech)) == conservation_totals.tech_entries`
- `len(polities) == conservation_totals.polities`
- Canonical `handoff_digest` (SHA-256) and `event_ledger_digest` match byte-for-byte on round-trip; any violation raises `HandoffConservationError` before simulation starts.

## 5. Backward Compatibility & Reduction

With `composition_mode` omitted or `"off"` (default), all prior engines and committed DOEs (R23, R24 36 cells, R25 18 cells, R26, R27, R28 20 cells, R29 K1–K4) must regenerate byte-for-byte.

## 6. Grounding

| Mechanism | Tier | Anchor |
|---|---|---|
| Body resource/hazard capacity mapping | DERIVED | R24 `sol.json` feedstocks/hazards + R25 `civ.json` `sol_bodies` |
| Coupled stock/dependency/regression laws in Sol | DERIVED | R25 §2 `DEPEND` + R28 §3 `TECH_LOST` applied to Sol topology |
| Polity posture to surplus-edge gating | NOVEL | R27 `economic_posture` + `export-control` coupled to R25 surplus routing |
| Versioned state/ledger handoff with conservation invariants | PUBLISHED | Standard multi-scale simulation checkpointing & conservation verification |

## 7. Acceptance DOE Specification (Neutral Fixtures)

The future implementation slice proves itself against 4 neutral studies (`C1`–`C4`):
- **C1 (`sol-dependency-cascade`):** Marginal outer-system Sol colony (`life-support: 0.6`) loses hub supply -> `DEPEND_LOST` -> `EXPIRE{cause: supplier-loss}` (with `europa` excluded `K=0`).
- **C2 (`posture-export-control-sever`):** `autarky` / `export-control` posture blocks or severs `DEPEND` supply -> `REFUSE{reason: export-control}` + `DEPEND_LOST`.
- **C3 (`handoff-conservation-roundtrip`):** Export at `2400.0` from `r24-sol` -> round-trip conservation check (`<= 1e-9`) -> continue in `r25-civ` with Go==Python parity.
- **C4 (`compat-composition-off`):** `composition_mode="off"` regenerates R24, R25, R27, and R28 committed DOEs byte-for-byte.

## 8. NOT_IN_SCOPE

Engine code edits (design only), private canon/scenarios, cross-study narrative rendering.
