# OXCE World Systems

> **Provenance:** Original research software by the SemperSupra contributors — Apache-2.0. Standalone settlement-expansion simulations; not part of the OXCE engine and includes no upstream code.
> Unofficial fan project — not affiliated with or endorsed by the OpenXcom or OXCE projects.

Research workcells for synthetic world-model controls supporting the OXCE /
Signal Frontier portfolio: abstraction and policy-mix controls, temporal and
feedback controls, agent-based-model engine qualification (Mesa, NetLogo,
Agents.jl, OpenSpiel, PettingZoo), logistics/readiness and state-sufficiency
controls, and 3D stellar-routing / planetary-envelope experiments, some using
NASA Exoplanet Archive positions fetched live at experiment time.

![Screenshot: Stellar Map Viewer mid-playback at year 2425 showing branching expansion across 52 light-years, scenario knobs, and chronological event feed.](docs/images/stellar-map-viewer.png)

## See it

- **Stellar Map Viewer:** live at https://oxce-world-systems-cabin.pages.dev/viewer/ (source: [`viewer/`](viewer/)) — a read-only interactive playback of a precomputed expansion sweep (canvas star chart, scenario controls, playback scrubber, and chronological event feed).
- **Live Cabin (DOE & History Explorer):** https://oxce-world-systems-cabin.pages.dev/ hosts the static read-only Cabin bundle built by `rdte/world-systems/cabin/build_cabin.py` (DOE summaries, cell tables, and SHA-256 manifest).

## Status

- This repository (`SemperSupra/oxce-world-systems`) is the public home
  of the world-systems research workcells. It was seeded by a one-commit
  extraction on 2026-12-18 from draft pull requests #1–#20 in
  `SemperSupra/oxce-mods` (see `PROVENANCE.tsv` for the exact source of
  every extracted file); those drafts were then closed with pointers
  here, branches kept.
- Nothing here is a released product. Experiments are synthetic controls
  and design-of-experiments probes; results carry the limits stated in
  each workcell's own documents.

## Layout

The extraction preserves the source layout unchanged, because workcells
cross-reference each other by relative path:

- `rdte/world-systems/` — the initial synthetic abstraction / policy-mix
  controls (source PR #1; its R-number is UNKNOWN) plus one directory per
  numbered workcell: `rdte/world-systems/r<N>/` for R4–R22 (extracted) and
  R23–R32 (post-extraction world-systems extensions):
  - `r23`–`r27`: expansion, Sol simulation, civilization/resource laws, two-carrier cultural/genetic/machine transmission, and polities/memberships/emergent polities/economics;
  - `r28`: regression and recovery of capability under sustained isolation or supplier loss;
  - `r29`: scenario feasibility workcell (inverse search, gap attribution, breakthrough loop, and iterative rotations);
  - `r30`: Sol-Civ composition and versioned interstellar handoff;
  - `r31`: regionally divergent historical knowledge and archive-vs-ledger layer;
  - `r32`: phenotype/environment adaptation, discovery-to-production pipeline, and institutional diffusion.
  R2 and R3 are absent from this set; no claim is made about them.
- `viewer/` — Stellar Map Viewer, a read-only static web UI for precomputed expansion sweeps.
- `rdte/world-systems/cabin/` — Cloudflare Pages static Cabin builder (`build_cabin.py`) packaging `report_viewer.py` output and a SHA-256 manifest.
- `.github/workflows/world-systems-*.yml` — one workflow per workcell plus
  `world-systems-hygiene.yml` (public metadata & source hygiene guard).
  Triggers are `pull_request` (and `workflow_dispatch` where present); no
  workflow triggers on push to `main`.
- `PROVENANCE.tsv` — path → source PR, source head SHA, git blob SHA,
  byte size, mode, for all 197 extracted files.
- `LICENSE`, `NOTICE` — licensing and third-party/data notices.

## Provenance

Extraction was the union of the head trees of oxce-mods draft PRs #1–#20
in stack order (terminal head R22 alone holds only part of the set),
minus the old oxce-mods `main` `README.md`. Zero path/blob conflicts.
Full verification record: oxce-mods-private issue #39 (authority) and the
Phase 5 census/gates records. A GPL-excerpt check against the referenced
OXCE sources passed on 2026-12-18 (no GPL source copied; see `NOTICE`).

## License

SemperSupra code in this repository is licensed under the Apache License
2.0 (`LICENSE`). Third-party tools and data sources are not vendored;
their terms are recorded in `NOTICE`. NASA Exoplanet Archive data is
fetched live by the relevant workflows and is not committed here; the
required acknowledgment and citations are in `NOTICE`.

## Developer & Reviewer Quickstart

Most of this repository is command-line verification harnesses. It also contains one web UI: the Stellar Map Viewer in `viewer/`, a read-only playback of a precomputed expansion sweep. Run it locally with `python3 -m http.server` inside the `viewer/` directory, then open the printed address in a browser.

From the repository root, run the unified check runner (or invoke individual suites):

```bash
# Unified DX runner (lists workcells/suites or runs all checks from root)
python3 rdte/world-systems/run_checks.py --list
python3 rdte/world-systems/run_checks.py --require-go

# Or run individual checks:
# 1. Public metadata & source hygiene guard (required before opening/updating PRs)
python3 rdte/world-systems/check_public_hygiene.py --self-test --repo-root .

# 2. Root synthetic controls (Python 3.10+, stdlib only)
python3 rdte/world-systems/abstraction.py
python3 rdte/world-systems/policy_mix.py

# 3. R23 / R24 Go & Python oracle verification (Go 1.23+)
(cd rdte/world-systems/r23 && go test ./... && python3 test_oracle.py)
(cd rdte/world-systems/r24 && go test ./... && python3 test_oracle.py)

# 4. R26 / R27 validator checks (see each workcell's README.md / RESULTS.md)
python3 rdte/world-systems/r26/validate_carriers.py
python3 rdte/world-systems/r27/validate_polities.py

# 5. Read-only DOE & emergent-history explorer (terminal summary, JSON, or offline HTML)
python3 rdte/world-systems/report_viewer.py --format summary
python3 rdte/world-systems/report_viewer.py --format html --output report.html

# 6. Cloudflare Pages static Cabin bundle (deterministic HTML + SHA-256 manifest)
python3 rdte/world-systems/cabin/build_cabin.py --self-test
python3 rdte/world-systems/cabin/build_cabin.py --out-dir rdte/world-systems/cabin/dist
```

## Unknowns / not run

- PR #1's R-number: UNKNOWN. R2/R3: absent from the extracted set.
- Native/human/assistive-technology acceptance of the workcells:
  AT acceptance is NOT_RUN. The Stellar Map Viewer (`viewer/`) is an interactive surface with native controls, a text event feed equivalent to the map, and keyboard operation; it has not had a formal assistive-technology acceptance trial.
- Extracted R4–R22 workflow runs in this repository after extraction:
  NOT_RUN unless separately dispatched/qualified; post-extraction R23–R32
  and hygiene workflows have been verified via pull requests and `main`.
