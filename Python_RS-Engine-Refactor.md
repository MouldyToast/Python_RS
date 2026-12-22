# Python_RS engine refactor

## Reusable prompt

> Continue the engine refactor in MouldyToast/Python_RS on `rev243_refactor`.
> Follow AGENTS.md and Python_RS-Engine-Refactor.md. Work on one responsibility,
> update the roadmap, verify, push and stop.

## Current checkpoint

**Item 9 in progress — player order and world scheduling reviewed.**
Each world shuffles usable slots on cycle zero and every 100–150 cycles.
Input, routes, combat participants, player main, boats and output share the
order. Admission refreshes observers without granting a gameplay turn.
Login and disconnect queues retain FIFO. A two-player ObjTakePlugin test
verified a priority change at cycle 100 and one pickup per stack.

At 262a85b NpcWorld.pre_tick ran player delay and timer bookkeeping on
the world. GameCycle and fixtures now call NpcWorld.process_world_main
after StartCycle and before shuffle. It publishes the current clock and
shares only relative callback dispatch with players. Like pinned OpenRune
WorldMainTickProcess and WorldQueueListProcess, this decrements before
dispatch. Cancellation, FIFO, failure isolation and next-pass requeue
remain intact. Dark Lure, the only world callback, already checks caster
and target lifetimes like DarkLureSpell, so no content migration was needed.

WorldDelayedProcess paces map additions. Python has no equivalent backlog.
Keep respawns after input in NPC main, damage and on-hit effects in combat,
room callbacks under controller teardown guards and prayer on StartCycle.
Ranged ammo uses the advanced clock and admitted recipients in world post
alongside ground expiry and scenery reverts.

Full verification passed all 1,999 Python and 323 Node tests without skips,
including callback failure and cancellation, Dark Lure slot reuse, sailing,
native startup and all four live browser login scenarios.

**Next action — observer updates.** Trace WorldPostTickProcess.process
through PlayerPostTickProcess against pinned OpenRune, checking snapshot
cleanup, sailing, admission and disconnect timing for both clients.

## Roadmap

- [x] **1. Queue execution** — Migrated alchemy, locked doors, sail transitions,
  chart completion and facility edits. Logout stops later player phases.
  Preserved FIFO, protected callbacks, separate combat timing and dialogue
  ownership. All 1,902 Python and 323 Node tests passed across runs.
- [x] **2. Resumable actions** — Shared stationary firemaking and hunter
  deadlines and repeated skill waits. Kept protected movement, dialogue,
  production cycles and independent spell and gathering clocks separate.
  All 1,908 Python and 323 Node tests passed across runs.
- [x] **3. Interaction decisions** — Shared follow and spell target checks,
  walk routing, footprint reach and cancellation. Kept unbound clicks
  walk-only and NPC chase separate. All 1,915 Python and 323 Node tests
  passed across runs.
- [x] **4. NPC lifecycle** — Scoped activity, combat and delayed work to
  NPC lives. Made teardown safe across callback failures and slot reuse.
  Preserved KBD membership across respawns and separate observer zones.
  All 1,952 Python and 323 Node tests passed.
- [x] **5. Movement and collision** — Shared counted footprints across NPCs,
  players and bots, including deck transfers and logout. Routes, wandering,
  combat, pets and Hunter share NPC step rules. Removed Hunter's duplicate
  step loops. Forced moves bypass validation. Combat still excludes the
  target even for PassThru. Cache 2796 lacks server flags, so NPCs default
  to normal movement and block NPCs. All 1,965 Python and 323 Node tests
  passed, plus a two-client native movement and disconnect check.
- [x] **6. Controllers** — Scoped ToA hazards to rooms and HUD work to
  instances. Removed the region wrapper and HUD polling. Kept wipe, Zulrah
  and Vorkath guards for distinct encounter lifetimes. Only InstanceManager
  reconciles occupants, timers and reclaim. Failures skip one session for
  the tick without deleting paid or public rooms. Grace exits move before
  leave notification so failed moves can retry. Teardown clears indexes
  even if region release fails. All 1,973 Python and 323 Node tests passed,
  including the full live login sequence after an earlier equip timeout.
