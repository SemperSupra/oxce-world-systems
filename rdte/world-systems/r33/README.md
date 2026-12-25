# R33 — Chronicle/Sifter: Story Sifting over the World-Systems Ledgers

**Status: IMPLEMENTED (slice 1).** A post-run sifter over committed
world-systems ledgers: it normalizes R18-style and typed (R23+) ledgers
into one event shape, matches a catalog of story patterns held as data,
scores matches by ensemble rarity and within-cell importance, and emits
`chronicle.json` plus one static per-colony chronicle page. It changes
no engine, no ledger, and no other package's files; the engines remain
deterministic oracles and the sifter only reads what they committed.

Host substrates: R18 ledgers (untyped founding records), the R23 typed
ledger vocabulary (`SETTLE` / `SHIP_LOST` / `FLYBY` / `EXPIRE`, colonies
carrying `generation`), and the stellar viewer bundle of precomputed
R18 cells, which is the slice's end-to-end corpus (see section 5).

## 0. Why this exists, and the admission test

Every prior layer emits ledgers; nothing reads them back for story. A
run's chronicle -- the accumulated event history -- is the primary
artifact, and the experience of a run is built by *sifting* that
chronicle for microstories (colony-level pattern matches), not by
steering the simulation. That separation (generate everything, then
curate) is the curationist methodology of Ryan's *Curating Simulated
Storyworlds*, with the sifting-pattern formalism of Kreminski et al.

Admission test: **every chronicle line must trace to pattern-match
bindings over committed ledger fields -- never to invented causes.**
Where a ledger lacks a cause, the line says so; attaching a plausible
reason after the fact would be retrodiction, and slice 1 generates
none.

Licensing posture: Felt and Winnow, the canonical sifters, carry no
license (all rights reserved), so they are methodology only -- the
pattern idea is reimplemented here from scratch, in this repository's
own JSON pattern format. Fabula (MIT) is not a dependency; only its
surprise-scoring design is borrowed. No third-party code or dependency
is added; Python standard library only.

## 1. Pipeline

```
committed ledger JSON
  -> normalize   (synthesize type:"SETTLE" for R18-style records;
                  typed ledgers pass through; one shared event shape)
  -> match       (patterns as data: patterns.json names a matcher
                  primitive + parameters per pattern; matchers share
                  variable binding over event/colony fields,
                  count/descendant aggregates, unless-style negation)
  -> score       (ensemble base rates -> surprise; descendant
                  propagation -> importance, origin = 1.0)
  -> chronicle.json + chronicle-page.html
```

Files:

- `sifter.py` -- normalizer, matcher primitives, the five implemented
  pattern matchers, scoring, line rendering, the static page render,
  and a CLI (`--corpus`, `--patterns`, `--out`, `--page-out`).
- `patterns.json` -- the pattern catalog as data (schema
  `public.world-systems.r33.patterns.v1`): all eleven catalogued
  patterns with status `implemented`, `deferred`, or `gap`.
- `doe_sifter.py` -- the end-to-end run over the committed corpus;
  writes `chronicle.json` and `chronicle-page.html`.
- `test_sifter.py` -- unit tests: normalizer, each implemented pattern
  (positive + negative fixtures), scoring, loader rejection of
  count-only DOE summaries, output determinism.
- `validate_sifter.py` -- catalog/README consistency plus a replay
  check: the committed outputs must equal a fresh regeneration.
- `chronicle.json` -- the committed sift of the corpus (schema
  `public.world-systems.r33.chronicle.v1`). Deterministic: no
  timestamps; the same corpus regenerates it byte-for-byte.
- `chronicle-page.html` -- one static, self-contained per-colony page
  for the colony with the strongest chronicle presence in the corpus.

## 2. The shared event shape

After normalization every event is the committed record plus a `type`.
R18-style records (no `type`) are completed foundings and get
`type: "SETTLE"` synthesized. Typed events (`SETTLE`, `SHIP_LOST`,
`FLYBY`, `EXPIRE`, and any later vocabulary) pass through untouched, as
do colony records (`{id, parent, arrived, mature, generation?}`).
Scenario `end_year` is joined from the ledger header or its `params`
where the substrate carries one.

## 3. Pattern catalog

All patterns are per-cell unless marked ensemble. Slice 1 implements
five; four are expressible but deferred; two are documented GAPs.

| # | Pattern | Status | Shape |
|---|---|---|---|
| 1 | daughter-surpasses-parent | implemented | SETTLE out-count of a colony exceeds its parent's |
| 2 | phoenix | implemented | settled, EXPIRE, settled again (one match per re-settlement) |
| 3 | outlived-its-origin | deferred | ancestor EXPIREs, descendant has no EXPIRE |
| 4 | last-ship-of-a-failed-line | implemented | last SHIP_LOST after which the line settles no more (unless-negation); strong form if it later EXPIREs. A SHIP_LOST is timed at its `arrive` (the recorded loss); "later" for both the negation and the strong form is judged against that `arrive`, never its `depart` |
| 5 | won-through-attrition | deferred | SETTLE to a destination preceded by SHIP_LOST to it |
| 6 | the-long-sleep | deferred | maximal crew_time_years (or transit time) SETTLE |
| 7 | matriarch | implemented | largest descendant set via parent chains |
| 8 | stillborn-frontier | implemented | mature > end_year and zero outgoing events |
| 9 | panspermia-flip | deferred (ensemble) | paired-cell FLYBY vs SETTLE under one toggle; needs a scenario-metadata join |
| 10 | too-late-breakthrough | **GAP** | needs `UNLOCK{colony, breakthrough, at}` / `DIFFUSE{from, to, breakthrough, at}` |
| 11 | the-message-that-founded-a-colony | **GAP** | needs a `TRANSMIT -> RECEIVE -> ADOPT` chain founding a settlement |

