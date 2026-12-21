# R31 — Regionally Divergent Historical Knowledge & Archive-vs-Ledger Layer

**Status: IMPLEMENTED.** The layer specified below has landed; its qualification DOE results are committed in `results-knowledge.json` (8 cases, KH1–KH8, all passing) and registered in the report explorer. This document is retained as the design record. It specifies a generic, reusable epistemic and archival layer over the landed world-systems engines, separating the **immutable ground-truth event ledger** from **time-indexed observations, assertions, carriers, archives, and remembered narratives**.

Host substrates: R26 two-carrier diffusion (`carriers.json`, `TRANSMIT`/`RECEIVE`/`ADOPT`), R28 regression and recovery (`regression.json`, `TECH_LOST`/`REMNANT_LOST`/`TECH_UNLOCK{cause=recovery}`), and R29 scenario feasibility matcher (`feasibility.json`). This design changes no engine and no baseline catalog.

## 0. Why this exists, and the admission test

Prior engines emit a single global event ledger: every settled colony's `SETTLE`, `EXPIRE`, `TECH_LOST`, or `SCHISM` is recorded as ground truth. Real historical knowledge is not global: a colony knows only what it witnessed, received by causal transmission, preserved in an archive, or rediscovered after a dark age. Conflating "it happened in the ledger" with "colony X knows it at year T" prevents modeling lost history, contested accounts, correlated rumors, and rediscovery.

Admission test: **every knowledge claim in a colony's archive or narrative must trace to a causal chain of ledger events, observations, and carriers — never to unmediated reads of the global ledger.**

## 1. Separation of Ledger vs Epistemic Layers

1. **Immutable Event Ledger (`ground_truth`):** Append-only, canonical-SHA-256-sealed events emitted by the host engine. Never mutated by observers or archives.
2. **Observations (`OBSERVATION`):** Created when a witness colony/observer is within sensory/communication horizon of an event (`observation_time >= event_time`).
3. **Records & Assertions (`ASSERTION`):** Written or encoded claims (`record_time >= observation_time`) citing a subject event or prior assertion, carrying `epistemic_status ∈ {direct-witness, transmitted, inferred, contested, retracted}` and `root_assertion_id` (lineage root).
4. **Carriers & Transmission (`TRANSMIT` / `RECEIVE`):** Reuses R26 carrier classes (`genetic`, `design`, `memetic`, `normative`) at `<= c` (`transmission_receipt_time >= record_time + leg_ly / speed_c`).
5. **Archives (`ARCHIVE`):** Regional/institutional repositories at a site or polity (`access_policy ∈ {public, institutional, restricted}`), subject to R28-style decay/loss (`ARCHIVE_LOST` analogous to `TECH_LOST` vault/population loss) and `retrieval_time >= max(record_time, transmission_receipt_time)`.

## 2. Provenance, Correlated Copies, and Drift

- **Source Lineage (`root_assertion_id`):** Two archives holding copies derived from the same `root_assertion_id` count as **one** independent witness, never two. Independent corroboration requires distinct `root_assertion_id` lineages from distinct observation events.
- **Causal Ordering Invariant:** Any claim where `retrieval_time < transmission_receipt_time` (for non-local events) or `observation_time < event_time` is rejected as **impossible foreknowledge** (`CausalOrderError`).
- **Linguistic & Memetic Drift:** Across isolation or high R25 drift (`|D_holder - issuer_drift|`), transmitted assertions accumulate fidelity loss or fork (`ASSERTION_FORK`), analogous to R26 `DESIGN_FORK` and R25 `BELIEF_FORK`.
- **Rediscovery & Correction:** Retrieving a surviving archive or re-observing physical remnants (`REMNANT_LOST` / `TECH_UNLOCK{cause=recovery}`) can supersede an earlier erroneous narrative (`epistemic_status = retracted`).

## 3. Grounding

| Mechanism | Tier | Anchor |
|---|---|---|
| Causal light-cone / transmission delay (`<= c`) | PUBLISHED | Special relativity; R23/R26 `TRANSMIT`/`RECEIVE` timing |
| Correlated-copy non-independence (stemmatic lineage) | PUBLISHED | Textual criticism / Lachmannian stemmatology; Bayesian source correlation |
| Archive loss & remnant recovery | DERIVED | R28 `TECH_LOST` (vault/population) and `REMNANT_LOST` |
| Epistemic separation over R29 pattern matcher | NOVEL | Dual-layer ledger vs observation/assertion/archive model |

## 4. Neutral Qualification Cases (`KH1`–`KH8`)

The future implementation slice proves itself against 8 neutral fixture cases:
- **KH1 (`no-witness-vs-witness`):** Unobserved outer-system `EXPIRE` leaves zero local assertions; observed event creates a `direct-witness` record.
- **KH2 (`conflicting-honest-accounts`):** Two observers at different `D` record conflicting `epistemic_status = contested` assertions over the same event without mutating the ground-truth ledger.
- **KH3 (`isolation-vs-contact`):** Isolated colony retains stale/drifted view; contact (`RECEIVE`) updates its archive at `transmission_receipt_time`.
- **KH4 (`surviving-vs-lost-archive`):** R28 vault/population regression triggers archive loss at site A while site B's copy survives.
- **KH5 (`copies-vs-independent-provenance`):** Three copies sharing `root_assertion_id` count as `independent_witnesses = 1`; two distinct observations count as `2`.
- **KH6 (`restricted-access`):** `access_policy = restricted` blocks retrieval by non-member polities (`ACCESS_DENIED`), while `public` permits retrieval.
- **KH7 (`discovery-correcting-prior-view`):** Archive rediscovery (`retrieval_time > event_time`) retracts a prior erroneous assertion and updates regional knowledge.
- **KH8 (`impossible-knowledge-before-receipt`):** Negative control: asserting knowledge of a remote event before `event_time + leg_ly / speed_c` fails validation (`CausalOrderError`).

## 5. NOT_IN_SCOPE

Engine code changes, private canon/narratives, story generation.
