# R31 — Historical Knowledge & Archive-vs-Ledger Layer Results

**Status: IMPLEMENTED** (`knowledge.py`, `test_knowledge.py`, `doe_knowledge.py`, `results-knowledge.json`).

## 1. Implementation Summary
- [knowledge.py](knowledge.py): Implements `ImmutableLedger` (read-only canonical SHA-256 wrapper), `KnowledgeStore` (`OBSERVATION`, `ASSERTION` with `root_assertion_id` lineage, `transmit_assertion` with `<= c` receipt timing & `ASSERTION_FORK` drift, `ARCHIVE` with `access_policy` & `ARCHIVE_LOST` decay, `retract_assertion`, and `independent_witness_count`), and `CausalOrderError` / `AccessDeniedError` enforcement.
- [test_knowledge.py](test_knowledge.py): 4 unit tests covering ledger immutability, impossible-foreknowledge rejection (`KH8`), correlated-copy witness counting (`KH5`), and restricted archive access (`KH6`).
- [doe_knowledge.py](doe_knowledge.py): Qualification DOE executing `KH1`–`KH8` deterministically.

## 2. Qualification DOE Findings (`results-knowledge.json`)
Digest: `57c2d0a38bf3be751a0089d427ade97ca9616a28edb86748fa7d6ed758469ba6`

| Case | Scenario | Outcome |
|---|---|---|
| **KH1** | `no-witness-vs-witness` | `PASS` (missed observation -> `None`; observed -> `direct-witness`) |
| **KH2** | `conflicting-honest-accounts` | `PASS` (two `contested` assertions; ground-truth ledger digest unchanged) |
| **KH3** | `isolation-vs-contact` | `PASS` (`receipt_time: 2415.0`, `drifted: true`) |
| **KH4** | `surviving-vs-lost-archive` | `PASS` (`lost_count: 0`, `surviving_count: 1`) |
| **KH5** | `copies-vs-independent-provenance` | `PASS` (3 correlated copies -> `1` independent witness; 2 distinct -> `2`) |
| **KH6** | `restricted-access` | `PASS` (`AccessDeniedError` raised for non-owner polity) |
| **KH7** | `discovery-correcting-prior-view` | `PASS` (retracted prior assertion -> `retracted`) |
| **KH8** | `impossible-knowledge-before-receipt` | `PASS` (`CausalOrderError` raised when `retrieval_time < transmission_receipt_time`) |

## 3. NOT_RUN
- Go-engine binary integration for `ARCHIVE`/`OBSERVATION` is deferred (R31 is a read-only epistemic layer over landed canonical ledgers).
