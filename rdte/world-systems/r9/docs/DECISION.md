# ADR R9 — specialist game-design toolchain; ABM framework comparison is evidence-gated

Status: **OWNER CONCURRED WITH DIRECTION; R9 CANDIDATE NOT YET MERGED OR RELEASE-ADOPTED**. Date: 2026-12-09.

## Decision

1. Retain Mesa as **provisional** ABM reference because R5–R7 reproduced synthetic agent/scheduling/spatial behavior in the real Mesa runtime. Do not assert it is universally fastest or the only scientific platform.
2. Reuse OpenSpiel for formal game theory and PettingZoo for standardized multi-agent player interfaces, each with its separate existing R8 12-case runtime evidence. Neither replaces the OXCE engine or an ABM backend.
3. Run a direct NetLogo 7.0.4 and Agents.jl 7.0.3 comparison against the same source-locked Go R6 3-site reference **before** choosing the preferred second ABM. Other candidates (GAMA/Repast) remain documented, triaged by geography or scale requirements.
4. Adopt the shared Model Mechanisms B1 DOE protocol *only after* its owning DLE accepts honest typed world-law treatment; do not encode active simulation changes as treatment `none`.
5. Keep the Way-of-Working's DLE #39/#27 and three-audience usability, no new queue/registry, private-work delegation or new release gate.

## Rationale and decision criteria (not ungrounded weighted scores)

Prioritize: (a) source-to-runtime semantics and inspectable event trace, (b) ability to express OXCE's laws faithfully and distinguish implicit scheduler assumptions, (c) reproducible method and explicit interventions, (d) stable deployable deterministic interface for humans/automation/agents, (e) actual measured CPU/memory and installation costs, (f) licensing/maintenance, and (g) eventual stock-engine and human usability. Separate binary hard-fail constraints from comparative subjective considerations. Review contrary evidence rather than retrofitting weights to Mesa.

## What the public experiments do and do not show

- R5 Go↔Mesa resource model: exact 7,048 finite scenarios. R6 Go↔Mesa spatial neighborhoods: exact 4,374 finite scenarios. R7 maintained Mesa Prisoner's Dilemma: 108 real example episodes and scheduler effects. R8 actual OpenSpiel/PettingZoo 12-case contract: passed source-safe standard CPU CI. These results prove **bounded mechanisms**, not gameplay balance, competitive performance, player fun, or native OXCE laws.
- Published JuliaDynamics ABMFrameworksComparison compares historic Mesa/NetLogo/Agents versions, with authorship/benchmark-protocol bias risk. Reuse model declarations as prior art but do not transplant its speed ratios to OXCE.
- R9 is a **new semantic coverage workcell** on the existing R6 oracle; a green NetLogo/Agents result supports a future fair throughput/engineering-cost bake-off. A failed runtime download is a provider/packaging fault, not a simulator semantic result.

## Qualification ladder and gates

`SOURCE_REVIEW` → `ORIGINAL_CONTRACT_PASS` → `ACTUAL_EXTERNAL_RUNTIME` → `FULL_EVENT_TRACE_EQUIVALENCE` → `CONTROLLED_PERFORMANCE` → `NATIVE_OXCE_LAW_COMPARISON` → `HUMAN_EXPERIENCE`. Every later tier requires independent evidence, not inference. Run only on reviewed $0 public CPU and never copy commercial or private game contents. No automatic self-merge.

## Future decisions

If NetLogo and/or Agents.jl fails semantics, inspect the first causal difference, separate known engine configuration from an actual language/runtime limitation, and correct the *minimum* adapter without altering the benchmark law. If all pass, qualify cold/warm runs on matched hardware and prioritize OXCE-relevant domain models (timed logistics, research/manufacturing and tactical information) before making a general platform choice. Explicitly record multi-language UI/automation/agent diagnostics and lifecycle complexity.
