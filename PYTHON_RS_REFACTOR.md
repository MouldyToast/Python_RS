# Python_RS refactor

**Continue Magic. Correct Ancient Blood healing against NPCs.**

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

## Active task · Ancient Blood against NPCs

**Reproduce with Blood Rush** (218:88, object 4632). In the
[Magic discovery tests](tests/test_magic_content_discovery.py), call
`prepare_hold(88)`, set the caster to 5 of 10 HP and equip Ancient
sceptre 27624. Force an accurate 11 with `roll_max_hit` during
`cast_hold`, unequip the sceptre, then call `land_hold`. The demon
falls from 79 to 68 HP. The caster reaches 7 HP instead of 8.
All four tiers give the same result at 99 Magic. Equipping the sceptre
only after casting correctly gives 7 HP.

For a server reproduction, send Blood Rush through `OPNPCT` against
a Battle mage (1610) or an Aviansie (3174). With the same 11 damage,
check the caster at impact, before the NPC retaliates. Both reproduce
the 7 HP result with the sceptre. Keep healing in the spell callback.
Ordinary attacks and scripted `NpcRoll` and `Accuracy` effects use
[combat_nvp.npc_style_rolls](api/combat/combat_scripts/combat_nvp.py)
for the counterattack.

1. Compare pinned `AncientSpells.hitTarget`, `AncientSpellEffects.applyBlood`
   and `AncientSpellEffectsTest` with
   [AncientSpellAttack._cast_effect](content/skills/magic/ancient_spells.py).
   The heal branch ignores the cast-time sceptre. Compute each victim's
   heal as `damage * (275 if sceptre else 250) // 1000`, using the spell's
   configured strength and the same scaling as Shadow. Reuse
   [heal_hitpoints](api/stats/stats.py) for the cap and stat update.
2. Trace lethal hits and overkill before changing their behaviour.
   OpenRune schedules the rolled damage in a world queue before NPC main.
   [apply_pending_hits](api/combat/hit/npc_hit_processor.py) passes damage
   capped to remaining HP after the hit. Check caster assignment, spawn
   identity and timing explicitly. Keep the existing pending hit owner.

**Done when** Rush, Burst, Blitz and Barrage heal at impact with one
rounding step per victim. Cover manual casts, autocast, weapon swaps,
splash, accurate zero, HP cap, lethal hits, stale targets and logout.
Check area casts pay once, XP, HP output and the other Ancient effects.

```bash
python -m unittest -v tests.test_magic_content_discovery tests.test_npc_venom tests.test_protocol_interfaces tests.test_combat_plugin_boot tests.test_api_plugin_discovery tests.test_web_combat_options tests.test_cycle_npc_combat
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
