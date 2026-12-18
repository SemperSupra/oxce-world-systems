# R14 source relationship and nonclaims

**Upstream read-only public source:** `MeridianOXC/OpenXcom@668880bb756852f0734cfe92e438e400080a2f4d`. This document paraphrases specific source sections. No GPL engine implementation or commercial data is copied into the original synthetic fixture.

| Mechanism motivating the experiment | Exact source and Git blob | Claim tier |
|---|---|---|
| `Craft::load` reads `fuel`, `excessFuel`, `status`, and `lowFuel` independently; `Craft::save` writes them, with `lowFuel` and `excessFuel` omitted when false/zero. | [Craft.cpp lines 118–126, 191–196, 339–366](https://github.com/MeridianOXC/OpenXcom/blob/668880bb756852f0734cfe92e438e400080a2f4d/src/Savegame/Craft.cpp#L118-L126), blob `177232bb17bde471f43bdc4ea2332ba36e184652` | VERIFIED_SOURCE |
| An item-backed `Craft::refuel` can use one base item, update fuel/excess accounting, issue a shortage message once, and change READY/REFUELLING status. | [Craft.cpp lines 1299–1344](https://github.com/MeridianOXC/OpenXcom/blob/668880bb756852f0734cfe92e438e400080a2f4d/src/Savegame/Craft.cpp#L1299-L1344), same blob | VERIFIED_SOURCE |
| `Craft::setFuel` can return whole items for excess fuel, retaining the fractional remainder. Actual loaded refuel rates and stock may vary. | [Craft.cpp lines 802–828](https://github.com/MeridianOXC/OpenXcom/blob/668880bb756852f0734cfe92e438e400080a2f4d/src/Savegame/Craft.cpp#L802-L828), same blob | VERIFIED_SOURCE |
| `Craft::reuseItem` can reactivate READY partial-fuel craft upon the appropriate item, only subject to status, ammo, repair and other priority constraints. | [Craft.cpp lines 1888–1924](https://github.com/MeridianOXC/OpenXcom/blob/668880bb756852f0734cfe92e438e400080a2f4d/src/Savegame/Craft.cpp#L1888-L1924), same blob | VERIFIED_SOURCE |
| The geoscape maintenance loop invokes refueling only for currently REFUELLING craft in base/craft iteration order. | [GeoscapeState.cpp lines 1940–1984](https://github.com/MeridianOXC/OpenXcom/blob/668880bb756852f0734cfe92e438e400080a2f4d/src/Geoscape/GeoscapeState.cpp#L1940-L1984), blob `5b4ea2d66c1e7dfe411a8c89531f044e12405979` | VERIFIED_SOURCE |

## Explicit experimental simplifications

The R14 finite machine has one synthetic craft, fuel maximum 3, item-backed refuel rate 2, base inventory 0..2, an excess remainder 0..1, a boolean low-fuel latch, and two statuses (READY/REFUELLING). It permits two artificial experiment actions: `tick` and `deliver`. A delivery of one matching fuel item can reactivate a partial READY craft. A delivery into full storage is treated as a no-op, **not an OXCE storage/transfer rule**. Initial states range over all 96 combinations, including some possibly unreachable with actual OXCE rules. The synth observer displays `(fuel,stock,status)` and event notifications, but **actual player/UI visibility is not established**.

No weapon rearming, repair, auto-patrol, air combat, item metadata, more than one craft, loaded ruleset, item/transfer phase, actual save file or engine scheduler is instantiated. The uniform synthetic state distribution and three-action rollout are mathematical tests, not empirical campaign frequencies.

**Important distinction:** R14 multi-step equivalence class counts and information policy audits are exact **within this deliberately constructed state machine only**. Native OXCE state reachability, actual player information surfaces, save/reload fidelity and gameplay merit remain NOT_RUN under existing Engine/local admission. This source trace is a candidate for the existing private #57 owning writer, not a unilateral release gate.
