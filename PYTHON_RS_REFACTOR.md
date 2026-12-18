# Python_RS refactor

**Start with the worn Strength cape’s Warriors’ Guild action at 387:16.**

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
3. Start each change with one shared API or engine responsibility. Trace
   real callers in both repositories, refactor the shared owner in place,
   migrate every affected content caller and remove obsolete paths in the
   same change. Run focused gameplay tests, then repeat for related work.

Set `PYTHON_RS_TEST_CACHE` and `OSRS_CACHE_2796` to the extracted 2796
directory. Set `PYTHON_RS_CHROMIUM` if using a system Chromium.

## Active batch · Ordinary skillcape teleports

**First change** · In [TeleportTests](tests/test_teleport.py), equip
Strength cape 9750 or 9751 from 149:0 button 3 with base Strength 99.
Send `client_encoders.if_buttonx(387 << 16 | 16, 3)`. The worn click
leaves the player at the origin with no action delay. Held button 4
already reaches (2846, 3541, 0). Object param 452 and CS2 7777–7778
expose Warriors' Guild on the worn cape. Bind both forms in
[SkillcapePlugin](content/items/skillcapes.py) using the same destination
and the existing slot-aware teleport. The browser already forwards
registered direct worn actions.

Compare the pin's `SkillcapeTeleportTable`, `SkillcapeTeleportScript`
and `ItemTeleportCaster.cast`. Check base level 99 versus a boost on
both paths. Existing held tests use low-level players, so verify the
restriction before changing them. Preserve Python's existing landing
tiles. Cover both variants, real clicks, the three-tick wait, five-tick
cooldown, slot replacement, death, logout and the Max cape's distinct
eligibility. Keep the checks with cape content and the standard teleport.

- Check Fishing 9798/9799 for Fishing Guild and Otto's Grotto (held
  ops 3/4, worn 3/4). For Farming 9810/9811 trace Kourend visit varbit
  4897 (varp 1317 bit 31) through login and travel before applying the
  pin's unlock at departure and landing. Avoid locking out existing saves.
- Hunter 9948/9949 expose held button 4 rows 1–3 and worn ops 3–5.
  Compare Hunter Guild and both chinchompa destinations with the current
  two-choice dialogue. Check direct inventory clicks before removing
  any reachable dialogue.
- Crafting 9780/9781 use the pin's separate `CraftingCapeScript`.
  Compare its four-tick queue and level check with Python's existing
  held action before binding worn op 3. Keep Max cape timing separate.
- Max cape spellbook and feature actions still need a separate review
  of their bindings and rules. Leave held Teleports row 20 and worn
  Skilling Areas rows 5–6 disabled until Boat and Last Boat are verified.

**Personal Home remains unresolved.** Held Construction button 6
(Tele to POH) returns "Nothing interesting happens." Held Construction
Home row 1, held Max row 10 and both worn portal menus' row 1 do
nothing with an owned house. Also check worn Construction button 4
and Max button 2. The pin lists named portals only. CS2 1077 and
1079 control preference 4744, and 14670 controls building mode.
Verify whether those preferences and the same access checks apply to
each cape option before enabling Home. Keep entry and exit with
[ConstructionPlugin.resolve_house_teleport](content/skills/construction/construction.py)
and preserve spell and tablet timing and payment.

**Boat spells remain refusal-only.** Before enabling travel on 218:82
or 218:83, verify when selection type 6 versus 7 applies, eligible docks
and the landing or boarding rule for type 8. Compare DB rows 7314–7316,
CS2 8997 and 9081, `SailingState`, `previous_boat_slot` and
`open_boat_selection`. A saved dock or pose alone does not establish
eligibility. The pin supplies no successful boat spell. Preserve the
two menu choices and avoid payment until the destination is valid.

Diary-dependent alternate tablet destinations and toggles remain
deferred. The pin lacks those unlocks. Keep the Varrock diary refusal
separate and preserve the server's completed-quest defaults.

## What follows

Continue through shared player APIs, actions and interactions, dialogues
and interfaces. Address engine work alongside each responsibility. Return
to deferred content features after their shared dependencies are ready.

- **God spell drains remain unresolved.** Components 54–56 land damage
  without a stat effect in [direct spells](content/skills/magic/elemental_spells.py).
  The pin's `MagicSpellChecks.isGodSpell` feeds Charge damage. It lacks a
  drain handler, and objects 3309–3311 do not establish target eligibility,
  amount, stacking or accurate-zero behaviour. Do not infer those rules
  from Ancient Shadow. Keep arena unlocks separate.
- **Deferred Magic gaps** include browser spell targeting of NPCs and
  players and missing Corruption hit consumers. Keep player-target Grasp
  with the PvP spell path.
- **Boss gap** · OpenRune's `WildernessBear.resetFight` grants a one-use
  guaranteed Ice freeze on spawn and respawn for Callisto (6609) and
  Artio (11992). NPC 6503 is the Clan Cup variant. Python_RS has combat
  cards but no matching reset. Keep the grant with boss content. When
  available, claim before splash and bypass resistance and immunity once.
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
