# Python_RS refactor

**Goal.** Simplify the working Python_RS server in place. An author adding a
typical NPC conversation, scenery action, item operation or skill should need
only a content script, its definitions and tests. The code should explain the
gameplay without requiring knowledge of packet handling, session internals
or a central registration list.

**Status.** Doors, transition registration, Bury, Scatter, Eat, Drink,
earned levels, current stat updates, Lunar Dream, passive stat recovery,
boost decay, run energy, stamina, antifire, consumable toxin cures, Lunar
cures, healing transfers, both Vengeance spells, NPC death handling,
Magic Imbue, both Arceuus Offering spells, Degrime, Shadow Veil, Ward
of Arceuus, both Corruption casts, Death Charge and Standard Charge
are complete. Next, check Mark of Darkness and demonbane combat.

## Scope and references

- Work only on [rev243_refactor](https://github.com/MouldyToast/Python_RS/tree/rev243_refactor).
  It starts at [main 56fa9268](https://github.com/MouldyToast/Python_RS/commit/56fa9268204d6277e92c954b4726b77050024cec).
  This file and [AGENTS.md](AGENTS.md) carry the decisions and instructions
  for future sessions. Use Git for history.
- [OpenRune-Server bdf9e551](https://github.com/OpenRune/OpenRune-Server/tree/bdf9e5514d7e318223038d85ce466e652d4e9ac5)
  is the reference for the selected script contracts, responsibility boundaries,
  ordering, cancellation and cleanup. Read both the caller and the implementation.
  Record the reference used and explain meaningful differences. Match observable
  behaviour while using Python's own modules, types and control flow.
- [rev243_testing at ef11bdf3](https://github.com/MouldyToast/Python_RS/tree/ef11bdf3a8410026fca68734c6b7065f0f529ac8)
  contains useful examples of actions, route validation, isolation and tests.
  Inspect individual changes when they solve a current problem. Do not merge
  that branch, inherit its migration backlog or assume its tests pass here.
- Python_RS owns its runtime. Keep the native Python and cryptography setup,
  browser websockets, JSON characters, TOML and other existing readers,
  `config.py`, launchers, shutdown and [web/game-cache.json](web/game-cache.json).
  Preserve revision 243 and cache 2796, packet formats and gameplay data.
  Follow AGENTS.md for TSPS, cache and rendering work.
- Full OpenRune module parity is outside scope. No requirement to reproduce
  Kotlin packages, a general injection framework, a separate `or_cache` tree,
  server cache packing, databases or deployment services. Keep the existing
  cache reader and improve decoders in place when a live feature needs it.

## Rules for keeping the server small

- **Start with zero new production files.** Improve the existing owner by
  renaming, simplifying, combining or removing code. For example, examine
  [NpcWorld](engine/game/npc_world.py) when changing NPC tick order. Several
  OpenRune classes may correspond to methods on one Python object.
- **Make each addition earn its place.** A new production file needs a distinct
  responsibility and a caller that uses it in the same change. Explain why
  keeping it in an existing module would be harder to understand. Get explicit
  user approval before adding a top-level package or architectural subsystem.
- **Keep one implementation.** Reuse the live service. Avoid a second
  registry, dispatcher, loader or broad context alongside the working one.
  Remove wrappers that only rename or forward a call. A content author
  should be able to follow an operation directly to the code that owns it.
- **Finish the current action.** Migrate direct and indirect callers together.
  Delete displaced code, compatibility branches and unused dependencies.
  Do not start a new system while an old execution path still needs retiring.

## Readability and comment removal

Read the changed function without its comments. A reviewer should be able to
identify the gameplay rule, the state it changes and when it exits. If that
is difficult, rename ambiguous variables, name meaningful constants, reduce
nesting or extract a focused operation in the same module. Use descriptive
tests to show behaviour at boundaries such as interruption or a stale target.

Remove comments and docstrings that repeat the code, commented-out alternatives,
decorative dividers, resolved TODOs, stale explanations and porting history as
each area is refactored. Preserve unresolved work in this plan when it affects
the current task. Record reference commits and design decisions in Git.
Keep required licences, attribution, tool directives and runtime documentation.
Only retain a short explanation of a non-obvious external constraint when
clear code and tests cannot convey it. Review the affected code by hand.
Avoid bulk stripping or unrelated changes.

## How to resume and decide what to build

1. Read both documents. Check `git status -sb`, run `git fetch origin rev243_refactor`,
   and review the current head and changes since
   `git log -1 --format=%H -- PYTHON_RS_REFACTOR.md`. Reconcile the next task
   with the actual branch before editing. Keep the checkout runnable.
2. Choose one existing action. Write down what the author currently has to
   know, the intended simpler call, who owns the state and which code will go
   away. Trace discovery, registration, input, validation, execution, side
   effects, cancellation and teardown. Check other users of the same path.
3. Reproduce the current behaviour with a focused test. Compare the relevant
   OpenRune scripts and engine code. Preserve intentional Python_RS gameplay
   and data differences. When a bug is confirmed, demonstrate the failure
   first and test the correction. Resolve only dependencies for this action.
4. Refactor in place. Prefer an explicit function, an existing service or a
   small typed argument over a new hierarchy. Keep world state per server and
   action state per actor. Avoid wrapping the entire server in a new context.
   A new helper must simplify a real caller in the same change.
5. Move all users of the replaced responsibility and delete the old route,
   callbacks, imports, fallbacks and redundant tests of the old structure.
   Keep behavioural assertions. If work must span commits, record the remaining
   callers and the precise removal condition here. Finish that work first.
6. Exercise the normal entry point and compare the resulting script with
   the original. A passing helper test alone cannot show that gameplay uses it.
   Record the result below and publish as described in AGENTS.md.

## Current implementation

[GameServer](game_server.py) binds and starts discovered scripts through
[PluginScan](engine/events/event_bus.py). Keep that path and the rejection of
conflicting keyed handlers. The dispatcher resolves the visible loc, applies
route hooks and selects an exact ID, then a transition, then generic text.
[process_interaction](engine/interact/interaction_processor.py) revalidates
the placement around movement, publishes the selected action and clears a
completed interaction.

### Complete · Door registration and delivery

- [DoorPairScript](content/generic/locs/doors.py) binds the route hook and
  Open, Close and Release handlers to one [DoorMechanics](content/generic/locs/door_mechanics.py)
  per world. [DoorState](api/locs/door_state.py) owns the live snapshots.
  [LocWorld](engine/game/loc_world.py) applies collision and zone changes
  and schedules reverts. The dispatcher attachment, service lookup and
  three forwarding functions are gone. No temporary door paths remain.
- Register an exact first-option override with `on_door_op1(bus, loc_id, handler)`.
  The handler receives `session, info, operate`. Call `operate()` to run the
  generic option on that world's existing bus. Construction uses it outside
  a house. Inside, the partner moves first and both halves use the existing
  style pairs, including Fremennik 13107/13109 ↔ 13108/13110. Crafting calls
  it after level 40 and worn brown apron checks at 14910. The deferred cape
  perk remains outside this refactor.
- Locked doors and the Al Kharid toll retain their intercept order and use
  player messages directly. Area sounds select observers from the owning
  world's players. Door and transition fallback pairs share the index on
  `EntityDefs` instead of reusing the first server's definitions globally.
- Compared OpenRune `bdf9e551` using `DoorScript.kt`, `LocScriptEventExtensions.kt`,
  `ScriptContext.kt`, `LocInteractions.kt` and `PlayerInteractionProcessor.kt`.
  Registration supplies the target and binds dependencies before delivery.
  Python_RS keeps its revision-243 catalogue, text options, local movement,
  sounds, paired gates, tolls and restoration rules. OpenRune uses content
  groups, next-stage parameters and a loc repository.

**Verification.** Cache 2796 passed the reference hashes and door catalogue
digest. The focused Python suite and JS world-menu and loc tests passed.
Discovery tests exercise native OPLOC, browser Release through the native
encoder and packet reader, single delivery, stale targets, two worlds, both
delegates, locked doors, tolls, collision, sounds and timed restoration.
An automated Chromium session clicked Lumbridge door 1535 at (3226, 3223)
and then 1536 at (3227, 3223) through the running WebGL and native servers.
Both the live world and browser scene restored 1535. Each click operated once.
No manual client run.

### Complete · Cave entrance Toggle-warning

- [TransitionScript](content/generic/locs/transitions.py) resolves the
  catalogue's warning symbols at startup. Each option binds its slot, action
  and partner to the script. The handler factory and per-click server lookup
  are gone. The cached catalogue remains shared and unmodified. An author
  supplies the varbit symbol and prompt text in the existing placement.
- For entrance 3650 at (3748, 2973, 0), option 2, the live registration
  selects the transition after checking exact handlers. Yes sets
  `cave_horror_warning` (4331, varp 622 bit 29) to the requested state
  only if the player and entrance are still in place. No leaves it alone.
  Neither travels. **Option 1 still lacks the separate entry warning.**
- [Dialogues](api/player_output/dialogs.py) now route chatmenu through the
  existing pause-button handlers. Only component 219:1 and an offered slot
  can consume a choice. Closing or replacing the chat modal clears the
  callback before it can run again. Delayed players lose the choice.
  Compared OpenRune `bdf9e551` using `FaladorStairScript`,
  `LocScriptEventExtensions`, `PlayerInteractionProcessor`, `ifChoice`,
  `ResumePauseButtonHandler` and `ProtectedAccess.choice2`. Python_RS keeps
  callbacks and the catalogue's gameplay. No equivalent cave script at the pin.
- Compared [TSPS 22c43ce9](https://github.com/RSPSApp/tsps/tree/22c43ce98e84058921dd0852105297b3a9150d6b)
  `LocTeleports.plugin.js`, `OsrsClient`, `widgets/menu/utils`,
  `widgetClickInput` and `WidgetManager`. The browser now runs cache script
  58 to build the rows. The widget router sends the parent ID and dynamic
  slot once per menu. The bridge requires the mounted chatmenu and its
  PauseButton mask. Python_RS keeps the native revision-243 encoder.

**Verification.** Cache 2796 and automated Chromium with both servers
passed right-click Toggle-warning → No, Yes, Yes. The prompt changed from
Disable to Enable, the bit went 0 → 0 → 1 → 0 and the player stayed at
(3749, 2973, 0). Native input tests cover invalid components and slots,
replay, close, walk, relocation, delay, logout and replaced targets and
modals. Regression tests cover approach precedence, recorded travel, door
fallback, sailing, chat scripts and widget input. No manual client run.

### Complete · Bury and Scatter

- [BoneBuryScript](content/skills/prayer/prayer.py) registers every
  `ALL_BONE_DEFS` ID with one `held_op1` handler. Inventory button 2 on
  149:0 reaches it through `PlayerInputProcess`, `HeldOpScript` and
  `handle_inventory_click`. The script takes the tick from `GameCycle`'s
  `start_cycle` event before input. The player owns the shared one-tick
  cooldown. No server reference, separate handlers or local slot checker
  remain. A new definition supplies the name, XP and ash flag.
- [inv_remove](engine/game/inv.py) accepts `slot=` to restrict removal to
  the clicked stack. It checks the ID, preserves remaining metadata and
  returns the amount removed. Callers without a slot can still draw from
  multiple stacks. A rejected removal, death or active player delay gives
  no reward. Success sends inventory, queues the player sequence and sends
  the sound, message and Prayer update through the existing output and XP
  functions. Altar offerings retain their own four-tick cycle.
- Compared OpenRune `bdf9e551` using `PrayerBuryEvents`, `HeldOpScript`,
  `HeldInteractions`, `ProtectedAccess`, `InvTransactionExtensions`,
  `PathingEntityCommon` and `PlayerQueueProcessor`. OpenRune starts the
  animation and queues a slot recheck and reward for two queue cycles.
  Python_RS retains immediate consumption and XP, item-specific messages
  and distinct sounds. No new prayer mechanics or queue were added.

**Verification.** The focused Python and JavaScript suites passed with no
skips. All 42 actions matched the dump and cache 2796. Compared the browser
input path with [TSPS 2372666d](https://github.com/RSPSApp/tsps/tree/2372666db2f0037313839d8b2866314f83247bec)
`WidgetActionRouter` and `sendWidgetAction`. Python_RS sends inventory
button 2 through the native IF_BUTTONX encoder. Automated
Chromium clicks through the live bridge and native server consumed only the
second of two bones (526), then fiendish ashes (25766). The browser showed
both messages and slot updates. Sequences 827 and 2295 ran once each and
Prayer rose by 4.5 then 10 XP. Native tests check synths 2738 and 2444,
packet order, stale slots, repeat and mixed clicks, next-tick recovery,
metadata, XP rates, death, delay and altar cadence. No manual client run.

**Separate baseline issue.** With cache 2796, the Wizards' Tower return climb
in `tests.test_climb_links.PackedClimbTests.test_wizards_tower_climb_updates_multiway_on_arrival_in_both_directions`
reaches the unreachable message at 2148 (3103, 9576). The fixture has no
`packet_writer`. Reproduced on untouched `537e2657`. Investigate approach
and landing before changing the fixture when working on climb interactions.

### Complete · Eat in the clicked slot

- [ConsumablesPlugin](content/consumables/consumables.py) binds food,
  refusals and doses to their actual inventory options at startup. Missing
  consume verbs are reported and skipped. The option 1 fallback is gone.
  Eat follows the same native input path as Bury. A valid held operation
  cancels an active interruptible interaction. Eating finishes during input
  with no callback or queue left on logout.
- [FoodDef](content/consumables/consumable_defs.py) supplies the heal, delay
  and optional leftover. Ordinary bites use `inv_remove(inv, obj_id, slot=slot)`
  and keep remaining stack metadata. A stage requires one matching item.
  Cake changes in place (1891 → 1893 → 1895 → empty). Stackable returns use
  `inv_add` after freeing the slot. Spider on stick 6297 declares skewer 6305
  as its leftover. Its separate effect and second inventory send are gone.
  Food and Drink now call effects with just the player and tick.
- Compared OpenRune `bdf9e551` in `HeldOpScript`, `HeldInteractions`,
  `ConsumeFoodScript.consume`, `replaceConsumedStage`, `ProtectedAccess`
  and `ConsumableDelayState`. Validate consumption before success feedback,
  including after an area gate. Python_RS keeps sound 2393, sequence 829,
  pre-heal messages, one inventory update, delays, effects, healing and
  boosts in that order. It retains its potion-first lockout and existing
  combat timing. Cake uses three ticks per bite and pizza uses one.
- Compared [TSPS 34004a86](https://github.com/RSPSApp/tsps/tree/34004a86947bce8d4a4c08ea101300463e37e255)
  `WidgetActionRouter` and `sendWidgetAction`. The browser sends widget
  149:0, button 2, slot and item ID through the native IF_BUTTONX encoder.

**Verification.** The focused Python and JavaScript suites passed without
skips. The dump and cache 2796 agree on the registered options.
A seeded native-input comparison against the starting code for all food,
refusal and potion IDs found only the combined skewer update for valid
clicks. Tests cover stale and duplicate clicks, partial stacks, full packs,
death, player delay, area gates, full HP, combat and combo timing. Automated
Chromium with both servers clicked the second shark 385, purple sweets
10476 and every cake stage. Each click sent one operation. The first shark
remained, the sweet stack kept its metadata and restored 10 run energy,
and the browser showed each slot change. No manual client run.

### Complete · Drink in the clicked slot

- [ConsumablesPlugin](content/consumables/consumables.py) binds each
  [PotionDef](content/consumables/consumable_defs.py) and its remaining dose
  count to the held option at startup. Authors list IDs from one dose to
  full and set `vial` for a different container or `None` for no return.
  The second ID registry, per-click dose search and separate Drink slot
  writes are gone. No temporary paths remain.
- Eat and Drink share actor, slot and area validation. A changed item after
  a gate, a delayed or dying player, or a malformed potion stack cannot
  spend a dose or receive its effects. The same slot operation replaces
  stages and removes final items before feedback. Drink retains sequence
  829, sound 2401, messages, one inventory update, the three-tick lock,
  effects and boosts. No action is queued past input.
- Compared OpenRune `bdf9e551` in `HeldOpScript`, `HeldInteractions`,
  `ConsumePotionScript.drink`, `ProtectedAccess.invReplaceSlot` and
  `ConsumableDelayState`. Python_RS keeps its ascending dose definitions,
  area refusal order, messages before effects and food → potion → karambwan
  timing. Compared [TSPS cc041567](https://github.com/RSPSApp/tsps/tree/cc041567f7f80d0a09602011ba073d8a37dce189)
  `WidgetActionRouter` and `sendWidgetAction`. Inventory button 2 on 149:0
  uses the same browser bridge and native IF_BUTTONX path as Eat.

**Verification.** Focused Python and JavaScript suites passed without
skips. Cache 2796 confirms the dose options and non-stackable potions.
A seeded native-input comparison across all consumable IDs matched the
starting code for valid clicks, including output order and player state.
Tests cover all four energy doses, cooldown boundaries, duplicate clicks,
swapped slots, gate refusals, player delays and combo timing. Automated
Chromium with both servers drank the second energy potion 3012 → 3014 →
229, left the first untouched and returned cup 1980 from Guthix rest 4423.
Liquid adrenaline was refused normally. With a temporary test predicate
for that player, 27339 → 27341 → empty refreshed its timer. No manual run.
The standalone server still has no registered ToA consume gate. Raid
access and additional potion effects remain separate work.

### Complete · Earned stat levels

- Use `base_level(session.stats, STAT_PRAYER)` from
  [api/stats/stats.py](api/stats/stats.py) for a requirement or restoration
  cap. The stats module looks up earned levels 1–99 by binary search on
  exact centi-XP thresholds. Python_RS keeps current levels and centi-XP
  in the existing rows, HP and max HP separately, and the same JSON format.
  Loaded characters derive earned levels from `fine_xp` even when the
  saved level fields reflect a temporary change.
- Removed the scans in consumables, the Prayer tab, Slayer, Ectofuntus,
  `::heal`, Redemption, Healing Blade and the shipyard. The Superior Garden
  pool, enchanted bolts, staff requirements, boat limits and mooring checks
  use the same lookup. Port checks still use current Sailing. Slayer shares
  [combat_level](api/combat/combat_formulas/combat_formulas.py) with login,
  appearance and party display. Temporary changes no longer alter the
  calculated combat level. Combat rolls still use visible levels.
- Compared pinned OpenRune `bdf9e551` in `PlayerStatProperties`,
  `Player.statBase`, `PlayerStatMap`, `PlayerSkillXPTable`,
  `PlayerSkillXP.checkLevelUp` and `PotionEffectOperations`. OpenRune stores
  base levels and tenths of XP. Python_RS derives the previous and new
  levels on award. A real advance changes an unmodified skill, preserves
  boosts and drains, and still grants the existing HP gain. This fixes
  false restoration and level messages while drained and missing advances
  while boosted. Removed the second visible-level comparison and empty
  presentation callback. Level-up feedback remains chat only.

**Verification.** Native IF_BUTTONX on inventory 149:0 exercised Bury
and Drink through registered handlers. Prayer potion 139 → 141 → 143 →
229 restored 10 → 29 → 48 → 51 at one centi-XP below level 52. Compared
[TSPS 53d31ebf](https://github.com/RSPSApp/tsps/tree/53d31ebffd063eddf62f725d45ddb22e45997069)
`WidgetActionRouter`, `sendWidgetAction` and `getLevelForXp`. Automated
Chromium on cache 2796 sent button 2 for the second potion 141 → 143 → 229.
`ServerBinaryDecoder` and `OsrsClient.widgetStats` received current levels
29 and 48 with base 51 and 123659 whole XP. The first potion and server
centi-XP stayed unchanged. No manual client run. Python and JavaScript
regressions passed without skips, including threshold boundaries, JSON
reload, the 100-tick restore interval, Prayer and Defence requirements,
pool tiers, Slayer, hits, staff equipment and Sailing.

### Complete · Current stat updates and Lunar Dream

- [Stats](api/stats/stats.py) owns `current_level`, `set_current_level`
  and `heal_hitpoints`. A script supplies the target level or the amount
  to heal. HP lives on the player. Temporary changes preserve the stat
  row's centi-XP, floor at zero and send one update per actual change.
  Ordinary healing stops at max HP and leaves overheal alone. Effects
  still choose their own caps. `send_stat` reads current state for XP
  awards and explicit resends, including the login batch and respawn.
  `set_debug_level` alone resets XP to a level threshold. Login now
  displays saved HP even when the HP row holds a higher level.
- Migrated Eat, Drink, Prayer drain and altars, pools, bolts, Healing
  Blade, Toxic Siphon, Sanguinesti, blood spells, Lunar transfers,
  regeneration, boss drains, incoming hits, Redemption and `::heal`.
  Removed the consumable accessors and heal function, Prayer subtraction
  helper, per-effect packet arithmetic and optional-XP debug setter.
  [Player hits](api/combat/hit/player_hit_processor.py) handles typeless
  damage for poison, venom, self-damage and ToA traps. Zero hits still
  show a splat and play a sound. Vengeance now sends its message without
  breaking the rest of the hit. No temporary paths remain.
- [Dream](content/skills/magic/magic.py) uses current HP and max HP.
  Widget 218:130, op 1 resolves spell 11148 through the existing registry.
  The browser requires a mounted spellbook, static slot and registered
  handler. The rune manager checks the book, level 79 and supplies.
  A cast costs two astral, one cosmic and five body runes and awards 82
  Magic XP. The cast tile, plane and tick replace the separate counters
  and lazy movement anchor. Count the cast tick first. Play 7627, repeat
  spot 277 every four ticks and heal one HP every 34 ticks. Moving or
  reaching full HP wakes the player with 7628 and a two-tick delay.
  Refresh the delay during sleep instead of locking for 999 ticks.
  Death ends sleep without overwriting the death sequence. The state
  belongs to the session, with no saved or scheduled continuation.
- Compared OpenRune `bdf9e551` in `PotionEffectOperations`,
  `PrayerDrainScript`, `PrayerAltarScript`, `StatRegenScript`,
  `PlayerStatExtensions`, `PlayerStatMap` and `PlayerStatUpdateProcessor`.
  OpenRune marks pending stats and flushes them together. Python_RS keeps
  immediate output, including inventory before the potion's stat, recharge
  before the altar message and depletion on the tick after reaching zero.
  No equivalent Dream script at the pin. Compared [TSPS b66fa6bc](https://github.com/RSPSApp/tsps/tree/b66fa6bccee47cb8410e29b1b3f31c2d33b26450)
  `WidgetActionRouter`, `sendWidgetAction` and `OsrsClient` skill updates.
  Python_RS keeps its native IF_BUTTONX bridge and UPDATE_STAT_V2 codec.

**Verification.** Reproduced the injured cast refusal, incorrect login HP,
dropped browser Cast and Vengeance import failure before fixing them.
Checked cache 2796 hashes, Dream's definition, widget and dump references.
Seeded native input for every food, refusal and potion ID matched the
starting code for packets, inventory, stats, HP, energy and hit displays.
Tests cover Prayer input, drain, recharge, damage, death, respawn, XP
precision, refusals, repeat clicks, Dream timing and movement. Automated
Chromium through both servers drank potion 141 → 143, restoring Prayer
10 → 29 at base 51, then clicked Dream. The client received 82 Magic XP
and HP 9 → 10. Sleep ended with 115499 Hitpoints centi-XP intact.
The focused Python and JavaScript suites and live login check passed
without outstanding skips. Set both `OSRS_CACHE_2796` and
`PYTHON_RS_TEST_CACHE` for the packed Sailing and browser checks.
No manual client run.

### Complete · Passive stat recovery and boost decay

- [StatRegenScript](api/stats/player_regen.py) starts both per-player
  countdowns at login. API discovery precedes content. Every 100 player
  ticks after queues and before item timers, move each modified skill one
  level toward its earned level in stat ID order. Skip Prayer in both
  directions and decay overhealed HP last. Content authors set the current
  level or declare the potion boost. No item script needs to undo an ordinary
  boost or drain. [Consumables](content/consumables/consumables.py) retains
  salt, silk, antifire and stamina. Salt expiry still resets to base after
  any passive change that tick and takes precedence over reapplication.
- [CombatSystem](api/combat/combat.py) calls `regenerate_hitpoints` after
  movement and only outside the death countdown. The early clock continues
  during death. The HP clock pauses. Rapid Heal starts a 50-tick interval
  and disabling it starts 100. The Hitpoints cape halves the next interval
  after it fires, including 50 → 25. Removed the consumable recovery loop,
  combat HP timer setup and duplicate prayer resets. The Prayer tab,
  depletion, Redemption and Vorkath use
  [replace_active_prayers](api/combat/combat_commons/combat_effects.py)
  for whole prayer changes. This fixes quick prayer and forced shutdown
  leaving a stale Rapid Heal countdown. No temporary paths remain.
- Compared OpenRune `bdf9e551` in `PlayerMainProcess`, `PlayerTimerProcessor`,
  `StatRegenScript`, `StatDecayRules`, `PrayerTabScript`, `QuickPrayerScript`
  and the player and prayer extensions. Python_RS shares a countdown for
  equal recovery and decay intervals, keeps immediate packets and its
  late HP phase, cape and respawn behaviour. No new timers, Preserve,
  Rapid Restore, bracelet or boost prevention mechanics were added.

**Verification.** Native IF_BUTTONX tests and automated Chromium through
the live bridge and server used inventory 149:0, button 2, slot 3, Attack
potion 121 → 123. With seeded levels and the normal login countdown,
the browser showed Attack 58 → 57, Defence 45 → 46 and HP 12 → 11
on tick 100. Prayer stayed 3. XP and base levels held and tick 101
made no further change. Compared [TSPS 0fb068e5](https://github.com/RSPSApp/tsps/tree/0fb068e561d31edcefae329c6de92330642703d8)
`WidgetActionRouter`, `sendWidgetAction`, `emitSkills` and `OsrsClient`.
Python_RS uses UPDATE_STAT_V2 and derives base levels from XP. Cache
2796 hashes, item actions and Rapid Heal 4111 (varp 83 bit 7) checked.
Tests reproduced the orb failure before the fix and cover two logins,
reordered stat rows, death, cape 9768, quick prayers, forced shutdown,
salt 27343 with a test gate, expiry order, silk and antifire. Focused
Python and JavaScript regressions passed without skips. No manual run.

### Complete · Run energy state and output

- `Player.run_energy` holds a transient percentage, initially 100. JSON is
  unchanged. [stats.py](api/stats/stats.py) owns `set_run_energy`,
  `add_run_energy` and explicit login output via `send_run_energy`. Restore
  effects pass a percentage. Only a change sends a packet during play.
  Login always sends the current value between weight and animation reset.
- Drink, food, ambrosia, the Agility cape (including Max cape), garden
  pools, `::energy`, Vile Vigour and Energy Transfer use this path. Removed
  the consumable helpers, private pool import, cape packet and hardcoded
  login value. The command now changes the player and Energy Transfer
  updates the recipient's orb. No transitional callers remain.
- Compared OpenRune `bdf9e551` in `UpdateRun`, `RunEnergyRestore`,
  `PotionEffectService` and `VileVigourScript`. Python_RS keeps percent
  units, existing delays, sound and the spell timer. Vile Vigour really
  binds object 15304 (`placeholder_snakepet_blue`) to 218:186. It checks
  full energy, cooldown, current Prayer and the existing cast requirements.
  After paying runes, spend up to one Prayer per missing percent rounded
  up, update energy and award Magic XP. Clear varbit 12292 after 17 ticks
  and on login because the timer is transient. No equivalent Lunar
  transfer was found at the pin. Keep Python_RS costs and effects.
- Compared [TSPS 3db4f8c5](https://github.com/RSPSApp/tsps/tree/3db4f8c520030f7afc2b0b75c4b5bfcfb295fa72)
  from `WidgetActionRouter` and `sendWidgetAction` through packet decoding,
  `inboundUi`, `OsrsClient` and `WidgetTransmitProcessor`. The bridge relays
  native UPDATE_RUNENERGY_V2 (14, two big-endian bytes, 0–10000).
  The VM reads those units. Misc transmit on 160:26 runs cache scripts
  447 and 449 with opcode 3321 for text 160:29 and fill 160:31.

**Verification.** Reproduced the command, Prayer and relay failures.
Cache 2796 checked. Automated Chromium against the running server showed
100 at login, 35 after the command, 45 after Drink (149:0 button 2, slot 3,
3012 → 3014) and 68 after casting Vile Vigour. Prayer fell from 23 to 0
with XP unchanged. One soul and three air runes paid for 76 Magic XP.
Cooldown cleared. Native input tests include refusals, caps, fractional
energy and Energy Transfer (9133, 218:144, OPPLAYERT). The browser lacks
player-target spell selection. No manual client run. The unrelated Skills
total XP script 5035 logged unsupported opcode 4044 at login. All 515
seeded consumable cases matched prior state and packets with test gates
enabled. Python and JavaScript regressions passed without skips.

### Complete · Stamina application, refresh and expiry

- [Consumables](content/consumables/consumables.py) owns
  `apply_stamina(session, tick)`. It replaces the player's deadline with
  the current tick plus 200 and sets varbit 25. Input precedes the
  `player_tick` expiry check, so a refresh supersedes the old deadline.
  Expiry clears the deadline and bit and sends one message. After the
  saved varps load, `session_engine_login` silently clears the same state.
  The JSON varp map can contain the active bit without a timer. Other bits
  of varp 1575 survive and the save format is unchanged.
- Drink adds 20 energy after the dose change. [Agility and Max capes](content/items/skillcapes.py)
  restore full energy and play 1376. Both refresh stamina even at 100%.
  Removed the cape timer constant and icon writes. Dead, dying and delayed
  players cannot activate the cape perk. Max cape Stamina Boost now cancels
  an interruptible action like its Agility counterpart.
- [PlayerInputProcess](engine/process/player_input_process.py) checks the
  clicked slot for both inventory button types. Only inventory 149:0 can
  dispatch held submenus. Only 13280 offers the Max cape submenus in the
  dump and cache 2796. Removed their registrations on seven cosmetic
  variants while retaining passive checks. Worn actions remain separate.
- Compared OpenRune `bdf9e551` in `HeldOpScript`, `HeldInteractions`,
  `IfSubOpHandler`, `ConsumePotionScript`, `PotionEffectData`,
  `PotionEffectService` and `PotionEffectTimerScript`. OpenRune saves
  remaining ticks and schedules a warning. Python_RS keeps the temporary
  effect, existing expiry text and player tick. No buff bar, movement
  costs or passive energy changes.
- Compared [TSPS 7868c878](https://github.com/RSPSApp/tsps/tree/7868c87805b24453e2108fc4371f1fe1f8bf1ef8)
  `WidgetActionRouter`, `sendWidgetAction`, `ServerBinaryDecoder`,
  `inboundUi`, `OsrsClient` and `WidgetTransmitProcessor`. TSPS derives
  bit 25 from run energy state. Python_RS relays the native varp change
  directly. Bit 22 of 1575 triggers script 447 on 160:26 and procedure
  454 selects the icon on 160:33, even without an energy change.

**Verification.** Reproduced the stale login bit, wrong interface and
cosmetic cape activations, delayed and dying activations and missed
interruption. Native IF_BUTTONX and IF_SUBOP tests cover stale slots,
9771/9772, refresh one tick before expiry, one expiry message, independent
players and a JSON logout and reload. Cache 2796 hashes and definitions
checked. Automated Chromium through both running servers clicked Drink
12625 → 12627, Agility cape 9771 and Max cape 13280 Features → Stamina
Boost (button 6, suboption 4). Energy went 35 → 55 → 100. Sprite 1069
changed to 1092 and reverted with one message after 200 ticks. Activating
again at full energy and reconnecting restored the normal icon. Focused
Python and JavaScript regressions passed without skips, including live
login. Run bank tests with `python -m unittest discover -s tests -p
'test_bank*.py'` to resolve their shared fixture. No manual client run.

### Complete · Ordinary and super antifire countdowns

- [Consumables](content/consumables/consumables.py) handles all doses of
  2452, 11951, 21978 and 22209 through one application and countdown
  calculation. Ordinary doses last 600 or 1200 ticks, super doses 300 or
  600. Drink replaces only the matching deadline before the player tick,
  even on the expiry tick. Remaining ticks round up in units of 30 for
  varbit 3981 and 20 for 6101. Simultaneous expiry sends the ordinary
  message first, once each. Removed the two factories and parallel tick
  branches.
- [Dragonfire protection](api/combat/combat_commons/dragonfire_protection.py)
  and [Vorkath](content/bosses/vorkath/mechanics.py) share the potion
  level and equipment check. Super takes precedence. The ordinary effect
  can outlast it. Vorkath keeps its additional shields and breath tables.
  Removed duplicate varbit IDs, the forwarding reader and obsolete
  revision and gameplay notes.
- Compared OpenRune `bdf9e551` in `ConsumePotionScript`, `PotionEffectData`,
  `PotionEffectService`, `PotionEffectTimerScript`, `DragonfireProtection`
  and `EffectInterpreter`. OpenRune saves remaining ticks and restores
  them or clears the fields when absent. Python_RS saves varps without
  the deadlines. Restoring those fields alone gave indefinite protection.
  As with stamina, `session_engine_login` now clears them silently after
  loading the save. No JSON change, new warnings or buff bar.
- Checked revision 243 definitions and cache 2796 for all dose variants
  and varp 277 bits 0–5 and 15–20. Compared
  [TSPS 3784234a](https://github.com/RSPSApp/tsps/tree/3784234ae8d0728e4fcee4729b5762e4baa270ba)
  `WidgetActionRouter`, `sendWidgetAction`, `ServerBinaryDecoder`,
  `inboundWorld` and `TimersOverlay`. TSPS uses custom seconds and type
  varps for its overlay. Python_RS sends the changed native varp through
  the browser bridge to the CS2 variable manager.

**Verification.** Reproduced stale protection with all four potions.
Native IF_BUTTONX tests cover inventory 149:0 option 2, packet changes,
overlap, refresh, expiry, combat, player isolation and JSON reload.
Simulated each dose through every tick. Compared damage caps with the
starting code and ran King Black Dragon and Vorkath abilities through
the effect interpreter with controlled rolls and projectile transport.
Automated Chromium against the running servers clicked all four potions,
observed both counters decrement and refresh, then saw one message each
with test deadlines advanced near expiry. Drinking again and reconnecting
cleared both fields while preserving bit 8. Python and JavaScript
regressions passed without skips. No manual client run.

### Complete · Poison and venom immunity from consumables

- [Player poison](api/mechanics/toxins/player_poison.py) owns
  `apply_antidote`, `reduce_poison`, `cure_poison` and infection checks.
  [Consumables](content/consumables/consumables.py) binds durations and
  the venom reduction rule to the existing effects. Removed the two
  factories, separate Antidote++ and Sanfew handlers, Ambrosia's deadline
  write and Guthix rest's private severity access. Strange fruit
  cures without granting protection.
- [CombatState](api/combat/combat_commons/types.py) holds the next hit
  and both immunity deadlines. A shorter dose no longer shortens either
  interval. Death clears protection even without an active infection.
  Initial and recurring hits share cleanup so a lethal toxin hit cannot
  save another hit. Varp 102 still persists active poison or venom in
  JSON. The first combat tick after login arms the next hit 30 ticks
  later. Immunity ends with the session. No new save fields or timers.
- Drink runs during input before NPC and player combat. The
  [boss interpreter](api/bosses/runtime/effect_interpreter.py) passes the
  effect tick directly to `try_poison`. Removed the combat forwarding
  function, zero tick defaults and inert worn-poison stub. NPC cards
  apply poison on damaging hits at landing. Vorkath and Zulrah check
  venom immunity at impact. The deadline tick itself allows infection.
- Compared OpenRune `bdf9e551` in `ConsumePotionScript`, `PotionEffectData`,
  `PotionEffectService`, `ToxinImmunity`, `PlayerPoison`, `PlayerVenom`
  and `PlayerPoisonTimerScript`. It saves remaining immunity, uses the
  last venom hit for conversion and returns before granting protection
  on conversion. Python_RS retains its dose durations and cure rules.
  Antipoison, superantipoison and Antidote+ convert venom to severity 26
  and grant poison protection. Antidote++, Sanfew, Ambrosia and the
  anti-venoms cure outright. Only anti-venoms grant venom protection.
  Guthix rest converts venom or subtracts one poison severity point.
- Cache 2796 and the dump agree on Drink for all dose variants. Compared
  [TSPS 425a1816](https://github.com/RSPSApp/tsps/tree/425a1816d6c25b5938ceda3ba3312072e2d7d92a)
  `WidgetActionRouter`, `sendWidgetAction`, `ServerBinaryDecoder`,
  `inboundWorld` and `WidgetTransmitProcessor`. The native varp update
  reaches CS2 script 446 on 160:7 and changes the health indicator on
  160:11. No custom overlay or protocol change.

**Verification.** Reproduced shorter protection, immunity after respawn
and stale lethal saves. Native IF_BUTTONX tests cover inventory 149:0
button 2, stale and repeated clicks, expiry boundaries, player isolation,
NPC damage, boss effects, death and JSON reload. Single-dose comparisons
matched the starting code across all doses and strange fruit. Exercised
King Black Dragon, Vorkath and Zulrah with controlled rolls and timing.
Automated Chromium through both running servers saw Ambrosia refused
outside ToA, antipoison 2446 → 175 → 177 and health sprites 1102 → 1061
→ 1060. Extended anti-venom+ followed by anti-venom kept both deadlines.
Reconnect allowed fresh infection. Successful Ambrosia still requires
a test gate. Python and JavaScript regressions passed without skips.
No manual client run.

### Complete · Lunar Cure Me, Cure Other and Cure Group

- [MagicPlugin](content/skills/magic/magic.py) binds the three spell
  symbols to `_cast_cure`. The event bus owns duplicate detection. Removed
  the plugin's parallel key sets, unused Lunar utility symbol list,
  separate cast routines and duplicate [effects](content/skills/magic/lunar_defs.py).
  [Player poison](api/mechanics/toxins/player_poison.py) still clears
  varp 102 and the next hit without changing immunity.
- During input, check the caster, action delay, Defence 40 and recipients.
  A healthy recipient or empty group leaves the current action alone.
  A cast attempt cancels interaction, combat, production and pending
  spell pursuit before the rune manager checks book, Magic and payment.
  Delayed, dead and dying players cannot cast. One successful cast pays
  once and awards XP once, before combat can apply a due toxin hit.
- [InteractionDispatcher](engine/interact/interaction_dispatcher.py)
  sends OPPLAYERT through the same live, ready, visible, same-plane
  target checks as other player operations. Cure Other excludes the
  caster. Cure Group and Heal Group share the adjacent player scan.
  Include the same tile and diagonals, exclude the caster, other planes,
  loading, logged-out, dead and dying players. No new queue or save state.
- Compared pinned OpenRune `bdf9e551` in `If3ButtonHandler`,
  `OpPlayerTHandler`, `PlayerTInteractions`, `VileVigourScript`,
  `MagicRuneManager`, `PlayerPoison` and `PlayerVenom`. No equivalent
  Lunar cure script at the pin. Python_RS keeps immediate targeted casts,
  its combined toxin varp, existing messages and spell rules.

| Spell | Object and component | Runes | Magic XP | Delay |
|---|---|---|---:|---:|
| Cure Me | 9113 · 218:118 | 2 astral, 2 cosmic, 1 law | 69 | 3 ticks |
| Cure Other | 9110 · 218:114 | 1 astral, 1 law, 10 earth | 65 | 5 ticks |
| Cure Group | 9116 · 218:122 | 2 astral, 2 cosmic, 2 law | 74 | 5 ticks |

**Verification.** Checked cache 2796 hashes, packed spells, widgets,
sequence 4411, spots 742 and 736 and sounds 2884, 2886 and 2889.
Compared [TSPS f77cab02](https://github.com/RSPSApp/tsps/tree/f77cab0244d5752c3d43e24857a8f7ce859b91e2)
`WidgetActionRouter`, `sendWidgetAction`, `ServerBinaryDecoder`,
`inboundWorld` and `WidgetTransmitProcessor`. Reproduced dropped browser
casts, invalid casters, stale recipients and a second pending cast.
[BrowserWidgetActions](net/browser_widget_actions.py) now admits both
static Cast buttons on the mounted book with op 1 and a registered handler.
Automated Chromium and a second native client on the running server at
(3222, 3218, 0) used seeded levels, runes and toxins. Cure Me cleared venom
(1102 → 1060), Cure Group cleared the native player's poison, then native
Cure Other restored the browser orb (1061 → 1060). CS2 script 446 updated
160:11. Verified costs, XP and messages. No manual client run. Browser
player targeting remains separate. Native tests cover refusals, repeated
input, cooldown boundaries, group selection and interruption. Compared
all keyed registrations with the starting code and checked conflicts.
Python and JavaScript regressions passed without skips.

### Complete · Lunar Heal Other and Heal Group

- [MagicPlugin](content/skills/magic/magic.py) binds both spells to
  `_cast_heal`. The player event supplies the selected player. The
  static button uses the same one-tile scan as Cure Group. Removed the
  two transfer routines, their partial validation helper and duplicate
  recipient sound. Healing and cures share caster and target checks,
  cancellation and rune payment. A delayed, dead or dying caster cannot
  pay. Neither spell revives dead or dying players. Full targets and
  empty groups leave the current action alone. No delayed heal remains.
- Keep Defence 40 and require HP above 11% of max rounded up. Transfer
  at most three quarters of current HP rounded down, capped by the total
  missing HP. Previously the caster could lose seven while restoring four
  or lose two while restoring none. `_healing_shares` splits evenly,
  redistributes amounts that would exceed max HP and gives remaining
  points in the existing player iteration order. Only positive shares
  count for feedback. The [stats API](api/stats/stats.py) deducts their
  sum once, then updates each recipient once. Hitpoints XP is unchanged.
- Heal Other (9134, 218:145) uses OPPLAYERT, three astral, three law and
  one blood rune, 101 Magic XP and a five-tick action delay. Heal Group
  (9137, 218:148) uses IF_BUTTONX op 1, four astral, six law and three
  blood runes, 124 Magic XP and seven ticks. One payment and XP award
  per cast. [BrowserWidgetActions](net/browser_widget_actions.py) now
  accepts the registered static group cast on the mounted spellbook.
- Compared OpenRune `bdf9e551` in `If3ButtonHandler`, `OpPlayerTHandler`,
  `VileVigourScript`, `MagicRuneManager` and `PlayerStatExtensions`.
  The pin has no equivalent Lunar healing scripts. Cache 2796 and the
  dump describe transfers up to 75%. Python_RS retains its HP cost and
  action delays. TSPS's additional group HP, recipient limit and separate
  90-second cooldown are outside this refactor. Python_RS does not set
  `heal_group_timelimit` for the optional cooldown display in script 2614.

**Verification.** Checked cache 2796 hashes, spell definitions, widgets,
sequences 4409 and 4411, spots 745 and 736 and sounds 2892, 2894 and 2895.
Compared [TSPS 6957e397](https://github.com/RSPSApp/tsps/tree/6957e397936965ed9db363d2c5bd342b3531aa1d)
`WidgetActionRouter`, `sendWidgetAction` and `emitSkills`. Python_RS
decodes UPDATE_STAT_V2 into `OsrsClient.widgetStats` and triggers scripts
446 and 449 for HP text 160:10. Automated Chromium and two native clients
at (3222, 3218, 0) with seeded levels and runes went from 10/9/4 HP to
3/10/10 after one browser Heal Group, then 10/10/3 after native Heal Other.
Checked messages, HP text, XP and inventory. Native tests cover refusals,
range, interruption, cooldown, repeat clicks and output order. Compared
allocations with one-point rounds and rechecked keyed registrations.
Python and JavaScript regressions passed without skips. No manual run.
Browser selection of another player remains separate.

### Complete · Vengeance and Vengeance Other

- [MagicPlugin](content/skills/magic/magic.py) binds both spell symbols
  to `_cast_vengeance`. IF_BUTTONX op 1 on 218:147 casts on the player.
  OPPLAYERT on 218:146 supplies the other player. Both reuse the Lunar
  aid checks, cancellation and single payment. A delayed, dead or dying
  caster and a dead or dying target cannot spend runes. Successful casts
  interrupt combat, production, interaction and pending spell pursuit.
- The caster's existing spell timers own the shared 50-tick deadline.
  Input on the deadline can start a new cooldown before player timers run.
  Expiry clears only varbit 2451. The recipient owns varbit 2450 until
  a positive incoming NPC hit or death. Engine login clears both after
  JSON restore, preserving the other bits of varp 439. Removed the second
  handler, private cooldown and active flag. No temporary paths remain.
- [Player hits](api/combat/hit/player_hit_processor.py) consume one
  rebound after protection, mitigation and the HP cap. Return three
  quarters rounded down. One damage consumes the effect silently.
  Positive reflection uses [land_hit](api/combat/hit/npc_hit_processor.py)
  for encounter rules, hitsplat, headbar, damage credit and NPC death.
- Compared OpenRune `bdf9e551` in `If3ButtonHandler`, `OpPlayerTHandler`,
  `PlayerTInteractions`, `VileVigourScript`, `MagicRuneManager`,
  `StandardNpcHitProcessor` and `NpcDeath`. The pin has no Vengeance
  script. Python_RS keeps its cast rules, immediate target delivery
  and damage calculation. The client sees cooldown on both icons.

| Spell | Object | Astral / death / earth | Magic XP | Delay |
|---|---:|---:|---:|---:|
| Vengeance | 9136 | 4 / 2 / 10 | 112 | 3 ticks |
| Vengeance Other | 9135 | 3 / 2 / 10 | 108 | 5 ticks |

**Verification.** Checked cache 2796 hashes, spells, widgets, varp 439
bits 6 and 7, sequences 8316, 4411 and 4417, spots 725 and 726, model
16828 and sounds 2907 and 2908. Compared [TSPS 5cd29591](https://github.com/RSPSApp/tsps/tree/5cd295911beb81881eefd3c20a1c3c7acc50b56e)
`WidgetActionRouter`, `sendWidgetAction`, `ServerBinaryDecoder`,
`inboundWorld` and `WidgetTransmitProcessor`. The browser bridge permits
the mounted, registered static self-cast. Native varp changes reach
`OsrsClient` and CS2 2614 and 2623. Automated Chromium and a native
client at (3222, 3218, 0) used seeded runes, levels and incoming hits.
Both icons changed transparency 0 → 150 → 0 over 50 ticks. A miss
preserved the effect. Four damage returned three and the NPC respawned.
Native Vengeance Other restored the browser player's rebound during
the browser player’s cooldown. A second kill finished and respawned after
the native client disconnected mid-animation. Verified costs, XP, messages and HP.
Tests cover repeated input, refusals, interruption, expiry, JSON logout
and reload, death, Redemption and disconnect during a reflected kill.
Keyed registrations matched the starting commit. Python and JavaScript
regressions passed without skips. No manual run. Browser player selection
and the Animation option remain separate.

### Complete · NPC death ownership

- Compared OpenRune `bdf9e551` in `StandardNpcHitProcessor.takeHit`
  and `NpcDeath`. The NPC queues death on the killing hit and waits
  for its animation before despawn. Python_RS uses the existing
  [NPC tick](engine/game/npc_world.py) to count down on each dying NPC.
  [GameCycle](engine/game_cycle.py) passes only this tick's completed
  animations to NPC main. Deaths finish in NPC iteration order before
  burns, queued hits and poison. New kills start counting down next tick.
- Ordinary hits, Vengeance, burns and toxins use the same
  [death path](api/combat/death/npc_death.py) through `land_hit`.
  No player death list, logout transfer, substitute combat state or
  effect-specific death queues remain. A weak reference identifies the
  killing session for hooks without keeping it alive. Only the same
  connected participant can receive drops. Despawn and the death event
  still run with no killer. Deleted NPCs cannot reappear from a stale
  countdown. The world retains its existing respawn schedule.

**Verification.** Cycle tests cover simultaneous deaths, a failing
listener, deleted NPCs, a replaced player slot, reflected damage and
logout. Tested poison and venom, drop hooks and Death Charge. Automated
Chromium and native clients on cache 2796 exercised Vengeance with
seeded hits, including a disconnect during the second death animation.
Python and JavaScript regressions passed without skips. No manual run.

### Complete · Magic Imbue

- [MagicPlugin](content/skills/magic/magic.py) binds `82_magic_imbue`
  (9124) with the Lunar utility spells. Native IF_BUTTONX op 1 and
  [browser Cast](net/browser_widget_actions.py) use the same static
  button 218:133. The bridge requires the mounted book and a registered
  handler. The shared caster check rejects delayed, dying and dead
  players. Imbue retains its Lunar book and Magic 82 requirements.
  The separate Defence check still applies to Lunar aid spells.
- An active effect refuses a repeat before interrupting anything.
  A cast attempt cancels the interaction, combat target, production and
  pending spell pursuit. The rune manager charges two astral, seven water
  and seven fire runes once. Success awards 86 Magic XP and delays the
  next action for three ticks. Imbue and Vengeance share the deadline
  check. Input at tick 20 can replace the deadline before player timers
  run. A failed recast leaves the old effect to expire on that tick.
- The existing spell timer clears varbit 5438. Engine login clears it
  after JSON restore because the deadline is transient. Only bits 2–3
  of varp 439 belong to Imbue. Removed the private deadline, tick
  routine, duplicate varbit alias and unused Lunar production symbol
  list. No temporary path, save change or new queue.
- Compared OpenRune `bdf9e551` in `If3ButtonHandler`, `MagicImbueEvents`,
  `MagicRuneManager`, `MagicImbue`, `PlayerQueueProcessor` and
  `RunecraftAction`. OpenRune replaces a weak queue and announces expiry.
  Python_RS keeps its active-cast refusal, effects, output order and
  silent expiry. Combination rune crafting remains outside this change.

**Verification.** Checked cache 2796 hashes, spell, widget, varbits,
sequence 722, spot 141 (model 3104, sequence 680) and sound 2888.
Compared [TSPS 5cd29591](https://github.com/RSPSApp/tsps/tree/5cd295911beb81881eefd3c20a1c3c7acc50b56e)
`WidgetActionRouter`, `sendWidgetAction`, `ServerBinaryDecoder`,
`inboundWorld` and `WidgetTransmitProcessor`. Automated Chromium on
both running servers at (3222, 3218, 0) used seeded levels and runes.
Two casts each paid once. The first changed varp 439 from 2 → 6 → 2
and CS2 script 2614 changed icon transparency from 0 → 150 → 0.
Disconnecting during the second cast and logging back in kept the
Lunar book, remaining runes and 172 XP gain with a normal icon.
Native tests cover refusals, interruption, duplicate input, output order,
both boundary outcomes, Vengeance, spellbook changes and JSON reload.
Magic registrations matched the starting commit. Python and JavaScript
regressions passed without skips. No manual client run.

### Complete · Demonic and Sinister Offering

- [MagicPlugin](content/skills/magic/magic.py) registers Lunar and
  Arceuus utility buttons in one place. Both Offerings use
  `_cast_offering` with the ash flag bound at startup. Removed the
  string-based Arceuus handler lookup, unused symbol list, duplicate
  cast routines and per-click item maps. The [browser bridge](net/browser_widget_actions.py)
  sends op 1 on the mounted, registered static buttons through IF_BUTTONX.
- Pick up to three matching **items** in slot order. Use
  [BoneDef](content/skills/prayer/prayer_defs.py) for XP, type,
  `offering_restore` and `offering_level`. Selected superior dragon
  bones require 70 current Prayer before payment. Invalid input, death,
  delay, cooldown and an empty selection leave the existing action
  alone. A cast attempt uses the same cancellation and rune check as
  Imbue. [BoneBuryScript](content/skills/prayer/prayer.py) registers its
  altar task for production cancellation so another sacrifice cannot
  run after the spell.
- Remove the selected quantities with `inv_remove(..., slot=slot)`.
  Award triple Prayer XP for the actual removals, then restore one
  point each, two for infernal ashes and hydra, dagannoth, ourg or
  superior dragon bones. Cap at the updated earned level and leave
  boosts alone. Keep the three-tick action delay. Both buttons read
  varbit 12423 until the player timer clears it at tick +10, after
  input. Engine login clears bit 11 of varp 2972 after JSON restore.
  No new save fields, queues or temporary paths.

| Spell | Object | Button | Magic level | Runes | Magic XP |
|---|---:|---|---:|---|---:|
| Demonic Offering | 15346 | 218:182 | 84 | 1 soul, 1 wrath | 175 |
| Sinister Offering | 8796 | 218:183 | 92 | 1 blood, 1 wrath | 180 |

Compared OpenRune `bdf9e551` in `If3ButtonHandler`, `OfferingScript`,
`PrayerTable`, `MagicRuneManager`, `PlayerStatProperties`,
`PlayerStatExtensions` and `PlayerQueueProcessor`. Python_RS retains
its item catalogue, XP, messages, sounds, immediate packet order and
ten-tick timer. OpenRune queues nine cycles. Compared
[TSPS 5cd29591](https://github.com/RSPSApp/tsps/tree/5cd295911beb81881eefd3c20a1c3c7acc50b56e)
`WidgetActionRouter`, `sendWidgetAction`, `ServerBinaryDecoder`,
`inboundWorld`, `emitSkills` and `WidgetTransmitProcessor`.

**Verification.** Cache 2796 hashes, spells, widgets, varbit, sequence
8975, spots 1871/1872, sequences 8992/8991, models 41543/41555 and
sounds 5051/5033 checked. Native casts of all 42 definitions at full
Prayer matched the starting packets and state. Magic registrations
matched. Tests cover partial stacks, metadata, invalid actors, failed
payment, interruption, the level gate, XP thresholds, boosts, shared
expiry and JSON reload. Automated Chromium through both running servers
at (3222, 3218, 0) used a seeded inventory and stats. Prayer rose
12 → 16 → 20. An early second spell spent nothing. Script 2614 dimmed
both icons and restored them together. Reconnecting during the second
cooldown preserved the remaining items and gains of 355 Magic XP and
1084.5 Prayer XP. Both icons reset. Python and JavaScript regressions
passed without skips. No manual client run.

### Complete · Degrime

- Native input previously paid for spell 15345 and played the preparation,
  then the timer looked up a missing server symbol table and dropped the
  cast. The browser also rejected 218:184. The mounted static Cast action
  now reaches the same registered MagicPlugin handler through IF_BUTTONX.
  The handler keeps the resolved spell through completion. Removed the
  unused closure, second lookup and separate finish path.
- `_cleanable_herbs` reads earned Herblore and the existing cleaning
  recipes before payment and again at completion. No suitable herbs
  means no payment. `_can_cast` and `_begin_cast` handle availability,
  interruption and one rune attempt. Level 70 Arceuus costs four earth
  and two nature runes. Existing rune substitutions still apply.
- Player queues run after input and before the player tick. Count the
  input tick in the first delay. Prepare with 8981, play 8980, spot 1885
  and sound 5052 at +4, then grant 83 Magic XP at +6. Convert eligible
  slots in place with metadata and quantity intact. Grant half normal
  Herblore XP per item. Removing every eligible herb during the cast
  leaves only the Magic reward. The next cast can start at +7.
- Walk input is blocked during the delays. Displacement, plane change,
  death, modal close and competing production stop the pending cast.
  Logout drops session-only work. No refund, retry, save field or
  alternate completion path.

Compared OpenRune `bdf9e551` in `If3ButtonHandler`, `ProtectedAccess.delay`,
`DegrimeScript`, `MagicRuneManager` and `CleaningHerbsEvents`. Python_RS
keeps its herb catalogue, slot order, sound and combined XP update.
Compared [TSPS 3a4eff9d](https://github.com/RSPSApp/tsps/tree/3a4eff9d13851c526b645770099d4c79a9df29a1)
`WidgetActionRouter`, outgoing widgets, `ServerBinaryDecoder`, `inboundUi`
and `inboundWorld`. Checked revision 243 definitions, CS2 spellbook
initialisation and redraw, cache 2796 hashes, packed spell, widget,
sequences, sound and spot model 41552 with sequence 9002.

**Verification.** Native packet tests cover both delays, all 15 recipes,
drains and boosts, changed slots, stacks, failed payment, repeat input,
interruptions and JSON reload. Automated Chromium at (3222, 3218, 0)
used the running servers and seeded stats and inventory. One cast cleaned
three herbs, left the higher-level herb alone and awarded 83 Magic and
4.4 Herblore XP. Repeated and ineligible clicks spent nothing. Disconnect
during another paid cast preserved the uncleaned herb and previous XP on
reconnect. Python and JavaScript regressions passed without skips. No
manual client or audiovisual check.

### Complete · Shadow Veil

- [MagicPlugin](content/skills/magic/magic.py) binds spell 15344 to
  218:185. Both clients use static Cast, op 1. Check availability and
  cooldown before interrupting interaction, combat, production and pending
  spell pursuit. The rune manager requires Arceuus, current Magic 47 and
  five each of earth, fire and cosmic runes. Award 58 Magic XP before
  reading earned Magic for the duration. Keep the three-tick action delay,
  coloured messages, sequence 8979, spot 1881 and sound 5032.
- Use `_start_spell_timer(session, varbit, ticks)` to set the bit and
  replace its deadline. Imbue, Vengeance, both Offerings, Vile Vigour,
  Ward, both Corruption spells and Death Charge also use it. Removed
  the separate flag writes, Shadow Veil aliases and private expiry clock.
  Recast at +50 can replace both timers before player tick. Failed payment
  leaves the original duration alone. Expiry clears active 12414 and
  announces the fade once. Engine login silently clears it and cooldown
  12291 after JSON restore, preserving other bits of varps 1042 and 2972.
- [Pickpocket](content/skills/thieving/thieving.py) resolves through the
  existing skill registration. Only a failed attempt while active rolls
  for a 15% escape before retaliation, stun and damage. No loot or XP on
  escape. Timers run before the interaction. Removed the dispatch wrapper
  and duplicate NPC ownership map. Other Thieving mechanics are unchanged.
- Compared OpenRune `bdf9e551` in `If3ButtonHandler`, `ShadowVeilScript`,
  `MagicRuneManager`, `PlayerStatExtensions`, `PlayerQueueProcessor`,
  `MapClockScript` and `ThievingScript`. The pin and revision 243 agree
  on 50 ticks for 30 seconds and base Magic for duration. Python_RS uses
  its session timers. [UI output](api/player_output/ui_api.py) flushes
  flags and sends a transient map clock sample before script 5931 for
  structs 3122 and 3121. Client timers advance locally. Clear the active
  start on expiry so a later transmit cannot restart it. No new save state
  or continuous clock broadcasts.
- Compared [TSPS 5f2b37ae](https://github.com/RSPSApp/tsps/tree/5f2b37ae17983cdd9a6a690ab81a9ed09eb48e80)
  `WidgetActionRouter`, outgoing widgets, `ServerBinaryDecoder`,
  `inboundWorld`, `OsrsClient`, `WidgetOps` and `WidgetTransmitProcessor`.
  The browser bridge accepts the registered button on the mounted book.
  The browser mounts 651 at 161:6 and runs 5929, 5931 and 5937. Restored
  dynamic widget colour, scroll dimension and operation base handling
  used by the cache timers. Removed duplicate IF_SETCOLOUR registration.

**Verification.** Reproduced invalid casts, incomplete cancellation,
stale save bits, incorrect duration, missing protection, dropped browser
input and missing buff display. Checked cache 2796 hashes, spell, widget,
varbits, structs, sequences, spot model 41550 and sequence 8998, sound and
NPC 3106. Native IF_BUTTONX and OPNPC3 tests cover refusals, boosts,
drains, level-up, refresh, expiry boundaries, failed payment, JSON reload,
normal rewards and the 14/15 roll boundary. Magic registrations matched
the starting commit. Compared all nine other timer callers through native
input and expiry. Packets, inventory, stats and deadlines matched.
The resolved NPC table and seeded pickpockets without the spell also
matched. Focused Python and JavaScript regressions passed without skips.

Automated Chromium through both running servers at (3222, 3218, 0)
with seeded level 55 and runes showed 33s active and 30s cooldown.
An early click spent nothing. The icon returned to normal before the
active effect expired. Recasting and reconnecting preserved the remaining
runes and 116 Magic XP gain with both effects cleared. The unrelated
Skills script 5035 still warns about unsupported opcode 4044. No manual
client or audio check.

### Complete · Ward of Arceuus

- [MagicPlugin](content/skills/magic/magic.py) binds 20763 to 218:179.
  Browser and native Cast use static IF_BUTTONX op 1. Ward and Shadow
  Veil share availability, cooldown refusal, cancellation, rune payment
  and XP. A repeat during cooldown leaves the existing action alone.
  Ward requires Arceuus and current Magic 73. Spend four soul, two nature
  and one cosmic rune for 83 Magic XP. Keep the three-tick action delay,
  sequence 8970, spot 1851, sound 5044 and coloured feedback.
- Sample current Magic after XP. [CombatState](api/combat/combat_commons/types.py)
  owns the one active deadline. The pin defines 64211 in its own
  gamevals.toml. Cache 2796 has no such varbit. The existing spell timer
  owns cooldown 12293 on varp 2972. Recast at +50 can replace both
  deadlines before player timers run. Failed payment preserves the
  original expiry. Clear the active display and announce expiry once.
  Login clears the saved cooldown bit after JSON restore. No new save
  state, private session attribute, cache overlay or parallel timer.
- [roll_npc_damage](api/combat/combat_formulas/combat_formulas.py)
  replaces the repeated rolls in melee, projectile and scripted NpcRoll
  attacks. On success, check the attack tick against the target's deadline.
  For demon attackers (existing NPC attribute 65432), subtract a tenth
  rounded down from the maximum before rolling. Hits already in flight
  retain their roll. Fixed damage and shield processing are unchanged.
- Compared OpenRune `bdf9e551` in `If3ButtonHandler`, `WardOfArceuusScript`,
  `MagicRuneManager`, `PlayerStatProperties`, `PlayerQueueProcessor`,
  `NvPCombat`, `EffectInterpreter`, `DamageReductionAttributeCollector`,
  `MaxHitOperations`, `DukeSucellus`, `GraspSpells` and `CorruptionScript`.
  Ward clears incoming corruption when 12142 is positive. The three
  incoming fields occupy all of varp 2974. Leave offensive 12136 alone.
  Python_RS has no live PvP corruption drain or player-target Grasp bind.
  Duke uses the normal demon spell template here. The pin's separate
  Duke encounter mechanics, PvP and new offensive effects remain outside
  this change.
- Compared [TSPS 16a1459d](https://github.com/RSPSApp/tsps/tree/16a1459d03aca4b7122b2d3f17bff8104e8970f3)
  `WidgetActionRouter`, outgoing widgets, `ServerBinaryDecoder`,
  `inboundWorld`, `OsrsClient` and `WidgetTransmitProcessor`. Script 5931
  starts structs 3126 and 3125. Procedure 5940 uses base Magic for Ward,
  so [UI output](api/player_output/ui_api.py) shifts the active start by
  current minus earned Magic. Both start values must be positive even
  just after server startup. Cooldown stays at 50 ticks.

**Verification.** Checked cache 2796 hashes, packed spell, widget,
sprites, varbits, structs, scripts, sequences, model 41548, sequence
8982 and sound. Tests reproduced rejected browser input, missed
cancellation, invalid casts, stale cooldown, absent protection and
incorrect refresh timing. Covered failed payment, boost, drain, level-up,
expiry and JSON reload. Controlled rolls through the loaded server
checked all 192 demon IDs and a non-demon at cast, final active tick
and expiry. All 119 keyed Magic registrations and the other nine
timer callers matched the starting code through 105 ticks.

Automated Chromium through both running servers at (3222, 3218, 0)
showed active durations of 80 then 79 ticks at base 73 as the boost
decayed. The first cast removed seeded incoming corruption and kept
Greater Corruption primed. An early click spent nothing. The icon
recovered before the ward expired. Reconnect cleared the second ward
and cooldown, preserving remaining runes and 166 Magic XP gained.
Python and JavaScript regressions passed after using real combat state
in the Death Charge fixture. No skips or manual client or audio check.
The unrelated Skills script 5035 warning about opcode 4044 remains.

### Complete · Lesser and Greater Corruption

- Native `IF_BUTTONX` and mounted browser Cast actions on 218:180 and
  218:181 reach [MagicPlugin._cast_corruption](content/skills/magic/magic.py).
  Both registrations bind a [tier](content/skills/magic/arceuus_defs.py).
  The shared Arceuus cast checks delays and cooldown before interruption,
  rune payment and XP. Both use sequence 8977. Lesser (10511) uses spot
  1877, sound 5037 and struct 3118. Greater (20762) uses 1878, 5045 and 4156.
- Removed both separate handlers, the unused session copy and the 51-tick
  timer. Varbit 12136 alone holds the primed tier (1 or 2). The shared
  cooldown 12288 ends at +50, including input before tick cleanup.
  Replacing a tier requires payment. Login clears the saved cooldown
  because its deadline is session-only. The primed tier survives expiry,
  JSON reload and Ward's cleanse of incoming corruption on varp 2974.
- Checked OpenRune `bdf9e551` through `If3ButtonHandler`, `CorruptionScript`,
  `MagicRuneManager` and `PlayerQueueProcessor`. The pin consumes a
  successful roll through `PlayerAttackManager` and `CorruptionHitHook`
  or Muspah's shield. Python_RS has neither hit path. The spell stays
  primed until replaced. No PvP, shield or private Mark of Darkness
  state was added.
- Checked [TSPS 1b8a4e18](https://github.com/RSPSApp/tsps/tree/1b8a4e188ef5bb078186d1c72a7e9f67072c2f39)
  from `WidgetActionRouter` through outgoing actions and from
  `ServerBinaryDecoder` through `inboundWorld`, `OsrsClient`,
  `WidgetTransmitProcessor`, `GfxManager` and `SoundEffectSystem`.
  Cache 2796's cooldown listener watches varp 439 while the tier and
  cooldown share 2972. Send script 5931 for the active struct and
  explicitly start 3119 at the same map clock to initialise varc 515.

**Verification.** Checked cache hashes, spells, widgets, sprites, scripts,
varbits, structs, sequences, models and sounds. Reproduced invalid casts,
missed cancellation, late expiry, rejected browser input and stale cooldown
on login. Tested payment, interruption, isolation, both replacement orders,
same-tier refresh, Ward and JSON reload. Other timed spells matched the
starting implementation through 105 ticks. Automated Chromium at
(3222, 3218, 0) showed both buttons dim, an early Greater click spend
nothing, then both buttons recover with Lesser still primed. Greater
replaced Lesser and survived reconnect with the correct runes and 170 XP
gained. Casting Lesser worked again. Python and JavaScript regressions
passed without skips. No manual native client or audio check. The unrelated
Skills script 5035 warning about opcode 4044 remains.

### Complete · Death Charge and the Rite of vile transference

- [MagicPlugin](content/skills/magic/magic.py) binds object 15309 to
  native and mounted browser Cast on 218:188, op 1. The shared Arceuus
  checks reject busy, delayed, dead and dying casters and early repeats
  before interruption. A cast attempt stops interaction, combat,
  production and spell pursuit. Arceuus and current Magic 80 are
  required. Spend one rune each of death, blood and soul for 90 Magic XP
  and a three-tick action delay.
- [CombatState](api/combat/combat_commons/types.py) holds the existing
  spell deadlines and the remaining charge count. Cast and kill checks
  use `spell_ticks_left`. Cooldown 12138 is the only deadline, at +100.
  Input can replace it before NPC deaths and player timers on that tick.
  Failed payment leaves the old cast to expire. Login clears 12138 and
  12411 after JSON restore. Removed the private deadline, active flag,
  upgrade copy, varbit aliases and second expiry check.
- Inventory 149:0 button 2 now delivers Read for the rite (30806)
  through the existing held operation. Remove one from the clicked slot
  only on first learning. Varbit 16269 persists in varp 4711. Cast
  grants one charge before learning and two afterwards. The pin uses
  custom varbit 64212 for the count. Cache 2796 has no such varbit.
  Keep 12411 at one while active. CS2 5942 multiplies it by 100.
- [DeathChargeKillHook](content/skills/magic/death_charge.py) binds
  itself to the world's existing kill hooks. At death completion only
  the credited, connected session can benefit. Check the same plane,
  within 16 tiles of the NPC origin on both axes and more than ten
  ticks since any recorded PvP combat. Add 150 to special energy up
  to 1000. Only the last charge ends the active effect. Unused charges
  expire with one sound and message. Both paths share the end graphic
  and clear the active display. A spent cast expires silently.
- Compared OpenRune `bdf9e551` in `If3ButtonHandler`, `HeldInteractions`,
  `MagicRuneManager`, `DeathChargeScript`, `PlayerQueueProcessor`,
  `NpcDeath`, `DeathChargeKillHook` and `SpecialAttackEnergy`. Python_RS
  keeps its pending and cooldown messages, coloured feedback, sounds
  and session timers. The PvP timestamp is only supplied in tests.
  No new PvP logic, save fields or queues.
- Compared [TSPS 1b8a4e18](https://github.com/RSPSApp/tsps/tree/1b8a4e188ef5bb078186d1c72a7e9f67072c2f39)
  widget routing, outgoing actions, `ServerBinaryDecoder`, `inboundWorld`,
  `OsrsClient` and `WidgetTransmitProcessor`. Checked cache 2796 hashes,
  spell, scroll, widget, varbits, scripts, structs 3124 and 3123,
  sequence 8970, spots 1854/1855 and 3288/3289, model 41547, sequences
  8983/8984 and sounds 5034/5056.

**Verification.** Native packet tests run discovery, payment, cancellation,
repeat input, both expiry outcomes, credited kills, range, PvP grace,
energy cap, stale scroll clicks and JSON reload. All previous Magic
registrations remain. Only Read was added. Compared the other ten
timed casts with `7c29a83a` through tick +105. Output, inventory,
stats, energy, flags and deadlines matched.

Automated Chromium through both running servers at (3222, 3218, 0)
used seeded levels, runes, a scroll and lethal hits on NPC 3106. Read
consumed the scroll. Cast started two one-minute timers. An early
repeat spent nothing. The two deaths restored 80% → 95% → 100%.
Only the second cleared the active timer. The icon recovered after
100 ticks. Reconnecting during the next cast preserved the upgrade,
remaining runes and 180 Magic XP gained with both timers clear.
No manual native client or audio check.

JavaScript regressions passed. Ran Python discovery in batches with
cache 2796. The live welcome test missed an interaction log on a
rotated scenery click, also on untouched `7c29a83a`. It passed on
rerun here. The separate Wizards’ Tower return climb error above
reproduced on both versions. No skips.

### Complete · Standard Charge

- [MagicPlugin](content/skills/magic/magic.py) binds 3323 (`80_charge`,
  218:71) with the other self-casts. Browser widget actions and native
  IF_BUTTONX share slot, delay, life, cancellation and payment checks.
  Level 80 costs three each of blood, air and fire. Preserve 180 Magic
  XP, two ticks of delay, animation 811, spot 111 at height 100 and
  the existing messages. A paid refresh from tick +100 replaces the
  600-tick deadline. Failed refreshes leave it intact.
- [CombatState](api/combat/combat_commons/types.py) owns one
  `charge_until` per player. Magic expires it during player_tick before
  combat and resets the saved display varp on login. The old separate
  binding and two dynamic session fields are gone. Orb charging and
  Arceuus Death Charge retain separate state.
- OPNPCT already selected all three spells, but the attack registry
  rejected them. [StandardSpellAttack](content/skills/magic/elemental_spells.py)
  now serves elemental spells, Crumble Undead and the three arena
  spells. Manual casts and autocasts use the same staff, rune, XP,
  splash, damage and retaliation paths. A row in
  [GOD_SPELLS](api/combat/combat_scripts/spells_fx_data.py) supplies
  the impact and matching cape IDs to registration and the attribute
  collector. Include wearable ordinary and imbued arena capes, including
  locked, Deadman and battle royale variants. No placeholders or notes.
  [SpellAttackManager](api/combat/attack_manager.py) computes hit timing
  once, including casts without a projectile. Removed the duplicate
  Ancient delay calculation, forwarding methods and old god spell set.
- Compared OpenRune bdf9e551 PvNCombatScript, PvNCombat, ElementalSpells,
  SpellAttackManager, MagicSpellChecks, CombatMagicAttributeCollector
  and MagicMaxHitOperations. The pin lacks these attack scripts and
  reads the same icon preference as the old Python collector. After
  registering the attacks, all three reached 30 uncharged with the icon
  hidden and only 20 charged with it visible. The collector now checks
  the active effect and equipped cape at attack time. The existing
  formula adds 10 before percentage modifiers.
- Compared [TSPS 08180fac](https://github.com/RSPSApp/tsps/tree/08180fac084e958d30aac69074a52879752eb961)
  CombatSpells, applyChargeMaxHit and Graphic for cape matching, base
  hit 20 and ground impacts. Retained Python_RS duration and cast FX.
  Checked WidgetActionRouter → outgoing/widgets and ServerBinaryDecoder
  → inboundWorld → OsrsClient → WidgetTransmitProcessor. Verified
  revision 243 cache 2796 against the dump. Saradomin Strike, Claws of
  Guthix and Flames of Zamorak use 218:54–56, objects 3311/3309/3310,
  sequence 811 and spots 76/77/78. Those spots and 111 use models
  3066/3068/2267/3091 and sequences 647/648/901/667 respectively.
  Client script 5931 starts struct 3080, varc 487. Varp 272 counts
  down from 300 in two-tick units. Scripts 5933 and 5942 update
  listener 11. Script 4596 sets the display preference 12356.

**Verification.** Discovery and native packet tests cover invalid input,
cancellation, payment, +99/+100, all 600 ticks, failed refresh and JSON
reload. Forced successful maximum rolls exercise the PvN formula and
hit queue for all three spells, both display settings, cape swaps and
autocasting. Also tested wrong staff, splash, Wind Strike, Blood Burst
and Crumble Undead against Vorkath's spawn.

Automated Chromium at (3222, 3218, 0) through both running servers showed
a six-minute timer, rejected an early repeat and cleared the timer at
expiry with an accelerated deadline. Recast and reconnect retained
360 XP and the correct runes with the effect off. After a fresh cast,
an injected native OPNPCT for Flames of Zamorak on NPC 3106 queued 30
at 56 client cycles and landed after two ticks with forced accuracy
and maximum roll. Repeated with the icon disabled. No manual native
client or audio check. Browser targeting of NPCs with spells remains
outside the existing inventory-target bridge. Secondary god spell stat
drains and arena unlock progression were outside this damage check.

JavaScript and focused tests passed. Batched Python discovery with
cache 2796 passed except the existing Wizards’ Tower return climb
error, reproduced on untouched `85598996`. No skips.

### Next task · Mark of Darkness

1. Trace 20392 (`br_bass`, 218:175) through the spell registry, actual
   handlers and demonbane attacks. Check cache scripts and the pin for
   supported effects, timing and requirements.
2. Reproduce the collector's use of `buff_mark_of_darkness_disabled`
   (12406) through a damage or accuracy roll. Verify whether any
   registered attack reaches it before changing the formula.
3. Reuse self-cast validation, payment, cancellation and timer handling
   where supported. Test eligible and unrelated targets with both
   display settings, expiry, recast and logout. Resolve only prerequisites
   needed to demonstrate the effect.

## Remaining order

Each row is a direction for the next real example. Recheck priorities against
the preceding result. Avoid building later systems in advance.

| Order | Work in existing code | Evidence of improvement |
|---|---|---|
| 1. Player and gameplay API | Follow an item action through the existing player, inventory, equipment, skill and output code. Simplify repeated animation, message and movement calls as needed. | Authors can request the operation without manipulating session fields or sending packets. State changes and output occur once and can be tested without a socket. |
| 2. Actions and interactions | Trace fishing and a scenery click through engine/interact, player movement and engine/game/player_queue.py. | The engine handles approach, range, target revalidation, tick delays, interruption and logout once. Scripts express the action. |
| 3. Dialogues and interfaces | Follow a choice and a quantity prompt through api/player_output, input and the tick. | Scripts can wait for a valid reply. Close, movement, replay and disconnect cannot resume stale work. Remove displaced callback chains. |
| 4. Engine cleanup | Trace remaining orchestration in GameServer, NpcWorld, player processes, combat, network and cache code. | Each moved responsibility has one live owner. Tick order, observer visibility, login, saves and shutdown remain correct. |
| 5. Remaining content | Migrate one related group at a time using patterns proven above. | Remove the last uses of obsolete helpers. Demonstrate a new ordinary script through discovery with no core edits. |

## Verification and handover

Run the smallest relevant tests before and after a change. Start from the repository
root with the existing test dependencies installed.

```bash
python -m unittest -v tests.test_food tests.test_prayer tests.test_web_inventory tests.test_rev243_startup_definitions
python -m unittest -v tests.test_api_plugin_discovery tests.test_combat_plugin_boot
python -m unittest -v tests.test_doors_and_gates tests.test_loc_interaction_liveness
python -m unittest -v tests.test_location_services tests.test_loc_transitions
python -m unittest -v tests.test_protocol_interfaces tests.test_web_chat_cs2
node --test tests/test_web_widget_presentation.mjs tests/test_web_widget_root.mjs tests/test_web_world_menu.mjs tests/test_web_loc_updates.mjs
```

Set `PYTHON_RS_TEST_CACHE` to the extracted 2796 cache directory for cache-backed
checks. Record any skips. Verify the affected action
through native and browser input where shared behaviour changes. Distinguish
synthetic tests, automated client runs and manual observations. Broaden testing
for shared paths and keep generated data and saves out of commits.

### Reporting checklist

For each implementation change, compare the starting commit with the verified
result. Use `git diff --name-status -M` and `git diff --numstat -M` with those
two revisions. Separate production code from tests, documentation and data.

- Report production files modified, added, removed and renamed, plus lines
  added, removed and net change. Justify each new production file.
- Name the live owner, callers migrated, old implementations removed and any
  temporary paths left. Show what a content author can now do more simply.
- Note which confusing code was simplified and which comments became redundant.
  Never trade readable names, behaviour or coverage for a smaller diff.
- Report tests passed, failures, skips, client checks and the verified remote
  commit. State any remaining verification gaps.

Refresh the status and next task here before handing over. Keep only current
decisions, unfinished work, relevant verification and the next unblocked
action with acceptance checks. Keep historical counts in the change report.
