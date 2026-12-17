# Python_RS refactor

**Continue Magic. Implement and verify the three Arceuus Grasp attacks against NPCs.**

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

## Active task · Grasp spells against NPCs

**Verified starting point.** A cache 2796 server boot resolves Ghostly,
Skeletal and Undead Grasp (218:176–178, objects 21826, 21829, 21832).
None has a registered attack. The cache supplies requirements. The pinned
OpenRune `GraspSpells.kt` supplies damage and bind rules.

1. Start in [Magic discovery tests](tests/test_magic_content_discovery.py).
   Reproduce the missing attack via native OPNPCT, `PvNCombatScript`,
   `process_interaction` and `attack_magic_spell`. Check autocast too.
2. Reuse [DirectSpellAttack](content/skills/magic/elemental_spells.py)
   and `SpellAttackManager` for payment, XP, splash, delayed damage and
   continuation. Verify animation 8972, the graphics and magic delay
   against the dump and cache. No travelling graphic.
3. Trace OpenRune `GraspSpellAttack.cast → queueBind → CombatEffects.freeze`.
   On a non-splash, sample `session.combat.mark_of_darkness_until` at
   cast time. Never use icon preference 12406. Base/marked bind chances
   are 10/20, 25/50 and 50/100 percent. Max hits are 10, 17 and 24.
   Holds last 2, 3 and 4 ticks respectively.
4. Inspect `PendingHit.target_life`, `on_land`, `apply_pending_hits` and
   [freeze_npc](engine/game/npc_world.py). Apply the hold at impact only
   to the same surviving NPC while the caster remains assigned. Check
   resistance and immunity at impact. Compare `BindSpellAttack` carefully.
   Grasp can deal damage even when the target cannot be held.

**Done when** all tiers pay and award XP once, reject invalid casts,
and handle autocast, splash, zero damage, chance boundaries, Mark expiry
in flight, blocked holds, death, despawn, slot reuse and caster logout.
Verify the slot-1 bind graphic only appears on a successful hold.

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
