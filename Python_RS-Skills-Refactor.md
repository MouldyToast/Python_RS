# Python_RS skill review and refactor roadmap

**23 December 2026 · rev243_refactor · A1 in progress**

[Python_RS baseline][py] · [Project instructions](AGENTS.md) · [Pinned OpenRune][or]

## Current checkpoint

**Open — A1.** Tool checks, ammunition batch sizing and timing,
registration and recipe definition validation are complete. Fletching now
derives bindings and payment inputs from one recipe type. Next compare
selection and quantity replies from Fletching `_on_knife_log` and
[Smithing][sm] `_open_anvil` through `_smith_product`. Trace the same
reply handling in jewellery and the workbench. Keep A2 pending.

The [source inventory](#source-inventory-at-the-planning-baseline)
covers 19 skill directories with 130 tracked Python files. Group E adds
five combat stats. All 24 skill reviews remain open. A checked entry
requires verified migrations or evidence that the existing owners suffice.

## Reusable session prompt

> Continue the skills refactor in MouldyToast/Python_RS on `rev243_refactor`.
> Follow AGENTS.md and Python_RS-Skills-Refactor.md. Resume one responsibility
> from the skills checkpoint. Trace existing handlers and independent callers
> first. At each stage compare pinned OpenRune and identify which duplicated
> structures can be removed. Record the plan, verify, update the skills
> roadmap, push and stop.

For a review-only request, record findings only within the requested scope.
Leave implementation boxes open. For implementation, follow AGENTS.md for
setup, verification and delivery. Keep revision 243 and cache 2796. Refresh
TSPS main and record its SHA for browser work.

## A. Establish what can actually be shared

- [ ] **A1. Fletching and Smithing comparison.** Characterise the paired flows below. Compare timing, checks and state changes before proposing a shared operation. Trace any apparent mismatch through packets and cancellation. Record gameplay corrections separately from behaviour-preserving changes.
- [ ] **A2. Material availability.** Trace fixed-cost calculations across skills and item charging, including aliases and one-unit variants. Define the unit of each result. Reuse an existing implementation if possible. Verify that identical calculations can share one operation across skills without changing menus or batch sizes.
- [ ] **A3. Production and inventory ownership.** Compare Crafting, Cooking, Herblore, Smithing, Fletching, Prayer and the workbench. Identify duplicated validation, payment, reward or cancellation rules that remain after accounting for existing helpers. Only migrate proven matches. Give each shared change one owner and record all callers under that entry.
- [ ] **A4. Registration and definition ownership.** Compare held-item pairs, location verbs, exact IDs, generic fallbacks and interface buttons. Trace definitions from dumps or packed cache through startup. Check duplicate keys, reversed item pairs, missing symbols and multiple server boots. Preserve different entry points where they represent different clicks.

### A1 evidence and test plan

1. Trace `on_op_held_u` → `held_u` → `_on_knife_log` → `skill_menu` →
   `_skill_menu_continue` → `_start_recipe`. Check both pair orders and
   a replaced menu. Anvil buttons instead reach `_smith_product` with a
   selected bar, child and saved quantity. Preserve both selection paths.
2. Follow `production_task.start` → `tick` → `_advance` → `_begin` →
   `_finish`. For delayed recipes the guard runs before animation and
   the step runs at payment. Immediate work enters `_finish` directly
   and runs `_begin` there. Verify task identity after replacement.
3. Compare `_log_cut_step` and `_bolt_tip_step` with `_smith_step`.
   The anvil guard counts bars, while `_can_smith` runs at selection
   and payment. OpenRune's `processSmithTask` checks before payment and
   again before queuing a repeat. Trace its strong opening queue and
   weak continuation through the processor before comparing elapsed ticks.
4. Separate direct inventory mutation in a fixture from a real drop,
   trade or equipment action. Trace cancellation through `cancel_others`,
   `cancel_tasks`, UI closure, death and logout. Check that a stale
   callback cannot clear a replacement. If a gap survives, decide whether
   the recipe can use the current guard or step before changing scheduling.

Keep A1 open for any remaining paired comparisons below. Move to A2 only
after recording which checks are shared and which depend on the recipe.

Read [fletching.py][fl] and [smithing.py][sm] alongside their sibling definition files. Follow [FletchingAction.kt][fa], [FletchingRecipe.kt][fr], [AnvilSmithingScript.kt][an], [CannonBallScript.kt][cb] and [SkillingMenu.kt][menu]. Compare the actual scripts at the pinned revision before relying on a Python comment.

| Responsibility | Fletching | Smithing | Review decision |
|---|---|---|---|
| Registration | PluginScript registers held item pairs via on_op_held_u. Partials bind the recipe or its ordered alternatives. | SkillPlugin resolves anvil and furnace nodes, binds Smith and Smelt verbs, accepts bar-on-anvil input and binds product buttons. | Both use discovery. Held pairs and location verbs require different dispatch rules. See the registration result below. |
| Recipe data | FletchingRecipe supplies costs, tools and outputs. pairs_for resolves and groups rows. | _resolve_data builds products from enums 844–846, symbols and the grid. | Share named item and positive count checks before registration. Keep trigger matching and enum joins local. |
| Selection | Log menus offer products. Ammo may run immediately or ask for sets. | Anvils remember a bar type or use an explicitly selected bar. Furnaces open a skill menu and prioritise cannonballs with a mould and steel. | Keep bar selection and ammunition policy local. Compare the quantity and reply plumbing with jewellery and the workbench. |
| Scheduling | Two production_task.start sites, _start_recipe and _start_ammo. Logs use 3 ticks, stringing 2, tips 4, timed ammo 1. | Two start sites. Anvils and ordinary smelting use 5 ticks. Cannonballs use a separate cycle with pickup animations. | Both already use production_task. Verify first effect, first payment, repeat delay and last animation across both skills. |
| Validation | _on_knife_log checks the knife. _log_cut_step rechecks the knife, material and level. Crossbow assembly can check a hammer again. | _can_smith rechecks hammer, level and bars. _can_smelt checks all ingredients and adjusts steel costs for double moulds. | Compare when a check runs and which failure message wins. A guard before animation and a check at payment protect different moments. |
| Payment and reward | _make_ammo scales material costs by batch and XP by produced units. Ogre shafts and wolfbone tips have random yields. | _smith_step awards XP per bar. Failed iron can consume ore with no output or XP. Gold equipment and double moulds change rewards. | Preserve inv_exchange and stat_advance. Keep success rolls, reward units and messages with the recipe. Test a full inventory and a failed exchange. |

#### A1 revisit — definition ownership

Baseline `b2b08db2207c7831fef0783716676173b458e852`. Pinned OpenRune
`8151c2e9709c64511d3fbdf4f476b2b48786c338` adapts five tables to
FletchingRecipe. [FletchingDefinitions][fd] pairsFor and byToolAndPrimary derive
keys from inputs. Material resolves items. FletchingAction checks tools
and inputs before awarding products. SmithingData still joins bar enums
separately. Python's plugin walks tables before walking them again to
bind. HeldOpScript tries both orders. Menu replies carry the recipe to
production_task, whose guard precedes animation and whose step rechecks
costs before inv_exchange and XP. Replacement and cancellation own the
task, never the definition. Immediate ammo also has a direct rollback test.

**Result.** One immutable FletchingRecipe now covers all 143 recipes,
including five special actions. Removed the plugin validation pass, five
row classes, redundant log keys and global ammo index. `pairs_for` uses
the same item and count checks as Smithing while building groups, before
any handler binds. Held tools stay outside costs. Bow string registration
retains string-first order. Nine actions share menu option construction,
the material guard, task start and exchange. Their messages, checks and
cycles stay local. Ammo keeps its immediate path and per-unit rewards.
Smithing still needs its own enum joins. No API or engine additions.

**Verification.** The 138 regular rows and 119 ordered registrations
matched baseline. Compared all 143 products in both click orders through
inventory packets, menu replies and four ticks with fixed random rolls.
The first comparison caught missing animation 1248 on composite ogre bow
assembly. Restored it and added a regression test. All 286 traces then
matched for menu options, animation, inventory, messages, XP and task
completion. Two cache 2796 boots retained 119 bindings and one listener.
All 77 focused tests, 2,107 Python tests and 360 Node tests passed.
Live Play exposed a test still reading the old single material field.
Reproduced it and migrated the assertion to verify all four products in
order and the exact cost of one log each. Focused Play and the complete
four-login Chromium journey passed on rerun. No skips or manual playtest.

#### A1 result — recipe definition validation

Baseline `b25ff82a2f919eec7bc64f07532fa27085e2c981` on rev243_refactor.
Compared OpenRune `8151c2e9709c64511d3fbdf4f476b2b48786c338`.
GameServer loads obj.sym, dump.obj and dump.enum before PluginScan.
Smithing resolves the grid by bar and child. The menu and _can_smith use
level and bar count, _smith_step exchanges for the declared yield and pays
XP per bar. Furnace guards index the first material. Fletching's held
pairs select authored products, with ammo division before exchange.
inv_plan_exchange rejects nonpositive counts only at payment and does
not require a named output. Cancellation and task identity cannot repair
bad definitions. BuildRequirements intentionally ignores zero rows.

Reproduced missing or zero enum 844 yielding one bronze nail instead of
15, zero bar cost and negative level surviving startup, and invalid log
costs, yields and missing output 999999 registering all 119 pairs.
Pinned SmithingData.productMeta omits incomplete joins. AnvilSmithingScript
divides by barCount and awards numProduced. SmeltingScript and
CannonBallScript keep ore and mould rules local. FletchingDefinitions
maps typed objects and defaults absent input amounts to one. FletchingRecipe
uses input counts as divisors. FletchingAction and SkillingProducts
transact before XP. Preserve the explicit Python grid and reject malformed
rows at startup rather than leaving a clickable incomplete recipe.

Both plugins now validate before registration. Shared checks in
`api/skills/recipe_definitions.py` require named items and positive integer
counts. Fletching now derives triggers and checks every alternative before
binding. Smithing requires all three enum values and preserves the two
level-zero bronze entries as playable at level one. Removed the default
yield, Fletching label fallback and duplicate strict lookups in Cooking,
combos, cocktails, churning, wine and containers. Optional display labels,
packed workbench data, dynamic yields and payment rules remain separate.

Cache 2796 matched all 362 distinct item references and all 468 grid
values. No data changes. Eight regression tests cover malformed definitions
and packed grid parity. Additional automated probes exercised 238 ordered
Fletching paths, all 156 anvil exchanges including XP and hammer retention,
vessel filling and emptying, and repeated server startup with unchanged
registrations. Full verification passed 2,105 Python tests, 360 Node tests
and the live Chromium login journey without skips. No manual playtest.

#### A1 result — registration and handler selection

Baseline `ad9106fa3a5f855e7a5bcb8970366b2e6b8ef863` on rev243_refactor.
Verified OpenRune `8151c2e9709c64511d3fbdf4f476b2b48786c338`.
GameServer owns the bus and SkillRegistry. PluginScan constructs fresh
scripts on each start. Fletching binds 119 ordered pairs and one tick
listener. HeldOpScript closes prior work, verifies both slots, then tries
the selected order and its reverse. EventBus rejects identical keys only.
On cache 2796 the full boot had 973 held keys. The sole opposite was
pestle (233) and chocolate (1973). With two bars, pestle first opened
Cooking's quantity menu, bar first paid one dust immediately in Herblore.

Pinned HeldScriptEventExtensions checks the opposite key before subscribing.
HeldUInteractions resolves both orders with slots in registration order.
FletchingDefinitions groups alternatives before AttachingEvents binds them.
Herblore's chocolate crushing row and CrushingEvents own the pestle pair,
rechecking at weak queue payment. CakeEvents handles cake separately.

Smithing uses SkillPlugin → register_table → bind_verb. resolve_op checks
exact IDs and transitions before Smith/Smelt text. The registry routes by
ID or records an unknown. OPLOCT tries loc_t, loc_u then loc_u_obj after
validation. The 12 anvils own loc_u, leaving 19 furnaces available for
Crafting's item fallback. Modal and event checks protect product buttons.
A duplicate anvil silently collapsed before register_table. OpenRune
LocUInteractions checks type before category. AnvilSmithingScript and
SmeltingScript use category hooks plus explicit exceptions.

**Gameplay correction.** The shared `on_op_held_u` now rejects an existing
opposite on the same bus. EventBus still rejects exact duplicates. Either
order now reaches Herblore for chocolate grinding. Removed Cooking's
duplicate recipe. The former pestle-first menu or three-tick single make
becomes an immediate grind with three-tick repeats. Herblore checks the
tool and input again, uses inv_exchange, awards no XP and stops on failure,
interruption or exhaustion. Knife cutting and both cake inputs remain
distinct. All production pair registrations use the DSL. Other Cooking and
Herblore recipe groups, Crafting, Firemaking, Farming, Runecrafting and
item charging had no reversed conflicts.

**Refactor.** Fletching binds the five recipe families with partials.
The single ammo index includes ogre rows and keeps the first recipe's
material order. Removed the five factories, second pair scan and unused
lookups. Smithing checks both node families before table registration
and binds anvil targets from the resolved nodes. Removed the parallel
anvil set and stale numeric location comments. Keep both plugin types.
Held pairs select a recipe while Smithing routes by location, selected
bar and active interface. Neither requires a new base class or queue.

**Verification.** Two cache 2796 GameServer boots in one process each had
972 held pairs, no opposite duplicates, all 119 Fletching bindings and one
router per Smithing verb. Rechecked the first after the second. All 31
locations matched both dump and packed cache verbs. Separate packet sweeps
passed 238 Fletching routes (both orders for 52 menu and 67 ammunition
pairs). Regression tests cover reversed slots, same-item pairs, duplicate
keys and locations, chocolate grinding, cake, knife, fallback isolation
and discovery. Full verification passed 360 Node and 2,097 regular Python
tests including native login. The live browser test timed out on the first
music tab selection sequence. Both run_first and the full four-login test
then passed unchanged on Chromium 149. No skips or manual client run.
The intermittent music timeout remains outside this registration change.

#### A1 result — tool loss at payment

On rev243_refactor at
`542c0c611d13f77d08ea01ebdf11f0cb5d7f0c5f`, compared OpenRune
`8151c2e9709c64511d3fbdf4f476b2b48786c338`. Compared menu, first delay and repeat loss before changing payment.

HeldOpScript.use_item closes overlays, verifies slots and tries both
held_u orders. The registered knife/log handler builds skill_menu.
_skill_menu_continue resumes the current option and starts fletching_task.
The player_tick guard checks materials before animation. At payment the
log, gem, achey and wolfbone steps omitted their held tool before inv_exchange
and stat_advance. Bark and dragon assembly already recheck with messages.
Anvil buttons use _can_smith at selection and payment, including worn
hammers. Preserve these differences. Drop, equip, drag and reuse go through
if_close → cancel_tasks. Walk and replacement cancel competing work,
death and logout clear registered tasks, and _finish checks task identity.
No player trade transfer handler found. The empty command clears all inputs.

OpenRune FletchingTables assigns cutting knives and gem-tip chisels.
FletchingAction checks hasTool on start and silently at each weak queue
payment. AnvilSmithingScript checks before payment and before requeue.
PlayerQueueProcessor decrements once per clock, closes modals for strong
work and gates protected launches. Keep Python scheduling and recipe IDs.

**Gameplay correction.** In the original server packet test, opening
`::item Opal` during cutting, then issuing `::empty` and taking only an
opal from the picker left production active. Tick 4 consumed the gem,
gave 12 tips and 1.6 XP and reported using a chisel. Normal drop packets
cancelled in all six knife/chisel cases. Direct removal exposed 12 failures
across four recipes at the menu, during delay and between products.

All four steps now use inv_has before payment or random yield. Missing
tools silently end the task without spending material, output or XP.
Guards still allow the opening animation. No caller migration or scheduler
change was needed. The four registered paths already share production_task
and inv_exchange. Dragon assembly and Smithing keep distinct hammer rules
and messages. OpenRune requires hammers for more crossbows, a separate
recipe difference. Crafting uncut gems use their own step for B3 review.

**Verification.** 106 automated checks passed across recipe exchanges,
item catalogues, the Food output-limit control, interaction liveness and
sailing build lifecycle (19 initially skipped, then passed with cache).
Includes reversed pairs, menu replacement, opal payments at ticks 4/8,
dragon hammer loss and anvil repeat loss at tick 10. No manual client run.

#### A1 result — ammunition batch sizing and reward timing

At `5e7ec2aa2f5e808265bcc501e5ad64b1e3670015` on rev243_refactor,
rechecked OpenRune `8151c2e9709c64511d3fbdf4f476b2b48786c338`.
HeldOpScript tries both IF_BUTTONT orders after closing competing tasks.
All 67 distinct pairs route through held_u to _on_ammo. Level and broad
unlock gate selection. Instant or at most one set pays directly. Otherwise
skill_menu → pause reply → _start_ammo → player_tick → _ammo_timed_step
recounts inputs. Both routes use _make_ammo → inv_exchange → stat_advance
→ message. No independent ammunition producer found. Smithing consumes
bars per product or mould cycle, with separate eligibility and XP per bar.

Packet trace before edits (tick 0 is use or reply, no animation throughout).
23 dart tips and 28 feathers paid 23 darts and 41.4 XP immediately. 15
shafts paid 15 headless arrows and 15 XP immediately. For 32 shafts and
37 feathers the menu offered 28 sets. Reply 28 paid 15/15/2 on ticks
1/2/3 and left 25 pending until tick 4. Arrow messages reported javelin
heads on feathers. 17 javelins paid 15/2 on ticks 1/2. Equal enum values
alias both timed types and all three instant types.

Pinned AttachingEvents → openFletchMenu → SkillingMenu uses ceiling sets.
FletchingRecipe counts per-unit inputs and scales partial XP. startFletching
caps again and processFletchTick pays via transaction then stops on exhaustion.

**Changes.** Selection, reply and payment now call `_ammo_units` for the
limiting number of whole units. `_ammo_sets` rounds up to include a partial
set. Menu and reply cap the requested sets independently, retaining the
dialog limit of 28. A shrinking stack ends the task on its last paid tick.
Later replenishment cannot revive it. Removed duplicate inventory scans
and the redundant one-tick guard. A failed exchange stops before XP or
success chat. A new held pair cancels the previous task through if_close.
The five ammo types now have separate identities so the message names
the correct attachment. No shared API, registration or scheduler changes.

**Packet trace after the change.** Tick 0 denotes the input or menu reply.
None of these Python paths plays an animation. Costs apply to each input.
XP here uses the fixture's normal rate.

| Input | Menu and reply | Payment ticks | Units consumed and produced per payment | XP per payment | Message subject | Sets left after each payment |
|---|---|---|---|---|---|---|
| 23 bronze dart tips, 28 feathers | Direct | 0 | 23 | 41.4 | Feathers on dart tips | 0 |
| 22 opal tips, 27 bolts | Direct | 0 | 22 | 35.2 | Bolt tips on bolts | 0 |
| 15 shafts, 20 feathers | Direct | 0 | 15 | 15 | Feathers on shafts | 0 |
| 32 shafts, 37 feathers | Max 3, reply 28 | 1, 2, 3 | 15, 15, 2 | 15, 15, 2 | Feathers on shafts | 2, 1, 0 |
| 17 bronze heads, 22 javelin shafts | Max 2, reply 28 | 1, 2 | 15, 2 | 15, 2 | Javelin heads on shafts | 1, 0 |

**Retained differences.** Python intentionally keeps the existing full-stack
instant action and direct single-set shortcut in this refactor. Pinned
FletchingTables and openFletchMenu issue one set of up to 10 per click for
instant recipes and offer menus even for one timed set. PlayerQueueProcessor
decrements weak work once per clock and waits for access. Arrow rows take
two ticks and javelins one, with repeat delay plus one for requeue countdown.
Python paid both every tick before and after this change. The apparent
two-tick javelin path was unreachable. Keep animation and XP data separate
from batch arithmetic, including bronze arrows (Python 1.333 per item,
reference 19.5 per 15). Smithing stays separate. Python anvils pay on
ticks 5/10, cannonballs on 8/16 with pickup every fourth tick. The reference
anvil opens with a strong delay of 3 plus countdown and repeats weakly
with equipment modifiers. CannonBallScript caps by mould and has its own
delayed effects. Neither uses partial ammunition sets.

**Verification.** 98 focused tests passed without skips (recipe exchanges,
output overflow and retry, location liveness and sailing builds). A separate
packet sweep passed all 67 recipes in both orders with broad unlock enabled,
checking outputs, remaining materials, XP and cleanup. No manual client run.
A1 remains open for the other paired comparisons.

### A2 evidence and examples

The candidate operation returns the number of complete makes from fixed
consumable costs. It has no side effects. Check existing inventory operations
first. `BuildRequirements.material_totals` combines repeated IDs, ignores
zero rows and rejects negatives. It does not calculate a batch limit.
`inv_plan_exchange` separately checks the actual exchange including space.
Keep quantity caps, prompts, XP, tool eligibility and payment at their
existing owners unless the trace shows equivalent rules.

| Live path | Current calculation | What to preserve |
|---|---|---|
| [Fletching ammo][ammo] | _ammo_units counts whole units at menu, reply and payment. _ammo_sets rounds up for partial sets. | Instant threshold, set cap, partial last batch and XP per produced unit. |
| [Herblore complex potions][herb] | The same division determines whether one make can bypass the menu. | Missing-ingredient feedback and the single-make shortcut. |
| Herblore tar, unfinished and finished potions, and cape perk | Tar divides the stack by TAR_QTY. The potion shortcuts compare unit counts. | Compare the one-make shortcuts. Exclude the pestle from payment. |
| [Sailing workbench][bench] | _makeable feeds preparation, menu maximum and the selected quantity cap. | Category maximum versus selected recipe maximum. Preserve tool checks, Construction XP and staged space failure. |
| [Cooking combinations][combo] | _max_makes sums alternatives within each group before taking the limiting group. | Keep pooling explicit. A flat list would incorrectly require every alternative. |
| [Smithing][sm] | Anvil costs depend on the product. A double mould changes steel consumption and output. | Determine current costs in content. Keep worn tools out of consumable counts. |

**Outside skills.** Trace `content/items/eye_of_ayak.py` (`affordable`),
`warped_sceptre.py` (`affordable_charges`), `tumekens_shadow.py`
(`_max_rune_charges`) and `zoryas_tome.py` (`_charge`). These use the same
division with different eligibility and capacity rules. Compare plain item
counts, restricted stacks, free charge capacity and prompt-time rechecks.
Test mixed eligible and restricted stacks before sharing arithmetic.
Keep the charge update and item metadata with the item handler.

For a fixed recipe needing 2 of A and 3 of B, inventories of 7 A and 8 B support **2 complete makes**. With 1 A the result is zero. If two cost rows consume the same item, establish whether the definition loader already combines them. Check [BuildRequirements.material_totals][requirements] before adding another implementation. Reject invalid quantities at the appropriate data boundary. Never use a menu estimate as permission to pay later.

### Existing ownership to check first

| Owner | Responsibilities to trace |
|---|---|
| [dialogs.py][dialogs] | SkillOption, skill_menu, make_quantity, count prompts, grants, stale replies and chat closure. |
| [production_task.py][production] | Anchor, first cycle, immediate work, guards, animation timing, replacement and failure cleanup. |
| [inventory_api.py][inventory] and [inv.py][inv] | Plan costs and outputs, apply once, preserve metadata and send updates. The workbench stages a plan and sends after XP. Verify ordering before substituting inv_exchange. |
| [SkillPlugin][plugin] and [SkillRegistry][registry] | Definition resolution, verb ownership and dispatch. Check direct PluginScript callers too. |
| [GatheringLocPlugin][gather], gathering_tools.py and success_rate.py | Tool choice, node timers, attempts and depletion. Distinguish mobile NPC targets from scenery. |
| [skill_xp.py][xp] and [stats.py][stats] | Skill modifiers, combat XP distribution, rounding and stat updates. Keep recipe-specific awards in content. |

### Boundaries already established on this branch

| Prior work | Consequence for the skills review |
|---|---|
| Production replies and routes | Reuse mounted interface and permission checks for production replies. Verify a revoked option and a closed or reopened anvil. Scenery and item-on-scenery share route validation. Check target replacement without clearing a newer walk. |
| Stationary actions and movement | Firemaking and Hunter use `StationaryAction` and `advance_stationary`. Hunter registers both lay and reset for cancellation. Check shared `step_away` separately from anchored builds that finish or refund after movement. |
| Server registration and Sailing | Verify registration across two servers. Preserve Sailing deck event timing and trim replacement. Trace the workbench separately from helm work. |
| Logout and delayed hits | Check logout cleanup and delayed hit identity before moving XP or kill credit. A form change and a new NPC life have different consequences. |

For A4 include `api/script/script_dsl.py`, `EventBus.compose_key` and
`api/skills/recipe_unlocks.py`. Sailing shipyard schematics already call
`learn_from_item`. Compare unlock sources before applying this to other skills.

OpenRune places its shared skill menu in content/skills/utils. Its anvil script imports quantity operations from Crafting. Use the behaviour and caller relationships as evidence. In Python, keep recipe decisions in content, reusable gameplay operations in the API and shared scheduling or state transitions in the engine. A helper used only within one skill may belong beside that skill.

## B. Production skills

Complete a whole-skill review even when A has already migrated one common operation. Each entry names its peers and a concrete behaviour that can distinguish correct consolidation from a regression.

- [ ] **B1. Fletching** — Compare Smithing, Crafting and Herblore. Cover log cutting, stringing, assembly, gem tips, ammo, Celastrus and ogre variants. Review repeated start and step methods, tool loss, broad unlocks, reversed pairs, partial batches and random yields. Use FletchingAction and FletchingRecipe.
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
- [ ] **F2. Verify ownership.** For each shared rule, list its live callers, operation owner, retired code and deliberate exceptions. Remove dead registrations only after checking discovery, startup and real dispatch. Resolve duplicate paths or document the concrete blocker.
- [ ] **F3. Verify integration.** Exercise normal use, refusal, interrupted actions, stale replies, delayed work, logout, reconnect, inventory rollback and cleanup. Compare tick-by-tick results. Apply the impact table in AGENTS.md and record which client paths ran. Record failures, skips, automated coverage and manual gaps. Recheck the current branch before marking complete.

## Verification and handover

For the A1 hammer control use `python -m unittest tests.test_recipe_exchanges.RecipeTests.test_anvil_count_close_reopen_and_tool_validation`.
This is a Smithing control. It cannot establish Fletching tool-loss behaviour.
Include `tests/test_loc_interaction_liveness.py` for route changes and
`tests/test_sailing_build_lifecycle.py` for anchored builds. Shared execution
changes require `python -m tools.verify --full` under AGENTS.md.

Extend coverage in tests/test_recipe_exchanges.py, especially stringing, cannonball timing, anvil reopening, tool validation, inventory rollback and cancelled prompts. Add missing paired tests before moving execution. Other starting points include test_gathering_tools.py, test_fishing_action.py, test_resumable_actions.py, test_build_requirements.py, test_sailing_workbench.py, test_agility_routes.py, test_construction.py, test_magic_content_discovery.py and test_stats.py under tests/. A file name is a starting point, not proof of coverage.

For each completed entry replace the current checkpoint and retain a short result beside its checkbox. Keep the remaining list intact. A session can span multiple skills when they share the selected responsibility. Split large skills by behaviour and keep their parent entry open until every relevant path is covered.

| Checkpoint field | Record |
|---|---|
| Baseline | Branch, commit, reference SHA, entry and peers reviewed |
| Evidence | Input → checks → execution → state changes → cancellation and cleanup |
| Decision | Reuse, extract, keep local or investigate a gameplay difference |
| Migration | Callers moved, paths removed and exceptions with reasons |
| Verification | Before and after traces, tests, skips, regressions and outstanding risks |
| Next | One concrete starting file, symbol and comparison |

## Source inventory at the planning baseline

Counts cover tracked Python files under each skill including definitions and subpackages. Columns count direct call sites by syntax. They do not measure runtime frequency, indirect calls or the amount of duplication. A zero can indicate delegation to an inherited implementation.

| Skill directory | Python files | production_task.start | skill_menu | inv_exchange | stat_advance |
|---|---:|---:|---:|---:|---:|
| agility | 7 | 0 | 0 | 0 | 1 |
| construction | 28 | 1 | 0 | 0 | 2 |
| cooking | 9 | 4 | 5 | 7 | 6 |
| crafting | 3 | 12 | 11 | 17 | 17 |
| farming | 7 | 0 | 0 | 0 | 6 |
| firemaking | 6 | 1 | 0 | 0 | 2 |
| fishing | 3 | 0 | 0 | 0 | 3 |
| fletching | 3 | 10 | 10 | 10 | 10 |
| herblore | 3 | 7 | 5 | 8 | 9 |
| hunter | 3 | 0 | 0 | 0 | 2 |
| magic | 12 | 4 | 2 | 0 | 1 |
| mining | 3 | 0 | 0 | 0 | 0 |
| prayer | 5 | 2 | 0 | 3 | 3 |
| runecrafting | 4 | 0 | 0 | 2 | 2 |
| sailing | 22 | 1 | 1 | 1 | 7 |
| slayer | 3 | 0 | 0 | 0 | 1 |
| smithing | 3 | 2 | 2 | 3 | 3 |
| thieving | 3 | 0 | 0 | 1 | 2 |
| woodcutting | 3 | 0 | 0 | 0 | 0 |

[py]: https://github.com/MouldyToast/Python_RS/tree/218ffafc5f9f2b2aad94e21310ee8d7a09a71128
[or]: https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338
[fl]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/content/skills/fletching/fletching.py
[sm]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/content/skills/smithing/smithing.py
[ammo]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/content/skills/fletching/fletching.py#L288-L353
[herb]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/content/skills/herblore/herblore.py#L375-L398
[bench]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/content/skills/sailing/sailing_shipyard_workbench.py#L24-L98
[combo]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/content/skills/cooking/cooking_combo.py#L106-L145
[requirements]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/api/skills/build_requirements.py
[dialogs]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/api/player_output/dialogs.py
[production]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/api/skills/production_task.py
[inventory]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/api/inv_plugin/inventory_api.py
[inv]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/engine/game/inv.py
[plugin]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/api/skills/skill_plugin.py
[registry]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/api/skills/skill_registry.py
[gather]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/api/skills/gathering_loc.py
[xp]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/api/skills/skill_xp.py
[stats]: https://github.com/MouldyToast/Python_RS/blob/218ffafc5f9f2b2aad94e21310ee8d7a09a71128/api/stats/stats.py
[fa]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/fletching/src/main/kotlin/org/rsmod/content/skills/fletching/FletchingAction.kt
[fr]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/fletching/src/main/kotlin/org/rsmod/content/skills/fletching/FletchingRecipe.kt
[fd]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/fletching/src/main/kotlin/org/rsmod/content/skills/fletching/FletchingDefinitions.kt
[an]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/smithing/src/main/kotlin/org/rsmod/content/skills/smithing/AnvilSmithingScript.kt
[cb]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/smithing/src/main/kotlin/org/rsmod/content/skills/smithing/CannonBallScript.kt
[menu]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/content/skills/utils/src/main/kotlin/org/rsmod/content/skills/SkillingMenu.kt
