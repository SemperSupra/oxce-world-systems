# R5: computational world-system semantic portability and DOE admission

**Status:** original synthetic *method* qualification, **not** OXCE native/stock or human acceptance. This directory contains no commercial game data, private repositories, private scientific holdouts, secrets, or derived OXCE engine source. Go is the reference implementation; Python is an independent oracle; Mesa is a separate external execution substrate, not the actual OXCE runtime.

## Human, automation, and agent contract

Run in the `rdte/world-systems/r5/` directory. Inputs are fixed, program-generated 7,048 finite scenarios. All actions are read-only and CPU-bounded. No database or service is required. Program output is JSONL (one complete scenario per line), and the comparator produces one JSON result. Failure is signaled by a nonzero exit; do not promote a failed comparison. Requirements: Go 1.22+, Python 3.12+ standard library; optional `mesa==3.5.4` for the *actual* external framework replay, and optional `jsonschema==4.25.1` for B1 compatibility probe.

```sh
go test ./...
go vet ./...
go run ./cmd/reference > go.jsonl
python3 tools/offline_oracle.py > oracle.jsonl
python3 tools/compare.py go.jsonl oracle.jsonl
python3 -m unittest -v tools.test_compare
# Only after Mesa 3.5.4 is positively installed and verified:
python3 tools/mesa_reference.py > mesa.jsonl
python3 tools/compare.py go.jsonl mesa.jsonl
```

The local oracle is **not** an external engine; the separately pinned public CPU Actions job installs official Mesa 3.5.4 and exercises actual `mesa.Model`, `mesa.Agent`, `AgentSet.sort`, `AgentSet.do` and staged activation. It compares all fields, case identities, outcomes and event traces with Go; the independent mathematical oracle protects against agreeing on a shared mistake. It runs in two explicit phases: exhaustive 0–3 exploration and expanded 0–4 stress. The second includes the first and is **not** a statistically independent held-out population.

### Factor and state contract

| Field | Domain | Meaning |
|---|---|---|
| `stock_a`, `stock_b` | integer 0..3 / 0..4 | Resource at location A/B |
| `demand_a`, `demand_b` | integer 0..3 / 0..4 | Actor demand at location A/B |
| `shared` | boolean | Can resources be pooled without transfer loss? |
| `schedule` | `sequential`, `staged` | Activate one actor at a time, or propose before stable-ID round-robin grant |
| `order` | `AB`, `BA` | Explicit activation order; staged settlement always stable A/B ID order |
| outcome | served A/B, remaining, unmet, full event trace | Resource-conservation and semantic comparison, not utility/fairness inference |

**Controls:** zero-stock and zero-demand, one-location resource isolation, global pooling, source/actor-order permutation, staged order invariance, no negative or surplus consumption, identical scenario identity, duplicate/extra/missing field rejection, and injected wrong-service failure. All finite frequencies are percentages over a **designed enumeration**, never real-world or gameplay estimates.

### Actual external reference provenance

- Mesa project: <https://github.com/mesa/mesa>, Apache-2.0. Stable **3.5.4**, published 2026-11-26, not the 4.0 prerelease. This repo imports the installed Mesa Python package and uses its public API but does not vendor Mesa code or a third-party reference model.
- Authoritative PyPI 3.5.4 wheel SHA256: `1c570ecc027c09f028beb6d92d2bcb2651d3d51ad97a6b7b2c6711a7d0c37251`, published from Mesa commit `ff4951c78ed738a25fd6686562605a21eb00fe29` per PyPI provenance. The CI job downloads the wheel separately, checks this digest, and installs it into a disposable venv. Any unavailable package or version mismatch yields a **BLOCKED/FAIL**, not a substitute simulator.
- Modeled physical transport, actor perception, and resource utility are artificial; engine-semantic equivalence is only for the specified 2-agent fixture. The same semantics do **not** establish portability of stock OXCE rules, actual GAMA/NetLogo, or emergent DIME systems.

### B1 shared DOE compatibility (independent read-only probe)

`tools/probe_b1.py` operates against the exact upstream public B1 schema pinned to `SemperSupra/model-mechanisms@f18e6e2504cb0050715502d71c9202f7ead38919`, `schemas/doe-cell.schema.json`, Git blob `1258feddc5d2a56f91fad80d17a765ec29f3e85a`. The public job downloads **only this one public data schema**, checks its Git blob, and tests six positive/negative controls with the upstream schema's JSON Schema 2020-12 validator. The B1 schema supports `family=other` and control `treatment.kind=none` but does **not** express an honest active world-law treatment kind. This is a semantic extension request for the owning model-mechanisms authority, not an accepted adapter or independent generic DOE framework. No private schema, B1 source tree or legacy model assets are copied.

### Red / blue TRIZ and DOE review

- Contradiction: deterministic portability versus native execution-order semantics. **Red:** unqualified agent activation, implicit registry order, hidden transfer, masking resource saturation, or matching total service while changing distribution and event sequence. **Blue:** actor ID, activation phase/order, explicit location and transport law, exact event traces, source-pinned second engine, deliberate mutation-negative controls.
- Contradiction: common typed method contract versus domain-specific interventions. **Red:** silently encode active allocation under B1 `kind=none` or treat generic field `factors` as executable source bindings. **Blue:** fail closed, use actual upstream schema, review a narrow versioned typed extension at its owner.
- **Hypotheses:** H0 existing serialized state/activation and transferable/nontransferable stock produce exact identical per-scenario outcomes across Go/Mesa; H1 scheduling/transfer changes alter actor-level allocation even when aggregate service matches; H2 B1 schema already admits the actual world treatment (falsified by accepted type enumeration). No probabilities or model scientific confidence inferred from exhaustive finite controls.
- **Stop:** any Git blob, package digest, Mesa version, scenario count, comparator result, positive/negative invariant, or authority mismatch. Exact source SHA and provider logs are evidence, not automatic promotion. Each child may run independently on free public CPU; do not use paid private minutes.

## Next owner action

Reconcile evidence into the existing Computational World Systems Engineering DLE. A real second-engine execution may establish `VERIFIED_RUNTIME` **for this artificial Mesa microfixture only**; stock OXCE and human experience remain `NOT_RUN`. Request review at the existing B1 owner before adopting any DOE schema extension. No new scheduler or portfolio registry.
