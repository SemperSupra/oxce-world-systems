# R34 — Real Neighborhood fixture and viewer

Owner-directed 2026-12-24: a Stellar Map Viewer over **real** stars,
built alongside the R18 fictional-fixture viewer (which is unchanged).

## What this is

- `fixtures/exoplanet-archive-snapshot-20261224.csv` — a dated snapshot
  of the NASA Exoplanet Archive composite table (`pscomppars`), query:
  all rows with `sy_dist <= 7.67 pc` (25.0 ly), accessed 2026-12-24 via
  the archive TAP service. This snapshot is the fixture's only input.
- `build_fixture.py` — deterministic builder. Rule: every distinct
  host system in the snapshot becomes one fixture object, plus Sol as
  origin. Distances are the archive's `sy_dist` converted at
  1 pc = 3.26156 ly. Inclusion follows the archive's composite table
  as-is — the builder does not promote candidates and does not
  adjudicate planets whose status is debated in the literature; the
  archive's table is the authority, and the snapshot date is the
  version.
- `fixtures/neighborhood.json` — the built fixture (40 objects: Sol +
  39 host systems, 84 catalogued planets). Same geometry schema as the
  R16 fixture (`id`, `ra_deg`, `dec_deg`, `distance_ly`), plus display
  annotations (`name`, `spectral`, `planets`).

## Documented exclusion

- **Gl 725 B** — the archive row gives `sy_dist` 6.84 pc, inconsistent
  with its binary companion Gl 725 A (3.52 pc; the pair is ~11.5 ly
  away). The value is not trusted, so the host is excluded rather than
  corrected by hand. Recorded in the fixture's `excluded` list.

## The viewer

`viewer-neighborhood/` (repo root) is the same viewer code as
`viewer/`, pointed at a bundle generated from this fixture by
`viewer/tools/generate_bundle.py` — the R18 Go expansion engine across
the same 48-cell factorial, every cell verified exactly against R18's
independent Python oracle at generation time; a mismatch aborts
generation. The cabin builder packages it at `/viewer-neighborhood/`
next to the existing `/viewer/`.

**Framing, stated on the page itself:** the star positions, distances
and planet lists are real catalog data; the expansion scenarios played
over them are hypothetical simulations, not predictions.
