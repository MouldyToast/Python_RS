# Python_RS refactor

Build a lightweight revision 243 gameplay framework with clear ownership and
simple content scripts. This is the sole roadmap and handover. [AGENTS.md](AGENTS.md)
defines the [review process](AGENTS.md#source-driven-architecture-review)
and engineering constraints. Source and tests determine current behaviour.

## Start here

**Active area** [api/instances](api/instances)

**Phase** Plan, awaiting review.

No production, test, tooling or gameplay changes are authorised in this
phase. Raid features remain paused. The earlier dialogue investigation is parked.

1. Check the working tree, fetch `origin rev243_refactor` and compare heads.
   Verify the full OpenRune pin below. Use the existing checkouts read-only
   for investigation. No generated inventory is required.
2. Revalidate only affected findings. Run `git diff --name-status e625f4de HEAD`
   for this baseline, inspect local changes and search for new callers across
   the repository. Include hooks, tests, inherited methods and changes outside
   the package. If the baseline is unavailable, trace the area afresh.
3. Review **INS-01** first. The decision is whether to give the existing
   session queries sole ownership of remaining time. Until implementation
   is requested, refine evidence and proposals only. Do not advance into a
   caller's features, the parked dialogue work or another area automatically.

## Instances pilot

Reviewed Python_RS [e625f4de](https://github.com/MouldyToast/Python_RS/tree/e625f4dee3f2bd574aa232744760d4e90fbe6d98)
against [OpenRune revision 243](https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338)
at `8151c2e9709c64511d3fbdf4f476b2b48786c338`. These are static observations.
The listed tests are verification targets. No runtime defect is established by
this review alone. Keep this baseline until the relevant paths are reviewed
again. Record decisions and evidence here, reconstruct inventories from source.

### Responsibility map

Start at [server wiring](game_server.py). The region manager owns copied
space. The instance manager uses it for gameplay sessions. Construction and
sailing also allocate space without creating a boss session. This distinction
sets the boundary for the review.

| Responsibility | Python_RS ownership and caller evidence | Pinned OpenRune comparison and decision |
| --- | --- | --- |
| Definitions and registration | `instance_settings.py` supplies settings and room descriptions. `InstanceScript.startup` binds entry and exit operations and calls plugin configuration. | `BossInstanceRegistry`, `InstanceSettingsDb`, `InstanceScript` and `InstanceObjectHookRegistry` separate data and hooks. **Retain** Python settings and automatic discovery. Exclude a second registry and DB layer. |
| Entry and access | KBD uses `instance_script.py` for public entry and `instance_menus.py` for private choices. `InstanceManager.join` enforces access. | `KingBlackDragonInstance.configure` and `InstanceScript.defaultInstanceEntry` follow the same split between script and manager. **Refactor candidate INS-02** for access editing. |
| Allocation and payment | `instance_manager.py` creates, indexes and destroys sessions. Creation checks coins, allocates, starts, spawns when configured and charges through `service_payment.py`. | `InstanceManager.create` charges after region allocation, before spawning. **Retain** the later Python debit to avoid a refund on partial spawn. Public creation uses the same allocator without owner indexing. |
| Session lifecycle | `instance_session.py` owns occupant and deadline transitions. The manager maintains player and region indexes, emits events and reconciles departures. | `InstanceSession`, `InstanceLifecycleScript` and `InstanceManager.reconcileOccupants` are the counterparts. **Retain** removal of missing players and protection for guests when the owner cancels entry. Check death separately in INS-03. |
| Region storage and copying | `instance_region.py` reserves slots, translates coordinates, copies squares or rotated zones and rolls back collision, scenery and indexes. `swap_region` moves an existing session. The build-area processor reads `zone_copy_at`. | `InstanceAreaResolver`, `RegionRepository` and `RegionRegistry` split placement, allocation and storage. **Retain** the shared reservation and release path. Keep session policy outside the copier. |
| NPC membership and lifetime | `instance_npcs.py` indexes members and translates source coordinates. `NpcWorld` owns slots, removal and natural respawn. NPC death resolves the instance before despawn and conditionally detaches afterwards. | `InstanceManager.attachNpc/detachNpc`, `NpcRepository` and `InstanceBossDeathHook` distinguish membership from world lifetime. **Retain** one path for ordinary actors and bosses. |
| Fixed actors and groups | `room_npc.py` resolves a particular region and NPC life through `InstanceNpcs`. The seal holds a reference and `CrondisPalm` subclasses it. Jad uses live coordinates directly. | `ToaEncounter.spawn/adopt/despawn`, `spawnPalm` and `spawnSeal` separate encounter references from repository operations. **Retain** the reference guard. Investigate replacement guarantees in INS-04. |
| Delayed work | [process_controllers](engine/process/controller_main_process.py) calls `tick_reclaim`. Due callbacks run before reconciliation, timers and reclaim. Jad uses `schedule_in_region`. The raid encounter also checks room, stage and attempt. | `InstanceTickScript` calls reclaim in LateCycle. `ToaEncounter` scopes tasks to its lifetime. **Retain** distinct cancellation scopes. A region check alone cannot detect a wipe in the same room. |
| Countdown and grace | `instance_timing.py` generates warning labels. The manager sends them and performs expiry. Session and manager both calculate remaining time. | `InstanceTiming`, `InstanceSession` and `InstanceManager` contain the same division and arithmetic overlap. **Consolidate candidate INS-01**. |
| Damage and kill times | Hit processing and burns feed `record_damage` and `damage_contributions.py`. `instance_kill_timer.py` reports private fight times. KBD can respawn naturally, Vorkath spawns awake and Zulrah opts out. | `InstanceNpcDamageContributor`, `DamageContributions` and `InstanceKillTimer` inform the split. **Retain** attribution and reporting separately. Keep current in-memory records and messages. |
| Deck and preview scenes | `world_entity_scene.py` validates scene identity and delegates encoding. `zone_snapshot.py` groups location packets for live decks and previews. `placement_edit.py` guards queued shipyard edits against stale inputs. | `RegionRegistry.registerWorldEntity` and `WorldEntityProvider` cover adjacent storage and network concerns. No direct edit or snapshot equivalent established. **Retain provisionally**. Revisit placement only with sailing and network callers in scope. |

### Lifecycle evidence

- **KBD entry.** Compare [KBD](content/bosses/kbd/instance.py) with
  `KingBlackDragonInstance`. Operation 1 enters the public lair, 2 peeks
  and 5 opens private options. Creation and joining converge in
  `complete_instance_entry`. The session and region must still match before
  telejump and `finalize_entry`. [Vorkath](content/bosses/vorkath/instance.py)
  adds an interruptible climb before completion. OpenRune's
  `completeInstanceEntry` also finalises after telejump.
- **Leaving and death.** [Logout](engine/process/player_logout_process.py)
  calls `handle_logout`. [Player death](api/combat/death/player_death.py)
  publishes `player_death_finish` before the override or normal teleport.
  Vorkath calls `handle_death` from a listener. Ordinary out-of-bounds
  departures can instead reach `_remove_occupant` on reconciliation.
  OpenRune provides `InstanceDeathCleanupHook`. Verify order before moving
  any cleanup. A death override can deliberately keep the player inside.
- **Room reuse.** [NPC death](api/combat/death/npc_death.py) can leave
  KBD attached while awaiting respawn. Room teardown must also cancel a
  pending return. [TOA](content/bosses/toa/instance.py) replaces the region
  within a session. [Construction](content/skills/construction/construction.py)
  and [decks](api/sailing/boat_scene.py) use `allocate_zoned` directly.
  Never infer gameplay membership from a copied coordinate alone.

### Proposed queue

These items have no implementation approval. Resolve each question before
moving to its successor. A retain decision closes the item without a code change.

1. **INS-01 · Consolidate deadline arithmetic.** In
   [InstanceManager](api/instances/instance_manager.py), `_tick_active_timer`
   computes limit minus elapsed and `_tick_grace_timer` subtracts the tick
   from the deadline. [InstanceSession](api/instances/instance_session.py)
   already exposes `remaining_ticks` and `grace_remaining_ticks`. Prefer
   those queries and retire the duplicate calculations if the event and
   warning semantics match. Keep transitions and notifications in the
   manager. Check unlimited and empty rooms, exact expiry, overdue ticks,
   warning deduplication, live bosses, guest departure and public reset in
   [instance tests](tests/test_instance_menus.py). No new timer API.
2. **INS-02 · Consolidate access selection.** In
   [instance menus](api/instances/instance_menus.py), `_create` and
   `_edit_access` both translate a row and generate a code. Editing writes
   two fields directly. OpenRune's `showCreateDialogue` and
   `editInstanceSettings` produce one `InstanceAccess` value. Evaluate
   one local selection rule and a consistent session update. Keep join
   enforcement in the manager. Verify cancellation, code rotation, stale
   prompts, owner changes and fee confirmation through KBD operations.
   Do not expand into a dialogue redesign.
3. **INS-03 · Investigate death ownership.** Trace KBD, Jad, Vorkath and
   an in-room override through the death and controller phases. Compare
   hook timing, event recipients, player index, exit position and remaining
   guests. Use [instance tests](tests/test_instance_menus.py) and
   [raid regressions](tests/test_food.py). Propose shared cleanup only
   if the traces demonstrate missing or repeated work. Preserve overrides.
4. **INS-04 · Compare replacement contracts.** In
   [InstanceNpcs](api/instances/instance_npcs.py), `spawn_configured`
   constructs a replacement before removing the old roster. `ensure_group`
   removes the old group first when replacing. `spawn_group` rolls back
   partial creation. Check slot exhaustion, delayed retries, stale lives,
   one-time setup and region reuse against KBD rejoin, Wardens and the
   palm and seal tests. Keep the policies distinct if their callers need
   different failure guarantees. No encounter feature work.

For region changes include [copy and rollback tests](tests/test_instance_region.py).
For scene boundaries inspect [placement](tests/test_placement_edit.py),
[scene](tests/test_world_entity_scene.py) and [snapshot](tests/test_zone_snapshot.py)
tests. Recompute affected coverage when the scope changes.

### Unresolved evidence

A repository search found definitions but no direct Python callers for
`InstanceManager.contributions_for` or `can_spawn_bosses`. The pin exposes
`contributionsFor` and `canSpawnBosses`. Check dynamic references and
external consumers before deciding whether to retain either operation.
Their existence alone does not justify building new content.

## Parked work

Dialogue choices remain a separate comparison of OpenRune `Dialogue` and
`ProtectedAccess` with [Python dialogues](api/player_output/dialogs.py).
Check semantic choices, cancellation, invalid rows and stale prompts in two
live scripts before considering an API. Earlier retain decisions for
interaction validation, movement, discovery and event dispatch need fresh
evidence before reuse. Other framework areas remain unreviewed by this pilot.

## Verification commands

Follow [AGENTS.md](AGENTS.md#verification-and-delivery) for the required
coverage. Run from the checkout with Python 3.12+, Node and the existing
test dependencies. In the prepared cloud environment use

```sh
export OSRS_CACHE_2796=/workspace/openrs2-2796/cache
export PYTHON_RS_TEST_CACHE="$OSRS_CACHE_2796"
export HOME=/workspace
```

Elsewhere point both variables to the same extracted cache. Set
`PYTHON_RS_CHROMIUM` when using system Chromium. For focused development
use `python -m unittest` with a dotted case or method. For grouped checks
and the final pass use [tools.verify](tools/verify.py). It validates
the cache for Python runs, prints a short summary and saves detailed
logs and timings under a unique temporary directory. Set `TMPDIR` to an
existing scratch directory to choose its parent. Check the exit status
and counts. Empty selection, skips and failures require investigation.

## Delivery and handover

Use [verification and delivery](AGENTS.md#verification-and-delivery).
For reviews, report the baseline, findings, unknowns and document checks.
For implementation, compare starting and fetched commits with
`git diff --name-status -M` and `git diff --numstat -M`. Explain ownership,
caller migrations and removals. Separate production line totals (+/−/net)
from tests, documentation and data. Report failures, skips, automated and
manual coverage and remaining gaps. Update the active phase, decisions
and next authorised item. Preserve unrelated work and verify remote files.

## Deferred notes

<details>
<summary>Historical client and gameplay leads — inactive and unverified by this pilot</summary>

Recheck these leads against source before use. They do not select work.
Add only a brief pointer for new unrelated discoveries.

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

**Chat reply limitation** · Native pause replies carry a component and
row. Two successive identical prompts cannot be distinguished by a token.
Verify the visible menu and reply order on both clients.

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

### Paused raid content

Retain these notes for later. Resume Het only when raid work is active again.

Start with a cached 46164 route and barrier 45135 in tests/test_food.py.
Two loose mirror spawns (3689, 5285) and (3675, 5289) cover nonblocking
45325 on layer 2 in cache 2796. The third (3675, 5271) is empty on that
layer. Test both cases first. Extend LocWorld's placement ownership to
restore the original shape, angle, collision and observer output on
removal. Avoid scanning all world locations per piece. Do not restore
over a newer placement or leave a deleted marker hiding static scenery.
Compare HetBoard.build, solidify, refresh and clear with LocPlacement
and Encounter.schedule. Verify a second draft in one attempt, a wipe
during the two-tick rise and a reused region. Keep 11706 protected and
damage, XP and exit 45131 locked until the beam can weaken the seal.

Use pinned HetPuzzleTables.kt for four layouts and team health.
Its 64104 and 64105 are server-only and absent from cache 2796.
Check all four layouts against the copied map, including shape 11
mirrors and shape 10 barriers, both blocking one tile.
Trace HetPuzzleScript pickup, place, rotate, push and clean for 27296
and 45455–45457. Test full inventory, failed transfer rollback, dirty
and fixed restrictions, two observers, removal on departure and reset.
Then compare mineSeal and damageSeal, 11707, ToaPickaxeStorage tier order,
headbar 10, hitmark 43, glow and interruption before enabling progress.
Keep Wardens charging, obelisk attacks, phase progression, HP scaling
and reward access separate from 11690 startup.

**Encounter HUD** · Keep interface 303 separate from NPC headbars.
Trace ToaHpBar and BossHpBarScript against CS2 2099 and 2376 before
adding a player HUD. Verify 1682/1683, 6099/6100 and 12401, ownership
against sailing and settings, point one tick after a form change and
cancel on leave, wipe or replacement. Check fade at +5 and clear at +9.
The pin's script numbers and argument counts diverge from 243. Verify
browser mounting on 161:2 and script and colour relay before enabling.

**Unsupported encounters** · Het, Scabaras and Apmeken lack puzzle completion
producers. Compare HetPuzzleEncounter seal damage, ScabarasPuzzleEncounter
and ApmekenBaboons with registered content before enabling progress. Only
Zebak has a path boss completion caller. Wardens and the reward crystal lack
a verified completion route to the tomb. Keep the individual reward exit
separate from granting access or loot.

**Related checks** · Check wipe fade, minimap and music separately. Verify pit-fall callers
and the movement, swimming and hazard scheduling rules for GreatRoar,
TidalWaves and ZebakPoison before extending encounter mechanics.
Keep content-specific movement and damage separate from shared death timing.

### Other deferred gameplay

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

</details>
