# R4 independent synthetic controls — computational world systems

**Status:** synthetic-method fixtures only. These original Go programs do not load, model, distribute, or qualify OXCE game assets, engine internals, private data, or actual DIME systems. Nothing here changes an engine, game, release, shared DOE framework, or scientific acceptance gate.

## Run (human, automation, agent)

Requires Go >=1.22 and standard library only. From this directory:

```sh
go test ./...
go vet ./...
go run ./cmd/temporal
go run ./cmd/information
go run ./cmd/feedback
```

Each tool emits one deterministic UTF-8 JSON object and exits nonzero when a declared control fails. `go test` exercises independent counterexamples and method invariants. There is no network, dependency installation, mutable state, storage access, credential, service, or external runner allocation. The individual commands are independent and may run concurrently. Input domains and bounds are source-locked; no CLI flags are needed. Command output is evidence of executing these artificial programs, **not** of engine behavior. Green tests do not imply scientific or product qualification.

## Three bounded, disjoint cells

| Cell | Purpose | Primary comparison | Controls | Limitations |
|---|---|---|---|---|
| Temporal | Event batching versus bounded step-by-step resource ledger | Coarse final stock mismatches versus ordered event replay | Independent step oracle; exact conservation; monotone sequence null; reverse-order perturbation | No real-time simulator, no OXCE source; holdout has different event-sequence length, not population samples |
| Information | Actor-observable decisions versus omniscient upper bound | Total service under full information vs best policy constant within visible `(supply, demand total)` classes | No hidden-state leakage for public policy; illegal action rejection; no-supply null | Uniform finite-world weights, hindsight class optimization, no blind-trained policy or out-of-sample inference; expanded domain nests exploratory cases |
| Feedback | Coupled queue dynamics under delayed observation | Difference in backlog area between adaptive current/delayed feedback, minus same difference for fixed policy | Fixed-policy delay null; input/output conservation; separate threshold 3 stress compared with threshold 2 exploration | Identical synchronized agents, deterministic integer dynamics; threshold stress is not independent physical replication; no DIME outcome inference |

### Scientific trace and TRIZ review

- **Temporal**: Domain law versus execution scheduling. Contradiction: coarser updates reduce cost but may erase state-dependent losses. Red team: final-state-only checks can hide intermediate overflow; early event ordering can be consequential. Blue team: record causally ordered events and compare to an independently implemented transition oracle before accepting batching.
- **Information**: Experimental observability versus actor realism. Contradiction: privileged telemetry increases diagnosis but contaminates decision-policy evaluation. Red team: no true masked inference model, assumed uniform finite-world distribution, oracle action aliasing. Blue team: expose an explicit observation contract; reject actor actions that change solely with hidden state, and keep diagnostic channels separate.
- **Feedback**: Low overhead delayed sensing versus endogenous control stability. Contradiction: slow telemetry reduces runtime cost but changes actor reactions and system trajectories. Red team: synchronized fixed-threshold agents, short horizon, initial transients, and treatment-policy changes; no random seeds or statistical significance. Blue team: retain event and sensor timing, implement paired factorial ablations, use independent thresholds, and later test different actor heterogeneity and service scheduling.

**Evidence:** The stdout JSON is the primary deterministic receipt. Each result includes explicit exploration/holdout or enlarged-domain labels and counts; case totals are finite enumeration, *not* statistical sample sizes. Verification order is CLI exit status, Go unit tests, `go vet`, expected SHA256 and independent second-venue reproduction. JSON provenance and CI run identity must be recorded separately in the owning engineering DLE before any promotion. No manuscript, source study, or source-code trace constitutes native-game runtime acceptance.

## Adjacent prior art and research

Read `CONCEPT_SURVEY.md` for a source-linked EN/DE/TH sweep and reusable patterns. Do not copy model code or restricted data from these references. Prefer composing existing qualified DOE tooling rather than spawning a new generic simulation/experiment platform.
