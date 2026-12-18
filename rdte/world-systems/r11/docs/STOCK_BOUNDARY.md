# Read-only public OXCE source-boundary findings (not an engine-port)

These pointers are to public upstream source at the pinned MeridianOXC/OpenXcom commit `668880bb756852f0734cfe92e438e400080a2f4d`. Public source is GNU GPL; this document paraphrases the observed relationships without copying the implementation.

| Mechanism | Exact public source | Confidence |
| --- | --- | --- |
| Maintenance iterates bases then craft, refueling only eligible status | [GeoscapeState.cpp lines 1940–1984](https://github.com/MeridianOXC/OpenXcom/blob/668880bb756852f0734cfe92e438e400080a2f4d/src/Geoscape/GeoscapeState.cpp#L1940-L1984); Git blob `5b4ea2d66c1e7dfe411a8c89531f044e12405979` | VERIFIED_SOURCE |
| Item-backed refuel deducts from base-local inventory, with partial-fuel and maintenance status handling | [Craft.cpp lines 1299–1344](https://github.com/MeridianOXC/OpenXcom/blob/668880bb756852f0734cfe92e438e400080a2f4d/src/Savegame/Craft.cpp#L1299-L1344); Git blob `177232bb17bde471f43bdc4ea2332ba36e184652` | VERIFIED_SOURCE |
| Repair/rearm/refuel/ready checkup states are prioritized | [Craft.cpp lines 1133–1167](https://github.com/MeridianOXC/OpenXcom/blob/668880bb756852f0734cfe92e438e400080a2f4d/src/Savegame/Craft.cpp#L1133-L1167) | VERIFIED_SOURCE |
| Timed transfer arrival credits destination storage | [Transfer.cpp lines 297–325](https://github.com/MeridianOXC/OpenXcom/blob/668880bb756852f0734cfe92e438e400080a2f4d/src/Savegame/Transfer.cpp#L297-L325); Git blob `babca51db06705676d5cd7e3b6876e8b07902470` | VERIFIED_SOURCE |

**No equivalence claim:** The R11 model invents a two-tick horizon, at-most-one-unit refuel/day, fixed three-craft locations, phase treatment, simple `ready=fuel>=1` predicate, and two-base capacity. Real stock OXCE has many other conditions, status transitions, rates, services, and arrival semantics. We do not claim these hypothetical interventions are expressible in a stock ruleset or can be executed in native OXCE. Cross-engine microfixture parity and synthetic DOE are separately useful method tests only. Source-to-runtime correspondence, rights-cleared original game reference and native-save controls remain `NOT_RUN` under existing engine and local gates.
