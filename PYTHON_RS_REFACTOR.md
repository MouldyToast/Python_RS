# Python_RS refactor

**Continue Magic. Apply Ancient Smoke poison to NPCs.**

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

## Active task · Ancient Smoke against NPCs

**Start with Smoke Rush** (218:92, object 4629). On a cache 2796 server,
a paid, accurate hit on NPC 3106 at tick 130 took it from 7 to 6 HP at
132. It is susceptible to poison. The only Smoke branch in
[AncientSpellAttack._on_land](content/skills/magic/ancient_spells.py)
logs a message. It never rolls for poison or calls the existing owner.

1. Reproduce through `prepare_hold(92)`, `cast_hold` and `land_hold` in
   [Magic discovery](tests/test_magic_content_discovery.py). Supply the
   real [NpcToxins](api/mechanics/toxins/npc_poison.py) as in
   `CombatSystem.process_npc_main`. Trace pinned `AncientSpells.hitTarget`,
   `AncientSpellEffects.applySmoke` and `NpcPoison.tryPoison`.
2. Roll once per accurate victim at impact (1 in 8), including accurate
   zeroes. Check the original living spawn and assigned caster as for Ice.
   Capture the sceptre at cast time. Rush/Burst use severity 10 and
   Blitz/Barrage 20, plus one with a sceptre. The current 2 and 4 represent
   damage. Check the severity conversion and 30-tick interval.
3. Reuse `NpcToxins.apply` and its existing processing and cleanup. Keep
   immunity, venom precedence and stronger poison intact. Check
   [pending hit order](api/combat/hit/npc_hit_processor.py) before
   choosing how to pass the effect. Avoid a second timer or toxin store.

**Done when** all four Smoke spells use the same NPC poison path. Cover
area targets, missed rolls, splashes, gear swaps, death, slot reuse and
logout before and after impact. Verify one payment per cast, XP and
damage per victim, first poison tick and expiry. Preserve Ice, Grasp,
ordinary binds, Blood, Shadow and existing weapon toxins.

```bash
python -m unittest -v tests.test_magic_content_discovery tests.test_npc_venom tests.test_protocol_interfaces tests.test_combat_plugin_boot tests.test_api_plugin_discovery tests.test_web_combat_options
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
