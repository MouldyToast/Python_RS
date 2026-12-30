# Python_RS skills continuation plan

`rev243_pure_python` · Revision 243 · Cache 2796 · [Project instructions](../../AGENTS.md) · [Pinned OpenRune][or]

## Current checkpoint

**S10. Container transformations.** Start at `_water` in
[Farming](../../content/skills/farming/farming.py). Trace the clicked slot,
replacement and patch update. Compare [ProduceContainersScript] and
[EssencePouchScript]. Check stale slots, full bags, overflow, partial
withdrawals and rollback before sharing transfers.

The finite can path still removes and adds by ID after a two-tick wait,
then changes the patch. Preserve the infinite can and bottomless bucket
exceptions. OpenRune selects slots in the produce transaction and replaces
degraded pouches separately. These paths have different guarantees.

A3 is paused. Work down S in order, [one responsibility at a time](../../AGENTS.md#one-responsibility-at-a-time).
Apply the completion rule below to each item before continuing. After S,
resume A3 at leather shields, followed by A4 and the whole-skill reviews.
A shared change includes every equivalent caller and removal of the old
path. Do not postpone those migrations to the individual skill reviews.

## S. Shared API and engine responsibilities

**Ownership.** Content chooses the recipe, target, eligibility, refusal message,
random outcome and rewards. The API applies common checks and commits the
chosen operation. The engine owns dispatch, movement, clocks, interaction
identity and inventory plans. Extend an existing operation only where real
callers need the same guarantee. A reviewed difference can stay local.
Keep revision 243, cache 2796, discovery, JSON saves, both clients and tick
order. No parallel scheduler or generic skill hierarchy.

**Execution order.** [Player main](../../engine/process/player_main_process.py)
runs queues, then `player_tick`, then timers before combat queue processing
and interactions. [Player queues](../../engine/game/player_queue.py) run ordinary
callbacks even under protection. Weak callbacks run afterwards, wait for
access and count the requeue pass once. Absolute deadlines run at the
registered listener. [Interaction processing](../../engine/interact/interaction_processor.py)
checks delay and target liveness around movement. A production task checks
its local position on tick.

**OpenRune comparison.** [PlayerInteractionProcessor] validates targets and
preserves replacement interactions. [PlayerQueueProcessor] waits for access before
running weak queues. [PlayerTimerProcessor] treats normal and soft timers
differently under protection. [AnvilSmithingScript] uses a strong first
queue and weak continuations. [FletchingAction] adjusts the repeat countdown.
Compare first and repeat ticks before moving callbacks. Preserve Python’s
listener order and cancellation rules.

**Completion rule.** For each item find callers, aliases, independent handlers,
direct writes and tests across the repository. Follow [AGENTS.md](../../AGENTS.md)
for the pre-edit map and verification. Close the item when equivalent callers
share one owner and tests cover the exceptions, or record evidence for
keeping the existing owners separate. Shared execution changes require full
Python and Node suites.

### Production

- [x] **S1. Delayed step validation.** [Production tasks](../../api/skills/production_task.py) use `recheck_guard` to repeat the opening check before delayed payment, replacing local checks. Immediate and one-tick steps check once. Keep live smelting batches, churn sources and surface rules in content. [Replacement tests](../../tests/test_resumable_actions.py) protect the successor and [Lunar casts](../../tests/test_magic_content_discovery.py) keep runes on target loss.

- [x] **S2. Quantity from menu to run.** [Dialogs](../../api/player_output/dialogs.py) require a limit per slot. [Production start](../../api/skills/production_task.py) caps the selection or Make-X request against live stock, replacing local clamps. Content keeps refusals, pooled inputs and mould choice. [Partial sets](../../api/skills/recipe_definitions.py) round up. [Wine and loom tests](../../tests/test_recipe_exchanges.py) prevent restocks from expanding a run or reviving an empty offer.

- [x] **S3. Payment outcome and continuation.** [Inventory planning](../../engine/game/inv.py) and [skill products](../../api/skills/skilling_products.py) share `ExchangeResult`, replacing input rechecks and blanket space errors. Only an explicit `True` requests a [repeat](../../api/skills/production_task.py). Failed iron can continue and the final offering stops after XP. [Write failures](../../tests/test_sailing_workbench.py) preserve workbench XP before refresh. Clear paid grinder and bag claims before output to prevent replay.

### Interactions and time

- [x] **S4. Start and resume an interaction delay.** [action_due](../../api/skills/skill_plugin.py) replaces local clock checks and Farming’s separate repeat path for patches, bins, stalls, pickpockets, trap operations and altars. [Interaction state](../../engine/interact/interaction_state.py) owns the wait alongside the player cooldown. Tree chopping uses S5. Missed ticks restart. [Regression tests](../../tests/test_skill_interaction_delay.py) cover foreign cooldowns, replacement traps and both movement passes.

- [x] **S5. Gathering attempts.** [Player](../../api/player/player.py) owns both deadlines. [Swings](../../api/skills/gathering_attempt.py) refresh on roll ticks. [Mining] rearms immediately and [TreeCutting] on the next pass. Farmed trees retain a single stump transition. [Fishing] replaces interaction polling with an interruptible weak queue. From tick zero, [tree rolls](../../tests/test_gathering_attempt.py) fall on 3, 7, 11 and [ordinary catches](../../tests/test_fishing_action.py) on 5, 9, 13 per [weak queue timing].

- [x] **S6. Interruption and replacement.** [Production tasks](../../api/skills/production_task.py) track one active name per player. Shared bindings replace global registration and manual advancement. [Overlay close](../../api/player_output/ui_api.py) preserves the [Fishing queue](../../tests/test_fishing_action.py). Keep Degrime’s stages, [Alchemy’s deadline](../../content/skills/magic/alchemy.py), Hunter’s anchored refunds and Python’s ignition timing when comparing [BurnLogEvents]. [Replacement tests](../../tests/test_resumable_actions.py) verify listener order and recovery after exceptions. [Death and logout](../../tests/test_magic_content_discovery.py) prevent queued casts from paying.

- [x] **S7. Target and position at completion.** [Interactions](../../engine/interact/interaction_state.py) retain route and target identity. [Movement](../../engine/game/movement.py) replaces raw tile checks with deck-aware positions and keeps [PlayerMovementProcessor] walk cleanup. [Live placements](../../engine/game/loc_world.py) keep [CampfireEvents] extensions distinct from replacements. [Protected crossings](../../tests/test_agility_routes.py) can change floors. [Pit jumps](../../tests/test_step_away.py) remain interruptible and paid builds finish or refund at their anchor. [Facility edits](../../tests/test_placement_edit.py) reject a changed floor. Paid [teleports](../../tests/test_magic_content_discovery.py) recheck arrival as in [SpellTeleportScript].

- [x] **S8. Independent timers.** [Player queues](../../engine/game/player_queue.py) replace separate Magic and stamina clocks with named deadlines at their original listeners. [Farming](../../tests/test_farming_timers.py) replaces per-tick polling with [FarmingScript]’s login and ten-tick refresh. Saved growth catches up once. [WineEvents], [PrayerDrainScript] and supply refresh use the soft timing of [PlayerTimerProcessor]. Keep Hunter trap state, world expiry, combat drain and Sailing’s deck and trim order separate. [Reconnect tests](../../tests/test_recipe_exchanges.py) verify one wine award after a new batch.

### Inventory, rewards and experience

- [x] **S9. Gathering rewards.** [Skill products](../../api/skills/skilling_products.py) replace separate adds and XP in [scenery](../../api/skills/gathering_loc.py), [Fishing](../../content/skills/fishing/fishing.py), Farming and Thieving. Content shares [pet rolls](../../content/pets/pet.py) on eligible completions. Keep tree time, [side drops], empty thefts, Hunter ground returns and Sailing claims distinct. [Refused ore](../../tests/test_gathering_attempt.py), [capped catches](../../tests/test_fishing_action.py), [repeat picks](../../tests/test_gathering_rewards.py) and [incomplete laps](../../tests/test_skilling_pets.py) give no extra rolls.

- [ ] **S10. Container transformations.**
  Trace [Farming](../../content/skills/farming/farming.py) `_water`, `_compost`, `_bin_take` and `_bin_potion` through direct remove/add and patch state.
  Compare Prayer clicked returns, Thieving `_open_pouches`, [essence pouches](../../content/skills/runecrafting/essence_pouch.py) and Sailing cargo.
  Reuse `inv_replace_one`, `inv_exchange` or a planned transfer where their guarantees fit.
  Keep slot identity, partial withdrawals, varbit counts and degradation distinct.
  Compare [ProduceContainersScript] and [EssencePouchScript].
  Check full bag, stale slot, stack overflow, rollback and no duplicated contents on reopen.

- [ ] **S11. Builds and material payment.**
  [BuildRequirements](../../api/skills/build_requirements.py) already aggregates materials and ignores zero rows.
  Construction `_complete_build` and Sailing `_build_part` and `_facility_build_commit` check and remove materials locally.
  Compare with workbench `_prepare_craft` and [SkillingProducts] for the inventory portion only.
  Share fixed-cost validation and payment where equivalent.
  Keep nail payment per swing, free builds, unlocks, target revalidation, pending refunds and room or deck changes separate.
  Check duplicated rows, last nail, replaced site, teardown and reward order.

- [ ] **S12. Spell costs and item conversion.**
  In [Magic](../../content/skills/magic/magic.py) compare `_cast_superheat`, `_bolt_step`, `_orb_step`, pie baking and jewellery with [alchemy](../../content/skills/magic/alchemy.py), furnace and Crafting exchanges.
  Inspect rune consumption, target slot and product together before combining any writes.
  Compare [AlchemyScript] target survival, [SpellAttackManager] and [SkillingProducts].
  Preserve cast failure rules, separate rune sources, partial bolt quantities and distinct cast and product XP.
  Test overlapping inputs, last rune, late target loss, failed add and interrupted repeats.

- [ ] **S13. XP units and modifiers.**
  [Skill XP](../../api/skills/skill_xp.py) applies rates and outfits before rounding to hundredths in [stats](../../api/stats/stats.py).
  Magic, alchemy and [attacks](../../api/combat/attack_manager.py) repeat raw cast conversion.
  Superheat also grants modified Smithing XP.
  Compare [PlayerStatExtensions] and [SpellAttackManager].
  OpenRune routes cast XP through `statAdvance`.
  Share identical conversions without changing Python’s raw cast rates or applying a second multiplier.
  Check fractional XP, non-unit rates, outfit bonuses, raw casts, per-batch versus per-item rounding and the skill cap.

- [ ] **S14. Combat credit.**
  Compare [ordinary attacks](../../api/combat/combat_scripts/combat_pvn.py), [specials](../../api/combat/combat_manager/special_attack_manager.py), spell and staff managers, Dark bow, crossbow and Scythe overrides.
  They cap or pass damage at different points before [hit processing](../../api/combat/hit/npc_hit_processor.py).
  In OpenRune [SpecialAttackManager] delegates damage XP to [PlayerAttackManager].
  Establish one eligible damage calculation per equivalent hit before E1–E5.
  Keep cast XP separate.
  [NPC death](../../api/combat/death/npc_death.py) invokes kill hooks and publishes `npc_death`.
  Slayer listens to the latter.
  Compare [SlayerNpcKillHook] before moving credit.
  Test overkill, simultaneous splats, target transformation, reused lives, logout and exactly one task decrement.

## A. Production and registration

- [x] **A1. Fletching and Smithing comparison.** [Production tasks](../../api/skills/production_task.py) own interruptible runs, including the first anvil strike. [Skill products](../../api/skills/skilling_products.py) own payment and XP. Death now uses shared interface cleanup so stale anvil clicks cannot spend bars.
- [x] **A2. Material availability.** [Recipe quantities](../../api/skills/recipe_definitions.py) replace fixed-cost divisions across skills and weapons. Keep pooled alternatives and stack eligibility in content. Staff replies respect the displayed cap from [EyeOfAyakCharging] and can shrink with live stock. Shadow requires full payment as in [TumekensShadowCharging]. Mixed stacks and stale replies are covered.
- [ ] **A3. Production and inventory ownership.** Paused at [Crafting](../../content/skills/crafting/crafting.py) `_on_leather_shield` through `_leather_shield_step`. Compare both held orders, live hammer, frame, hides and nails, interrupted repeats and refused output against the pinned [shield rows], [CraftingApi] and [CraftingWorker]. Then check remaining Crafting, Cooking, Smithing and Prayer paths against [SkillingProducts] and [PlayerQueueProcessor]. Reuse S results and review only unresolved differences.
- [ ] **A4. Registration and definition ownership.** Follow revision 243 dumps and packed cache through [PluginScan](../../engine/events/plugin_scan.py), [SkillPlugin](../../api/skills/skill_plugin.py), [SkillRegistry](../../api/skills/skill_registry.py) and [Script DSL](../../api/script/script_dsl.py). Cooking binds a verb and direct item use. Smithing also binds interface buttons. Fletching, Crafting and Cooking combinations group held pairs independently. Compare [CraftingApi] pair grouping and [FarmingScript] location dispatch. Preserve generic fallback and explicit handler priority. Check missing symbols, duplicate or reversed keys and two boots with [definition tests](../../tests/test_recipe_definitions.py). Trace shipyard schematics through [learn_from_item](../../api/skills/recipe_unlocks.py) before sharing unlock checks.

### Behaviour that shared changes must preserve

| Owner | Constraints |
| --- | --- |
| Skill products | Gems, potions, workbench sets, cocktails and soda ash already use the award operation. A refused exchange spends nothing. Workbench inventory refresh follows XP. Charge chemistry only on success. Cape mixes grant cleaning XP only. |
| Crafting | Seaweed pays on Cooking surfaces and Firemaking fires at tick two without XP. Both furnace inputs use one glass recipe. Glass and bucket commit together at tick two before XP. Leather spends studs or Kebbit claws with the base item. Sewing uses a one-in-six thread roll and four ticks. Tanning closes only on success. |
| Cooking | Cook and item use share a four-tick payment. Burns spend one raw without XP. Cake returns the tin on either outcome. Churn locks the source per cycle, returns a bucket only for milk and pays the XP difference after any of six exchanges. No pinned churn handler was found. Combinations select live alternatives with their containers. Garnish returns the shaker before or after heating. [Wine](../../content/skills/cooking/wine_creation.py) commits backpack and bank separately before rounding XP. |
| Prayer | Burial and scattering pay the clicked slot and share a one-tick server delay that survives a failed refresh. Altars accept only bones and require an exchange or a live Chaos save before effects and XP, immediately and every four ticks. Slime pays immediately and every three stationary ticks. Only paid fills animate. Missing buckets end repeats silently. |
| Ectofuntus | Grinding pays bone at load and pot at collection. Refusal allows retry. Stale recipes release the loader. Worship follows recipe order and pot XP, once per tick, returning both empties before effects, XP and credit. Preserve refused claims and clear paid credit before refresh to prevent replay. |
| Smithing and Fletching | Recheck ore and ring at payment. Failed iron consumes ore once without a bar or XP. Keep batch cost and yield together, including six-unit ogre ammo and live partial sets. |

## B. Production skills

Review each skill end to end after S and A. Check content rules, integration and remaining bypasses without repeating completed API work.

- [ ] **B1. Fletching** — Compare Smithing, Crafting and Herblore. Cover log cutting, stringing, assembly, gem tips, ammo, Celastrus and ogre variants. Review shared task starts and recipe-specific steps, tool loss, broad unlocks, reversed pairs, partial batches and random yields. Use [SkillingMenu], [FletchingAction] and FletchingRecipe. Compare crossbow and brutal arrow hammer requirements, ammo shortcuts, animation and timing. Reconcile per-item XP for bronze arrows, rune javelins and jade, dragonstone and onyx dragon bolts with pinned FletchingTables and existing tests.
- [ ] **B2. Smithing** — Compare Fletching and Crafting jewellery. Trace anvil selection, Make-X, furnace priority, iron failure, gold bonuses, ordinary and double moulds. Check current versus explicitly selected bars and stale buttons. Use [AnvilSmithingScript], [SmeltingScript] and [CannonBallScript].
- [ ] **B3. Crafting** — Compare spinning and weaving with Fletching, gold and silver interfaces with Smithing, and tanning with paid inventory exchanges. Cover alternate inputs, thread rolls, pottery, glass, moulds and payment after prompt replacement. Review pinned five-use thread spools, costume needles and spiked vambrace XP before changing those rules. Check [MakeQuantity], [GoldCraftingInterface] and TannerInterface.
- [ ] **B4. Herblore** — Compare cleaning, unfinished potions, complex potions, tar and mixes against Fletching and Cooking. Test one versus many, partial quantities, boosts expiring and chemistry charges spent only on success. Check [HerbloreDefinitions] and AmuletOfChemistryScript. Charge storage uses 16173 (Alchemist’s amulet) because cache 2796 lacks OpenRune’s custom 64498.
- [ ] **B5. Cooking** — Compare cooking.py, cooking_combo.py, milk_churning.py, gnome_cocktails.py and wine_creation.py. Preserve pooled alternatives, burn outputs, returned containers, recipe switching and independent fermentation. Check CookingEvents, WineEvents, [PieAssemblyEvents] and [PizzaAssemblyEvents].
- [ ] **B6. Firemaking** — Compare firemaking.py, campfire.py and fires.py with Hunter and Cooking. Verify stationary completion, log payment, original fire identity, movement, expiry and replacement. Compare BurnLogEvents and CampfireEvents.

## C. Gathering, timed resources and interactions

- [ ] **C1. Mining** — Compare Woodcutting and Fishing. Start at MiningPlugin and GatheringLocPlugin. Check [tool selection](../../api/skills/gathering_tools.py) and [success rates](../../api/skills/success_rate.py). Verify pickaxe eligibility, boosts, success rolls, competing miners, depletion, respawn and side drops. Compare Mining and MiningSideDropsScript.
- [ ] **C2. Woodcutting** — Compare Mining timers and rewards. Test two cutters, first swing, tree replacement, interruption, axe selection and restoration. Check TreeCutting and WoodcuttingRates. Retain tree-specific depletion rules.
- [ ] **C3. Fishing** — Compare `_fish`, `_attempt_catch` and `_catch` with scenery gathering and Hunter. Test moving spots, NPC slot reuse, bait depletion, full inventory and catch selection. Compare [Fishing] and [FishingCatchLogic].
- [ ] **C4. Hunter** — Compare stationary trap laying with Firemaking and anchored builds with Construction. Trace trap ownership, movement, expiry, catches and logout. Explain which work intentionally survives movement.
- [ ] **C5. Farming** — Compare patch processing and compost with wine fermentation and world expiry. Trace wall time, offline growth, bin capacity, bucket variants, leprechaun storage and persistence. Check FarmingSaplingsScript and ProduceContainersScript for matching paths.
- [ ] **C6. Thieving** — Compare stalls with Mining and pickpockets with NPC interactions. Trace guard checks, stun, damage, success rolls, loot capacity, depletion and target replacement. Check [ThievingScript] and ThievingChestScript where applicable.
- [ ] **C7. Agility** — Compare agility.py, agility_helpers.py and course scripts with existing movement and route operations. Trace protected crossings, forced movement, interruption, landing, lap credit and marks. Award completion once.

## D. Skills with several owners

- [ ] **D1. Runecrafting** — Compare _craft, altar item use and essence_pouch.py with inventory exchanges and container actions. Check essence priority, multiple outputs, pouch capacity, degradation and interrupted travel. Compare [RunecraftAction] and [EssencePouchScript].
- [ ] **D2. Prayer** — Compare offering and slime tasks with Cooking and Herblore. Separately trace prayer activation, drain and restoration across interfaces and combat. Verify immediate versus repeated offerings, floor changes and clock boundaries. Compare grinder coverage, ZealotRobes input saves and pending token persistence with EctoShared.
- [ ] **D3. Magic** — Compare alchemy, enchantment, offerings, item and scenery targets, teleport prompts and combat casting. Follow rune payment, charges, XP, delayed effects and target identity. Distinguish cast, arrival and impact. Check DarkLureSpell where applicable.
- [ ] **D4. Slayer** — Compare slayer.py with dialogue, persistence, NPC death hooks and item effects. Verify assignment, cancellation, task credit, streaks, unlocks and reconnect. Compare SlayerTaskChoiceScript and bracelet scripts.
- [ ] **D5. Construction** — Compare construction.py and rooms with the Sailing workbench, Smithing and Crafting. Trace tools, material totals, build selection, delayed edits, room identity, removal and house teardown. Preserve valid pending work and reject stale selections.
- [ ] **D6. Sailing** — Review shipyard and workbench first, then boarding, cargo, helm, charting and task rewards. Compare shared construction and inventory operations, world versus deck positions, owner and guest effects, dock changes and logout. This entry owns the cross-skill review. The [sailing plan](sailing.md) owns feature delivery.
  - [x] **Dock departure.** [Boarding](../../api/sailing/boarding.py) keeps the public hull and [boat movement](../../api/sailing/boat_manager.py) brakes it against the normal collision map. This deliberately departs from the owner-only assumption in [TSPS](https://github.com/RSPSApp/tsps/blob/211e4ebda799d470b9d65b3c060da0710523482b/server/src/main/typescript/elvarg/game/content/sailing/Sailing.ts#L344-L353). [Boarding tests](../../tests/test_sailing_boarding.py) check both observers, reboarding at the saved position and private forced exits.

The pinned tree has no matching skill module for Agility, Construction, Hunter or Sailing. Use S6–S8 and S11 for equivalent operations. Verify any script found elsewhere before claiming gameplay parity. Keep Python-specific behaviour where no equivalent exists.

## E. Combat stats outside the skill folders

[Combat migration](combat.md) owns special payment and registration. This review owns XP and kill credit.

Use S13 and S14 to follow the same hit from attack selection to landing and death. Check these splits in [stats](../../api/stats/stats.py) against [PlayerAttackManager].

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
[weak queue timing]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/game-process/src/test/kotlin/org/rsmod/api/game/process/player/PlayerWeakQueueTimingTest.kt
[HerbloreDefinitions]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/herblore/src/main/kotlin/org/rsmod/content/skills/herblore/HerbloreDefinitions.kt
[SkillingProducts]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/player/src/main/kotlin/org/rsmod/api/player/skilling/SkillingProducts.kt
[PieAssemblyEvents]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/cooking/src/main/kotlin/org/rsmod/content/skills/cooking/PieAssemblyEvents.kt
[PizzaAssemblyEvents]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/cooking/src/main/kotlin/org/rsmod/content/skills/cooking/PizzaAssemblyEvents.kt
[EyeOfAyakCharging]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/other/special-weapons/src/main/kotlin/org/rsmod/content/other/special/weapons/scripts/charge/EyeOfAyakCharging.kt
[TumekensShadowCharging]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/other/special-weapons/src/main/kotlin/org/rsmod/content/other/special/weapons/scripts/charge/TumekensShadowCharging.kt
[CraftingWorker]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/crafting/src/main/kotlin/org/rsmod/content/skills/crafting/CraftingWorker.kt
[PlayerInteractionProcessor]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/game-process/src/main/kotlin/org/rsmod/api/game/process/player/PlayerInteractionProcessor.kt
[FarmingScript]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/farming/src/main/kotlin/org/rsmod/content/skills/farming/FarmingScript.kt
[ThievingScript]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/thieving/src/main/kotlin/org/rsmod/content/skills/thieving/ThievingScript.kt
[RunecraftAction]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/runecrafting/src/main/kotlin/org/rsmod/content/skills/runecrafting/action/RunecraftAction.kt
[Mining]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/mining/src/main/kotlin/org/rsmod/content/skills/mining/scripts/Mining.kt
[TreeCutting]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/woodcutting/src/main/kotlin/org/rsmod/content/skills/woodcutting/scripts/TreeCutting.kt
[Fishing]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/fishing/src/main/kotlin/org/rsmod/content/skills/fishing/scripts/Fishing.kt
[FishingCatchLogic]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/fishing/src/main/kotlin/org/rsmod/content/skills/fishing/FishingCatchLogic.kt
[BurnLogEvents]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/firemaking/src/main/kotlin/org/rsmod/content/skills/firemaking/BurnLogEvents.kt
[AlchemyScript]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/magic/alchemy/src/main/kotlin/org/rsmod/content/skills/magic/alchemy/AlchemyScript.kt
[PlayerMovementProcessor]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/game-process/src/main/kotlin/org/rsmod/api/game/process/player/PlayerMovementProcessor.kt
[CampfireEvents]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/firemaking/src/main/kotlin/org/rsmod/content/skills/firemaking/CampfireEvents.kt
[SpellTeleportScript]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/magic/spell-teleports/src/main/kotlin/org/rsmod/content/skills/magic/spell/teleports/SpellTeleportScript.kt
[PlayerTimerProcessor]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/game-process/src/main/kotlin/org/rsmod/api/game/process/player/PlayerTimerProcessor.kt
[WineEvents]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/cooking/src/main/kotlin/org/rsmod/content/skills/cooking/WineEvents.kt
[PrayerDrainScript]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/interfaces/prayer-tab/src/main/kotlin/org/rsmod/content/interfaces/prayer/tab/scripts/PrayerDrainScript.kt
[ProduceContainersScript]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/farming/src/main/kotlin/org/rsmod/content/skills/farming/ProduceContainersScript.kt
[EssencePouchScript]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/runecrafting/src/main/kotlin/org/rsmod/content/skills/runecrafting/essencepouch/EssencePouchScript.kt
[SpellAttackManager]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/spells/src/main/kotlin/org/rsmod/api/spells/attack/SpellAttackManager.kt
[PlayerStatExtensions]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/player/src/main/kotlin/org/rsmod/api/player/stat/PlayerStatExtensions.kt
[PlayerAttackManager]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/combat/combat-manager/src/main/kotlin/org/rsmod/api/combat/manager/PlayerAttackManager.kt
[SpecialAttackManager]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/specials/src/main/kotlin/org/rsmod/api/specials/SpecialAttackManager.kt
[SlayerNpcKillHook]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/slayer/src/main/kotlin/org/rsmod/content/slayer/SlayerNpcKillHook.kt
[shield rows]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/crafting/pack/src/main/kotlin/org/rsmod/content/skills/crafting/pack/Crafting.kt
[CraftingApi]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/crafting/src/main/kotlin/org/rsmod/content/skills/crafting/CraftingApi.kt
[side drops]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/mining/src/main/kotlin/org/rsmod/content/skills/mining/scripts/MiningSideDropsScript.kt
