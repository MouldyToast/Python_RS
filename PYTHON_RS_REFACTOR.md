# Python_RS refactor

**Continue Magic. Cancel Home Teleport when the player walks.**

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

## Active task · Home Teleport cancellation

**Reproduce through player input.** In the
[Magic discovery tests](tests/test_magic_content_discovery.py), use a
standard-book player at (3222, 3218, 0) and a walkable strip. The
`teleother_players()` setup supplies both for a quick reproduction.
Use `self.cast(player, 6)` for Standard Home Teleport (218:6). Send a
game walk click one tile east through `send_input`, run `approach_tick`,
then click the original tile and run another tick. Advance 14 more ticks.
The player walks both steps, yet still jumps to (3221, 3218, 0).

Trace [MagicPlugin](content/skills/magic/magic.py) from spellbook
discovery through `_cast_home_teleport`, `_home_stage` and the queued
jump. The token and position checks only notice movement at a scheduled
stage or on arrival. The walk handler calls `clear_pending_action` →
`if_close`, which already publishes `dialog_close` and cancels production
tasks. Check how cancellation and the cast's action delay should end
together before changing this path.

Compare the pin's `SpellTeleportScript.castHomeTeleport` and
`processHomeTeleport` with `MoveGameClickHandler`, `Player.clearPendingAction`
and `Player.ifClose`. The player owns the weak queue. Closing clears it.
`PlayerMovementProcessor` and `EmotesScript` handle the animation reset.
Reuse the existing Python lifecycle. Preserve the four books' definitions,
timings and destinations. Keep ordinary paid teleports and accepted
Teleother jumps independent of Home Teleport cancellation.

**Done when** walking out and back, a replacement interaction or death
stops subsequent stages and the jump. A cancelled cast must leave no
stale lock, must respect a newer action's delay and must never disturb a
recast or its route. Verify uninterrupted casts on components 6, 108,
109 and 153, the final teleport restriction check, and no rune or XP
change. Include Magic discovery, input, movement, queue and logout tests.

Set `PYTHON_RS_TEST_CACHE` and `OSRS_CACHE_2796` to the extracted 2796
directory. Set `PYTHON_RS_CHROMIUM` if using a system Chromium.
Follow the [regression guidance](AGENTS.md#verification-and-delivery)
for shared paths. Full discovery includes the focused modules.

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
