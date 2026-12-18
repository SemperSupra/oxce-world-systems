# R15 — Independent allocation-policy falsification and hidden-information audit

**Qualification:** original source-safe synthetic RDT&E, with the controlling Computational World Systems Engineering DLE in the existing OXCE research authority. No game/engine code, commercial media, private repository data, native OXCE runtime, human game-balance evidence or production release is part of this package.

This increment independently reproduces a previous bounded three-actor policy screen, adds a separately implemented offline combinatorial oracle and complete event-journal controls, and then falsifies demand-aware policy legitimacy when private demand is not available to the actor. It is not a new experimental-framework or scheduling service.

## Run (human / automation / agent)

Requires Go >=1.22 and Python >=3.12, standard library only. From this directory:

```sh
go test ./...
go vet ./...
python3 -m unittest -v tools.test_compare
mkdir -p scratch
go run ./cmd/allocation > scratch/allocation-go.jsonl &
P1=$!
python3 tools/allocation_oracle.py > scratch/allocation-python.jsonl &
P2=$!
go run ./cmd/information > scratch/information-go.jsonl &
P3=$!
python3 tools/information_oracle.py > scratch/information-python.jsonl &
P4=$!
wait "$P1" && wait "$P2" && wait "$P3" && wait "$P4"
python3 tools/compare.py allocation scratch/allocation-go.jsonl scratch/allocation-python.jsonl
python3 tools/compare.py information scratch/information-go.jsonl scratch/information-python.jsonl
```

Compare the exact one-line JSON receipts with `receipts/*.json`; the public CI workflow replays and byte-compares both, with independent jobs. No packages, credentials, protected resources, downloads or hosted private runners are required. Executing the commands does not advance native or human qualification.

## Independent workcell A — three-actor policy/upper-bound experiment

- Inputs: demands (1..3) for three actors; arrivals (0..3) at the start of each of three steps. **1,728** deterministic factorial tuples, one complete event journal per synthetic policy. Actor may receive at most one unit per step and cannot exceed its remaining demand. All stock carries between steps.
- Policies: fixed actor-ID precedence; rotating precedence; demand-normalized least-satisfied-first (ties cyclic); remaining-demand-first (ties by satisfaction then cyclic). The last two **assume actual demand is visible to the policy**, an assumption scrutinized separately by B.
- Independent horizon-aware oracle: enumerate all feasible action subsets, including deliberate inaction, then maximize (total allocations, minimum 12×served/demand) lexicographically. This uses all future arrivals and is **privileged diagnostic only**, not a deployable on-line policy.
- Primary responses: per-actor service and ordered event trace; cases with total below oracle; cases with below-oracle satisfaction at oracle-total; fairness gains/losses versus fixed under the declared denominator. No player preference/fun/fairness validation. No statistical sampling, uncertainty or holdout claims from exhaustive toy cases.
- Red/blue/TRIZ: rotation may redistribute service, but can reduce final total or normalized fairness; an apparent lexicographic winner is not globally dominant. More diagnostic foresight improves retrospective scoring but is disallowed at actor decision time. Falsifier: any independent oracle disagreement, conservation failure, missing row or policy with greater lexicographic score than oracle.

## Independent workcell B — information legitimacy and observation closure

- Full state: three demands in (1..3), each served count in (0..demand), time in (0,1,2), available stock in (0..3). **8,748** finite artificial input states. Some are not reachable within workcell A's three ticks; this is a policy-function domain audit, not a trajectory distribution.
- Declared *public* observation is `(time, stock, served counts, active/not-complete flags)`; demand magnitudes are **hidden**. The active flags are assumed publicly observable for this artificial audit, **not asserted as stock OXCE UI facts**.
- Legal policies depend only on public observation: fixed priority, rotating priority and least absolute served. Deliberately privileged policies read hidden exact demand: demand-normalized satisfaction and remaining-demand priority.
- Compare policy orderings for all full states with identical public observation. Report ambiguous observation groups, first-choice ambiguity, disagreeing hidden-state pairs and concrete counterexamples. A tie/secondary order mismatch is counted separately from a changed first action.
- Falsifier: any public-only policy changes under an identical public observation, privileged policy illegitimately accepted, illegal actor permutation, mismatched exact independent state/event record or forged input ID.

**Evidence:** Synthetic only. A pass shows mathematical/algorithm agreement within these constructed scenarios. It does not show real OXCE actor observations, player intentions, DIME effects or game balance. Broader stock engine simulation and B1 typed treatment admission stay under their separate owning gates.

## Validity / operator stop conditions

`tools/compare.py` is fail-closed on duplicate keys, nonfinite JSON, forged IDs, missing/extra cases, illegal action/event sequences, violated resource bounds, broken forecasts, or hidden-state leakage by declared public policies. Go unit tests, Python unit tests, `go vet` and optionally `go test -race` are independent controls. Do not copy synthetic claims into stock gameplay requirements without verified source-to-runtime factor binding. Do not merge or publish game content as a result of green research CI.
