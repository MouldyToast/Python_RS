# Python_RS refactor

**Continue Magic. Implement and verify Arceuus Dark Lure against NPCs.**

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

## Active task · Dark Lure

**Reproduced on cache 2796.** Native OPNPCT for 218:187 selects object
15303 (`placeholder_snakepet_orange`). The registry knows level 50,
one death rune, one nature rune and 60 cast XP. The attack is missing.
`attack_magic_spell` returns “nothing happens” and keeps both runes.

1. Start in [Magic discovery tests](tests/test_magic_content_discovery.py).
   Exercise `PvNCombatScript` through input and `process_interaction`.
   Trace pinned `DarkLureSpell.kt`, `DarkLureScript`, `NpcExtensions.kt`
   and the NPC route consumer. Check the player-target refusal too.
2. Reject cooldown and already-lured targets before payment. A paid
   cast starts the 17-tick player cooldown (varbit 12289), even on a
   splash. Verify sequence 8974, graphics 1882–1884 and magic projectile
   timing against the dump and active cache. Reuse `SpellAttackManager`.
3. Compare splash with success carefully. Only splash queues a combat
   hit in OpenRune. Success requests a route to the caster at impact
   and sets the NPC's lure expiry to impact + 102 ticks. Use existing
   scheduling and movement. Check the same living spawn and assigned
   caster. Avoid a zero-damage hit that would cause retaliation.
4. Inspect [process_retaliates](api/combat/combat_scripts/combat_nvp.py).
   OpenRune suppresses low-HP retreat while lured. Preserve leash,
   collision and freeze checks. Verify cooldown and lure expiry on
   their exact ticks, logout, death, despawn, slot reuse and respawn.

**Done when** real input covers refusals, one payment and XP award,
splash, successful movement without damage, retreat suppression and
cleanup. Recheck the affected combat and movement paths.

```bash
python -m unittest -v tests.test_magic_content_discovery tests.test_protocol_interfaces tests.test_combat_plugin_boot tests.test_api_plugin_discovery tests.test_web_combat_options
```

Set `PYTHON_RS_TEST_CACHE` and `OSRS_CACHE_2796` to the extracted 2796
directory. Broaden regressions for shared paths. The Wizards’ Tower
return climb error in `tests.test_climb_links` predates this task.

## What follows

Finish any remaining callers for this task first. Then select the next
verified Magic gap. Keep Magic as the focus until it is complete.

- **Deferred Magic gaps** include browser spell targeting of NPCs and
  players, god spell drains and arena unlocks, and missing Corruption hit
  consumers. Keep player-target Grasp with the PvP spell path. Compare
  Ancient Ice resistance and guaranteed freezes with `AncientSpellEffects`
  before applying `NpcCombatDef.freeze_resistance` there.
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
