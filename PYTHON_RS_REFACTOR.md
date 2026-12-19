# Python_RS refactor

**Improve the shared gameplay API and engine first. Start with search cleanup on interface close.**

This is the sole plan and handover. Read it and [AGENTS.md](AGENTS.md) in full.
Use Git for history. The goal is a simpler standalone server where ordinary
gameplay needs only a content script, definitions and tests.

## Start here

1. Run `git status -sb` and `git fetch origin rev243_refactor`. Compare
   local and remote heads. Preserve concurrent work. Review changes since
   `git log -1 --format=%H -- PYTHON_RS_REFACTOR.md`.
2. Verify [OpenRune bdf9e551](https://github.com/OpenRune/OpenRune-Server/tree/bdf9e5514d7e318223038d85ce466e652d4e9ac5).
   Compare callers and implementations for behaviour, ownership, order,
   validation, cancellation and cleanup. Keep Python idiomatic.
   For gaps, follow [When behaviour is missing](AGENTS.md#when-behaviour-is-missing).
3. Start each change with one shared API or engine responsibility. Trace
   real callers in both repositories, refactor the shared owner in place,
   migrate every affected content caller and remove obsolete paths in the
   same change. Run focused gameplay tests, then repeat for related work.

Set `PYTHON_RS_TEST_CACHE` and `OSRS_CACHE_2796` to the extracted 2796
directory. Set `PYTHON_RS_CHROMIUM` if using a system Chromium.

## Active batch · Interface search cleanup

**First change** · Extend FairyRingPackets in
[test_protocol_interfaces.py](tests/test_protocol_interfaces.py).
Call configure() through object 29495, clear output and close SIDEMODAL
directly. The pair becomes [398] and no meslayer_close(28) is sent.
A normal if_close sends one. [FairyRingScript](content/transports/fairy_ring.py)
listens for if_close on 398 even though search belongs to the displayed
dial and travel log together.

1. Trace the pinned FairyRingScript, PlayerInterfaceExtensions.closeModal
   and the revision 243 search scripts. Bind cleanup to the pair. Verify
   normal close, direct close of either panel, replacement with and without
   a bus, walking, teleport, reopen and logout. Reject stale rotor, log and
   favourite clicks. Preserve destination validation and arrival timing.
2. Compare the remaining interface close subscribers in
   [settings_plugin.py](content/interfaces/settings_plugin.py) and
   [worldmap.py](content/interfaces/worldmap.py). Check the main, floating
   and overlay targets separately. Verify search flags, input restoration,
   replacement and Escape for settings. Preserve world map marker cleanup
   and gameframe restoration when closing the floating overlay. Check all
   subscribers before removing events.
3. Compare bank object search mode 11 with ring mode 28 and the settings
   keyboard listener before sharing a close operation. Keep independent
   search rules and avoid sending cleanup packets after logout.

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

Then review remaining shared interactions, followed by dialogues and
interfaces. Choose each improvement from repeated work in live scripts.
Verify the API through those scripts and address engine dependencies as
they arise. A missing encounter or item feature can wait until its shared
operations are ready.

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
