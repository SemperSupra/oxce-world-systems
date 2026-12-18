# R8 — Game-design toolchain qualification and bounded capability bake-off

**Status:** Original, public-safe, research-only fixtures. This is not a game, an OXCE implementation, a model of real DIME events, a production tool selection, or a claim that the competing systems implement identical world simulation. Reviewed under the existing Computational World Systems Engineering DLE.

## Why

Prior public R5–R7 research qualified Mesa 3.5.4 actual agent and spatial APIs, and its maintained Prisoner's Dilemma game model; it did **not** compare other tools. This R8 design adds source- and version-pinned actual **OpenSpiel** matrix-game runtime and **PettingZoo** multi-agent action-interface qualification against the same original public R7 Go payoff data. These are **complementary method primitives**, not apples-to-apples generic ABM substitutes. NetLogo, GAMA, Agents.jl and Repast are screened from authoritative primary sources; their OXCE-specific cross-framework runtime qualification remains **NOT_RUN**.

## Three audience contract

- Human: read `TOOLCHAIN_SURVEY.md`, its explicit nonclaims and qualification matrix, and the R7/R8 cross-source scenario trace.
- Automation: read `provenance/pins.json`, use the pinned public-wheel checksum gates and read-only workflow, consume one JSON result per executable job. Nonzero exit for any mismatch, no best-tool inference from green provider state.
- Agents: bounded workcells below; no surprise downloads outside explicit public wheels/dependencies; preserve the first failing control, exact source/job identity, digest and scope in the existing research DLE. No distributed scheduler, new shared DOE schema, GPU, private repository, license-restricted media, credentials, or backend work assignment is authorized here.

## Original shared case domain

Two actors choose C (cooperate) or D (defect); `CC` pays 100 to each, `D` against `C` pays selected bonus 120,160,200 (hundredths); all other individual payoffs 0. Twelve 2×2 action profiles across three bonus levels, original Go R7 baseline held fixed in `receipts/r7-qualified-payoffs.json` (canonical JSON SHA256 `c318997cd69f2d7ce38168082ad64b82fb95772c4f2e9c343c8e30cd8cbb73d8`). Nine **weak** pure Nash profiles and three Pareto-dominated profiles in the designed game. This cannot measure fun, player strategy, strategic balance broadly, or welfare in real social systems.

## Independent execution lanes

**A — Pure stdlib oracle**: `PYTHONPATH=tools python3 -m unittest -v tools/test_reference.py`. Checks exact R7 immutable JSON and negative payoff/row/order corruptions. No external runtime required.

**B — Actual OpenSpiel 2.0.2**: `PYTHONPATH=tools python3 tools/open_spiel_matrix.py`, using the actual binary `pyspiel.create_matrix_game` and its `player_utilities` to compute all 12 action payoffs and weak best-responses/Pareto checks. Compare to the independently authored Go R7 fixture, fail closed. No OpenSpiel game solver training claimed.

**C — Actual PettingZoo 1.28.0**: `PYTHONPATH=tools python3 tools/pettingzoo_contract.py`, using `ParallelEnv` and the official `parallel_to_aec` converter for the same 12 synthetic cases, with action legality, observation-boundary, terminal and reward controls. This proves an adapter for action/reward exchange only, *not* full PettingZoo API qualification or a learned policy. There are no OXCE agents or commercial assets.

The read-only public workflow uses separate standard `ubuntu-24.04` CPU jobs, pinned root public wheels and actual runtime imports; transient dependencies are recorded from `pip freeze` and need stricter locking before product promotion. The two jobs have different tool goals, so their timing or process footprint should **not** be compared as if they ran the same simulator kernel. Each job independently verifies exact numeric semantics and rejects a false record; one success cannot substitute for another.

## TRIZ / DOE pre-registration

Contradictions: (i) a single simulation engine vs specialist provers/policy interfaces; (ii) high-performance method vs debuggability/portability; (iii) richer diagnostics vs valid actor knowledge; (iv) exploration vs scientific comparability. Blue: independent model-specific tools behind a thin canonical state/action/observation/evidence contract. Red: no game-theoretic equilibrium claim from ABM without intervention; no game enjoyment inferred from scripted bots; do not compare raw Python and C++ runtime as tool ranking; only original/positively extracted public source on disposable runners. Experimental unit = one entire action-profile case; payoff profiles within one matrix are dependent design points, not samples. Confirmation is *tool-specific* API replication; no statistical confidence inference.

## Admission and stop

Pass this bounded source-safe R8 only if exact pinned version/wheel SHA, actual API use, original 12-case oracle equality and intentional negative controls succeed. Different matrix semantics, import/platform incompatibility, environment/tool failure, or drift is a preserved finding. Research accepts evidence only at its source/synthetic tier. Native stock OXCE and human play testing retain separate gates.
