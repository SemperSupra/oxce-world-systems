# R9 — World-systems ABM equivalence bake-off (Mesa / NetLogo / Agents.jl)

**Research-only proposal:** the owning state and acceptance remain in the existing governing research DLE, subordinate to the product integration DLE; private records are not mirrored here. This candidate does not change games, engine sources, CPE, the shared DOE, or any release. It is not a new experimental scheduler or a second framework of record.

## Adopted tool-selection direction

Provisional roles, not universal winners:

| Role | Candidate | Evidence required to promote |
|---|---|---|
| Reference ABM & explainability | Mesa 3.5.4 | R5–R7 exact bounded real Mesa evidence, ongoing reproducibility |
| Game theory | OpenSpiel 2.0.2 | R8 12-case game-theory API passed; deepen adversarial/hidden-info analysis |
| Automated-policy interface | PettingZoo 1.28.0 | R8 12-case Parallel/AEC API passed; real player adapters not yet admitted |
| Independent ABM comparator | NetLogo 7.0.4 | **R9 actual headless native parity not yet established at source creation** |
| Performance-oriented ABM | Agents.jl 7.0.3 | **R9 actual Julia agent-framework parity not yet established at source creation** |
| OXCE game rule authority | Stock OXCE | Actual native engine/gates remain separate |

Do **not** make a performance, quality, ease-of-development, or player-fun selection from package descriptions or synthetic test counts.

## Benchmark declaration (common contract)

The **same** original synthetic three-site `R6` scenario set is evaluated in each framework. The R6 Go reference at parent head `ab319fcdc441a857dfdfc3d0a2f2e20b96640ed9` is a fixed oracle rather than reimplemented separately here. Its no-proprietary-data case space is exactly `3^6 × 3 × 2 = 4,374` distinct deterministic configurations, **not** statistical samples. Stock/demand per site ∈ {0,1,2}; transfer radius ∈ {0,1,2}; actor activation order F/R. Each agent requests stock from eligible sources in shortest-distance then source-ID order; allocation is immediate and conservative. Every event is journaled as `destination<-source:quantity`.

**Causal invariants:** exact per-agent amounts, ordered events, identical parameter bindings, no out-of-radius transfers, no negative or newly created resources, all 4,374 distinct IDs, order-insensitivity at radius 0, and fixed oracle digest `f94ec0774a41ef6013c906f0b24a19543d0f78e2ec1725d5868a383119010da0`. Any divergence FAILS semantic parity and prohibits a speed ranking.

**Native APIs:** Mesa's real `CellAgent/OrthogonalVonNeumannGrid/AgentSet` using the existing R6 implementation; NetLogo 7.0.4's own real 3×1 patches, turtles, `ask`, and headless BehaviorSpace; Agents.jl 7.0.3's real `StandardABM`, typed agent and `Schedulers.ByID()`.

### Reproduce locally (human/automation/agent)

From the public R6-stacked branch's `rdte/world-systems/r6` directory:

```sh
go run ./cmd/spatial > /tmp/oxce-r9-go.jsonl
python3 tools/mesa_spatial.py > /tmp/oxce-r9-mesa.jsonl
python3 tools/compare.py /tmp/oxce-r9-go.jsonl /tmp/oxce-r9-mesa.jsonl
```

From this directory, the independent adapters (require their native runtimes):

```sh
python3 -m unittest -v tools.test_contract
julia --project=. engines/agents.jl > /tmp/oxce-r9-agents.jsonl
python3 ../r6/tools/compare.py /tmp/oxce-r9-go.jsonl /tmp/oxce-r9-agents.jsonl
# NetLogo 7.0.4 desktop tarball, official headless CLI and bundled Java:
# NetLogo_Console --headless --model engines/model.nlogox --experiment r9 --table /tmp/nl-table.csv --threads 1
python3 tools/netlogo_to_jsonl.py engines/r9-netlogo-output.txt > /tmp/oxce-r9-netlogo.jsonl
python3 ../r6/tools/compare.py /tmp/oxce-r9-go.jsonl /tmp/oxce-r9-netlogo.jsonl
```

If a runner cannot fetch an admitted runtime, preserve the provider/download/first-error result and mark that competitor `BLOCKED`, not slower or worse. Tests on different hosted machines must not be used for an absolute runtime ranking. A qualified performance round must run under matched hardware, warmup/JIT treatment, system load and measurement boundaries, with repeated runs and medians/IQR.

## Experimental protocol and admission

- **TRIZ contradiction:** rapid authoring and rich observability versus portable, faithful causal semantics. Test transformations in *actor scheduler, geography, information boundaries*, and event order separately rather than conflating them with engine performance.
- **Blue team:** canonical typed source bindings; immediate optimistic small behavior fixture; strict Go truth oracle; engine-native actor APIs; invariant-preserving protocol translation; extra negative controls and event logs.
- **Red team:** reject matching only total service; reject an adapter which silently implements a standalone Python/Julia loop without a real framework runtime; reject hidden privilege, JVM/JIT cold-start bias, duplicate IDs, changed agent activation order, unstable RNG seeds, unpinned source, or conflating one synthetic microfixture with a production-world selection.
- **DOE:** each entire configuration is an experimental unit for deterministic coverage, not an independent random replication. Permutation, radius, and event-order controls are predetermined. Separate exploratory/holdout configurations only when introducing novel behavioral mechanisms; this exhaustive fixed domain is a *contract regression*, not statistical inference. Human evaluation and OXCE native experiments remain separate gates.
- **Audiences:** humans read this file/decision and inspect comparison tables; automation runs commands and consumes JSON receipts; agents use file-local `--help`/known commands, strict error output, and DLE authority to determine admission and stop.

## Free-tier execution and provenance

`world-systems-r9.yml` uses source-reviewed public CPU jobs and no private access, artifact upload, external secrets, dispatch or paid private runner minutes. Mesa and Go reuse accepted R6 original code. NetLogo and Agents.jl adapters are original; the workflow downloads upstream runtime packages without redistributing them. Public code references are not an automatic release of any OXCE game or proprietary assets. Capturing `sha256sum` of a downloaded artifact identifies that one run but **does not authenticate it** without an independent pinned expected digest.

**Stop:** first failure, absence of legitimate runtime, changed target commit/source, mismatched oracle/event trace, running beyond time cap, or violating admission. Record correct status and next action in DLE #39. Preserve PR source candidates unmerged until ordinary independent review.

## Source-assisted Julia runtime correction

The first public Agents.jl 7.0.1 experiment failed before any model action: upstream `src/spaces/walk.jl` used an outdated Distributions `@check_args` form. Upstream Agents.jl 7.0.3 changes this to an explicit boundary check (source Git blob `1d969f0b2c46bb52708cdb3b7c299038a1b17841`). The source-locked candidate now uses Agents.jl 7.0.3 on Julia 1.13.4. This correction supersedes the earlier hypothesis that merely downgrading Julia to 1.12.7 would qualify 7.0.1; provider execution remains the gate.
