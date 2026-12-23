# Python_RS skills continuation plan

`rev243_refactor` · Revision 243 · Cache 2796 · [Project instructions](AGENTS.md) · [Pinned OpenRune][or]

## Current checkpoint

**A3 Crafting leather shield payments.** Start at [Crafting](content/skills/crafting/crafting.py)
`_on_leather_shield`. Trace both frame and leather orders through selection and
`_leather_shield_step`. Compare pinned Crafting.kt shield rows, CraftingApi and
CraftingWorker. Check live hammer, frame, hides and nails, interrupted repeats
and refused output before XP.

## A. Shared behaviour

- [x] **A1. Fletching and Smithing comparison.** [Production tasks](api/skills/production_task.py) own interruptible runs, including the first anvil strike. [Skill products](api/skills/skilling_products.py) own payment and XP. Death now uses shared interface cleanup so stale anvil clicks cannot spend bars.
- [x] **A2. Material availability.** [Recipe quantities](api/skills/recipe_definitions.py) replace fixed-cost divisions across skills and weapons. Keep pooled alternatives and stack eligibility in content. Staff replies respect the displayed cap from [EyeOfAyakCharging] and can shrink with live stock. Shadow requires full payment as in [TumekensShadowCharging]. Mixed stacks and stale replies are covered.
- [ ] **A3. Production and inventory ownership.** [Skill products](api/skills/skilling_products.py) own gem, potion, workbench, cocktail and soda ash awards. Seaweed pays atomically on Cooking surfaces and Firemaking fires at tick two without XP. Both furnace inputs use one glass recipe for registration, checks and payment. Glass and bucket commit together before XP or neither is paid. Keep the two-tick cycle. Cook and item use share selection and a four-tick payment. Burns consume one raw without XP. Cake returns its tin on either result or the whole exchange fails. Churning locks the source at cycle start. Only milk returns a bucket. All six exchanges commit before awarding the XP difference. Pinned OpenRune has no churn handler. Cooking combinations select live ingredients and their containers together. Late space loss cancels only the unpaid make. Cocktail garnish returns the shaker on either side of heating. Cape mixes grant cleaning XP only. Workbench sets commit once before XP and refresh inventory afterwards. Workbench space loss cancels without spending. [Wine](content/skills/cooking/wine_creation.py) commits backpack and bank separately before rounding XP. [Inventory](api/inv_plugin/inventory_api.py) handles Prayer payments and clicked container returns. Burial and scattering spend only the clicked slot. Both read the server tick directly and share a one-tick delay that survives a failed inventory write. Altars accept bones only. Each immediate or four-tick step requires a committed exchange or a Chaos save with a live bone before effects and XP. Manual grinding spends a bone at loading and a pot at collection. A refused swap keeps the grind for retry. Stale recipes release the loader and a second click cannot collect twice. Slime fills immediately and every three ticks while stationary. Only paid fills animate. Missing buckets stop silently on repeats and space refusal preserves the bucket. Worship uses recipe order and pot XP. One attempt per tick returns both empties before animation, XP and token credit. Disciple claims use a deferred inventory exchange. Refusal preserves all credit. Clearing paid credit before refresh prevents duplicate payouts after a failed write. One leather menu handler checks live requirements before animation and payment. Studs or Kebbit claws commit with the base item. Sewing keeps the one-in-six thread roll and four-tick cycle. Refused output spends nothing. Tanning closes only on successful exchange. Failed iron keeps an input-only exchange. Each paid failure counts once without a bar or XP. Ring and ore are checked at payment. Fletching recipes calculate costs and yield together. Ogre ammo pays in sixes, including partial sets limited by live feathers. Check remaining Crafting, Cooking, Smithing and Prayer paths against [SkillingProducts] and [PlayerQueueProcessor]. Preserve staged payment and XP order.
- [ ] **A4. Registration and definition ownership.** Trace dumps and packed cache through discovery to held pairs, location verbs, interface buttons and fallbacks. Check missing symbols, reversed or duplicate keys and two server boots. Compare unlock sources with shipyard schematics and `learn_from_item`.

### Existing owners to check before extracting shared code

- [BuildRequirements](api/skills/build_requirements.py) ignores zero rows. Keep workbench material counts separate from space checks and staged payment.
- [Inventory API](api/inv_plugin/inventory_api.py) and [inventory planning](engine/game/inv.py) own atomic exchanges. [Skill XP](api/skills/skill_xp.py) and [stats](api/stats/stats.py) apply modifiers and rounding.
- [Script DSL](api/script/script_dsl.py), [SkillPlugin](api/skills/skill_plugin.py), [SkillRegistry](api/skills/skill_registry.py) and [recipe unlocks](api/skills/recipe_unlocks.py) cover registration and dispatch. Search direct PluginScript and EventBus callers too.
- Compare [gathering](api/skills/gathering_loc.py), gathering tools and success rates before sharing node logic. Keep mobile NPC identity distinct from scenery.
- Check [route liveness](tests/test_loc_interaction_liveness.py) and [anchored builds](tests/test_sailing_build_lifecycle.py) when changing movement. Distinguish stationary cancellation from builds that finish or refund after movement. Preserve deck timing and trim replacement.
- For delayed hits, check logout, NPC form changes and new lives before moving XP or kill credit.

