# Python_RS refactor

**Continue Magic. Implement and verify Mark of Darkness through demonbane combat.**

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

## Active task · Mark of Darkness

**Starting point at `35f3a798`.** Magic discovery loads all four definitions.
Mark (20392, `br_bass`, 218:175) has no registered self-cast. Inferior,
Superior and Dark Demonbane (20398–20400, 218:172–174) lack registered
attacks. [CombatMagicAttributeCollector](api/combat/combat_formulas/combat_attributes.py)
reads the icon preference `buff_mark_of_darkness_disabled` (12406).
OpenRune uses server varbit 64210, absent from cache 2796. Use the
player's existing combat state for the effect. Do not invent a cache bit.

**Work in this order**

1. Start in [the Magic discovery tests](tests/test_magic_content_discovery.py).
   Prove the missing registrations. Trace native OPNPCT through
   `PvNCombatScript` and `attack_magic_spell`. Compare OpenRune
   `DemonbaneSpells`. Resolve only the attack prerequisites needed for Mark.
   Before changing the collector, reproduce the preference bug through
   an actual [accuracy or damage roll](api/combat/combat_formulas/pvn_formulas.py).
2. Trace native IF_BUTTONX and [mounted browser Cast](net/browser_widget_actions.py)
   into [MagicPlugin](content/skills/magic/magic.py). Reuse discovery,
   `_register_utility`, `_can_cast`, `_begin_cast` and existing spell timers
   where applicable. Keep one authoritative effect per player. A display
   setting must never grant or suppress combat benefits.
3. Check OpenRune `MarkOfDarknessScript` against the dump and packed cache.
   It awards XP before sampling earned Magic, uses three ticks per level,
   multiplies duration by five with a purging staff and warns ten ticks
   before expiry. Verify script 5931 and struct 3120 before wiring output.
   Compare both formula consumers with `MagicAccuracyOperations` and
   `MagicMaxHitOperations`.

**Done when** valid casts pay and award XP once, refusals and interruption
behave correctly, recasts replace pending warning and expiry, and logout
leaves no stale effect. Test both icon settings with and without Mark,
eligible and unrelated targets, staff and level boundaries, expiry and
JSON reload. Verify the mounted browser self-cast and native attack.

```bash
python -m unittest -v tests.test_magic_content_discovery tests.test_protocol_interfaces tests.test_combat_plugin_boot
```

Set `PYTHON_RS_TEST_CACHE` and `OSRS_CACHE_2796` to the extracted 2796
directory. Broaden regressions for shared paths. The known Wizards’ Tower
return climb error in `tests.test_climb_links` predates this task.

## What follows

Finish any remaining callers for this task first. Then select the next
verified Magic gap. Keep Magic as the focus until it is complete.

- **Deferred Magic gaps** include browser spell targeting of NPCs and
  players, god spell drains and arena unlocks, and missing Corruption hit
  consumers. These are separate from Mark.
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
