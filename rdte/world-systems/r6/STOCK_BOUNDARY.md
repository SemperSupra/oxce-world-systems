# Stock OXCE source comparison — R6 research-only boundary

The three-location R6 microfixture is **invented, not an extracted stock-OXCE rule**. It isolates graph reachability and deterministic actor ordering so those can be falsified independently of OXCE startup and commercial assets. Do not infer native engine parity from Go/Mesa equality.

## Independently checked pinned source

Public upstream `MeridianOXC/OpenXcom@668880bb756852f0734cfe92e438e400080a2f4d` exact source excerpts read 2026-12-09 through the GitHub connector:

| Verified source (Git blob) | Exact range | Read-only observation | Qualification limit |
| --- | --- | --- | --- |
| `src/Geoscape/GeoscapeState.cpp` (`5b4ea2d66c1e7dfe411a8c89531f044e12405979`) | 1940–1984 | Craft maintenance visits bases and crafts in container iteration order; calls `Craft::refuel()` only when status is `STR_REFUELLING`; callback may notify or auto-patrol. | Exact runtime iteration order, saved-game ordering, real mod and user effects not tested. |
| `src/Savegame/Craft.cpp` (`177232bb17bde471f43bdc4ea2332ba36e184652`) | 1299–1344 | Refuel may remove one base-local fuel item immediately, transition to READY when partially fueled but item unavailable, or enter low-fuel/notification behavior; full fuel can still require rearming. | The original toy has no craft statuses, conditional fuel rules, or low-fuel flag. |
| Same Craft source | 1133–1167 | Craft checkup prioritizes repair, rearm, refuel, then ready. | Not a generic resource allocation engine. |
| `src/Mod/RuleCraft.cpp` (`f89ba2ae0d2cbd98d876f9e8568f88d0c3647da5`) | 217–239 | Refuel item is linked after rules load; unrelated capacity checks exist. | Rule binding and mod reachability require separate review. |
| `src/Savegame/Transfer.cpp` (`babca51db06705676d5cd7e3b6876e8b07902470`) | 297–325 | Transfer decrements its remaining hours and credits arrived items to the destination base's storage only after arrival. | Do not treat in-transit stock as immediately borrowable at another site. |

## Candidate bridge for the owning B/E workcell

- **Primary stock system hypothesis:** Within a base, multiple refueling craft competing for a shared item can exhibit allocation differences if craft processing order changes. The exact source supports the *possibility* of ordered contention, not verified reachability for an installed ruleset.
- **Discriminating OXCE treatment:** Compare fixed base inventory, craft statuses/fuel/rates, and saved-game craft order with policy and RNG held fixed; measure item consumption, craft readiness, notifications, and save/reload consequences. Do **not** substitute a synthetic 3-node transfer graph for these inputs.
- **Negative controls:** no item-fuel requirement, refueling-ineligible craft status, no local inventory, item in transit but not arrived, partial-fuel ready transition, checkup's repair/rearm priority.
- **Independent reproduction gate:** read actual installed rules, allowed source/build commit, factor parser/consumer evidence, copied isolated save, native stock runtime, experimental unit and holdout. Engine #15 and local-asset approvals unchanged.
- **TRIZ contradiction:** aggregate readiness and simple allocation model reduce experiment cost but erase item location, timing and order-dependent state transitions; use exact source law and rich event journal only where the actual target requires them.

This text paraphrases public source behavior. It does not redistribute engine code, commercial media or private artifacts; all claims remain `VERIFIED_SOURCE`, runtime `NOT_RUN`, not product acceptance.