- [x] **7. Area transitions** — Replaced separate Kourend and multiway tick
  checks with one player area processor after interactions. Skip unchanged
  world tiles but recheck copied zones and instance combat flags independently.
  Logout clears temporary membership before saving and preserves visits.
  Combat, wilderness and ToA queries need live positions. Music and house
  tasks still advance while stationary. All 1,976 Python and 323 Node tests
  passed, including native startup and the live browser sequence.
- [x] **8. Events and discovery** — PluginScan replaced load_plugins and kept
  binding and startup order. Numbered operations share exact, transition and
  text precedence. Targeted item use validates on arrival. Configured buttons
  can claim input before extended and plain buttons. Native and browser pause
  replies now use one keyed bus per server for chat, skills, bank, construction,
  nexus, boats, parties and Teleother. Removed the global map, duplicate
  confirmation dispatch, unused DSL hooks and an unreachable GE command.
  Party handlers own membership and player lookup. Compared pinned EventBus,
  PluginScriptLoader, ResumePauseButtonHandler, ProtectedAccess and SkillingMenu.
  Keep ordered broadcasts, explicit wrappers, first-match defaults and priority
  death hooks distinct. Dialogue and InputDialog own cancellation and one-shot
  replies. Selections close before delay checks whereas persistent panels stay
  open. No live need for plugin unloading, lazy event factories or another
  suspension layer. Duplicate, two-server, stale and interrupted cases passed.
  All 1,994 Python and 323 Node tests passed with no skips, including native
  startup and all four live logins after an earlier music-tab timeout.
- [ ] **9. World cycle** — `engine/game_cycle.py`. Reconcile world scheduling, player processing order and observer updates. Verify clock boundaries, sailing, login and logout with both clients.

Read the game cycle early to understand timing. Leave changes to global ordering until the affected callers are understood. Review events alongside queues when tracing callbacks, even though event infrastructure has its own later pass.

## Maintaining this handover

Follow [AGENTS.md](AGENTS.md). Replace the current checkpoint in place.
Before editing code or tests, briefly record the reviewed revision, callers,
OpenRune comparison, decisions and ordered plan. If work spans sessions,
leave the item unchecked and retain only the current findings, migrations,
checks, remaining gaps and one next action. Revalidate on resume.