The GAPs are a checklist, not a wish: `patterns.json` names the exact
missing events for too-late-breakthrough and
the-message-that-founded-a-colony, and section 6 records how the
substrate has already moved toward both.

## 4. Scoring

- **Surprise (ensemble).** A pattern's base rate is the fraction of
  corpus cells in which it fires at least once. A match's surprise is
  `-log2(base rate)` bits: a pattern firing in half the cells scores 1
  bit; one firing everywhere scores 0. A cell earns a chronicle page
  when any match's surprise reaches 1.0 bit.
- **Importance (within a cell).** Descendant propagation: the origin
  colony is 1.0 by definition, and every colony's importance is
  `(1 + descendants) / (1 + origin's descendants)`, so importance
  grows with descendant count and the matriarch computation (pattern
  7) is the same quantity read as a story. A match inherits the max
  importance of its bound colonies.
- **Ordering.** Chronicle lines order by importance descending, ties
  by surprise descending, then pattern id, then bindings -- a total
  order, so output is byte-deterministic.

## 5. Corpus, and the substitution on record

The design record named the R23 DOE results file as the ready-made
test corpus. Re-verified at this slice's base: that file exists, but
its 68 rows carry event *counts* and ledger digests, not the ledgers
themselves, so there is nothing to sift in it (the loader rejects
count-only DOE summaries with an explicit error rather than silently
matching nothing). The closest committed equivalent is the stellar
viewer bundle (`viewer/data/bundle.json`): 48 precomputed R18 cells
with full `events[]` and `colonies[]`, 174 events. That is the slice's
end-to-end corpus.

The R23 acceptance reference ledger (`r23/testdata/reference_r18.json`)
was considered and excluded: its event multiset is identical to bundle
cell `b1-r11-s2-m15-i5`, so including it would double-count one cell
in the base rates.

Consequence, stated plainly: the bundle is an R18 corpus, so the typed
patterns phoenix and last-ship-of-a-failed-line match zero cells in
the committed end-to-end run -- no committed file holds a full typed
R23 ledger (only counts and digests). Both matchers are proven on
typed fixtures in `test_sifter.py`; their zero counts here are a
substrate fact, not a matcher gap. See RESULTS.md for the run.

## 6. Vocabulary drift (design record vs current substrate)

The design record's substrate was verified 2026-12-18 against the R23
slice-1 head. Re-verified for this slice at the current main; the
vocabulary has moved, and slice scope deliberately does not grow with
the drift:

- **Meme payload landed.** `TRANSMIT` / `RECEIVE` / `ADOPT` are now
  emitted (the R23 meme DOE reports their counts), where the design
  record found them design-only. Pattern 11's premise has therefore
  changed; it remains a GAP for slice 1 by scope and is the second
  re-check for a later slice.
- **Unlock events exist in later substrates.** `TECH_UNLOCK{colony,
  node, cause, at}` is emitted by the R24 and R25 substrates, and
  `TECH_LOST` by R25/R28 -- the design record's "no UNLOCK event"
  finding is superseded. Pattern 10 remains a GAP for slice 1 by
  scope; it is the first re-check for a later slice.
- **EXPIRE is cause-coded in R25.** Later EXPIRE records may carry a
  `cause` field (and colonies may carry tech/meme/gene/design fields).
  The normalizer passes unknown fields through untouched, so nothing
  in slice 1 needs to change; no pattern in slice 1 reads `cause`,
  because a sifted line must not present a cause the pattern did not
  bind.
- **R23 legacy mode still degrades to the R18 shape**, which is why
  the normalizer remains necessary.

## 7. Narrativization discipline

Exactly two templates, both from the design record, both consuming
bound variables only:

- daughter-surpasses-parent: "{C} was founded from {P} in {arrive}.
  It went on to launch {n} colonies of its own -- one more than {P}
  ever did. The frontier's center had moved." The template is stated
  for a margin of one; for wider margins the line renders the bound
  difference ("{d} more than") instead, so the text never claims more
  than the bindings hold.
- phoenix: "{S} was first settled in {arrived1} and expired in {at}.
  In {arrived2} a ship from {parent2} settled it again -- generation
  {g}. Whatever ended the first {S} is not in this record. The second
  one is."

The remaining implemented patterns render plain factual lines from
their bindings. No line anywhere in the output attaches a reason,
motive, or cause to an event.

## 8. NOT_IN_SCOPE / NOT_RUN

- Engine changes, new ledger events, viewer changes: out of scope.
  Patterns 10 and 11 wait for a later slice by design.
- Registering an `r33` suite in the shared `run_checks.py` would edit
  an existing file; this slice is new-files-only, so checks run
  directly (`validate_sifter.py`, `test_sifter.py`, `doe_sifter.py`)
  and via this package's own CI workflow.
- A full typed R23 ledger corpus is NOT_RUN (none is committed; see
  section 5). Sifting the R25/R28 substrates' ledgers is likewise
  future work for a later slice.
