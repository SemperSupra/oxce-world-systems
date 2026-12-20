# R29 — Scenario Feasibility Workcell Results

**Status: IMPLEMENTED** (`feasibility.py`, `test_feasibility.py`, `doe_feasibility.py`, `results-feasibility.json`).

## 1. Implementation Summary
- [feasibility.py](feasibility.py): Read-only scenario feasibility workcell implementing:
  - **Stage 0 (`validate_spec`):** Schema validation, landed vocabulary & enum checks (`EXPIRE` causes, `REFUSE` reasons, `TECH_LOST` causes), `after` DAG cycle detection, horizon satisfiability, forbidden/required overlap checks, host knob checks, and engine-based `vocabulary-pending` detection (`_engine_emitted_events`).
  - **Pattern Matcher (`match_ledger`):** R18 untyped `SETTLE` normalization, ordered event-sequence joins with variable binding (`?subject` and cross-clause variables), `when` temporal constraints, `forbidden` whole-ledger negation, fixed-metric `aggregates` with horizon-censoring rules, and lexicographic distance vectors.
  - **Dual-Engine Parity Runner (`EngineRunner`):** Executes `r23-expansion`, `r25-civ` (including R28 `civ_mode=full`, `regression_mode=on`, per-site `civ.sites`), and `r24-sol` via both Go binary and Python oracle; any single-byte canonical digest mismatch halts immediately with `UNDECIDED` (`parity-halt`).
  - **Stages 1–3 & Deterministic Surrogate:** Coarse grid, adaptive numeric boundary refinement ordered by a deterministic nearest-boundary regressor (sampling order only, never evidence), boundary-unresolved accounting (`budget-boundary` vs `INFEASIBLE-IN-SPACE`), and clean-state Stage 3 verification.
  - **Gap Attribution, Registry & Sandboxed Breakthrough Loop:** Pareto nearest-miss frontier, `EVENT` (colony-scoped) vs `ABSENCE` (`DERIVED`) attribution classified per §6.3, per-axis `binding_constraints`, append-only `gap_registry` updates, content-addressed sandboxed catalog copies (with candidate delta insertion), single-candidate ablation, and §8.4 reference DOE panel side-effect checks.
- [test_feasibility.py](test_feasibility.py): 14 unit tests covering Stage 0 validation, engine capability detection, sandbox delta insertion, matcher semantics, censoring, surrogate determinism, and gap registry persistence.
- [doe_feasibility.py](doe_feasibility.py): Acceptance DOE executing known-answer studies K1–K4 against compiled Go + Python engines.

## 2. Acceptance DOE Findings (`results-feasibility.json`)
Digest: `d325f4d51374ad6d90848a20e1f241990df69fa15e9a7cc293bb172b5898b568`

| Study | Scenario | Verdict | Reason | Cells / Execs | Key Finding |
|---|---|---|---|---|---|
| **K1** | `seed-ship-that-cannot-land` | `FEASIBLE-WITH-BREAKTHROUGHS` | — | 1 / 8 | `directed-panspermia` (`SPECULATIVE`) verified as `load-bearing` via sandbox ablation; §8.4 panel shows `bt-seed-beam-sail-r11-base` `0 -> 2` settled with `control-reference` untouched; baseline gap `technology\|SETTLE\|none\|SETTLE:c1` (`ABSENCE`). |
| **K2** | `r18-reference-feasible` | `FEASIBLE` | — | 1 / 4 | R18 branching reference cell (`s1-000`) verified against `settled_count >= 6` by 2470. |
| **K3** | `chem-ion-2401-impossible` | `INFEASIBLE-IN-SPACE` | — | 1 / 2 | Full grid exhausted; nearest miss attributed as `physics-geometry\|SETTLE\|none\|SETTLE:c1` (`ABSENCE`). |
| **K4** | `the-long-silence` | `INFEASIBLE-IN-SPACE` | — | 4 / 8 | Executed unchanged against landed `r25-civ` (R28 `civ_mode=full`, `regression_mode=on`); all 4 Arm A cells miss with `EXPIRE{cause=lifetime}` (`physics-geometry`, `EVENT`, 4 nearest misses). |

## 3. NOT_RUN
- Reference DOE panel §8.4 sweeps for `r25-civ` and `r24-sol` are deferred (disclosed in `report["not_run"]` when those engines run breakthroughs).
