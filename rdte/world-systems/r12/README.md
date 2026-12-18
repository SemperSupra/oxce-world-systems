# R12 — source-informed refueling state versus readiness abstraction

**Status:** Original, deterministic and public-safe synthetic research, NOT a native OXCE engine run, game patch, accepted source-to-runtime binding, rights-cleared original game fixture, DIME outcome prediction, or human-player validation. No OXCE GPL source files are copied. Source paths and exact upstream blobs are cited in `docs/SOURCE_TRACE.md`; the actual engine and its rulesets remain a separate verification gate.

## Why this follows R11

The previous R11 deliberately used `ready = fuel >= 1`. The upstream craft maintenance logic has a richer state machine: `REFUELLING`, `READY`, `REARMING`, a low-fuel-notification latch, and excess-fuel credit on overfill. This independent research creates two explicitly bounded alternatives to demonstrate what the simpler abstraction leaves out. It does NOT mean the real engine necessarily reaches every artificial state in these factorials.

## Two independent, source-safe workcells

**R12-A — status-aware shared-stock multi-tick pilot.** Two synthetic craft at one synthetic base, refueling for three artificial 30-minute ticks; initial max capacity 2 or 3, item-backed refuel rate 1 or 2, initial stocks and arriving shipment in `[0,2]`, initial per-craft fuel from zero to max, low-fuel latch boolean, craft processing order `F/R`, and alternative receipt phasing `before/after` maintenance at synthetic tick 1. Count exact per-craft fuel/status/low-latch/excess, notice flags and ordered events; test order, phase and no-arrival nulls. Note that receipt phase is a deliberate artificial intervention, *not* an admitted OXCE authoring factor. 7,200 synthetic unique factorial records.

**R12-B — single-call refuel accounting and status witness.** Bound max-fuel capacity 1..4, item-backed rate 1..4, current fuel `[0,max]`, stock `[0,3]`, fractional excess carry `[0,rate)`, low-fuel latch on/off, and rearming-weapon flag on/off. Evaluate one status-gated refuel opportunity: missing item behavior; shortage-notification latch; partial-fuel READY; full-fuel REARMING; overfill returning whole units to stock; carry remainder. 2,240 synthetic unique factorial records. The artificial initial excess carry may not be reachable in the real engine; it probes the source's arithmetic, not stock behavior frequency.

**Independent implementations:** Go 1.22+ and Python standard library only. Two Go programs and independently written Python oracles share outputs but not procedure implementation. `tools/compare.py` rejects duplicate/missing IDs, unsupported event types, malformed or nonfinite data, conservation violation, event/result disagreements and invalid no-arrival controls. Every paired result is compared field-for-field, including exact ordered event journal. An exhaustive designed factorial is not a statistical sample.

## Reproduction

```sh
cd rdte/world-systems/r12
go test ./...
go vet ./...
python3 -m unittest -v tools.test_compare
mkdir -p ./scratch
(go run ./cmd/refuel >scratch/refuel-go.jsonl) &
(python3 tools/refuel_oracle.py >scratch/refuel-python.jsonl) &
(go run ./cmd/priority >scratch/priority-go.jsonl) &
(python3 tools/priority_oracle.py >scratch/priority-python.jsonl) &
wait
python3 tools/compare.py refuel scratch/refuel-go.jsonl scratch/refuel-python.jsonl
python3 tools/compare.py priority scratch/priority-go.jsonl scratch/priority-python.jsonl
```

The `scratch` directory and generated JSONL streams should not be committed. Commands produce a single deterministic JSON receipt and exit nonzero on any failed gate. Public GitHub Actions uses two disjoint standard read-only CPU jobs; no credential, commercial media, private checkout, paid host, heavyweight simulation installation or additional workflow dispatch is needed.

## Scientific limits and TRIZ/DOE

Contradictions: aggregate fuel availability vs true service eligibility, short diagnostic model vs state/history fidelity, earlier shipment service vs unknown stock scheduling, efficient refuel overfill vs item conservation. Red: do not infer `READY` equals full fuel or operationally deployable, assume stable initialization/rearming/craft order, treat an arbitrary phase factor as an available stock rule, or treat a correct port of selected source branches as actual engine execution. Blue: preserve statuses, high/low latches, excess credit, source-referenced transition conditions, paired counterfactuals and full event traces; require a distinct native stock-ruleset, real save/reload and UI-observation witness before accepting an OXCE causal claim.

B1 method-neutral typed world-intervention admission remains separately held. This is only `SYNTHETIC_METHOD=PASS` if all tests and independent environment replay reproduce exact results, plus narrow `VERIFIED_SOURCE` source citations. No product merge, change in game rules, scientific population inference, native OXCE acceptance or human playtest claim.
