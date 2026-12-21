# R32 — Phenotype/Environment Adaptation, Discovery-to-Production & Institutional Diffusion

**Status: DESIGN ONLY — not implemented.** Specifies three general, reusable dynamics over the landed world-systems substrates: (1) phenotype/environment adaptation (`ADAPT`), (2) a staged discovery-to-research-to-production pipeline (`DISCOVER` -> `TECH_UNLOCK` -> `PRODUCTION_ONLINE`), and (3) institutional/knowledge diffusion laws.

Host substrates: R23/R25 (`profiles.json`, `civ.json`), R26 two-carrier diffusion (`carriers.json`, `GENE_*`, `DESIGN_*`), R27 (`polities.json`, `economic_posture`), R28 (`TECH_LOST`, `recovery`), and R31 (`ARCHIVE` access policies). This design changes no engine and no baseline catalog.

## 0. Why this exists, and the admission test

Prior layers model technology unlocks (`TECH_UNLOCK`), genetic carriage (`GENE_CARRY`/`GENE_INTEGRATE`), and polity postures (`economic_posture`), but treat unlocking a capability as equivalent to immediate industrial production, and treat site habitability as static rather than co-evolving with colony phenotype/technology. R32 separates empirical discovery, research unlock, and industrial scale-up, and couples site environmental fit to genetic/technological adaptation and institutional diffusion.

Admission test: **every adaptation, pipeline stage, and diffusion throttle must emit or gate a named ledger event.**

## 1. Phenotype / Environment Adaptation (`ADAPT`)

Each colony carries a normalized environmental fit `fit ∈ [0.0, 1.0]` against its site's physical parameters (`gravity`, `radiation`, `local_fractions`).
- **Mismatch Penalty:** When `fit < 1.0`, life-support demand and failure/decline rates scale inversely with `fit` (bounded by site `capacity_class`).
- **Adaptation Event (`ADAPT`):** Reuses R26 `GENE_INTEGRATE` or R23/R25 technological mitigation (`cause ∈ {genetic, technological}`) to raise `fit` toward `1.0`, emitting `ADAPT{colony, trait, fit_before, fit_after, cause, at}`.

## 2. Discovery-to-Research-to-Production Pipeline

Industrial output for a novel local resource or capability follows three strictly ordered stages:
1. **Discovery (`DISCOVER`):** Requires physical presence/survey at the target site (`SETTLE` or `FLYBY` / probe), emitting `DISCOVER{colony, target, domain ∈ {resource, biology, propulsion}, at}`.
2. **Research (`TECH_UNLOCK`):** Requires `DISCOVER` precondition plus research-point accrual (R23/R25 `research_rate`).
3. **Production (`PRODUCTION_ONLINE`):** Requires `TECH_UNLOCK` plus R25 industrial capacity (`P >= launch_fraction * K` and positive `industry` stock), emitting `PRODUCTION_ONLINE{colony, node, rate_scale, at}`.

## 3. Institutional & Knowledge Diffusion Laws

Institutional policy (`economic_posture` + R31 archive `access_policy`) modulates cross-polity knowledge diffusion:
- `federated` / `mercantile` with `public` archives: `diffusion_multiplier = 1.0` (`TECH_SEND` / `DESIGN_SEND` proceed at full rate).
- `extractive`: asymmetric outbound throttle (`0.5×` to non-parent colonies).
- `autarky` or `restricted` archive policy: blocks outbound cross-polity diffusion (`0.0×`) and emits `REFUSE{reason: export-control | political}`.

## 4. Backward Compatibility

With `adaptation_mode` omitted or `"off"` (default), all prior engines and committed DOEs (R23–R31) must regenerate byte-for-byte.

## 5. Grounding

| Mechanism | Tier | Anchor |
|---|---|---|
| Phenotype-environment fitness & genetic/tech adaptation | DERIVED | R26 `GENE_CARRY`/`GENE_INTEGRATE` + R24/R25 site hazard classes |
| Staged Discovery -> Research -> Production pipeline | PUBLISHED | Technology Readiness Level (TRL) / R&D-to-manufacturing lag models |
| Institutional diffusion throttling | DERIVED | R27 `economic_posture` + R31 `access_policy` coupled to R26 `TECH_SEND` |
| Coupled adaptation + pipeline + diffusion DOE | NOVEL | Falsifiable neutral-fixture acceptance suite (`A1`–`A4`) |

## 6. Neutral Acceptance DOE Specification (`A1`–`A4`)

- **A1 (`phenotype-environment-mismatch`):** High-hazard site without `ADAPT` suffers elevated decline; `ADAPT{cause=genetic}` raises `fit` and restores survival.
- **A2 (`discovery-before-production-gate`):** `DISCOVER` -> `TECH_UNLOCK` -> `PRODUCTION_ONLINE` ordered join holds; `PRODUCTION_ONLINE` cannot fire before `DISCOVER` or below `launch_fraction * K`.
- **A3 (`institutional-diffusion-throttle`):** `federated` policy transmits `TECH_SEND` across borders; `autarky` throttles and emits `REFUSE{reason=export-control}`.
- **A4 (`compat-adaptation-off`):** `adaptation_mode="off"` reproduces prior R23/R25/R28 DOEs byte-for-byte.

## 7. NOT_IN_SCOPE

Engine code edits (design only), private canon/scenarios, narrative rendering.
