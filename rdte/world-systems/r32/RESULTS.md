# R32 — Phenotype/Environment Adaptation, Discovery-to-Production & Institutional Diffusion Results

**Status: IMPLEMENTED** (`adaptation.py`, `test_adaptation.py`, `doe_adaptation.py`, `results-adaptation.json`).

## 1. Implementation Summary
- [adaptation.py](adaptation.py): Implements `hazard_mortality_multiplier` & `apply_adaptation` (`ADAPT`), staged `record_discovery` (`DISCOVER`) -> `bring_production_online` (`PRODUCTION_ONLINE` gated by `PipelineGateError`), `institutional_diffusion_step` (`federated` -> `1.0× TECH_SEND`, `extractive` -> `0.5× TECH_SEND`, `autarky`/`restricted` -> `0.0× REFUSE`), and `run_r23_compat` (`adaptation_mode="off"`).
- [test_adaptation.py](test_adaptation.py): 3 unit tests covering `A1`, `A2`, and `A3`.
- [doe_adaptation.py](doe_adaptation.py): Acceptance DOE (`A1`–`A4`).

## 2. Acceptance DOE Findings (`results-adaptation.json`)
Digest: `dd8a0bf85345a84508b2bc6e779beac348aa7f75578fb4f247c7e61083d9760e`

| Study | Scenario | Outcome |
|---|---|---|
| **A1** | `phenotype-environment-mismatch` | `PASS` (`2.5×` -> `1.0×` via `ADAPT`) |
| **A2** | `discovery-before-production-gate` | `PASS` (`PipelineGateError` before `DISCOVER`; `PRODUCTION_ONLINE` after) |
| **A3** | `institutional-diffusion-throttle` | `PASS` (`federated` `1.0× TECH_SEND`; `autarky` `0.0× REFUSE`) |
| **A4** | `compat-adaptation-off` | `PASS` (`compat_sha256_match: true` against `r23/oracle.py`) |

## 3. NOT_RUN
- Go-engine binary integration for `ADAPT` / `DISCOVER` / `PRODUCTION_ONLINE` is deferred (R32 v1 composes over the Python oracle without modifying landed `r23`/`r25` Go binaries).
