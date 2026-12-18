# Python_RS refactor

**Start with the worn Construction cape submenu on equipment 387:16.**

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

## Active batch · Worn cape portal options

**First change** · Restore static widget submenus in the browser. Equip
9789 with inventory button 3, open equipment via 161:63 and right-click
387:16. Only Remove and Boost appear. Listener 545 reaches CS2 7777
instruction 35 and stops on unsupported opcode 2311. Check enum 2775,
`wear_updateslot` (546), `wear_set_wear_ops_for_op` (7777) and
`wear_op_text` (7778). Compare TSPS main's `IF_SETOPSUBMENU` with
[WidgetOps](web/rs/cs2/handlers/WidgetOps.js) and
[Opcodes](web/rs/cs2/Opcodes.js). Share the existing 1311 row handling.
Verify clearing, sparse rows, one-based choices, inventory regressions
and an actual click. Keep client work separate from server refactoring.

**Server input** · [Browser forwarding](net/browser_server.py) and
[PlayerInputProcess](engine/process/player_input_process.py) accept
item submenus only for 149:0. Reproduce a worn Rimmington click with
`client_encoders.if_subop(387 << 16 | 16, 3, 65535, 65535, 2)` in
[TeleportTests](tests/test_teleport.py) with back slot 1 mapped to
387:16. Check the live client fields, including absent item and slot
sentinels. The native encoder currently packs both as unsigned shorts.

Trace OpenRune `WornOpScript.opWornSubOp` and
`SkillcapeTeleportScript.teleport`. Bind through the existing
[WornOpScript](api/inv_plugin/worn_op_script.py) and
[SkillcapePlugin](content/items/skillcapes.py). Reuse the named portals
and standard teleport. Check the mounted interface, actual worn slot,
stale item, modal and delay guards, replacement before arrival, death,
logout, house exit and ordinary removal. Construction 9789 and 9790
use op 3, rows 2–10. Worn Max 13342 uses op 6, rows 2–10. Verify the
equip and unequip paths first. Equipping 13280 currently retains its
held ID, which lacks 13342's worn options. Preserve JSON and perks.

**Personal Home** · Held Construction button 6 (Tele to POH) returns
"Nothing interesting happens." Construction Home row 1 and Max Home
row 10 do nothing even with a saved house. The pin only lists named
portals. Verify preference and access rules before enabling Home.
Keep entry and exit with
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
