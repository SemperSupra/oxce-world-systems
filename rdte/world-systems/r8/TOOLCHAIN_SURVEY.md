# Game-development simulation, balancing and toolchain comparison — R8 2026-12-09

## Scope and evidence tiers

Game developers use: economy flow diagrams/sheets and Monte Carlo, bot-driven headless playtesting, game-theoretic analysis, agent-based modeling, policy/self-play environments, telemetry/A-B tests, QA/replay, and human playtesting. The **question being asked** must determine the method before the tool. A source-described feature is `DOCUMENTED_ONLY`; a real versioned job and per-case oracle is `VERIFIED_RUNTIME` for the *tested case*; not native OXCE, player satisfaction or scientific generalization.

## Candidate / tool-by-task matrix

| Tool | Primary domain | Relevant capability | License / delivery | OXCE status / decision |
| --- | --- | --- | --- | --- |
| Mesa 3.5.4 | General Python ABM | Cells, agents, activation, collect; previous R5/6/7 actual verified runs | Apache-2.0 | Keep default ABM reference candidate, not presumed fastest |
| OpenSpiel 2.0.2 | Games, imperfect information, game theory, RL | Matrix/extensive-form games, exploitability, CFR, mixed strategies | Apache-2.0, Python/C++ | R8 actual matrix qualification; specialist strategic-analysis candidate |
| PettingZoo 1.28.0 | Multi-agent policy interface | Sequential AEC, simultaneous Parallel, observations/actions/rewards | MIT, Python | R8 action-contract adapter proof; not an ABM engine |
| NetLogo 7.0.4 | ABM teaching, diffusion and explanatory emergent systems | GUI, headless BehaviorSpace, seeded parameter sweeps | GPL-2.0-or-later | Independent ABM comparator READY research; native OXCE NOT_RUN |
| GAMA | Spatial GIS-heavy ABM | GIS graph/map agents, headless experiments and batch simulations | GPLv3 | GIS-intense specialization; exact version/runtime NOT_RUN |
| Agents.jl | Performance-sensitive general ABM | Julia simulation, event queues, data collection/parallel sweeps | MIT | Performance and resource-budget challenger; R8 not run |
| Repast4Py | Large distributed ABM | MPI and multiprocess distributed simulation | BSD-3-Clause | Defer until measured single-node scale demands it; heavyweight dependency |
| AgentPy | General Python ABM | Model/Experiment ecosystem | Open source | **Not recommended for new work by its own maintainers**; no duplicate implementation |
| Machinations | Visual economies and progression | Sources/sinks, Monte Carlo forecasting, dashboards and design collaboration | Commercial cloud service | Study reference UI/UX and resource semantics, not an authority or required paid service |
| Unity ML-Agents | Automated game-playing agents | Training and simulation for Unity games | Open-source toolkit; Unity host | Inform methodology; requires Unity-compatible environment, not drop-in OXCE |
| RLlib | Multi-agent policy training | Multi-policy coordination, training workers, PettingZoo/OpenSpiel wrappers | Open source | Later qualified policy-training adapter when authorized compute available |

## Existing independent-ish benchmark to reuse, with caveats

`https://github.com/JuliaDynamics/ABMFrameworksComparison` already compares Agents.jl, Ark.jl, MASON, NetLogo and Mesa across Wolf-Sheep, Flocking and Schelling. Its published README reports Mesa 3.2.0 and NetLogo 6.4.0 (not our pinned Mesa 3.5.4 / NetLogo 7.0.4), and is maintained by Agents.jl developers. Its measured timing and LOC comparison are valuable hypotheses but **not independent proof of a best framework**. Review the model declarations, oracle equality, seeds, clock, hardware and CI before reproducing on updated engines. Cite as provenance, not accepted OXCE performance measurements.

## Method plan for OXCE

1. Reconstruct actual OXCE law bindings from pinned parser/consumer/save/event chain before constructing cross-engine counterparts. No generated behavior substitutes for stock engine evidence.
2. Define experiment identity: exact law/config/factor bindings, observation/actuation authority, complete event journal, seed/budget/policy, initial state and counterfactual pair.
3. Begin static/invariant tests: bounds, conservation, order, partial visibility, rights, adverse controls. Use Go oracle for bounded mechanisms.
4. Perform Mesa/NetLogo/GAMA/Agents.jl comparisons **on the same declared ABM** with a single semantic state/action/clock contract and independently reviewed scheduling assumptions; report semantic disagreements before comparing performance.
5. Use OpenSpiel for strategic incentive/equilibrium/exploitability analysis; PettingZoo as policy adapter; do not switch OXCE simulation authority to either.
6. Use matched-seed DOE; isolate exploratory vs confirmation seeds, policy variations and observer privileges; uncertainty/power only when independent replication makes sense.
7. Qualify against native stock OXCE read-only/instrumentation as separately admitted; then humans with accessible playtests, subjective enjoyment and qualitative fairness assessments. Optimized statistical metrics cannot replace human acceptance.

## Primary-source links

- Mesa: https://mesa.readthedocs.io/ and the actual R5–R7 public runs in SemperSupra/oxce-mods drafts.
- OpenSpiel intro: https://openspiel.readthedocs.io/en/latest/intro.html ; latest PyPI 2.0.2: https://pypi.org/project/open-spiel/2.0.2/
- PettingZoo: https://pettingzoo.farama.org/ ; 1.28.0: https://pypi.org/project/pettingzoo/1.28.0/
- NetLogo BehaviorSpace: https://docs.netlogo.org/behaviorspace ; GPL: https://docs.netlogo.org/faq
- GAMA headless: https://gama-platform.org/wiki/RunningHeadless ; license: https://gama-platform.org/wiki/Overview
- Agents.jl: https://github.com/JuliaDynamics/Agents.jl ; existing benchmark: https://github.com/JuliaDynamics/ABMFrameworksComparison
- Repast4Py: https://repast.github.io/repast4py.site/guide/user_guide.html
- AgentPy maintainers: https://github.com/jofmi/agentpy
- Machinations game economy: https://machinations.io/games
- Unity ML-Agents game testing: https://unity-technologies.github.io/ml-agents/ML-Agents-Overview/
- RLlib multiple policies: https://docs.ray.io/en/latest/rllib/multi-agent-envs.html

## Honest decision as of R8 start

**No global winner qualified.** Mesa is current ABM reference on verified artificial fixtures; OpenSpiel is the strongest game-theoretic specialization candidate, PettingZoo the policy contract candidate. NetLogo and Agents.jl are the highest-value actual ABM comparison follow-ups, followed by GAMA for geography; do not force one tool into all roles. The DLE, not this survey, owns any promotion/acceptance.
