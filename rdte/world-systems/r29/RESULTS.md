# R29 — Scenario Feasibility Workcell Results

**Status: IMPLEMENTED** (`feasibility.py`, `test_feasibility.py`, `doe_feasibility.py`, `results-feasibility.json`).

## 1. Implementation Summary
- [feasibility.py](feasibility.py): Read-only scenario feasibility workcell implementing:
  - **Stage 0 (`validate_spec`):** Schema validation, landed vocabulary & enum checks (`EXPIRE` causes, `REFUSE` reasons, `TECH_LOST` causes), `after` DAG cycle detection, horizon satisfiability, forbidden/required overlap checks, host knob checks, and engine-based `vocabulary-pending` detection (`_engine_emitted_events`).
  - **Pattern Matcher (`match_ledger`):** R18 untyped `SETTLE` normalization, ordered event-sequence joins with variable binding (`?subject` and cross-clause variables), `when` temporal constraints, `forbidden` whole-ledger negation, fixed-metric `aggregates` with horizon-censoring rules, and lexicographic distance vectors.
  - **Dual-Engine Parity Runner (`EngineRunner`):** Executes `r23-expansion`, `r25-civ` (including faithful `r25-arm-c-hub-spoke` central topology `branching: false`, `max_leg_ly: 25`, `end_year: 3400`, `local_fractions: {"life-support": 0.6, "industry": ...}` on non-origin sites, `civ_mode="full"`, `regression_mode="on"`), and `r24-sol` via both Go binary and Python oracle; any single-byte canonical digest mismatch halts immediately with `UNDECIDED` (`parity-halt`).
  - **Stages 1–3 & Deterministic Surrogate:** Coarse grid, adaptive numeric boundary refinement ordered by a deterministic nearest-boundary regressor (sampling order only, never evidence), boundary-unresolved accounting (`budget-boundary` vs `INFEASIBLE-IN-SPACE`), and clean-state Stage 3 verification.
  - **Gap Attribution, Registry & Sandboxed Breakthrough Loop:** Pareto nearest-miss frontier, `EVENT` (colony-scoped) vs `ABSENCE` (`DERIVED`) attribution classified per §6.3, per-axis `binding_constraints`, append-only `gap_registry` updates, content-addressed sandboxed catalog copies (with candidate delta insertion), single-candidate ablation, and §8.4 reference DOE panel side-effect checks.
- [test_feasibility.py](test_feasibility.py): 14 unit tests covering Stage 0 validation, engine capability detection, sandbox delta insertion, matcher semantics, censoring, surrogate determinism, and gap registry persistence.
- [doe_feasibility.py](doe_feasibility.py): Acceptance DOE executing known-answer studies K1–K4 against compiled Go + Python engines.

## 2. Acceptance DOE Findings (`results-feasibility.json`)
Digest: `79174abc880c4cd0c101c405699c88521268d815896699841a4eab2b9c7e9346`

| Study | Scenario | Verdict | Reason | Cells / Execs | Key Finding |
|---|---|---|---|---|---|
| **K1** | `seed-ship-that-cannot-land` | `FEASIBLE-WITH-BREAKTHROUGHS` | — | 1 / 8 | `directed-panspermia` (`SPECULATIVE`) verified as `load-bearing` via sandbox ablation; §8.4 panel shows `bt-seed-beam-sail-r11-base` `0 -> 2` settled with `control-reference` untouched; baseline gap `technology\|SETTLE\|none\|SETTLE:c1` (`ABSENCE`). |
| **K2** | `r18-reference-feasible` | `FEASIBLE` | — | 1 / 4 | R18 branching reference cell (`s1-000`) verified against `settled_count >= 6` by 2470. |
| **K3** | `chem-ion-2401-impossible` | `INFEASIBLE-IN-SPACE` | — | 1 / 2 | Full grid exhausted; nearest miss attributed as `physics-geometry\|SETTLE\|none\|SETTLE:c1` (`ABSENCE`). |
| **K4** | `the-long-silence` | `INFEASIBLE-IN-SPACE` | — | 4 / 8 | All 4 Arm A/C hub-spoke cells execute in Go+Python parity (`parity_failure: null`) following PR #40's `r25` parity fix; all 4 cells exhaust the declared space without a feasible witness (`nearest_misses_count: 4`). |

## 3. Follow-On Studies & NOT_RUN
- **Dark-age regime variant (`results-dark-age.json`):** Executed `dark-age-regime-follow-on` (`life-support: 1.0`, dependent in `industry` `{low, high}`, `stock_cap_years` `{2, 5}`, `hub.settlement_lifetime_years: 300`, `end_year: 3400`, default `upkeep_scale = 1.0`) across all 4 cells (`8` Go+Python parity executions). Verdict: **`INFEASIBLE-IN-SPACE`** (`0` `EXPIRE{supplier-loss}` deaths, `0` `TECH_LOST`, gaps `technology|TECH_LOST|none|TECH_LOST:c1` and `technology|TECH_UNLOCK|none|TECH_UNLOCK:c2`), confirming R28 Arm A's sustainment-above-upkeep result via R29.
- Reference DOE panel §8.4 sweeps for `r25-civ` and `r24-sol` are deferred (disclosed in `report["not_run"]` when those engines run breakthroughs).
