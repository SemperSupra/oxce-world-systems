# R7 — Mesa game-design precedent and strategic-choice controls

**Status:** Research-only, original source-safe workcell. This is not a game, production engine, live OXCE experiment, playable build, accepted balance result, or general DOE framework. Owning state remains in the existing Computational World Systems Engineering DLE; the public research draft is evidence only.

## Why

Mesa has precedent in game-design research (GeoTicTacToe2018), game-theoretic agent models (official Demographic Prisoner's Dilemma), and game-like prototypes (independent Power Struggle). We test **strategy-payoff structure** separately from **activation scheduling and spatial interaction** in the maintained Mesa 3.5.4 example. Effects on synthetic game scores/agents cannot establish human fun, fairness, challenge or player satisfaction.

## Human, automation, and agent entrypoints

From this directory, Go 1.22+ and Python 3.12+ are required. No local Mesa installation is required for the source/math workcell:

```sh
go test ./...
go vet ./...
python3 -m unittest -v tools.test_compare_payoffs
go run ./cmd/payoffs > /tmp/oxce-r7-go-payoffs.json
python3 tools/payoff_oracle.py > /tmp/oxce-r7-py-payoffs.json
python3 tools/compare_payoffs.py /tmp/oxce-r7-go-payoffs.json /tmp/oxce-r7-py-payoffs.json
```

Real Mesa 3.5.4 must be installed from the pinned, hash-verified public wheel to run the maintained upstream demonstration. CI also installs pinned, hash-verified `networkx==3.6.1`, which Mesa declares in its `[network]` extra: official `mesa.examples.__init__` imports a separate alliance example requiring it. The first R7 cloud attempt revealed this missing optional dependency (`ModuleNotFoundError: networkx`); that run is retained as a meaningful environment failure and was not a failure of `PdGrid` mechanics. CI performs the corrected setup in an ephemeral venv on public CPU runners:

```sh
python3 -m unittest -v tools.test_mesa_pd_sweep
python3 tools/mesa_pd_sweep.py
python3 -O tools/mesa_pd_sweep.py
```

No network/credentials are used by the experiment code after package installation. Do not copy upstream Mesa source into this repository; the installed official model runs under its own Apache-2.0 license. The pinned source Git blobs are validated against the installed package before claiming official-source replay.

### Independent workcells

**T1 — Strategy/payoff oracle (Go + independent Python).** Reconstruct a two-action artificial dilemma at defection payoffs 1.2/1.6/2.0, cooperation payoff 1, all other payoffs 0. Enumerate 12 action profiles, unilateral profitable deviations, weak Nash states, Pareto-dominated profiles. Exact canonically sorted JSON comparator rejects a modified payoff or missing/duplicated case. This is a payoff analysis, not a normative game-balance score.

**T2 — Official Mesa 3.5.4 reference game.** Import `mesa.examples.advanced.pd_grid.model.PdGrid` from the exact published stable release. Factor treatments: activation regime (Sequential, Random, Simultaneous) × defect payoff (1.2, 1.6, 2.0) × 12 fixed seeds. Run a 6×6 toroidal Moore-neighborhood grid for 12 steps, retaining complete population cooperation traces and final cumulative scores. For each seed verify identical initial boards across all treatments; rerun selected cases and require exact output equality. Count paired sensitivity of final states/entire traces. This is a **parameter screen** of an existing toy model, not statistical inference from independent player populations.

**T3 — Source and design-precedent audit.** `GAME_PRECEDENTS.md` records directly sourced precedents and distinguish game-design work from model demonstrations and video-game deployment. The game-design observation made in AGILE 2018 does not qualify today's Mesa interfaces or production OXCE.

### Evidence and stop rules

The active actor should preserve: exact PR source head, Git blob checks of downloaded upstream reference model files, source/runner/dependency identity, command and exit status, stdout SHA256, first failing control, and authoritative DLE receipt. Fail closed if official Mesa import, version, package/source blob, initial-board pairing or deterministic replay fails. Public workflow access is read-only and uses bounded standard hosted CPU. No private checkout, commercial game assets, private minutes, seeding with hidden player information, or automatic merge.

TRIZ contradiction: richer strategic choice vs easier balancing; greater diagnostic observability vs valid player information; faster scheduler vs emergent game outcome fidelity. Blue team proposes payoff and scheduling sweeps with independent controls; red team rejects single-run win rates, RNG/scheduler confounding, entertainment claims, and conflating a source example with engine-native evidence.

No result here advances native OXCE, player/UI, complete balance, or experimental method adoption gates.