## B. Production skills

Complete a whole-skill review even when A has already migrated one common operation. Each entry names its peers and a concrete behaviour that can distinguish correct consolidation from a regression.

- [ ] **B1. Fletching** — Compare Smithing, Crafting and Herblore. Cover log cutting, stringing, assembly, gem tips, ammo, Celastrus and ogre variants. Review shared task starts and recipe-specific steps, tool loss, broad unlocks, reversed pairs, partial batches and random yields. Use [SkillingMenu], [FletchingAction] and FletchingRecipe. Compare crossbow and brutal arrow hammer requirements, ammo shortcuts, animation and timing. Reconcile per-item XP for bronze arrows, rune javelins and jade, dragonstone and onyx dragon bolts with pinned FletchingTables and existing tests.
- [ ] **B2. Smithing** — Compare Fletching and Crafting jewellery. Trace anvil selection, Make-X, furnace priority, iron failure, gold bonuses, ordinary and double moulds. Check current versus explicitly selected bars and stale buttons. Use [AnvilSmithingScript], [SmeltingScript] and [CannonBallScript].
- [ ] **B3. Crafting** — Compare spinning and weaving with Fletching, gold and silver interfaces with Smithing, and tanning with paid inventory exchanges. Cover alternate inputs, thread rolls, pottery, glass, moulds and payment after prompt replacement. Review pinned five-use thread spools, costume needles and spiked vambrace XP before changing those rules. Check [MakeQuantity], [GoldCraftingInterface] and TannerInterface.
- [ ] **B4. Herblore** — Compare cleaning, unfinished potions, complex potions, tar and mixes against Fletching and Cooking. Test one versus many, partial quantities, boosts expiring and chemistry charges spent only on success. Check [HerbloreDefinitions] and AmuletOfChemistryScript. Charge storage uses 16173 (Alchemist’s amulet) because cache 2796 lacks OpenRune’s custom 64498.
- [ ] **B5. Cooking** — Compare cooking.py, cooking_combo.py, milk_churning.py, gnome_cocktails.py and wine_creation.py. Preserve pooled alternatives, burn outputs, returned containers, recipe switching and independent fermentation. Check CookingEvents, WineEvents, [PieAssemblyEvents] and [PizzaAssemblyEvents].
- [ ] **B6. Firemaking** — Compare firemaking.py, campfire.py and fires.py with Hunter and Cooking. Verify stationary completion, log payment, original fire identity, movement, expiry and replacement. Compare BurnLogEvents and CampfireEvents.

## C. Gathering, timed resources and interactions

- [ ] **C1. Mining** — Compare Woodcutting and Fishing. Start at MiningPlugin and GatheringLocPlugin. Verify pickaxe eligibility, boosts, success rolls, competing miners, depletion, respawn and side drops. Compare Mining and MiningSideDropsScript.
- [ ] **C2. Woodcutting** — Compare Mining timers and rewards. Test two cutters, first swing, tree replacement, interruption, axe selection and restoration. Check TreeCutting and WoodcuttingRates. Retain tree-specific depletion rules.
- [ ] **C3. Fishing** — Compare _FishingAction and _fish with scenery gathering and Hunter. Test moving spots, NPC slot reuse, bait depletion, full inventory and catch selection. Compare Fishing and FishingCatchLogic.
- [ ] **C4. Hunter** — Compare stationary trap laying with Firemaking and anchored builds with Construction. Trace trap ownership, movement, expiry, catches and logout. Explain which work intentionally survives movement.
- [ ] **C5. Farming** — Compare patch processing and compost with wine fermentation and world expiry. Trace wall time, offline growth, bin capacity, bucket variants, leprechaun storage and persistence. Check FarmingSaplingsScript and ProduceContainersScript for matching paths.
- [ ] **C6. Thieving** — Compare stalls with Mining and pickpockets with NPC interactions. Trace guard checks, stun, damage, success rolls, loot capacity, depletion and target replacement. Check ThievingScript and ThievingChestScript where applicable.
- [ ] **C7. Agility** — Compare agility.py, agility_helpers.py and course scripts with existing movement and route operations. Trace protected crossings, forced movement, interruption, landing, lap credit and marks. Award completion once.

## D. Skills with several owners

