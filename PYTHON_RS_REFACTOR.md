# Python_RS refactor

**Continue Magic. Start the next batch with the shared Home Teleport cooldown.**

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
3. Work through related changes in the same session. For each change,
   recheck both repositories, reproduce the gap, migrate all callers and
   remove obsolete code. Run focused tests through the live path before
   starting the next change.

## Active batch · Magic

### First change · Home Teleport cooldown

**Reproduce through player input.** In the
[Magic discovery tests](tests/test_magic_content_discovery.py), cast
Standard Home Teleport with `self.cast(player, 6)` and advance 16 ticks.
After landing, varp 892 is still zero. Advance one more tick for the
action delay, set `VARBIT_SPELLBOOK` to 1 and cast component 108.
Sequence 4847 starts immediately. This also reproduces through
`GameCycle.run_cycle` with cache 2796.

Keep the rule in [MagicPlugin](content/skills/magic/magic.py).
Compare `_cast_home_teleport` and `_tick_home_teleport` with the pin's
`SpellTeleportScript.castHomeTeleport`, `processHomeTeleport` and
`HomeTeleportTest`. OpenRune checks a shared 30-minute cooldown before
starting, then records the Unix epoch minute only on successful landing.
See `ServerConfig.homeTeleportCooldown` and `RuneTime.epochMinute`.

Trace revision 243 varps `aide_tele_timer` (892) and `date_minutes` (3078)
through `magic_spellbook_showspellactive`, its var listener and
`buff_bar_get_value` in the dump. Compare the pin's `MapClockScript`
with the actual login and varp update paths. Verify the client receives
current minutes and the saved timer. Reuse JSON varp persistence and
check how login restores it. Keep unrelated clock work out of scope.

**Done when** all four components (6, 108, 109 and 153) share one timer,
including across logout and login. Verify the remaining-minute message,
the one-minute case and expiry at 30 minutes with a controlled clock.
Refusal, interruption, death, logout before landing and final denial
must never start or refresh the timer. Preserve the five stages, tick-16
landing, free cast, cancellation, paid teleports and accepted Teleother.
Include Magic discovery, account, login and varp output regressions.

### Continue the batch

After the cooldown passes its focused tests, check god spell stat drains
in [elemental_spells.py](content/skills/magic/elemental_spells.py) and the
Magic discovery tests against the pin. Verify which targets and hit
conditions support a drain before implementing it. Keep arena unlocks
separate. If the rule is unresolved, record the gap and select another
confirmed Magic change that shares the affected paths or tests.

Continue while related fixes can be completed and verified together.
Keep unrelated work separate. Reserve time to review and test the whole
batch before publishing.

Set `PYTHON_RS_TEST_CACHE` and `OSRS_CACHE_2796` to the extracted 2796
directory. Set `PYTHON_RS_CHROMIUM` if using a system Chromium.

## What follows

Keep Magic as the focus until it is complete.

- **Deferred Magic gaps** include browser spell targeting of NPCs and
  players, arena unlocks and missing Corruption hit consumers. Keep
  player-target Grasp with the PvP spell path.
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
