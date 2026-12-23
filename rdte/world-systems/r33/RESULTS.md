# R33 — Chronicle/Sifter Slice 1 Results

**Status: IMPLEMENTED** (`sifter.py`, `patterns.json`, `doe_sifter.py`,
`test_sifter.py`, `validate_sifter.py`; outputs `chronicle.json` and
`chronicle-page.html`).

## 1. Implementation Summary

- [sifter.py](sifter.py): Normalizer (R18-style records get
  `type: "SETTLE"` synthesized; typed ledgers pass through), the five
  implemented pattern matchers over shared binding/aggregate/negation
  primitives, ensemble scoring (base rate -> surprise in bits;
  descendant propagation -> importance with the origin at 1.0), line
  rendering from bindings only, and the static per-colony page render.
- [patterns.json](patterns.json): The eleven-pattern catalog as data --
  5 implemented, 4 deferred, 2 documented GAPs (patterns 10 and 11,
  with their missing events named).
- [test_sifter.py](test_sifter.py): 25 unit tests -- normalizer
  (untyped + typed), each implemented pattern with positive and
  negative fixtures, scoring rules, count-only-DOE rejection, and
  byte-determinism. All pass.
- [validate_sifter.py](validate_sifter.py): Catalog/README consistency
  plus replay -- the committed outputs equal a fresh regeneration
  byte-for-byte. PASS.

## 2. End-to-End Run (`doe_sifter.py` over the committed corpus)

Corpus: `viewer/data/bundle.json` -- 48 precomputed R18 cells, 174
events, 16 of them empty cells. (Substitution on record in README.md
section 5: the R23 DOE results file carries per-cell event counts and
ledger digests, not ledgers, so it cannot be sifted; the bundle is the
closest committed equivalent.)

Digest (`chronicle.json`): `bdae8c9b85c0b8611a9a49f26e5c76b5e9fc3ee65aed7a7d28a29113ba51b9eb`

| # | Pattern | Matches | Cells | Base rate | Surprise (bits) |
|---|---|---|---|---|---|
| 1 | daughter-surpasses-parent | 0 | 0 | 0.0 | 0.0 |
| 2 | phoenix | 0 | 0 | 0.0 | 0.0 |
| 4 | last-ship-of-a-failed-line | 0 | 0 | 0.0 | 0.0 |
| 7 | matriarch | 32 | 32 | 0.666667 | 0.584962 |
| 8 | stillborn-frontier | 5 | 5 | 0.104167 | 3.26303 |

Cells earning a chronicle page (any match at >= 1.0 bit): **5** -- in
every case the stillborn-frontier match is what earns the page, which
is the base rate working as intended: the common pattern is a
statistic, the rare one is the headline. The static page renders SOL
of cell `b0-r11-s1-m0-i10`, the colony with the strongest chronicle
presence in the corpus.

Findings behind the zeros, each verified rather than assumed:

- **daughter-surpasses-parent (0):** the maximum daughter-minus-parent
  SETTLE out-count over the whole corpus is 0 -- in this geometry the
  origin launches at least as much as any daughter, everywhere. The
  matcher is proven on a synthetic positive fixture in the unit tests.
- **phoenix, last-ship-of-a-failed-line (0):** the corpus is R18 --
  it contains no `EXPIRE` and no `SHIP_LOST`. No committed file holds
  a full typed R23 ledger (counts and digests only), so both matchers
  are proven on typed fixtures in the unit tests and their zeros here
  are a substrate fact.

## 3. NOT_RUN

- Sifting a typed (R23+) corpus end-to-end: NOT_RUN -- no full typed
  ledger is committed in the repository (see README.md section 5).
- Patterns 3, 5, 6, 9 (deferred) and 10, 11 (GAPs): not implemented in
  slice 1, by design; the GAPs' missing events are named in
  `patterns.json`, and README.md section 6 records that the substrate
  has already moved toward both.