- [ ] **D1. Runecrafting** — Compare _craft, altar item use and essence_pouch.py with inventory exchanges and container actions. Check essence priority, multiple outputs, pouch capacity, degradation and interrupted travel. Compare RunecraftAction and EssencePouchScript.
- [ ] **D2. Prayer** — Compare offering and slime tasks with Cooking and Herblore. Separately trace prayer activation, drain and restoration across interfaces and combat. Verify immediate versus repeated offerings, floor changes and clock boundaries. Compare grinder coverage, ZealotRobes input saves and pending token persistence with EctoShared.
- [ ] **D3. Magic** — Compare alchemy, enchantment, offerings, item and scenery targets, teleport prompts and combat casting. Follow rune payment, charges, XP, delayed effects and target identity. Distinguish cast, arrival and impact. Check DarkLureSpell where applicable.
- [ ] **D4. Slayer** — Compare slayer.py with dialogue, persistence, NPC death hooks and item effects. Verify assignment, cancellation, task credit, streaks, unlocks and reconnect. Compare SlayerTaskChoiceScript and bracelet scripts.
- [ ] **D5. Construction** — Compare construction.py and rooms with the Sailing workbench, Smithing and Crafting. Trace tools, material totals, build selection, delayed edits, room identity, removal and house teardown. Preserve valid pending work and reject stale selections.
- [ ] **D6. Sailing** — Review shipyard and workbench first, then boarding, cargo, helm, charting and task rewards. Compare shared construction and inventory operations, world versus deck positions, owner and guest effects, dock changes and logout. Track separate responsibilities under this entry.

At the pinned revision there is no same-named top-level folder under OpenRune content/skills for Agility, Construction, Hunter or Sailing. Search the rest of the reference for corresponding operations. Record any missing equivalent. Keep Python-specific gameplay where no equivalent exists.

## E. Combat stats outside the skill folders

Start in api/stats/stats.py, api/combat/combat_scripts/combat_pvn.py, api/combat/attack_manager.py and api/combat/combat_manager/special_attack_manager.py. Compare ordinary attacks, special attacks and content overrides. Trace the same damage event across these entries so that one shared fix covers all affected callers.

- [ ] **E1. Attack** — Verify accurate and shared-style XP, eligible damage and rounding.
- [ ] **E2. Strength** — Verify aggressive and shared-style splits, special hits and zero damage.
- [ ] **E3. Defence** — Compare defensive melee, longrange and defensive Magic splits.
- [ ] **E4. Ranged** — Compare standard attacks, multi-hit effects, ammo consumption and XP caps.
- [ ] **E5. Hitpoints** — Reconcile damage-based XP across combat styles, overkill, misses and secondary hits. Check that death and delayed impacts cannot pay twice.

## F. Close the review

- [ ] **F1. Search for bypasses.** Search content outside skills, including items, interfaces, NPC scripts, shops and transports. Look for direct inventory writes, XP changes, queued callbacks, timers, dialogue state, cancellation and repeated definitions. Trace aliases and indirect registrations. Record separate work for unrelated systems.
- [ ] **F2. Verify ownership.** Trace live callers, ownership and deliberate exceptions for each shared rule. Remove dead registrations only after checking discovery, startup and real dispatch. Resolve duplicate paths or document the concrete blocker.
- [ ] **F3. Verify integration.** Exercise normal use, refusal, interrupted actions, stale replies, delayed work, logout, reconnect, inventory rollback and cleanup. Compare tick-by-tick results. Apply the impact table in AGENTS.md. Report client coverage, failures, skips and manual gaps at delivery. Recheck the current branch before marking complete.

[or]: https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338
[SkillingMenu]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/utils/src/main/kotlin/org/rsmod/content/skills/SkillingMenu.kt
[FletchingAction]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/fletching/src/main/kotlin/org/rsmod/content/skills/fletching/FletchingAction.kt
[AnvilSmithingScript]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/smithing/src/main/kotlin/org/rsmod/content/skills/smithing/AnvilSmithingScript.kt
[GoldCraftingInterface]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/crafting/src/main/kotlin/org/rsmod/content/skills/crafting/interfaces/GoldCraftingInterface.kt
[MakeQuantity]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/crafting/src/main/kotlin/org/rsmod/content/skills/crafting/interfaces/MakeQuantity.kt
[SmeltingScript]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/smithing/src/main/kotlin/org/rsmod/content/skills/smithing/smelting/SmeltingScript.kt
[CannonBallScript]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/smithing/src/main/kotlin/org/rsmod/content/skills/smithing/CannonBallScript.kt
[PlayerQueueProcessor]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/game-process/src/main/kotlin/org/rsmod/api/game/process/player/PlayerQueueProcessor.kt
[HerbloreDefinitions]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/herblore/src/main/kotlin/org/rsmod/content/skills/herblore/HerbloreDefinitions.kt
[SkillingProducts]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/player/src/main/kotlin/org/rsmod/api/player/skilling/SkillingProducts.kt
[PieAssemblyEvents]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/cooking/src/main/kotlin/org/rsmod/content/skills/cooking/PieAssemblyEvents.kt
[PizzaAssemblyEvents]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/cooking/src/main/kotlin/org/rsmod/content/skills/cooking/PizzaAssemblyEvents.kt
[EyeOfAyakCharging]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/other/special-weapons/src/main/kotlin/org/rsmod/content/other/special/weapons/scripts/charge/EyeOfAyakCharging.kt
[TumekensShadowCharging]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/other/special-weapons/src/main/kotlin/org/rsmod/content/other/special/weapons/scripts/charge/TumekensShadowCharging.kt
