# Python_RS refactor

**Continue Magic. Fix Ancient Ice freezes against NPCs.**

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

## Active task · Ancient Ice against NPCs

**Reproduced with Ice Rush** (218:84, object 4633). In the
[Magic discovery tests](tests/test_magic_content_discovery.py), use
`prepare_hold`, `target_spell`, `process_interaction` and `land_hold`.
Force an accurate roll. Zero damage at 0% resistance leaves the NPC
unfrozen. A hit of one freezes it until tick 110 at both 0% and 100%
resistance.
[AncientSpellAttack](content/skills/magic/ancient_spells.py) skips
zero damage and applies a fixed duration without checking resistance.

1. Trace pinned `AncientSpells.hitTarget` and `AncientSpellEffects.applyIce`.
   Capture Ancient sceptre equipment at cast time. Apply its integer
   duration bonus (×11/10) to each victim, including area hits.
2. Use the existing hit and effect lifecycle. Check the same living
   spawn and assigned caster at impact. Distinguish an accurate zero
   from a splash. Compare `GraspAttack._bind_on_land` and `freeze_npc`
   before sharing NPC resistance and immunity checks.
3. Trace `claimGuaranteedFreeze` before rolling splash. OpenRune's
   `Callisto.resetFight` grants a one-use bypass of splash, resistance
   and immunity. Python_RS has a combat card for 6503. Check for an existing
   fight reset that grants the effect. If absent, record the missing
   boss behaviour. Do not grant the effect in the spell.

**Done when** all four Ice spells use one verified NPC freeze path.
Cover primary and secondary hits, zero, splash, resistance, immunity,
gear swaps in flight, death, slot reuse and logout. Verify one payment
per cast and check XP, damage and timing per victim. Preserve non-Ice
effects, Grasp and ordinary binds.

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
  consumers. Keep player-target Grasp with the PvP spell path.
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
