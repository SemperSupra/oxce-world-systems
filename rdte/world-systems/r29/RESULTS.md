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
Digest: `5b3d3b238e2011d95da51f38477b16a3f0351672b693572348231173b3a80137`

| Study | Scenario | Verdict | Reason | Cells / Execs | Key Finding |
|---|---|---|---|---|---|
| **K1** | `seed-ship-that-cannot-land` | `FEASIBLE-WITH-BREAKTHROUGHS` | — | 1 / 8 | `directed-panspermia` (`SPECULATIVE`) verified as `load-bearing` via sandbox ablation; §8.4 panel shows `bt-seed-beam-sail-r11-base` `0 -> 2` settled with `control-reference` untouched; baseline gap `technology\|SETTLE\|none\|SETTLE:c1` (`ABSENCE`). |
| **K2** | `r18-reference-feasible` | `FEASIBLE` | — | 1 / 4 | R18 branching reference cell (`s1-000`) verified against `settled_count >= 6` by 2470. |
| **K3** | `chem-ion-2401-impossible` | `INFEASIBLE-IN-SPACE` | — | 1 / 2 | Full grid exhausted; nearest miss attributed as `physics-geometry\|SETTLE\|none\|SETTLE:c1` (`ABSENCE`). |
| **K4** | `the-long-silence` | `UNDECIDED` | `parity-halt` | 1 / 2 | Under faithful `r25-arm-c-hub-spoke`, `s1-000` (`stock_cap=2`, `industry=0.05`) passes parity (`716` events), and `s1-001` (`stock_cap=2`, `industry=0.8`) halts on a genuine upstream `r25` Go/Python `drift` divergence (`go=ae749b335d70d6cf...`, `py=d6ed745056f92c17...`, colony `A` drift `0.171263` vs `0.181263`), exercising §5.5 `ABORTED-PARITY` without modifying the host engine (§14). |

## 3. Follow-On Studies & NOT_RUN
- **Upstream `r25` parity finding (`s1-001`):** Resolve the `r25` Go vs Python `drift` divergence on `r25-arm-c-hub-spoke` (`industry=0.8`, `life-support=0.6`, `civ_mode=full`, `regression_mode=on`) in `r25/` (out of scope for R29 §14), then re-run K4 to completion.
- **Dark-age regime variant (named follow-on study, not in PR #39 scope):** Spokes self-sufficient in `life-support: 1.0` and dependent in `industry`/`propellant`, expected to exercise regression-and-recovery (`TECH_LOST` + `TECH_UNLOCK{cause=recovery}`) end-to-end without premature `supplier-loss`/`starvation` expiry.
- Reference DOE panel §8.4 sweeps for `r25-civ` and `r24-sol` are deferred (disclosed in `report["not_run"]` when those engines run breakthroughs).
