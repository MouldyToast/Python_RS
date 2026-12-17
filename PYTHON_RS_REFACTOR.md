# Python_RS refactor

**Continue Magic. Fix Teleother cancellation during approach.**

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

## Active task · Teleother cancellation during approach

**Reproduce through player input.** In the
[Magic discovery tests](tests/test_magic_content_discovery.py), put
`mark_player()` on the standard spellbook with one law (563), soul (566)
and earth (557) rune. Create a target with `cure_player(index=2, severity=0)`,
an `InterfaceState` and `target.varps.store.defs.update(self.dumps.varbit_defs)`.
Enable Accept Aid (varbit 4180) and place the target 12 tiles east.

1. Send `self.cast(player, 67, target)` for Teleother Lumbridge (218:67).
   Send a game walk click one tile west through `send_input`. Move the
   target into ten-tile range before the next caster `tick`.
2. Repeat without the walk click. Queue and process target logout while
   the spell is pursuing, then advance the caster two tiles and tick.
3. Both paths consumed all three runes, gave 84 Magic XP and set
   `pending_teleother` on the original target, even after logout.

Trace `InteractionDispatcher._handle_player` → `player_t` →
[`_op_teleother`](content/skills/magic/magic.py) → `_pursue` →
`_teleother_fire`. Teleother is the last caller of `_start_pursuit`.
Walking clears the normal interaction but leaves `magic_pursuit` alive.
The target check during pursuit only tests `fully_ready`.

The pin has no dedicated Teleother script. Compare `OpPlayerTHandler`,
`MoveGameClickHandler`, `PlayerInteractionProcessor` and
`Player.isValidTarget` for route ownership, cancellation, target identity
and logout. Reuse the existing interaction lifecycle. Preserve Python's
spell data, ten-tile range, line of sight, Accept Aid and offer interface
326. Remove the redundant pursuit loop and its cleanup after migrating
all three Teleother destinations. Leave unrelated player spells alone.

**Done when** walk, replacement input, death, level change, logout and
player-index reuse before casting cannot spend runes, grant XP, replace
the new route or open an offer. Check refusal for disabled aid and busy
targets, valid approach and one payment, and accept/decline on the target.

```bash
python -m unittest -v tests.test_magic_content_discovery tests.test_protocol_input tests.test_protocol_movement tests.test_client_route_phase tests.test_protocol_interfaces tests.test_cycle_clock_and_logout tests.test_api_plugin_discovery
```

Set `PYTHON_RS_TEST_CACHE` and `OSRS_CACHE_2796` to the extracted 2796
directory. Set `PYTHON_RS_CHROMIUM` if using a system Chromium.
Include the modules above in the [regression run](AGENTS.md#verification-and-delivery)
for shared paths. Full discovery includes them all.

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
