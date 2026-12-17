# Python_RS refactor

**Continue Magic. Fix Telekinetic Grab pickup and validation.**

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
3. Recheck the findings below against both repositories before editing.
   Reproduce the failure, implement the fix and exercise the live path.

## Active task · Telekinetic Grab

**Reproduce through ground-item input.** In the
[Magic discovery tests](tests/test_magic_content_discovery.py), use
`mark_player()` on the standard spellbook. Give the player two law
runes (563), two air runes (556) and fill the other 26 slots. Put
a sceptre (27624) one tile east with `GroundObjRegistry.add`. Use the
same registry for the server and `get_ground_objs()`. Send
`client_encoders.opobjt(218 << 16 | 30, -1, -1, 27624, x, z)` through
`send_input` and advance the player queues with `tick`.

- Confirmed on revision 243, spell object 3290. A full inventory still
  costs one of each rune, awards 43 Magic XP and moves the item to the
  caster's tile. Filling the inventory during flight also moves it.
- With room, deleting the original and adding the same type on its tile
  during flight picks up the replacement. A successful grab of an item
  with metadata loses that metadata.

Trace pinned `TelekineticGrabScript.grab`, `take`, `hasRoomFor` and
`grabInto` through validation, payment, delay and removal. Compare
`OPOBJT_V2` → `InteractionDispatcher` → `obj_t` → `_op_telegrab` and
`_telegrab_fire` in [magic.py](content/skills/magic/magic.py). Check
[ordinary Take](api/obj_plugin/obj_take.py) and the existing
[ground registry](engine/game/ground_obj.py) before editing.

1. Bind the original visible stack at input. Recheck it after approach
   and at pickup. Reuse `find_visible`, `is_visible` and the existing
   Take and inventory logic. Check scripted Take restrictions, ownership
   and capacity before charging. Remove repeated type/coordinate lookups.
2. Commit the transfer only if the whole stack still fits and the exact
   object can be removed. Preserve metadata. Remove the full-inventory
   respawn path. Keep payment and XP at successful cast time.

**Done when** tests cover normal and stacked pickups, private/public
overlap, replacement, metadata, inventory full before and after casting,
out-of-range approach, interruption and logout. Check rune cost, XP,
inventory and ground updates. Leave other Magic pursuits alone.

```bash
python -m unittest -v tests.test_magic_content_discovery tests.test_ground_obj_interaction tests.test_protocol_input tests.test_protocol_interfaces tests.test_cycle_clock_and_logout tests.test_api_plugin_discovery tests.test_web_inventory
```

Set `PYTHON_RS_TEST_CACHE` and `OSRS_CACHE_2796` to the extracted 2796
directory. Set `PYTHON_RS_CHROMIUM` if using a system Chromium.
Broaden regressions for shared paths. The Wizards’ Tower
return climb error in `tests.test_climb_links` predates this task.

## What follows

Finish any remaining callers for this task first. Then select the next
verified Magic gap. Keep Magic as the focus until it is complete.

- **Deferred Magic gaps** include browser spell targeting of NPCs and
  players, god spell drains and arena unlocks, and missing Corruption hit
  consumers. Keep player-target Grasp with the PvP spell path.
- **Boss gap** · OpenRune's `WildernessBear.resetFight` grants a one-use
  guaranteed Ice freeze on spawn and respawn for Callisto (6609) and
  Artio (11992). NPC 6503 is the Clan Cup variant. Python_RS has combat
  cards but no matching reset. Keep the grant with boss content. When
  available, claim before splash and bypass resistance and immunity once.
- **Later order** is player and gameplay API → actions and interactions
  (fishing and scenery) → dialogues and interfaces → engine cleanup →
  remaining content. Recheck each against live code before starting.
- **Other open issues** include cave 3650's entry warning, the missing
  ToA consume gate and Skills script 5035's unsupported opcode 4044.

## Delivery and handover

- Follow AGENTS.md. Refactor in place, default to zero new production
  files, migrate all callers and remove obsolete paths. Preserve standalone
  operation, revision 243, cache 2796, JSON saves and both clients.
- Fetch, commit and push only to `rev243_refactor`. Fetch again and verify
  the remote commit and changed files. Never push or merge into `main` or
  `rev243_testing`. Use the latter only for individual examples or tests.
- Report `git diff --name-status -M` and `git diff --numstat -M` between
  starting and verified commits. Separate production files and line totals
  (+/−/net) from tests, docs and data. Explain new files, ownership,
  migrated callers, removals, author benefits, checks, failures, skips,
  automated versus manual client coverage and remaining gaps.
- **Replace the active task on handover.** Leave one concrete next action,
  its starting evidence and acceptance checks. For unfinished work, name
  the owner, migrated and remaining callers, removed paths, last verified
  result and exact resume point. Remove resolved issues. Keep completed
  work, reference comparisons and test logs in commits and change reports.
  Never append a completed-task section or create another handover.
