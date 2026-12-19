# R28 — Regression and Recovery: Results & Interpretations

Implementation of `rdte/world-systems/r28/README.md` (§§1–8) and
`regression.json` on the R25 civ engine (`rdte/world-systems/r25/`).

## 1. Gates Verified

- **Validator:** `python3 rdte/world-systems/r28/validate_regression.py` →
  `PASS: regression.json consistent with README.md (13 nodes, 3 events, 6 parameters, DOE 20 cells / 40 executions)`.
- **Backward compatibility (§7, `regression_mode=off`):**
  `r25/results.json` (18 cells), `r25/results-belief.json` (4 cells), and
  `r25/results-normative.json` regenerate byte-for-byte with identical Go and
  Python outputs.
- **Unit tests:** `r25` `go test -count=1 ./...` and
  `python3 -m unittest -v test_oracle` (`29/29`, including
  `TestR28RegressionAndRecovery` / `test_r28_regression_and_recovery`).
- **DOE parity (`r28/doe_regression.py` → `results-regression.json`):**
  `20` cells / `40` Go+Python parity executions (`R28_DOE_PASS`), replay-identical.

## 2. DOE Findings

- **Arm A (`armA-cap{2|5}-ind{0.05|0.8}`, 4 cells):** Measured zero —
  spokes neither lapsed nor expired (`settled=5, matured=5` across all 4
  cells) because `A`'s population (`~660k`) keeps
  `sustainment_rate = P * 0.05 * local_fraction_industry` above upkeep even
  at `local_fractions.industry = 0.05`.
- **Arm B (`armB-up{0.5|1.0|2.0}-end{1000|3400}`, 6 cells):** The
  `upkeep_scale` axis `{0.5, 1.0, 2.0}` is inert in this fixture (ledgers at
  each horizon are byte-identical across the three scales).
- **Arm C (`armC-rem{true|false}-{modest|marginal}`, 4 cells):** Exercises
  the `overshoot` decline path (`marginal` `K=100` vs `modest` `K=10000`)
  under `remnants_enabled` `{true, false}`.
- **Arm D (`armD-rem{true|false}-rr{5.0|2.5}`, 4 cells):** Varies
  `remnants_enabled` × `research_rate` (`5.0` vs `2.5`) under `upkeep_scale=50.0`
  (note: this DOE varies `research_rate` directly rather than constructing a
  mid-run dependency-edge reconnection toggle). Under `rr=5.0`, `remnants=true`
  yields `21` recoveries with completed `recovery_times`, vs `5` recoveries and
  `0` completed episode recoveries when `remnants=false`.
- **Controls (`ctrl-regression-off-r25`, `ctrl-regression-off-r23`, 2 cells):**
  `regression_mode=off` controls with zero regression events or fields.

## 3. Interpretations & Deviations Recorded

1. **`vault` basis (§2.2) & `vault` remnant channel (§5.1) vacuous in R25:**
   Like `fab` class (§2.4), `gene_packages` / gene-pool state lives in the R23
   engine rather than the R25 civ engine. Consequently, `vault` basis tests and
   the `vault` remnant channel are treated as vacuous in `r25/`; only
   `population` basis, `upkeep` deficit/stock-grace, and the `records` remnant
   channel (`P >= 200`) are active here.
2. **`decline_delta_of` overshoot branch ordering (`r25/oracle.py`):**
   Reordered `decline_delta_of` so `cause == "overshoot"` is evaluated before
   the `decline_delta` lookup (whose `civ.json` entry is a prose formula
   string `'0.10 * (P/K - 1), evaluated at step start'`). Inert on all R25 §7
   backward-compatibility gates.
3. **Episode summary fields (`first_lapse_year`, `recovered_year`):**
   Per-colony `regression.first_lapse_year` and `regression.recovered_year`
   track the most recent dark-age episode (reset when a new episode begins),
   while `episodes`, `max_depth`, and `total_lost` accumulate across the run.