Once verified, check the item and keep its short outcome in the roadmap,
including what changed or was removed, deliberate exceptions, reasons and
test results. Replace the finished checkpoint with the next starting point.
Keep completed work logs, benchmark tables and verification transcripts
in Git history. Preserve the [engine comparison](#comparison-at-a-glance)
and its source links when updating the checkpoint. Its section numbers
identify topics. The roadmap checkboxes determine work order.

## Historical references

[Completed work logs and measurements](https://github.com/MouldyToast/Python_RS/blob/4a47d9f593b1c4d3a546b5708f0c3f4cef154b08/Python_RS-Engine-Refactor.md)
remain available if a specific question comes up.

[Client checks](https://github.com/MouldyToast/Python_RS/blob/a40a1ddc3ec9d9e3dfe29c1628e702fc5cd7eda6/PYTHON_RS_REFACTOR.md#outstanding-client-and-interface-checks)
and [gameplay notes](https://github.com/MouldyToast/Python_RS/blob/a40a1ddc3ec9d9e3dfe29c1628e702fc5cd7eda6/PYTHON_RS_REFACTOR.md#deferred-gameplay)
are preserved in Git. Revalidate only when explicitly in scope.

---

## Comparison at a glance

These findings describe [Python_RS at 5e86a4c3][py] and the pinned
[OpenRune revision][or]. The six sections below are reference material.
Use the nine checkboxes above for work order. Recheck findings against
current code before making changes.

| Area | Existing Python_RS coverage | Main difference to investigate |
|---|---|---|
| Events | Keyed and unbound dispatch | Suspendable handlers and plugin ownership |
| Interactions | Player interaction processing around movement | Shared decisions for players, NPCs and engine defaults |
| Game | Most cycle phases and entity updates | World scheduling, player order, controllers and NPC behaviour |
| Coroutine | Generators, callbacks, timers and cancellation | Consistent rules for waiting, resuming and interruption |
| Map | Map loading, polygons, zone lookup and instance conversion | Area membership, parent relationships and transitions |
| Routefinder | BFS, reach, line checks and multi-tile steps | Dynamic occupancy, movement strategies and multi-tile searches |

A missing equivalent means the review found no shared implementation at the reviewed revision. It does not establish a gameplay bug or require a new framework.

## 1. Events

[OpenRune events][events] · [Python_RS event bus][bus]

OpenRune separates `Event.kt`, `EventBus.kt`, `EventIdMap.kt` and `EventMap.kt`. The Python bus combines dispatch and plugin infrastructure in `event_bus.py`.

| Capability | Python_RS |
|---|---|
| Unbound events with multiple listeners | Present |
| Keyed events, composite keys and duplicate protection | Present |
| Suspendable event with an execution context | No shared equivalent found |
| Typed event contracts | Limited. Handlers generally receive keyword arguments |
| Construct an event only when listeners exist | No equivalent to `publishIfHeard` found |
| Plugin discovery | Present through `PluginScript`, `PluginModule` and `PluginScan` |
| Remove handlers by plugin class loader | No equivalent found. Relevant only if unloading is needed |

Trace `api/script/script_dsl.py` through registration and publication. Check whether discovery and dispatch can be separated without changing startup order. Investigate actual resumable callers before adding another event type.

## 2. Interactions

[OpenRune interaction decisions][interact] · [Python_RS interaction package][pyinteract] · [OpenRune player processor][playerinteract] · [OpenRune NPC processor][npcinteract]

OpenRune's `InteractionTarget`, `Interactions` and `InteractionStep` supply shared decisions. Player and NPC processors execute them. Python_RS distributes these duties across `interaction_dispatcher.py`, `interaction_ops.py`, `interaction_processor.py`, `interaction_state.py` and `distanced_npcs.py`.

| OpenRune decision | Python_RS at the reviewed revision |
|---|---|
| TriggerScriptAp | `fire_ap` invokes an approach handler |
| TriggerScriptOp | `fire_op` invokes an operation handler |
| TriggerEngineAp | No explicit equivalent in `_step`. OpenRune resets approach range |
| TriggerEngineOp | No explicit equivalent in `_step`. OpenRune supplies a default response |
| Continue | `continue`. Python also handles `unreachable` here |

Python already checks target validity before and after movement, distinguishes moving and static targets, reroutes, checks approach distance and line of sight, and protects replacement interactions.

The dispatcher walks adjacent for unhandled NPC options and uses walk-to handling for unhandled scenery. NPC combat approach lives in combat code. Following runs in player main and boat coordinates receive special handling inside the interaction processor. Compare each fallback before deciding which decisions can share one implementation.

## 3. Game and tick order

[OpenRune game entities][game] · [OpenRune cycle][cycle] · [Python_RS cycle][pycycle]

| Order | OpenRune | Python_RS |
|---|---|---|
| 1 | StartCycle | Present |
| 2 | WorldMainTickProcess | No dedicated equivalent |
| 3 | NpcPreTickProcess | Partial |
| 4 | PlayerIdShuffleProcess | No equivalent found |
| 5 | PlayerInputProcess | Present |
| 6 | PlayerRouteRequestProcess | Present |
| 7 | NpcMainProcess | NPC world and combat |
| 8 | ControllerMainProcess | Instance management |
| 9 | PlayerMainProcess | Present, followed by the sailing boat update |
| 10 | PlayerLogoutProcess | Present |
| 11 | PlayerLoginProcess | Present |
| 12 | MapClock advancement | Present |
| 13 | LateCycle | Present |
| 14 | WorldPostTickProcess | Present |
| 15 | PlayerPostTickProcess | Present |
| 16 | EndCycle | Present |

### World and player order

OpenRune processes database synchronisation, world queues and delayed actions during world main. Python_RS uses NPC world callbacks, instance scheduling, ground-item timers and cycle events. Compare when work becomes due and who owns cancellation. Database services fall outside this project's needs.

OpenRune reshuffles player processing every 100–150 ticks. Input, route requests and player main use the shuffled list. Python_RS builds the active list from dictionary iteration order. Test two players competing for the same resource before deciding whether to change that order.

### Controllers and NPCs

OpenRune controllers resume paused work, process AI timers, queues and timers, and handle failures per controller. Python's controller phase calls `InstanceManager.tick_reclaim(tick)`. Trace the existing instance and encounter guards before considering a broader controller lifecycle.

| OpenRune NPC main sequence | Python_RS |
|---|---|
| Resume paused execution | No general equivalent found |
| Reveal | Partial through spawn and respawn |
| Hunt | Distributed |
| Regenerate | Present |
| AI timers and AI queues | No shared equivalent found |
| NPC queues and timers | Limited. The NPC world callback queue is shared across the world |
| Behaviour modes and interactions | Distributed across NPC world, combat, boss runtime and content |

OpenRune shares movement and execution state through `PathingEntity`. Python_RS uses separate player and NPC representations. Look for common functions that can own the same rule while preserving each entity's distinct lifecycle.

## 4. Coroutines, queues and interruption

[OpenRune coroutine package][coroutine] · [OpenRune player queues][queues] · [Python_RS player queues][pyqueues]

OpenRune's `GameCoroutine` stores a suspension and advances it when a predicate succeeds or the expected input arrives. An owner can inspect the wait, resume with a value or cancel it. The engine also provides suspension, completion and predicate/deferred condition types.

| Existing Python_RS owner | What it already does |
|---|---|
| `engine/game/player_queue.py` | Delays, callbacks and timers |
| `engine/game/movement.py` | Movement generators that yield ticks and close on interruption |
| `api/player_output/dialogs.py` | Dialogue generators resumed with `conversation.send(reply)` |
| `api/skills/production_task.py` | Repeated production actions and guards |
| `api/instances/instance_manager.py` | Scheduled callbacks scoped to regions |
| `api/bosses/runtime/instance_encounter.py` | Encounter timelines and closure |
| `api/player/actions.py` | Replacement, interruption and cancellation |

### First investigation

OpenRune distinguishes strong, soft, weak and logout-accelerated work. Queue categories affect modal closure and whether work can run under protected access. Python's general queue stores a delay and callback. Some callers apply their own guards.

The earlier isolated Python check ran this sequence with a callback that recorded the remaining delay.

```python
delay(player, 3)
queue_action(player, 1, callback)
process_queues(player)
```

**Observed result** — The callback ran with two ticks of delay remaining. This establishes the current queue behaviour. It does not establish that every callback should wait.

Start with `content/generic/locs/al_kharid_gate.py`, which pairs a delay with a queued walk. Compare it with sailing callbacks and the NPC world callback in `content/skills/magic/elemental_spells.py`. For each use, determine what starts it, whether it can run while delayed, what invalidates it and who cleans up. Preserve legitimate differences when consolidating.

## 5. Map and area lifecycle

[OpenRune map][map] · [OpenRune area processor][areas] · [Python_RS map][pymap]

| OpenRune capability | Python_RS |
|---|---|
| CoordGrid, Bounds and Translation | Coordinates, rectangle checks and arithmetic spread across callers |
| ZoneKey, ZoneGrid, MapSquareKey and MapSquareGrid | Tuples, packed integers and local conversions |
| Coordinate neighbours | Distributed |
| Polygon clipping and indexing | Present, specialised |
| Area parents, inclusion and exclusion | No general equivalent found |

Python's map package mainly contains `map_loader.py` and `terrain_water.py`. Also inspect `engine/game/multiway_areas.py`, `engine/routefinder/collision_map.py`, `api/areas/`, `api/instances/instance_region.py` and `engine/game/loc_world.py`.

OpenRune detects changes, normalises instance coordinates, resolves areas and their parents, compares old and new membership, queues exits and entries, and forces exits on logout. Barrows and Gemstone Crab use these callbacks.

Python already normalises coordinates and checks polygons. Player main calls `record_kourend_visit(session)` and `update_multiway_indicator(session)` separately. Trace their timing and side effects before deciding whether a shared area transition would help.

## 6. Routefinding and collision

[OpenRune routefinder][route] · [Python_RS routefinder][pyroute] · [OpenRune step factory][step]

Python_RS already has breadth-first search (BFS), alternative destinations, collision flags, directional walls, scenery collision, reach strategies, line-of-sight and line-of-walk checks, and multi-tile step validation.

| Difference | Evidence |
|---|---|
| Source footprint | Python's `find_route()` accepts destination dimensions but assumes a one-tile source. OpenRune searches separately for sizes 1, 2 and N |
| Collision strategy | Python's shared step validator uses normal collision with extra flags. OpenRune also supports NoClip, Blocked, Indoors, Outdoors and LineOfSight movement |
| Raycast output | Python returns visibility or walkability. OpenRune can also return traversed coordinates |
| Actor occupancy | Python combat can avoid a target rectangle. OpenRune updates shared occupancy flags through entity registration, movement and removal |

### NPC occupancy check

Python_RS decodes `move_restrict` and `block_walk` in `engine/game/npc_type_decoder.py`. The review found no connection from those assignments to general NPC movement and occupancy.

An isolated Python check spawned two NPCs using a definition with `block_walk=1`. One started at (100, 100) and routed toward (102, 100). The other occupied (101, 100).

| Observation | Result |
|---|---|
| BLOCK_NPCS on the occupied tile after spawn | 0 |
| Moving NPC after one step | (101, 100) |
| Other NPC | (101, 100) |

Both NPCs occupied the same tile in this check. The combat-specific `avoid=(session.cur_x, session.cur_z, 1, 1)` guards a particular target. Before replacing it, test other players, multiple NPCs, larger footprints, movement exceptions and removal of one actor from a shared tile.

---

**Evidence limits** — This handover records source inspection and two isolated Python checks from the earlier comparison. OpenRune was inspected at the pinned revision. The checks were not live gameplay comparisons. Use the repository's current verification rules for any future edits.

[py]: https://github.com/MouldyToast/Python_RS/tree/5e86a4c3c0e34c1284dad2eb8ed832f40a1efc26
[or]: https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338
[bus]: https://github.com/MouldyToast/Python_RS/blob/5e86a4c3c0e34c1284dad2eb8ed832f40a1efc26/engine/events/event_bus.py
[pyinteract]: https://github.com/MouldyToast/Python_RS/tree/5e86a4c3c0e34c1284dad2eb8ed832f40a1efc26/engine/interact
[pycycle]: https://github.com/MouldyToast/Python_RS/blob/5e86a4c3c0e34c1284dad2eb8ed832f40a1efc26/engine/game_cycle.py
[pyqueues]: https://github.com/MouldyToast/Python_RS/blob/5e86a4c3c0e34c1284dad2eb8ed832f40a1efc26/engine/game/player_queue.py
[pymap]: https://github.com/MouldyToast/Python_RS/tree/5e86a4c3c0e34c1284dad2eb8ed832f40a1efc26/engine/map
[pyroute]: https://github.com/MouldyToast/Python_RS/tree/5e86a4c3c0e34c1284dad2eb8ed832f40a1efc26/engine/routefinder
[step]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/route/src/main/kotlin/org/rsmod/api/route/StepFactory.kt
[events]: https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338/engine/events
[game]: https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338/engine/game
[coroutine]: https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338/engine/coroutine
[interact]: https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338/engine/interact
[map]: https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338/engine/map
[route]: https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338/engine/routefinder
[cycle]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/game-process/src/main/kotlin/org/rsmod/api/game/process/GameCycle.kt
[playerinteract]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/game-process/src/main/kotlin/org/rsmod/api/game/process/player/PlayerInteractionProcessor.kt
[npcinteract]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/game-process/src/main/kotlin/org/rsmod/api/game/process/npc/NpcInteractionProcessor.kt
[areas]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/game-process/src/main/kotlin/org/rsmod/api/game/process/player/PlayerAreaProcessor.kt
[queues]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/game-process/src/main/kotlin/org/rsmod/api/game/process/player/PlayerQueueProcessor.kt
