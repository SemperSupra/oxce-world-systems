# R6 — Spatial agent visibility and allocation semantics

Original research-only microfixture. This is **not OXCE gameplay**, **not an implementation of real DIME**, and **not a claim that Mesa or OXCE are generally equivalent**.

## Run (human / automation / agent)

Requires Go >=1.22 and Python >=3.12 standard library; optional Mesa 3.5.4 in a separate Python environment. No private source, game data, secrets or local state.

```bash
go test ./...
go vet ./...
python3 -m unittest -v tools.test_compare
go run ./cmd/spatial > /tmp/spatial.go.jsonl
python3 tools/independent_oracle.py > /tmp/spatial.oracle.jsonl
python3 tools/compare.py /tmp/spatial.go.jsonl /tmp/spatial.oracle.jsonl
python3 tools/mesa_spatial.py > /tmp/spatial.mesa.jsonl  # requires mesa==3.5.4
python3 tools/compare.py /tmp/spatial.go.jsonl /tmp/spatial.mesa.jsonl
```

The executable enumerates three geographic cells in a non-toroidal 3×1 Von Neumann grid; local stock and demand each 0..2. Radius 0,1,2 and forward/reverse activation yield 3^6 ×3×2 = 4,374 finite designed case rows. Each site first uses itself, then reachable neighbors ordered by distance and site ID; source stock is decremented immediately after transfer. This is an explicit **toy-world law**, not an inferred physical law. Mesa run exercises actual `CellAgent`, `OrthogonalVonNeumannGrid`, `Cell.get_neighborhood`, and `AgentSet.sort().do()` APIs. Actor insertion order is deliberately 2,0,1. A separate mathematical Python oracle and Go implementation provide independent checks.

Check exact per-site served/remaining, event journal and input vector; reject missing/duplicate cases, non-finite fields, illegal transfers, conservation errors, false nulls. Include order/radius paired ablations and negative controls. Observations from exhaustive tiny domains are not estimates of empirical frequencies. Stress increasing grid dimension and heterogeneous agents in follow-up, after this primitive is accepted.

**TRIZ:** Sparse transport reduces infrastructure/cost but constrains aggregate availability. Scheduling throughput competes with distributional fairness; ordering must be explicit, not treated as incidental implementation detail. Red-team checks privileged distant resources, toroidal wrap and row aliasing; blue-team verifies actual graph traversal and action trace. This fixture intentionally does not model shipping time, network congestion, actor learning or governance.

Research authority and product integration decisions remain in their owning DLE; B1 method admission remains separately held. Distinguish source, synthetic method, external runtime and OXCE native proofs.
