# Python_RS refactor

**Start with secondary spellbook clicks for Varrock, Camelot and Watchtower.**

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

## Active batch · Secondary spellbook teleport operations

**Reproduce through both inputs.** Use `InterfacePackets.check_static_cast`
in [protocol interfaces](tests/test_protocol_interfaces.py). Mount 218
under 161:82 and register the Magic handlers. Relay `widget_action` for
children 26, 37 and 50 with slot −1 and ops 1, 2, 3 and 10. Only op 1
reaches `native.if_buttonx`. The test currently expects op 2 to fail
even for Varrock.

Use [Magic discovery](tests/test_magic_content_discovery.py) to send
the equivalent native clicks with the correct book, level and runes.
Op 2 reaches the Grand Exchange, Seers' Village or Yanille. Op 3 does
nothing even when the client presents it as Cast. Verify the dynamic
menu with varbits 4585, 4560 and 4548 respectively. Check the complete
revision-243 `magic_spellbook.if3`, CS2 2615 and its redraw caller.

Start with [MagicPlugin](content/skills/magic/magic.py) and the existing
[spell definitions](content/skills/magic/standard_defs.py). Compare
`SpellTeleportScript.castSpellTeleport` and `SpellTeleport.option`
at the pin. Keep one owner for the supported cast options. Trace
`WidgetActionRouter` through [relay_input](net/browser_server.py) and
[BrowserWidgetActions](net/browser_widget_actions.py) before changing
the shared browser check. Keep the mounted interface, registered
handler, slot and sub-operation checks. Never enable secondary clicks
for every spell simply because its primary action exists.

**Done when** valid town and alternate clicks reach the same Magic
handler on both transports. Verify selected centre, level, payment,
XP, delay and collision at arrival. Check hidden, unmounted and
unrelated actions. Configure (op 10) must never cast or consume
runes. Check other teleport options separately against the pin and
cache. Preserve existing diary and quest policy. Keep browser entity
targeting and new unlock systems separate.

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
  players, secondary spellbook operations and missing Corruption hit consumers. Keep
  player-target Grasp with the PvP spell path.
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
