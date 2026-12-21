# Python_RS refactor

**Build a lightweight Python gameplay framework by systematically comparing OpenRune’s API and engine with Python_RS. Raid content is paused. Start with NPC lifecycle and instance management.**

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
3. Resume the [active framework batch](#active-framework-batch). Before
   adding an API, compare existing operations and their callers in both
   projects. Record what already works, what overlaps and what is missing.
   A comparison can conclude that the existing design should stay.
4. Change content only to migrate affected callers, preserve existing
   behaviour and verify the shared operation. Remove superseded paths in
   the same batch. Record unrelated discoveries under deferred gameplay.
   Once callers pass, return immediately to the next framework question,
   including when the session has time left.

## Active framework batch

**First task** — Trace one ordinary NPC, one instanced boss and one
stationary puzzle NPC from spawn to removal. Start in
[tests/test_npc_lifetime.py](tests/test_npc_lifetime.py) and
[InstanceNpcs](api/instances/instance_npcs.py). Compare the following
paths before designing or implementing any new API.

| Review in order | Python_RS | Pinned OpenRune | Decision to make |
| --- | --- | --- | --- |
| 1. NPC lifecycle | [NpcWorld](engine/game/npc_world.py), InstanceNpcs, [RoomNpc](api/instances/room_npc.py), Zulrah, Zebak, Crondis palm and Het seal | NpcRepository.add and despawn, NpcRegistry, ToaEncounter.spawn, release and despawn | Which owner creates, identifies, validates, replaces and removes each NPC? Which checks are repeated in callers? |
| 2. Instance management | [InstanceManager](api/instances/instance_manager.py), [InstanceRegionManager](api/instances/instance_region.py), InstanceNpcs and room transitions | RegionRepository, RegionRegistry, ToaRaid and ToaEncounter.destroy | Who owns membership, region allocation, coordinate translation, rollback and cleanup when rooms change or the last player leaves? |

For each operation, identify the existing owner, live callers, OpenRune
equivalent, observed gap or overlap, and regression coverage. Classify it
as retain, refactor, extract, implement or exclude. Put the evidence in
the change report. Reuse or extend the existing owner wherever it fits.
A new API needs a demonstrated gap that existing operations cannot cover.

Start by comparing RoomNpc.ensure with spawn, spawn_group, find,
live_group, remove and clear. Separate shared lifetime checks from
movement locking and encounter-specific reset rules. Determine whether
RoomNpc adds distinct behaviour or can be consolidated. Boss status alone
does not justify a separate spawn path.

Verify normal spawn and removal, duplicate requests, partial group failure,
death and replacement, stale life IDs, wipe, logout with players remaining,
last departure, region swap and slot reuse. Use tests/test_instance_region.py,
tests/test_zulrah_encounter.py and tests/test_food.py alongside lifetime
coverage. Check that stale work cannot affect the next occupant.

### Framework review order

After NPC lifecycle and instance management, continue in this order.

1. NPC combat, targeting and retaliation.
2. Scheduling, queues, cancellation and stale callbacks.
3. Scenery placement, replacement and restoration, including LocPlacement.
4. Encounter lifecycle and participant management, including the existing
   ToA Encounter and shared boss runtime.

Keep raid features paused throughout this review. Reconsider the deferred
raid backlog only after the framework review and caller migrations are
complete. A passing caller test does not activate that caller's backlog.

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

## Direction and scope

Apply the [Python-first rules](AGENTS.md#python-first-api-and-engine-work)
and [two-way comparison](AGENTS.md#compare-each-responsibility-in-both-directions)
to every responsibility. Recheck older observations against the pin.
Matching revisions do not guarantee matching data or gameplay rules.
Keep Python_RS standalone and preserve revision 243, cache 2796, JSON
saves, automatic discovery, both clients and the existing tick loop.

### Comparison priorities

These are working decisions to validate through live callers. Revisit a
decision when the caller or its lifecycle provides new evidence. Resolve
only prerequisites of the active responsibility. Keep detailed comparisons
and completed work in commits and reports.

| Responsibility | OpenRune entry points and owners | Python_RS evidence and proposed direction |
| --- | --- | --- |
| Interaction and movement | PlayerInteractionProcessor, PlayerMovementProcessor, engine/interact and routefinder | **Retain** shared target validation and routefinding. Keep movement running during player delay and revalidate before dispatch. Keep forced walks bound to their routes. Keep scripted movement bound to its steps. Keep interrupted movement cleanup separate from arrival rewards. |
| Script discovery and events | ScriptContext, PlayerScriptEventExtensions, EventBus | **Retain** PluginScan, EventBus, script_dsl registration and exact lookup in sym_resolve. |

Review remaining shared interactions, dialogues and interfaces through live
content. Extend the comparison to skill production and gathering, animation and
effects, temporary attributes and persistence, combat and hit timing,
death, NPC behaviour, world objects and instances. For each area, select a
live script and identify its API and engine owners before classifying it.
Prioritise repeated author work and shared lifecycle risks over parity gaps.

## Outstanding client and interface checks

**Browser verification environment** · In Work Mode with local Chromium
152 and SwiftShader, test_web_welcome_login timed out at the first
session visibility check. Both 5fd4a695 and the Nexus changes reached
state 25 with root 161 and DAT2 range ERR_EMPTY_RESPONSE in isolation.
Check cache request latency and server responsiveness on a machine with
working Chromium before drawing conclusions about later welcome steps.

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

## Delivery and handover

- Follow [verification and delivery](AGENTS.md#verification-and-delivery).
  Fetch before publishing, push only to `rev243_refactor` and verify the
  fetched commit and file contents. Preserve concurrent changes.
- Report `git diff --name-status -M` and `git diff --numstat -M` between
  starting and verified commits. Separate production files and line totals
  (+/−/net) from tests, docs and data. Explain new files, ownership,
  migrated callers, removals, author benefits, checks, failures, skips,
  automated versus manual client coverage and remaining gaps.
- **Keep the handover focused on the framework.** Update the active
  framework batch with the next shared responsibility, owner, evidence
  and acceptance checks. If a migration is unfinished, list remaining
  callers, removed paths, last verified result and where to resume the
  framework review after migration. Never promote a caller's next feature
  into the active batch. Keep deferred content in its backlog.
  Remove resolved issues. Keep completed work, comparisons and test logs
  in commits and change reports. Do not create a second handover.
