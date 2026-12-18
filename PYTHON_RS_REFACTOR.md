# Python_RS refactor

**Start with landing-square selection for spellbook teleports.**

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

## Active batch · Spellbook teleport landing squares

**Reproduce through a spellbook click.** In
[Magic discovery](tests/test_magic_content_discovery.py), use the setup
from `test_varrock_teleport_spends_at_cast_and_awards_xp_only_on_valid_arrival`.
Give the player and server map loader the same `CollisionFlagMap`. Set
`BLOCK_PLAYERS` at (3213, 3424, 0) and leave (3214, 3424, 0) open.
Cast component 26 on interface 218 and advance four ticks. The spell
lands on the blocked centre even with a reachable neighbour.

Trace [MagicPlugin](content/skills/magic/magic.py) from `_cast_teleport`
through `_launch_teleport` to [land_teleport](engine/game/teleport.py).
Compare the pin's `SpellTeleportScript.processQueuedTeleport`,
`processHomeTeleport`, `landingSquare` and `ProtectedAccess.mapFindSquareLineOfWalk`.
Generalise the existing `_tablet_landing` in place for the Magic callers.
Keep the selected centre, plane and radius distinct. Load the relevant
collision area at arrival, check player and walk blocking and use the
existing line-of-walk validator. Keep one square selector.

**Done when** a paid cast can reach the only open tile within the pinned
radius, avoids wall-separated tiles and falls back to the centre when
there is no valid candidate. Verify the default radius of two, Lumbridge
Home and tablet radius of one, and exact Edgeville and Arceuus Home
destinations. Check other books against the pin before changing them.
Keep existing coordinates, payment, XP, denial and interruption timing.
Test a changed collision map during the wait and a raised destination.
Preserve Teleother's exact landing through the shared launcher unless
its own reference establishes a different rule. Keep non-Magic jumps
separate. Cover [tablet and spell inputs](tests/test_magic_content_discovery.py),
[teleport regressions](tests/test_teleport.py) and
[browser inventory](tests/test_web_welcome_login.py).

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
