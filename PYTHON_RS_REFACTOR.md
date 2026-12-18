# Python_RS refactor

**Improve the shared gameplay API and engine first. Start with storage grid ownership and delayed quantity replies.**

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

## Active batch · Storage grid buttons and delayed quantities

**First change** · Add a packet regression for the [deposit box](content/interfaces/bank/deposit_box.py)
using BankTestCase with BankOpenScript registered. On a fresh player
without an open modal, put a shark (385) in backpack slot 0. IF_BUTTONX
on 192:24, op 5, sub 0, item 385 opens Deposit-X. Replace slot 0 with
an iron scimitar (1323) and send RESUME_P_COUNTDIALOG with 1. This
deposited the scimitar. Split the checks so a legitimately opened
prompt also rejects a changed item. See [catalogue tests](tests/test_item_catalogues.py)
for packet helpers and [deposit box tests](tests/test_deposit_box_interface.py)
for existing transaction coverage.

1. Trace the pin's If3ButtonHandler, InterfaceEvents, bank side and main
   handlers, countDialog and inventory checks. Verify the revision-243
   grid sub, item, operation and placeholder rules. Compare the normal
   storage opens with [Sailing cargo](content/skills/sailing/sailing_cargo_hold.py)
   and its boat and slot checks. Use the existing input and UI owners.
2. Check [bank deposits and withdrawals](content/interfaces/bank/bank_item_ops.py),
   group storage and leprechaun storage alongside the deposit box.
   Separate slots that carry item IDs from static tool buttons. Validate
   the correct main or paired window, operation, slot and item before
   prompting or transferring. Revalidate on reply. Keep bank rules and
   inventory mutations with their existing owners.
3. Cover valid moves, swaps while waiting, replacement, close, duplicate
   replies and logout. Rejection must preserve inventories, quantity
   settings and any unrelated prompt. Test paired and standalone hosts
   through packets. Keep ordinary inventory, overlay and catalogue input
   independent. A count reply carries only an integer.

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
- **Other open issues** include cave 3650's entry warning and Skills script 5035's unsupported opcode 4044.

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
