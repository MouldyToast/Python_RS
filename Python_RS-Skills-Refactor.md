# Python_RS skills continuation plan

`rev243_refactor` · Revision 243 · Cache 2796 · [Project instructions](AGENTS.md) · [Pinned OpenRune][or]

## Current checkpoint

**A1 is open. Next compare selection and quantity replies.** Start at
[Fletching](content/skills/fletching/fletching.py) `_on_knife_log`. Follow
the selected option through [dialogs](api/player_output/dialogs.py)
`_skill_menu_continue` to `_start_recipe`. Compare [Smithing](content/skills/smithing/smithing.py)
`_open_anvil` through `_smith_product`, including an explicitly selected bar.

| Compare | What to establish |
| --- | --- |
| [Jewellery](content/skills/crafting/crafting.py) and anvils | Follow `bind_make_quantity`, Make-X and the saved count. Check which interface can accept a reply after close, reopen or replacement. |
| [Shipyard workbench](content/skills/sailing/sailing_shipyard_workbench.py) and Fletching | Follow `_open_skillmulti` through `_select_recipe`. Distinguish the menu maximum from what the selected recipe can still make. |
| Pinned OpenRune | Compare [SkillingMenu] and [FletchingAction] with [AnvilSmithingScript] and [GoldCraftingInterface]. Both interfaces use [MakeQuantity]. Identify which duplicate handling Python can remove. |

Use [recipe exchanges](tests/test_recipe_exchanges.py) and [workbench tests](tests/test_sailing_workbench.py)
to check revoked options, stale replies, changed supplies and oversized counts.
Keep bar choice, ammunition sets and recipe limits with their owners.
Finish this comparison and stop. Leave A2 pending.

## A. Shared behaviour

- [ ] **A1. Fletching and Smithing comparison.** Tool checks, ammunition batch sizing and reward timing, registration and definition validation are covered. Fletching derives pairs and costs from one recipe type. Smithing resolves its grid from enums. Both reuse item and quantity checks. Finish selection, scheduling, payment and cancellation before closing A1.
- [ ] **A2. Material availability.** Compare complete makes across skills and item charging. Establish the unit, eligible stacks, repeated costs and alternatives before sharing arithmetic. Preserve menu limits and recheck at payment.
- [ ] **A3. Production and inventory ownership.** Compare Crafting, Cooking, Herblore, Smithing, Fletching, Prayer and the workbench. Consolidate equivalent validation, payment, reward and cancellation rules. Preserve workbench inventory staging and update order relative to XP.
- [ ] **A4. Registration and definition ownership.** Trace dumps and packed cache through discovery to held pairs, location verbs, interface buttons and fallbacks. Check missing symbols, reversed or duplicate keys and two server boots. Compare unlock sources with shipyard schematics and `learn_from_item`.

### Remaining A1 checks after selection

- **Scheduling and validation.** Follow [production_task](api/skills/production_task.py) from guard and first animation through payment, repeats and cleanup. Compare `_log_cut_step` and `_bolt_tip_step` with `_can_smith` and `_smith_step`. Trace strong and weak queues in OpenRune before comparing ticks. Check failure message order.
- **Payment and rewards.** Check full inventory, failed exchange and retry. Distinguish random ogre yields, XP per bar, failed iron, gold equipment and double moulds. Trace furnace priority and [CannonBallScript] pickup timing independently.
- **Cancellation.** Compare actual drop, equip, walk, menu replacement, death and logout with direct fixture mutation. Verify that stale callbacks cannot clear newer tasks or award twice.

### A2 comparisons

| Paths | Preserve |
| --- | --- |
| Fletching ammo and Herblore potions, tar and cape perk | Whole units versus partial sets, one-make shortcuts, missing ingredient feedback and held tools. |
| Cooking combinations and Smithing | Pool interchangeable ingredients. Resolve bar costs and mould-dependent steel consumption before counting. |
| Shipyard workbench and [BuildRequirements](api/skills/build_requirements.py) | Check repeated IDs, zero rows and invalid costs. Material totals and space checks serve different purposes. |
| Item charging in `eye_of_ayak.py`, `warped_sceptre.py`, `tumekens_shadow.py` and `zoryas_tome.py` | Compare mixed restricted stacks, free capacity and prompt-time rechecks. Keep charge metadata with the item. |

### Existing owners to check before extracting shared code

- [Inventory API](api/inv_plugin/inventory_api.py) and [inventory planning](engine/game/inv.py) own atomic exchanges. [Skill XP](api/skills/skill_xp.py) and [stats](api/stats/stats.py) apply modifiers and rounding.
- [Script DSL](api/script/script_dsl.py), [SkillPlugin](api/skills/skill_plugin.py), [SkillRegistry](api/skills/skill_registry.py) and [recipe unlocks](api/skills/recipe_unlocks.py) cover registration and dispatch. Search direct PluginScript and EventBus callers too.
- Compare [gathering](api/skills/gathering_loc.py), gathering tools and success rates before sharing node logic. Keep mobile NPC identity distinct from scenery.
- Check [route liveness](tests/test_loc_interaction_liveness.py) and [anchored builds](tests/test_sailing_build_lifecycle.py) when changing movement. Distinguish stationary cancellation from builds that finish or refund after movement. Preserve deck timing and trim replacement.
- For delayed hits, check logout, NPC form changes and new lives before moving XP or kill credit.

## B. Production skills

Complete a whole-skill review even when A has already migrated one common operation. Each entry names its peers and a concrete behaviour that can distinguish correct consolidation from a regression.

- [ ] **B1. Fletching** — Compare Smithing, Crafting and Herblore. Cover log cutting, stringing, assembly, gem tips, ammo, Celastrus and ogre variants. Review shared task starts and recipe-specific steps, tool loss, broad unlocks, reversed pairs, partial batches and random yields. Use FletchingAction and FletchingRecipe. Compare crossbow hammer coverage, ammo shortcuts, animation, timing and XP separately from batch arithmetic.
- [ ] **B2. Smithing** — Compare Fletching and Crafting jewellery. Trace anvil selection, Make-X, furnace priority, iron failure, gold bonuses, ordinary and double moulds. Check current versus explicitly selected bars and stale buttons. Use AnvilSmithingScript, SmeltingScript and CannonBallScript.
- [ ] **B3. Crafting** — Compare spinning and weaving with Fletching, gold and silver interfaces with Smithing, and tanning with paid inventory exchanges. Cover alternate inputs, thread rolls, pottery, glass, moulds and payment after prompt replacement. Check MakeQuantity, GoldCraftingInterface and TannerInterface.
- [ ] **B4. Herblore** — Compare cleaning, unfinished potions, complex potions, tar and mixes against Fletching and Cooking. Test one versus many, partial quantities, boosts expiring and chemistry charges spent only on success. Check HerbloreDefinitions and AmuletOfChemistryScript.
- [ ] **B5. Cooking** — Compare cooking.py, cooking_combo.py, milk_churning.py, gnome_cocktails.py and wine_creation.py. Preserve pooled alternatives, burn outputs, returned containers, recipe switching and independent fermentation. Check CookingEvents, WineEvents and assembly scripts.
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
- [ ] **D2. Prayer** — Compare offering and slime tasks with Cooking and Herblore. Separately trace prayer activation, drain and restoration across interfaces and combat. Verify immediate versus repeated offerings, floor changes and clock boundaries.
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
[CannonBallScript]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/smithing/src/main/kotlin/org/rsmod/content/skills/smithing/CannonBallScript.kt
