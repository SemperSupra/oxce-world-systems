# OXCE World Systems

Research workcells for synthetic world-model controls supporting the OXCE /
Signal Frontier portfolio: abstraction and policy-mix controls, temporal and
feedback controls, agent-based-model engine qualification (Mesa, NetLogo,
Agents.jl, OpenSpiel, PettingZoo), logistics/readiness and state-sufficiency
controls, and 3D stellar-routing / planetary-envelope experiments, some using
NASA Exoplanet Archive positions fetched live at experiment time.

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
  numbered workcell, `rdte/world-systems/r<N>/` for R4–R22.
  R2 and R3 are absent from this set; no claim is made about them.
- `.github/workflows/world-systems-*.yml` — one workflow per workcell,
  preserved as extracted. Triggers are `pull_request` (and
  `workflow_dispatch` where present); no workflow triggers on push to
  `main`.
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

## Unknowns / not run

- PR #1's R-number: UNKNOWN. R2/R3: absent from the extracted set.
- Native/human/assistive-technology acceptance of the workcells:
  NOT_RUN. Workflow runs in this repository after extraction: NOT_RUN
  until separately dispatched/qualified.
