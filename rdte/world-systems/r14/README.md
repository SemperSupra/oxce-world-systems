# R14 — Multi-step state abstraction and actor-information qualification

**Status:** Original, deterministic synthetic research. Source-informed but **not** a stock OXCE engine run, a runnable game mod, a verified player-visible state, a complete simulation of a native save, or any production/human gameplay acceptance. Research authority: existing Computational World Systems DLE #39; parent OXCE integration #27. No new scheduler or generic DOE framework.

## Why this follows R13

R13 demonstrated one-step ambiguity when a simplified fuel/inventory observation omits low-fuel history, excess accounting or maintenance conditions. R14 asks the deeper multi-step question: *could two states that look identical now yield different observable events several interventions later?* A separate workcell audits whether a simulated player policy illegally reads the richer diagnostic state.

## Reproduction — three audiences, one source

Requirements: Go 1.22+, Python 3.12+ standard libraries only, no network/credentials. From this directory:

```sh
go test ./...
go vet ./...
go test -count=1 -race ./...
mkdir -p receipts
go run ./cmd/transition > receipts/go-rows.jsonl
python3 -m tools.oracle > receipts/python-rows.jsonl
python3 -m unittest -v tools.test_controls
python3 -m tools.compare receipts/go-rows.jsonl receipts/python-rows.jsonl
python3 -m tools.abstraction receipts/go-rows.jsonl
python3 -m tools.policy receipts/go-rows.jsonl
```

The local 192-row generated JSONL streams are **scratch evidence**, not committed production/game assets. The immutable `receipts/*.json` summaries, input domain and full Go/Python proof mechanisms are source-controlled; CI runs two independent jobs with exact digest and receipt comparisons. Negative tests reject changed action/event outputs, missing/duplicate cells or JSON keys, forged IDs and hidden-state access violations.

### Workcell A — Multi-step semantics

A complete 96-state artificial refueling machine with fuel0..3, stock0..2, excess0..1, low-fuel latch and READY/REFUELLING status. Compares `tick` and `deliver` transitions from Go against a distinct stdlib Python implementation **field by field**. For 144 distinct input-state pairs sharing the same current `(status,fuel,stock)` observation, independently runs shortest distinguishing-sequence BFS and state-partition refinement. Separately tests passive tick only and active tick+delivery. The events in the synthetic observable are instrumented outputs, **not a statement about OXCE UI visibility**.

### Workcell B — Actor knowledge boundary

Defines two public-observation-consistent policies (`constant_tick`, `public_supply`) and two deliberately noncompliant policies (`privileged_low`, `privileged_excess`) that read synthetic hidden fields. For each of 96 starting states, run a fixed 3-decision policy rollout using the Go-verified transition graph and retain complete canonical journal digests. Audit every unordered pair of states having identical synthetic current observations and **reject** policies that choose different actions solely on hidden fields. Metrics reflect this designed state universe only; action or reward superiority is not claimed to be player strategy quality.

## Red / blue TRIZ, DOE and acceptance

- **TRIZ contradiction:** compact observer state and efficient authoring vs behaviorally sufficient state under interventions. Blue: action-profile-specific state partition and shortest independent counterexamples; red: no claim that one-step equality proves multi-step sufficiency.
- **Information boundary:** privileged diagnostics assist research but must not contaminate player/agent decision policies. Blue: explicit actor observation projection and action-consistency audits; red: test hidden-low/excess policies as mandatory invalid examples.
- **DOE discipline:** exhaustive finite cases have no statistical confidence, sampled players or independent real-world replications; holdout not meaningful here. The independent Go/Python transition implementations and BFS/partition algorithms instead test structural validity.
- **Important original-model exceptions:** potentially unreachable initial states, synthetic stock bound for delivery, no other status or weapon/rearm/repair subsystem, no native item metadata/transfer caller. See `docs/SOURCE_TRACE.md` and `docs/EXPERIMENT.json`.

**Promote only:** Go/Python exact transition-table match, strict negative-control suite and independently executed public CPU receipts as `SYNTHETIC_METHOD` for this small artificial model. Actual stock-engine state reachability, player-visible information, save/reload, larger DIME world, human gameplay/playability, CPE schema and B1 typed-world DOE adoption remain separately HELD/NOT_RUN.
