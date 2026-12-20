# Python_RS refactor

**Build a lightweight Python gameplay framework by systematically comparing OpenRune’s API and engine with Python_RS. Start with player action interruption.**

This is the sole plan and handover. Read it and [AGENTS.md](AGENTS.md) in full.
Use Git for history. The goal is a simpler standalone server where ordinary
gameplay needs only a content script, definitions and tests.

## Start here

1. Run `git status -sb` and `git fetch origin rev243_refactor`. Compare
   local and remote heads. Preserve concurrent work. Review changes since
   `git log -1 --format=%H -- PYTHON_RS_REFACTOR.md`.
2. Verify [OpenRune revision 243 · 8151c2e9](https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338).
   Compare callers and implementations for behaviour, ownership, order,
   validation, cancellation and cleanup. Keep Python idiomatic.
   For gaps, follow [When behaviour is missing](AGENTS.md#when-behaviour-is-missing).
3. Start each change with one shared API or engine responsibility. Trace
   real callers in both repositories, refactor the shared owner in place,
   migrate every affected content caller and remove obsolete paths in the
   same change. Run focused gameplay tests, then repeat for related work.

Set `PYTHON_RS_TEST_CACHE` and `OSRS_CACHE_2796` to the extracted 2796
directory. Set `PYTHON_RS_CHROMIUM` if using a system Chromium.

## Direction and scope

Use OpenRune to identify the small, reusable operations that make gameplay
easy to write. Content owns rules, choices, rewards and feedback. The API
gives authors discoverable operations. The engine owns state, validation,
execution order, suspension, cancellation and cleanup.

Keep Python_RS standalone. Retain the revision 243 protocol and both
transports, cache 2796 readers, definitions, JSON saves, configuration,
automatic discovery, launch commands and existing tick loop. Exclude
OpenRune’s dependency injection, Gradle layout, or-cache, YAML, database
services and code generation. If a useful operation depends on those
systems, identify the behaviour and use existing Python facilities.
Matching revisions do not guarantee matching cache data or gameplay rules.
Recheck older observations against the new pin before acting on them.

### How to compare each responsibility

1. **OpenRune to Python_RS.** Start at a working content call. Trace its
   public API into the engine, including ticks, validation, failure,
   replacement, disconnect and cleanup. Find the Python equivalent by
   behaviour, including responsibilities hidden inside larger modules.
2. **Python_RS to OpenRune.** Look for repeated checks, callback chains,
   private state writes and manual cleanup in production scripts. Trace
   indirect users through discovery, input handlers and event dispatch.
   Identify the smallest shared operation that would remove that work.
3. Choose **Retain** for an adequate owner, **Refactor** for an existing
   operation needing improvement, **Extract** for a misplaced responsibility,
   **Implement** for a missing capability with real callers, or **Exclude**
   for unnecessary infrastructure. Document the evidence and author benefit.
   Base decisions on behaviour and ownership regardless of file size.
4. Reuse the natural owner. Extract a named module inside an existing
   package only when no suitable owner exists. Keep one implementation.
   Obtain explicit approval before adding a subsystem or top-level package.
5. For each implementation batch, change the shared operation and **all
   affected content and other callers together**. Remove superseded paths.
   Demonstrate the simpler script and verify it through normal gameplay,
   including interruption and cleanup, before advancing to another area.

### Comparison priorities

These are working decisions to validate through live callers. Revisit a
decision when the caller or its lifecycle provides new evidence. Resolve
only prerequisites of the active responsibility. Keep detailed comparisons
and completed work in commits and reports.

| Responsibility | OpenRune entry points and owners | Python_RS evidence and proposed direction |
| --- | --- | --- |
| Player actions | EquipmentStats, MoveGameClickHandler, ProtectedAccess.stopAction, Player.clearPendingAction, PathingEntity.clearInteraction | **Extract** player action orchestration from ui_api. Movement and world interactions separately cancel combat. Preserve differences between replacing an action and stopping movement. |
| Queues and timers | WineEvents, PlayerQueueProcessor, PlayerTimerProcessor, PlayerQueueList, PlayerTimerMap | **Refactor** player_queue. A key currently controls replacement and moves execution from before player_tick to after it. Wine fermentation and delayed modal setup both use keys. Verify their different cancellation rules before changing scheduling. |
| Dialogue and suspension | AlKharidTollGate.askToll, Dialogue, ProtectedAccessLauncher, GameCoroutine, resume handlers | **Refactor** the nested gate conversation and trace pending input across dialogs, ui_api and player_input_process. Evaluate sequential dialogue against existing continuations. Require evidence from multiple scripts before proposing a general coroutine subsystem. |
| Interaction and movement | PlayerInteractionProcessor, PlayerMovementProcessor, engine/interact and routefinder | **Retain** the existing interaction state, processor and routefinding owners. Compare approach, target liveness, route replacement and pre/post-movement dispatch before moving any checks from scripts. |
| Inventory transactions | ToaRetrievalScript.unlock, Player.invDel, engine/objtx Transaction | **Refactor** exact bank debits. Compare inv_plan_exchange and bank_storage with the fee and bow callers below. Keep tab repair in the bank API. |
| Script discovery and events | ScriptContext, PlayerScriptEventExtensions, EventBus | **Retain** PluginScan and EventBus. Consider extracting symbol resolution from script_dsl independently of button validation and registration. Verify startup and named bindings before moving code. |

For the next scheduling comparison, start with WineEvents’ two soft timers.
Trace wine_creation._schedule_fermentation and ui_api.MAIN_MODAL_SETUP
through PlayerMainProcess. Check [recipe tests](tests/test_recipe_exchanges.py)
and [catalogue tests](tests/test_item_catalogues.py) for first decrement,
same-key restart, independent keys, modal replacement, walking and logout.
Keep NPC and world scheduling separate unless a shared caller requires it.

Review remaining shared interactions, dialogues and interfaces through live
content. Extend the comparison to skill production and gathering, animation and
effects, temporary attributes and persistence, combat and hit timing,
death, NPC behaviour, world objects and instances. For each area, select a
live script and identify its API and engine owners before classifying it.
Prioritise repeated author work and shared lifecycle risks over parity gaps.

## Active batch · Player action interruption

**First change** · Extend the equipment panel packet test in
[tests/test_bank_worn.py](tests/test_bank_worn.py) to check follow state
before and after a valid 387:1 click and a rejected operation. Pair it with
[ground item interactions](tests/test_ground_obj_interaction.py). A missing
targeted ground item currently clears the pending interaction and route
without cancelling combat. A valid pickup replaces combat and clears
retaliation. Test these boundaries before moving the handlers.

1. Trace EquipmentStats and ItemsKeptOnDeathScript through stopAction.
   Compare MoveGameClickHandler, OpLocHandler, OpNpcHandler, OpObjTHandler
   and HeldUOpScript. Distinguish closing interfaces, clearing an interaction,
   replacing an action and fully stopping movement.
2. Inspect [ui_api](api/player_output/ui_api.py), interaction_state,
   interaction_ops, interaction_dispatcher and player_input_process.
   Keep modal teardown with the UI and interaction state with the engine.
   Evaluate a named player action owner under api/player for the repeated
   coordination of UI closure, combat cancellation, facing and route cleanup.
   Preserve the new route when a click has already installed it.
3. Migrate equipment panels, fairy rings, held and worn operations,
   movement, follow and NPC, player, scenery and ground item handlers.
   Check direct state writes in magic for equivalent semantics before
   treating them as callers. Keep narrower spell-specific resets separate.
4. Verify delayed and invalid clicks, stale targets, follow replacement,
   item use, queued hits, retaliation, animation reset, map flags, prompt
   cancellation, travel and close callbacks. Exercise real cleanup in tests
   that currently mock clear_pending_action. Remove obsolete UI exports.

## Outstanding shared work

### Consolidate exact bank debits

**First change** · Extend [bank storage tests](tests/test_bank_storage.py)
beside test_service_fee_debits_one_container_and_compacts_multiple_stacks.
With five coins in the bank, requesting seven from
[remove_banked_item](api/bank/bank_storage.py) removes all five and
returns None, indistinguishable from success. Live callers currently
precheck or cap the debit. Reproduce the helper boundary and preserve
the callers' distinct payment rules.

1. Compare the pin's Player.invDel, strict transaction deletion and
   ToaRetrievalScript.unlock with inv_remove, inv_plan_exchange and
   exchange_banked_items. Check how to reuse stack removal while keeping
   tab repair in bank_storage.
2. Trace pay_service_fee, ToaRetrieval.unlock_or_collect and Venator bow
   configure_charges. Keep single-container fees, split retrieval fees
   and capped essence charges distinct. Verify positive exact payment,
   insufficient funds, zero and negative amounts, multiple tabs, metadata
   and the bow's position after packing. Failed debits must leave balances,
   tabs and modified slots unchanged.
3. Check add_banked_item on the bow refund path for the same failure
   boundaries, including a full bank, overflow and placeholder reuse.
   Keep price and fee calculation separate.

## Outstanding client and interface checks

**Bank client follow-up** · Verify live revision 243 bank tutorial entry,
Escape and Finish, looting-bag dismissal and the group-storage round trip.
Check CS2 294, 3406–3413 and the bank grid after stop and full retransmit.
Keep unsupported container views and individual looting-bag withdrawals
separate from display ownership.

**Retrieval client follow-up** · Capture live native and browser 243 clicks
on 602:3, 6 and 10. Check the item ID and slot from CS2 1985/1992, fee
display from 3478 and discard replies against the registered packet tests.

**Exchange client follow-up** · Capture native 243 clicks on 465:26,
465:24, 467:0 and 402:5–12 and compare them with the registered packet
tests. Check browser market slot updates, CS2 750, 773, 778 and 779,
object and count replies and BrowserWidgetActions before enabling the
exchange windows. Verify the price display with varp 5753. Keep high-value
trading, platinum, mixed-currency display IDs, third-slot payouts, Modify,
repeat offers and custom percentages separate from modal input. The current
transaction and stockmarket packet paths use signed 32-bit prices and
coin totals. A native object reply has no prompt ID to distinguish two
consecutive searches.

**Shipwright client follow-up** · Capture native and browser 243 list
selection and redraw on 819:38. Check CS2 7144, 9768, 9771 and 9772
including deselection and resizing. Verify whether an independent
819:5 request is needed after redraw. Check the browser producer's
item IDs, slots and grants before enabling 819/806 in BrowserWidgetActions.
Keep a single transaction per click when checking local buy triggers.

**Browser input follow-up** · The gameframe script list includes 109
(name) but lacks 108 (count) and 110 (string). Check the browser relay
and widget listeners for TRIGGER_ONDIALOGABORT (84), CS2 138 and
meslayer_close before enabling other inputs. Verify keyboard submit,
Escape, replacement and walking with cache 2796 and the TSPS client.
Native count replies contain only the amount, so a late packet after a
second count opens cannot be distinguished by a prompt ID.

**Browser chat follow-up** · Thammaron's dismantle starts with objectbox
193 before the confirmation. Check CS2 2868 and 2869, IF_SETOBJECT and
IF_SETTEXT, the rendered Continue button and Space. BrowserWidgetActions
does not yet relay 193:0. Check double item statements, message and
chathead continuations and skillmulti 270 separately against cache 2796.

**POH client follow-up** · Check native room and furniture selection with
mouse and number shortcuts. BrowserWidgetActions currently restricts
non-chat resume input to sailing. Verify browser CS2 652, 1405 and 1632
and the emitted components and slots before enabling 212 and 458.

**Nexus follow-up** · Capture native 243 IF_BUTTOND targets for empty
panels, occupied rows, reorder and left-click. Check CS2 2360 and 2361
against the runtime component and sub IDs. BrowserWidgetActions lacks
19 and the browser relay currently handles inventory moves only. Verify
the browser producer and release path before enabling configuration.
Keep rune payment, quest and stat checks (CS2 2664), alternate radio
selection (2650) and house access rules separate from modal ownership.

**Fairy ring follow-up** · POH furniture 29228 and 29229 has definitions
in superior_garden.py but no ring travel handlers. Keep POH access,
quest, staff and visited-destination rules separate from modal actions.
Investigate the unrelated XP drops listener on 122:0 separately. Script
999 reports unsupported opcode 8022 on browser login.

**Equipment follow-up** · Check the browser player preview on 84 against
the cache model and TSPS widget renderer. The character was absent from
the centre of the panel in Chromium. Keep price calculation and follower
gameplay separate from panel ownership.

**World switcher follow-up** · World hopping remains separate. Before
enabling world entries or favourites, verify the world list source,
CS2 747, dynamic row operations and the transfer and save lifecycle.

**Music follow-up** · Browser gameplay MIDI playback remains separate.
The relay in net/browser_server.py lacks MIDI_SONG_V2 and MIDI_SONG_STOP.
Trace TSPS playback and cancellation before extending the title synth.
Keep playlist editing separate. Validate the source indices in
data/music_regions.json before changing regional track assignments.
Fourteen regions have indices beyond the 893 music records in cache 2796.
Keep area indices distinct from the 868 visible jukebox slots.
Before unifying scripted playback, verify boarding and shipyard fades,
repeat sends and exit timing. Their _play_music calls bypass MusicSystem
and the gangplank writes varp 3883 directly.

**Orb follow-up** · CS2 2792 also uses the special orb for Wind Mote
Release when 9482 selects sailing wind. Verify the charge source, locked-in
facility and sailing owner before implementing that action. XP setup Save
and Discard close the modal. Editing and persisting tracker goals is a
separate gameplay feature.

**Browser frame limitation** · The browser currently renders gameplay
root 161. IF_MOVESUB is absent from net/browser_server.py's relay map,
BrowserWidgetActions clears mounts on IF_OPENTOP and OsrsClient clears
unsupported roots. Verify the complete root and subinterface move path
before enabling other browser layouts. Test native frame moves separately
from browser replacements on 161.

**Native drag verification** · When a live revision 243 RuneLite session
is available, compare IF_BUTTOND item IDs after CS2 6013, 285, 298 and
705 with the packet cases in tests/test_web_inventory.py and
tests/test_storage_input.py. Check an empty drop, an occupied swap and
a non-adjacent bank insert in both directions. Confirm the new positions
after reopening the interfaces. The browser snapshots backpack IDs before
the listener. Keep its replay checks separate from native widget redraws.

**Browser follow-up** · BrowserWidgetActions does not currently list
100 or 300 among its supported widget actions. Verify the browser's
actual item IDs, sub indices and operation grants before expanding it.
Keep the paired shipyard shop distinct from the standalone picker.

**Set interface follow-up** · CS2 8023 also recognises a full set of noted
components for Pack. Python currently packs the listed unnoted components.
Verify the intended input preference before extending it. BrowserWidgetActions
does not currently list 430/451 among its supported widget actions. Verify
the browser item ID and slot path separately before adding support.

## Deferred gameplay

These are open questions for later work. Recheck them against the branch
before acting on them.

**Tombs puzzle exits** · Extend [the Het tests](tests/test_food.py). Start Het
with start_het(), leave the room stage STARTED and the puzzle game state
absent, then use door 45131. [The continue handler](content/bosses/toa/instance.py)
checks an optional game-state flag, so missing state can allow travel.
Verify against ToaRaidScript.puzzleExit and the actual completion callers.
Use the encounter stage as the authority. Check 45131, 45397, 45337 and
45500 against cache 2796, including op1 confirmation and op2 quick travel.
Reject incomplete challenges and stale confirmations after leaving, room
replacement or a wipe. Prove a completed puzzle advances exactly once.

**Osmumten** · Compare ToaRaidScript.osmumten and rewardCrystal with
_on_osmumten_click, mark_path_cleared and _do_complete_room. The NPC
handler currently grants path credit and returns to the Nexus without
checking completion. Verify boss completion, reward-room exit, both
NPC actions, ghost restrictions and disconnects before changing travel.
Keep path credit with the verified completion owner.

**Related checks** · Check wipe fade, minimap and music separately. Verify pit-fall callers
and the movement, swimming and hazard scheduling rules for GreatRoar,
TidalWaves and ZebakPoison before extending encounter mechanics.
Keep content-specific movement and damage separate from shared death timing.

**PvP overhealing** · OpenRune disables food overheal during active PvP.
Python_RS has a Death Charge reader for `last_combat_pvp` but no verified
production writer. Check the player combat path before adding this
restriction. Wilderness location or NPC combat alone is insufficient.

**Unverified Boost actions** · Param 451 exposes Boost on Prayer
9759–9760 and Hitpoints 9768–9769. The pin only scripts Crafting.
[Stat recovery](api/stats/player_regen.py) treats these resources
separately. Establish whether drained points can be restored, any
reuse limits and the overboost rules before enabling either pair in
[SkillcapePlugin](content/items/skillcapes.py). Verify worn Agility
13340–13341 button 3 separately against the held stamina action.

There are no existing players. Keep the JSON save format and use
recorded visits for Farming cape access without a backfill.

**Unverified cape rules** · Preserve current spellbook access and
stamina behaviour until limits and unlocks are established. Keep Max
Features rows 2–3 (Ring of Life and Commune), boat actions and rename
separate until their rules are known. Leave held Teleports row 20 and
worn Skilling Areas rows 5–6 disabled pending Boat and Last Boat rules.

**Personal Home remains unresolved.** Held Construction button 6
(Tele to POH) returns "Nothing interesting happens." Held Construction
Home row 1, held Max row 10 and both worn portal menus' row 1 do
nothing with an owned house. Also check worn Construction button 4
and Max button 2. The pin lists named portals only. CS2 1077 and
1079 control preference 4744, and 14670 controls building mode.
Verify whether those preferences and the same access checks apply to
each cape option before enabling Home. Keep entry and exit with
[ConstructionPlugin.resolve_house_teleport](content/skills/construction/construction.py)
and preserve spell and tablet timing and payment.

**Boat spells remain refusal-only.** Before enabling travel on 218:82
or 218:83, verify when selection type 6 versus 7 applies, eligible docks
and the landing or boarding rule for type 8. Compare DB rows 7314–7316,
CS2 8997 and 9081, `SailingState`, `previous_boat_slot` and
`open_boat_selection`. A saved dock or pose alone does not establish
eligibility. The pin supplies no successful boat spell. Preserve the
two menu choices and avoid payment until the destination is valid.

Diary-dependent alternate tablet destinations and toggles remain
deferred. The pin lacks those unlocks. Keep the Varrock diary refusal
separate and preserve the server's completed-quest defaults.

- **God spell drains remain unresolved.** Components 54–56 land damage
  without a stat effect in [direct spells](content/skills/magic/elemental_spells.py).
  The pin's `MagicSpellChecks.isGodSpell` feeds Charge damage. It lacks a
  drain handler, and objects 3309–3311 do not establish target eligibility,
  amount, stacking or accurate-zero behaviour. Do not infer those rules
  from Ancient Shadow. Keep arena unlocks separate.
- **Deferred Magic gaps** include browser spell targeting of NPCs and
  players and missing Corruption hit consumers. Keep player-target Grasp
  with the PvP spell path.
- **Boss gap** · OpenRune's `WildernessBear.resetFight` grants a one-use
  guaranteed Ice freeze on spawn and respawn for Callisto (6609) and
  Artio (11992). NPC 6503 is the Clan Cup variant. Python_RS has combat
  cards but no matching reset. Keep the grant with boss content. When
  available, claim before splash and bypass resistance and immunity once.
- **Other open issues** include cave 3650's entry warning and the missing
  playtime source for Account Summary (currently zero).

## Delivery and handover

- Follow AGENTS.md. Refactor in place, use clearly named owners,
  migrate all callers and remove obsolete paths. Preserve standalone
  operation, revision 243, cache 2796, JSON saves and both clients.
- Review the combined diff. Run one final regression pass for the batch
  following [AGENTS.md](AGENTS.md#verification-and-delivery). Group affected
  modules for scoped changes or run the full suites for broad changes.
- Fetch before publishing. Commit and push the verified batch together
  to `rev243_refactor` only. Fetch again and verify the remote commit and
  changed files. Never push or merge into `main` or `rev243_testing`.
  Use the latter only for individual examples or tests.
- Report `git diff --name-status -M` and `git diff --numstat -M` between
  starting and verified commits. Separate production files and line totals
  (+/−/net) from tests, docs and data. Explain new files, ownership,
  migrated callers, removals, author benefits, checks, failures, skips,
  automated versus manual client coverage and remaining gaps.
- **Replace the active batch on handover.** Give the next batch a concrete
  first change, its evidence and acceptance checks. Identify related
  candidates to verify next. For unfinished work, name the owner, migrated
  and remaining callers, removed paths, last verified result and exact
  resume point. Remove resolved issues. Keep completed
  work, reference comparisons and test logs in commits and change reports.
  Never append a completed-task section or create another handover.
