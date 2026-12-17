# Python_RS refactor

**Start with shared inventory input while a player is delayed.**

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

## Active batch · Held item access during a delay

**Reproduce through inventory input.** In [TeleportTests](tests/test_teleport.py)
put a Strength cape (9750) in slot 2 and a Herblore cape (9774) in slot 3.
Send `client_encoders.if_buttonx(149 << 16, 4, 2, 9750)`, run one
`process_queues(player)`, then send the same operation for slot 3 and
9774. Search adds a vial of water (227) during the three-tick teleport.
This also happens through the native client with the full plugin scan.

Trace [PlayerInputProcess](engine/process/player_input_process.py),
[HeldOpScript](api/inv_plugin/held_op_script.py) and
[handle_inventory_click](api/inv_plugin/combat_equipment_ops.py) before
changing content. Compare the pin's `HeldOpScript.opHeld`,
`Player.isAccessProtected` and `HeldInteractions.interact`. Verify when
to close a dialogue, refuse a held action, resend inventory state and
cancel an interaction. Use the existing player delay. Keep combat action
delay, food and potion clocks distinct.

**Done when** protected input cannot dispatch Search or replace the
teleport animation. The original jump must still resolve once. Search
must work after release. Cover death, stale slots, repeated clicks,
Examine, equip, drop and interrupted skilling. Migrate affected callers
and remove redundant local guards only where the shared path covers them.
Check inventory drags and Max cape sub-operations against the pin's
`dragHeld` and `SubOpHandler` in the same batch. Preserve modal inventory
handlers and test native and browser input with
[the inventory regressions](tests/test_web_inventory.py).

Continue while related fixes can be completed and verified together.
Keep unrelated work separate. Reserve time to review and test the whole
batch before publishing.

Set `PYTHON_RS_TEST_CACHE` and `OSRS_CACHE_2796` to the extracted 2796
directory. Set `PYTHON_RS_CHROMIUM` if using a system Chromium.

## Deferred Magic · Spell teleport tablets

**Reproduce through inventory input.** Use the inventory plugin setup from
`test_death_charge_rite_consumes_only_clicked_scroll_and_persists_without_timers`
in [Magic discovery](tests/test_magic_content_discovery.py). Give slot 3
five Varrock tablets (8007). Send `client_encoders.if_buttonx(149 << 16, 2, 3, 8007)`
through `self.send_input`. There is no `held_op1` handler for 8007.
After four ticks all five tablets remain and the player is still at
(3222, 3218). Verify this again with the live plugin scan.

Trace `PlayerInputProcess` and [inventory dispatch](api/inv_plugin/combat_equipment_ops.py)
to `on_op_held_named`. Compare the pin's `TabletTeleportScript.breakTablet`
and `TabletTeleportScriptTest`. Keep the behaviour in
[MagicPlugin](content/skills/magic/magic.py). Use slot-specific `inv_remove`,
`can_teleport`, `land_teleport` and existing delay and queue operations.
Tablets have their own payment timing. Do not charge runes or award Magic XP.

Follow revision 243 `param_608` from `poh_tablet_varrockteleport` to
`25_varrock_teleport`. Reuse [the existing destinations](content/skills/magic/standard_defs.py).
Check busy varbit 12393, sequences 4069 and 4071, sound 965 and spot
animation 678 in the dump and cache. Check the server's quest completion
defaults before applying any quest restrictions.

**Done when** the Break action validates the player and destination,
consumes exactly one tablet from the original slot on tick 2 and lands
near (3213, 3424) on tick 4. Test a stale or moved stack, repeated
clicks, denial, death and logout on either side of payment. Verify busy
state and animation cleanup, no double payment and no stale landing.
Keep the spellbook, Home Teleport and Teleother paths covered.

### Other tablets

Check all eight tablets in the pin (8007–8012, 28790 and 28824),
including named destination options for Varrock, Camelot and Watchtower.
Trace the Varrock diary refusal separately. Check both native and browser
inventory input. Keep new diary or quest systems out of scope.

## What follows

Continue through shared player APIs, actions and interactions, dialogues
and interfaces. Address engine work alongside each responsibility. Return
to deferred content features after their shared dependencies are ready.

- **God spell drains remain unresolved.** Components 54–56 land damage
  without a stat effect in [direct spells](content/skills/magic/elemental_spells.py).
  The pin's `MagicSpellChecks.isGodSpell` feeds Charge damage. It lacks a
  drain handler, and objects 3309–3311 do not establish target eligibility,
  amount, stacking or accurate-zero behaviour. Do not infer those rules
  from Ancient Shadow. Keep arena unlocks separate.
- **Deferred Magic gaps** include browser spell targeting of NPCs and
  players, secondary spellbook operations and missing Corruption hit consumers. Keep
  player-target Grasp with the PvP spell path.
- **Boss gap** · OpenRune's `WildernessBear.resetFight` grants a one-use
  guaranteed Ice freeze on spawn and respawn for Callisto (6609) and
  Artio (11992). NPC 6503 is the Clan Cup variant. Python_RS has combat
  cards but no matching reset. Keep the grant with boss content. When
  available, claim before splash and bypass resistance and immunity once.
- **Other open issues** include cave 3650's entry warning, the missing
  ToA consume gate and Skills script 5035's unsupported opcode 4044.

## Delivery and handover

- Follow AGENTS.md. Refactor in place, default to zero new production
  files, migrate all callers and remove obsolete paths. Preserve standalone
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
