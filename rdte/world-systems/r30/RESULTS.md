# R30 — Sol-Civ Composition & Versioned Interstellar Handoff Results

**Status: IMPLEMENTED** (`composition.py`, `test_composition.py`, `doe_composition.py`, `results-composition.json`).

## 1. Implementation Summary
- [composition.py](composition.py): Implements `map_sol_body` (mapping `sol.json` bodies onto R25 `capacity_class` & `local_fractions`, excluding `europa` at `K=0`), `compose_sol_civ` (`composition_mode="full"`/`"off"`, `DEPEND` / `DEPEND_LOST` cascades, `autarky` -> `REFUSE{reason=export-control}` + `DEPEND_LOST{cause=export-control}`), and `export_handoff` / `import_handoff` / `verify_handoff_conservation` (`public.world-systems.r30.handoff.v1`, `<= 1e-9` conservation & digest invariants).
- [test_composition.py](test_composition.py): 3 unit tests covering body mapping, handoff round-trip + `HandoffConservationError`, and `autarky` export-control severing.
- [doe_composition.py](doe_composition.py): Acceptance DOE (`C1`–`C4`).

## 2. Acceptance DOE Findings (`results-composition.json`)
Digest: `dc17dd6cf51e7f69343b915235e6efec1a31dce951366d252de869ad86629f58`

| Study | Scenario | Outcome |
|---|---|---|
| **C1** | `sol-dependency-cascade` | `PASS` (`europa_K: 0.0`, `depend_lost_count: 7`, `supplier_loss_expire_count: 7`) |
| **C2** | `posture-export-control-sever` | `PASS` (`refuse_export_control: 7`, `depend_lost_export_control: 7`) |
| **C3** | `handoff-conservation-roundtrip` | `PASS` (`colonies_exported: 10`, `handoff_digest: 30a6f7f73daebb85...`, `<= 1e-9` conservation verified) |
| **C4** | `compat-composition-off` | `PASS` (`compat_sha256_match: true` against `r24/oracle.py`) |

## 3. NOT_RUN
- Go-engine binary integration for `composition_mode="full"` is deferred (R30 v1 composes via the Python oracle interfaces without modifying landed `r24`/`r25` Go binaries).
