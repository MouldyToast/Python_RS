# Python_RS refactor

**Start with Teleport to House and the existing Construction entry and exit paths.**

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

## Active batch · Teleport to House

**First change** · Replace the `67_house_teleport` stub in
[standard spells](content/skills/magic/standard_defs.py). Reproduce with
[Magic discovery](tests/test_magic_content_discovery.py), a player with
a saved house and standard spell 8828 on 218:34. Give the player level
40 Magic and one law, air and earth rune. Op 1 says Construction is
unavailable even with a house. Op 2 (Outside) and op 3 silently fail.

Check `magic_spellbook.if3`, CS2 2615 and `poh_tele_toggle` (4744).
Inside is op 1 when clear and op 3 when set. Outside stays on op 2.
Trace the saved `House.tele_inside` preference through login, House
Options and redraw. Keep group choices 4 and 5 separate.

Compare the pin's `SpellTeleportScript.castSpellTeleport` and
`TeleportToHouse` options. They distinguish missing-house refusals
before payment but provide no working house entry. Trace
[ConstructionPlugin](content/skills/construction/construction.py)
from the portal to `enter_house`, `leave_house` and pre-save logout.
Check existing ownership rules first. `_house_of` creates a default
house when none is loaded. Do not create one just to check eligibility.

Keep payment, delay, arrival validation and XP with
[MagicPlugin](content/skills/magic/magic.py). Reuse the spellbook
destination check on both transports. Construction owns the outside
portal tile, instance allocation, rebuild and cleanup. Verify a saved
house inside and outside, re-entry, both menu settings, no house,
unavailable instancing, hidden options, insufficient runes, blocked
arrival, death and logout. Check one payment and 30 XP on success,
no leaked regions and no instance coordinates in JSON saves.

Check boat buttons 218:82 and 218:83 separately afterwards. CS2 2615
labels op 2 for the last boat. The pin has missing-destination messages.
Verify Sailing's actual boat state before offering any destination.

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
