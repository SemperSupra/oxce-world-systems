# R11 — Cross-layer logistics and organizational-readiness causal controls

**Status:** original source-safe synthetic-method candidate, not an OXCE rule emulator, native-game test, operational DIME prediction, or release acceptance. Governing admission and integration decisions remain in the existing owning project DLE (not this public source). This public source contains no private repository content, installed game assets or credentials. Follow the adopted Way of Working through the owning project entrypoint.

## Why this experiment

R9 establishes equivalent event semantics in Mesa, NetLogo and Agents.jl for a 3-site abstract transport model. R10 measures whole-process cost of those source-qualified adapters separately. R11 tests a **different source-inspired domain abstraction** before making any OXCE import or adapter decision: can simple resource allocation and scheduling choices change the readiness distribution of an organization even when total fuel is conserved?

**Source boundary:** Read-only public OXCE source shows base-local refuel inventory consumption, craft maintenance iteration and transfer credit on arrival. That motivates this toy test but does not prove that our two-tick, discrete, three-craft model is reachable from any actual ruleset or save. See `docs/STOCK_BOUNDARY.md`. This candidate never attempts forbidden private engine/rules mutations or installed-master use.

## Shared, explicit toy semantics

* Two bases: craft 0 and 1 belong to base 0; craft 2 belongs to base 1.
* `stock[base]` and initial `fuel[craft]` are each integers 0..2.
* Every craft has capacity 2. At most one fuel unit is granted per craft per tick when on-site stock exists.
* The horizon is two ticks (t=0, t=1); there is one planned cargo transfer of quantity 0..2, destination 0 or 1, with arrival at t=0, t=1 or t=2 (outside horizon).
* Factor `phase=before|after` determines whether a due transfer is credited before or after maintenance on the same tick.
* Factor `order=F|R` processes craft 0,1,2 or 2,1,0. A refill immediately consumes one unit from base stock.
* `ready` counts craft with remaining fuel >=1; `full` counts fuel==2. This is a deliberately simplified synthetic readiness predicate, **not** a stock OXCE status or sortie rule.
* Observables: final on-hand stock, per-craft fuel, undelivered cargo, consumed items, readiness counts and the complete causally ordered transfer/refuel event journal.

`3^5 * 3(cargo) * 3(ETA) * 2(dest) * 2(phase) * 2(order) = 17,496` finite factorial rows; 8,748 intervention-matched pairs for each of the order and phase contrasts. These are designed exhaustive toy cases, **not** stochastic replications. No extrapolation to human fairness, game balance, combat readiness or real institutions.

## Three audiences: run, observe, diagnose

Go 1.22+ and Python 3.12+, standard libraries only, no binary extensions or model downloads:

```sh
cd rdte/world-systems/r11
go test ./...
go vet ./...
python3 -m unittest -v tools.test_compare
mkdir -p /tmp/oxce-r11-results
(go run ./cmd/logistics > /tmp/oxce-r11-results/go.jsonl) &
(python3 tools/oracle.py > /tmp/oxce-r11-results/oracle.jsonl) &
wait
python3 tools/compare.py /tmp/oxce-r11-results/go.jsonl /tmp/oxce-r11-results/oracle.jsonl
```

Exit nonzero on any missing/duplicate row, illegal factor/value, conservation violation, event-trace mismatch, readiness inconsistency or due-transfer violation. The comparator accepts no partial design or per-case success filtering. The `docs/experiment.json` describes expected controls and exact output hash. For automation, parse JSON stdout, preserve source SHA, runtime versions and first failure. Agents may plan experiments but cannot promote results to native/human qualification.

## TRIZ / DOE and interpretation

* **Contradiction 1:** Efficient fixed processing order vs fair allocation of scarce stocks. **Blue:** make scheduler an explicit intervention and compare actor-level allocation under both orders; **red:** total fuel conservation may hide distribution changes.
* **Contradiction 2:** Accurate transfer timing vs cheap tick batching. **Blue:** compare before/after-arrival on a fixed tick, with ETA beyond horizon as a null. **Red:** simulation-time rounding may cause false outcomes not present in the real engine.
* **Contradiction 3:** Concise organizational readiness vs causal visibility. **Blue:** retain full per-craft fuel and event journals; **red:** a single ready-count proxy may conceal which organization/facility actually benefits.

Primary estimands: number of matched initial-state pairs whose per-craft final fuel vector differs under order or transfer-phase intervention; signed impacts on readiness are secondary and must be inspected per pair before game design recommendations. Negative control: ETA=2 cannot induce a phase effect within two ticks. No held-out statistical population; full finite enumeration and independent source implementations are used instead.

**Evidence level:** SYNTHETIC_METHOD only for original artificial mechanics. Actual stock OXCE save, refuel-item/rate binding, craft status, partial-fuel/maintenance priority, transfer duration, player-accessible information and performance/human acceptance are separate gates retained in the owning DLE. No automatic release, shared-B1 world treatment admission, or engine patch.
