# Python_RS refactor

**Goal.** Simplify the working Python_RS server in place. An author adding a
typical NPC conversation, scenery action, item operation or skill should need
only a content script, its definitions and tests. The code should explain the
gameplay without requiring knowledge of packet handling, session internals
or a central registration list.

**Status.** Planning only. The first implementation task is door registration
and delivery. No runtime changes have been made on this branch.

**Baseline checks at `56fa9268`.** The two commands below passed 30 tests.
One additional test, `test_catalog_matches_tsps_on_cache_2796`, skipped
because the extracted cache was unavailable. Repeat with cache 2796 before
signing off the door change. No interactive client checks yet.

## Scope and references

- Work only on [rev243_refactor](https://github.com/MouldyToast/Python_RS/tree/rev243_refactor).
  It starts at [main 56fa9268](https://github.com/MouldyToast/Python_RS/commit/56fa9268204d6277e92c954b4726b77050024cec).
  This file and [AGENTS.md](AGENTS.md) carry the decisions and instructions
  for future sessions. Use Git for history.
- [OpenRune-Server bdf9e551](https://github.com/OpenRune/OpenRune-Server/tree/bdf9e5514d7e318223038d85ce466e652d4e9ac5)
  is the reference for the selected script contracts, responsibility boundaries,
  ordering, cancellation and cleanup. Read both the caller and the implementation.
  Record the reference used and explain meaningful differences. Match observable
  behaviour while using Python's own modules, types and control flow.
- [rev243_testing at ef11bdf3](https://github.com/MouldyToast/Python_RS/tree/ef11bdf3a8410026fca68734c6b7065f0f529ac8)
  contains useful examples of actions, route validation, isolation and tests.
  Inspect individual changes when they solve a current problem. Do not merge
  that branch, inherit its migration backlog or assume its tests pass here.
- Python_RS owns its runtime. Keep the native Python and cryptography setup,
  browser websockets, JSON characters, TOML and other existing readers,
  `config.py`, launchers, shutdown and [web/game-cache.json](web/game-cache.json).
  Preserve revision 243 and cache 2796, packet formats and gameplay data.
  Follow AGENTS.md for TSPS, cache and rendering work.
- Full OpenRune module parity is outside scope. No requirement to reproduce
  Kotlin packages, a general injection framework, a separate `or_cache` tree,
  server cache packing, databases or deployment services. Keep the existing
  cache reader and improve decoders in place when a live feature needs it.

## Rules for keeping the server small

- **Start with zero new production files.** Improve the existing owner by
  renaming, simplifying, combining or removing code. For example, examine
  [NpcWorld](engine/game/npc_world.py) when changing NPC tick order. Several
  OpenRune classes may correspond to methods on one Python object.
- **Make each addition earn its place.** A new production file needs a distinct
  responsibility and a caller that uses it in the same change. Explain why
  keeping it in an existing module would be harder to understand. Get explicit
  user approval before adding a top-level package or architectural subsystem.
- **Keep one implementation.** Reuse the live service. Avoid a second
  registry, dispatcher, loader or broad context alongside the working one.
  Remove wrappers that only rename or forward a call. A content author
  should be able to follow an operation directly to the code that owns it.
- **Finish the current action.** Migrate direct and indirect callers together.
  Delete displaced code, compatibility branches and unused dependencies.
  Do not start a new system while an old execution path still needs retiring.

## Readability and comment removal

Read the changed function without its comments. A reviewer should be able to
identify the gameplay rule, the state it changes and when it exits. If that
is difficult, rename ambiguous variables, name meaningful constants, reduce
nesting or extract a focused operation in the same module. Use descriptive
tests to show behaviour at boundaries such as interruption or a stale target.

Remove comments and docstrings that repeat the code, commented-out alternatives,
decorative dividers, resolved TODOs, stale explanations and porting history as
each area is refactored. Preserve unresolved work in this plan when it affects
the current task. Record reference commits and design decisions in Git.
Keep required licences, attribution, tool directives and runtime documentation.
Only retain a short explanation of a non-obvious external constraint when
clear code and tests cannot convey it. Review the affected code by hand.
Avoid bulk stripping or unrelated changes.

## How to resume and decide what to build

1. Read both documents. Check `git status -sb`, run `git fetch origin rev243_refactor`,
   and review the current head and changes since
   `git log -1 --format=%H -- PYTHON_RS_REFACTOR.md`. Reconcile the next task
   with the actual branch before editing. Keep the checkout runnable.
2. Choose one existing action. Write down what the author currently has to
   know, the intended simpler call, who owns the state and which code will go
   away. Trace discovery, registration, input, validation, execution, side
   effects, cancellation and teardown. Check other users of the same path.
3. Reproduce the current behaviour with a focused test. Compare the relevant
   OpenRune scripts and engine code. Preserve intentional Python_RS gameplay
   and data differences. When a bug is confirmed, demonstrate the failure
   first and test the correction. Resolve only dependencies for this action.
4. Refactor in place. Prefer an explicit function, an existing service or a
   small typed argument over a new hierarchy. Keep world state per server and
   action state per actor. Avoid wrapping the entire server in a new context.
   A new helper must simplify a real caller in the same change.
5. Move all users of the replaced responsibility and delete the old route,
   callbacks, imports, fallbacks and redundant tests of the old structure.
   Keep behavioural assertions. If work must span commits, record the remaining
   callers and the precise removal condition here. Finish that work first.
6. Exercise the normal entry point and compare the resulting script with
   the original. A passing helper test alone cannot show that gameplay uses it.
   Record the result below and publish as described in AGENTS.md.

## Current implementation and first task

The starting branch already discovers scripts. In [game_server.py](game_server.py),
`GameServer` creates one `PluginScan`, binds modules, then starts discovered
scripts with the event bus and server. [PluginScan.start](engine/events/event_bus.py)
constructs the scripts before startup. [script_dsl.py](api/script/script_dsl.py)
already supports specific, named and generic operations. Preserve this discovery
path and the rejection of conflicting keyed handlers.

### Next task · Remove the door service lookup on the dispatcher

**Why start here?** [DoorPairScript](content/generic/locs/doors.py) builds
`DoorMechanics`, subscribes its route handler and writes the instance onto
`server.interactions.door_mechanics`. The registered action then calls
[handle_door_operation](api/locs/door_state.py), which retrieves that instance
from the dispatcher. Authors have to know about this hidden connection.
The dispatcher should deliver the input. The door operation should already
have the dependency it needs.

1. Recheck OpenRune's `DoorScript.kt`, `LocScriptEventExtensions.kt`,
   `ScriptContext.kt` and `PlayerInteractionProcessor.kt` at the reference
   above. Trace how registration supplies the target and how the script uses
   its dependencies. Retain the Python door catalogue, pairing and local rules.
2. Trace `InteractionDispatcher._handle_locobj` →
   `process_interaction` → keyed publication → the door handler →
   [DoorMechanics.operate](content/generic/locs/door_mechanics.py) →
   [LocWorld](engine/game/loc_world.py). Check route selection, generic
   fallback, exact-ID precedence and the locked-door and toll interceptors.
3. Cover the indirect callers before deleting anything. Construction's
   [house door click](content/skills/construction/construction.py) delegates
   outside a player-owned house. [Crafting](content/skills/crafting/crafting.py)
   opens the guild door after its level and apron checks. Search again with
   `git grep -nE 'door_mechanics|handle_door_(open|close|operation)' -- '*.py'`.
4. Give the registered handlers and legitimate delegates access to the same
   world-local operation through a narrow dependency. Keep one set of live
   door snapshots and reverts. Remove the dispatcher attribute, lookup and
   superseded forwarding code. Avoid another global, server lookup, event
   bus or parallel door implementation.
5. Make the house and overworld branches of `_poh_door_click` clear from the
   code itself. Remove the repeated explanation above the fallback. Check
   the guild door handler and door registration for similar narration. Aim
   to complete this change within the existing production files.
6. Prove discovery and a real dispatched click reach the operation exactly
   once. Exercise open, close, release, double doors, stale replacements,
   timed restoration, collision, sound, locked doors, tolls and both delegates.
   Check that two worlds cannot open or close each other's doors. Update the
   fixture that currently reads `self.dispatcher.door_mechanics`.

**Done when** an ordinary door action can be registered and executed without
attaching a service to the dispatcher, all delegates still work, and the
production path and tests no longer depend on that attachment. A new script
framework is unnecessary for this task.

## Order after the first task

Each row is a direction for the next real example. Recheck priorities against
the preceding result. Avoid building later systems in advance.

| Order | Work in existing code | Evidence of improvement |
|---|---|---|
| 1. Script registration | Extend the door lesson to another scenery or NPC script. Review PluginScan, script_dsl and the event bus together. | A second script can register from its module with only its required dependencies. No central edit, duplicate handler or raw server lookup. |
| 2. Player and gameplay API | Follow an item action through the existing player, inventory, equipment, skill and output code. Simplify repeated animation, message and movement calls as needed. | Authors can request the operation without manipulating session fields or sending packets. State changes and output occur once and can be tested without a socket. |
| 3. Actions and interactions | Trace fishing and a scenery click through engine/interact, player movement and engine/game/player_queue.py. | The engine handles approach, range, target revalidation, tick delays, interruption and logout once. Scripts express the action. |
| 4. Dialogues and interfaces | Follow a choice and a quantity prompt through api/player_output, input and the tick. | Scripts can wait for a valid reply. Close, movement, replay and disconnect cannot resume stale work. Remove displaced callback chains. |
| 5. Engine cleanup | Trace remaining orchestration in GameServer, NpcWorld, player processes, combat, network and cache code. | Each moved responsibility has one live owner. Tick order, observer visibility, login, saves and shutdown remain correct. |
| 6. Remaining content | Migrate one related group at a time using patterns proven above. | Remove the last uses of obsolete helpers. Demonstrate a new ordinary script through discovery with no core edits. |

## Verification and handover

Run the smallest relevant tests before and after a change. For the first task,
start from the repository root with the existing test dependencies installed.

```bash
python -m unittest -v tests.test_api_plugin_discovery tests.test_combat_plugin_boot
python -m unittest -v tests.test_doors_and_gates tests.test_loc_interaction_liveness
```

Set `PYTHON_RS_TEST_CACHE` to the extracted 2796 cache directory for cache-backed
checks. Record any skips. The starting door fixture calls plugin startup
directly, so add coverage through normal discovery. Verify the affected action
through native and browser input where shared behaviour changes. Distinguish
synthetic tests, automated client runs and manual observations. Broaden testing
for shared paths and keep generated data and saves out of commits.

### Reporting checklist

For each implementation change, compare the starting commit with the verified
result. Use `git diff --name-status -M` and `git diff --numstat -M` with those
two revisions. Separate production code from tests, documentation and data.

- Report production files modified, added, removed and renamed, plus lines
  added, removed and net change. Justify each new production file.
- Name the live owner, callers migrated, old implementations removed and any
  temporary paths left. Show what a content author can now do more simply.
- Note which confusing code was simplified and which comments became redundant.
  Never trade readable names, behaviour or coverage for a smaller diff.
- Report tests passed, failures, skips, client checks and the verified remote
  commit. State any remaining verification gaps.

Refresh the status and next task here before handing over. Keep only current
decisions, unfinished work, relevant verification and the next unblocked
action with acceptance checks. Keep historical counts in the change report.
