# Mesa in game analysis/design — source-audited precedents

This ledger distinguishes a *game-design intervention* from a *game-theoretic example*, a *general simulation*, and a *deployed game*. All sources are public; no proprietary assets or code included.

| Precedent | Evidence and link | Classification | Relevance to computational worlds | Limitation |
|---|---|---|---|---|
| GeoTicTacToe2018 | Thomas Heinz and Christoph Schlieder, **A Pattern-based Framework for Designing Location-based Games**, AGILE 2018, pp. 4–5: https://agile-gi.eu/images/conferences/2018/documents/shortpapers/106%20A%20Pattern-based%20Framework%20for%20Designing%20Location-based%20Games.pdf | **Explicit game-field balancing/design** using a geographical extension of Mesa | Location capture patterns, locality, proximity, dwell time, competing strategies, field layout | Research/prototype; not evidence of adoption by commercial studios or interoperability with modern Mesa. |
| Demographic Prisoner's Dilemma on a Grid | Official Mesa 3.5.4 model at `mesa/mesa@v3.5.4`, `mesa/examples/advanced/pd_grid/model.py` blob `bd30d2d1e2a1238c39009f8f65eff3f58a4ed87e`, agent blob `7178c9e48adec8a0facde26471e3b8ffc45400e9`: https://github.com/mesa/mesa/tree/v3.5.4/mesa/examples/advanced/pd_grid | **Official game-theoretic simulation** | Cooperation/defection payoffs, neighboring strategy imitation, agent activation order | Synthetic benchmark; not a human game-design outcome. Stable API pin required. |
| Sugarscape with Traders | Mesa core example: https://mesa.readthedocs.io/stable/examples.html | **Social/economic simulation** rather than a shipped game | Resource scarcity, decentralized trade, emergent price dynamics | Economic source model, not player experience or direct game-balancing claim. |
| Power Struggle Game | Public independent project: https://github.com/sasankaweera123/Mesa-Multi_Agent_Simulation | **Game-like prototype** | Point changes and elimination after spatial agent encounters | Community prototype; no independent quality/commercial acceptance established. |
| Alliance Formation Model | Mesa `experimental.meta_agents` example: https://mesa.readthedocs.io/latest/examples.html | **Experimental game-theoretic alliance simulation** | Organizations and coalition structures as higher-order agents | Experimental APIs lack stable semver guarantees; do not use as a release dependency. |
| Video-game balance using autonomous agents (independent technique) | Politowski et al., **Assessing Video Game Balance using Autonomous Agents** (2023): https://arxiv.org/abs/2304.08699 | **Game-balance evidence, NOT known to use Mesa** | Automated testing to complement human playtesting | Must not misattribute this work to Mesa. |

## Intake criteria for OXCE

1. Preserve exact model and source version; avoid calling imitation of a game mechanic an actual game test.
2. Define player-available observation vs diagnostic state, independent decision policies and honest intervention bindings.
3. Score strategic diversity, policy dominance, first-player advantage, sensitivity to initialization, resource/campaign pacing and feedback, **without equating any statistic to fun**.
4. Reconcile source-grounded engine rules and any necessary human playtesting under the existing native-game and product DLE; no new framework or release gate automatically follows from this survey.

Date of research: 2026-12-09. External source verification and licenses are descriptive, not compatibility/quality admission.
