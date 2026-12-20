# R29 — Scenario Feasibility Workcell Results

**Status: IMPLEMENTED** (`feasibility.py`, `test_feasibility.py`, `doe_feasibility.py`, `results-feasibility.json`).

## 1. Implementation Summary
- [feasibility.py](feasibility.py): Read-only scenario feasibility workcell implementing:
  - **Stage 0 (`validate_spec`):** Schema validation, landed vocabulary & enum checks (`EXPIRE` causes, `REFUSE` reasons, `TECH_LOST` causes), `after` DAG cycle detection, horizon satisfiability, forbidden/required overlap checks, host knob checks, and `vocabulary-pending` detection.
  - **Pattern Matcher (`match_ledger`):** R18 untyped `SETTLE` normalization, ordered event-sequence joins with variable binding (`?subject` and cross-clause variables), `when` temporal constraints, `forbidden` whole-ledger negation, fixed-metric `aggregates` with horizon-censoring rules, and lexicographic distance vectors.
  - **Dual-Engine Parity Runner (`EngineRunner`):** Executes `r23-expansion`, `r25-civ`, and `r24-sol` via both Go binary and Python oracle; any single-byte canonical digest mismatch halts immediately with `UNDECIDED` (`parity-halt`).
  - **Stages 1–3 & Deterministic Surrogate:** Coarse grid, adaptive numeric boundary refinement ordered by a deterministic nearest-boundary regressor (sampling order only, never evidence), and clean-state Stage 3 verification.
  - **Gap Attribution, Registry & Sandboxed Breakthrough Loop:** Pareto nearest-miss frontier, `EVENT` vs `ABSENCE` (`DERIVED`) attribution classified per §6.3, append-only `gap_registry` updates, content-addressed sandboxed catalog copies, and single-candidate ablation.
- [test_feasibility.py](test_feasibility.py): 13 unit tests covering Stage 0 validation, matcher semantics, censoring, surrogate determinism, and gap registry persistence.
- [doe_feasibility.py](doe_feasibility.py): Acceptance DOE executing known-answer studies K1–K4 against compiled Go + Python engines.

## 2. Acceptance DOE Findings (`results-feasibility.json`)
Digest: `40347328a57312e0100cb23d7efbb234917656f6b7812c6a417c06a91fa6e562`

| Study | Scenario | Verdict | Reason | Cells / Execs | Key Finding |
|---|---|---|---|---|---|
| **K1** | `seed-ship-that-cannot-land` | `FEASIBLE-WITH-BREAKTHROUGHS` | — | 1 / 8 | `directed-panspermia` (`SPECULATIVE`) verified as `load-bearing` via sandbox ablation; baseline gap `technology\|SETTLE\|none\|SETTLE:c1` (`ABSENCE`). |
| **K2** | `r18-reference-feasible` | `FEASIBLE` | — | 1 / 4 | R18 branching reference cell (`s1-000`) verified against `settled_count >= 6` by 2470. |
| **K3** | `chem-ion-2401-impossible` | `INFEASIBLE-IN-SPACE` | — | 1 / 2 | Full grid exhausted; nearest miss attributed as `physics-geometry\|SETTLE\|none\|SETTLE:c1` (`ABSENCE`). |
| **K4** | `the-long-silence` | `UNDECIDED` | `vocabulary-pending` | 0 / 0 | Detected `TECH_LOST` / `TECH_UNLOCK{cause=recovery}` as design-only in `feasibility.json` at Stage 0 without spending executions. |

## 3. NOT_RUN
- `K4` execution with `--include-r28-vocab` against `r25-civ` was not part of the frozen `results-feasibility.json` table (reserved for follow-on `r28`/`r29` integration studies).
- Reference DOE side-effect panel sweeps (§8.4) return `[]` in `feasibility.py` v1 (single-candidate ablation is active; full reference-panel replay is deferred).
