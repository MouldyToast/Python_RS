# Python_RS engine refactor

## Reusable prompt

> Continue the engine refactor in MouldyToast/Python_RS on `rev243_refactor`.
> Follow AGENTS.md and Python_RS-Engine-Refactor.md. Work on one responsibility,
> update the roadmap, verify, push and stop.

## Current checkpoint

**C1 and C2 verified.** The nine [original passes](#completed-work) and the
[review at cfec4b5](https://github.com/MouldyToast/Python_RS/tree/cfec4b5e3d8a51c790ba0172bcd60d2a2457999c)
remain the basis for consolidation against [pinned OpenRune][or].

**Next action — C2.1 only.** Read [GroundObjRegistry](engine/game/ground_obj.py)
in full. Trace the existing zone processor and every delivery caller before
changing packet timing. Follow [AGENTS.md](AGENTS.md).

## Roadmap

### Engine consolidation

Work in order, including C2.1 between C2 and C3. B1 is a separate client
follow-up. The item numbers in parentheses refer to the [original objectives](#original-objectives).
Apply the [verification requirements](#verification-requirements) to each task.

**Trace existing handlers first, every session and before each change.**
Recheck the current branch on resume. Search by behaviour across content,
API, engine, network code and tests, including aliases, registrations,
callbacks, independent queues and direct mutations. Follow actual callers
through success, interruption, failure and cleanup. Compare the existing
owners with pinned OpenRune. Record the paths and reuse decision in the
checkpoint before editing code or tests. Repeat for any newly discovered
path before changing it.

Reuse or extend the existing owner. Before adding a helper, wrapper, handler
or queue, identify a live caller and document the exact guarantee existing
code cannot provide and why extending it would be unsafe. Migrate equivalent
callers together, remove superseded paths and search again for bypasses.
Explain retained differences with evidence from timing, visibility,
cancellation or failure handling.

#### P0 — World continuity and logout

- [x] **C1. Keep world updates running after delivery failure (1, 9).**
  Reproduced duplicate ammunition after a broken pipe at 018d595.
  PvN and specials already use [ranged ammunition](api/combat/combat_manager/ranged_ammo.py).
  Like OpenRune RangedAmmunition and EntityLifecycleProcess, keep world
  timers independent of observer delivery. [GroundObjRegistry](engine/game/ground_obj.py)
  retires due work before sending. Immediate loot, skills, inventory, cheats
  and encounters share the same guarded add/remove delivery. Pickup keeps
  its separate inventory commit. [Scenery](engine/game/loc_world.py) isolates
  consumed callbacks without replay or rollback, retaining door, gate, swap
  and area cancellation rules. Door sounds isolate each recipient too.
  [Fire expiry](content/skills/firemaking/fires.py) now passes the active list
  directly for ashes, matching BurnLogEvents' despawn timing. Failed sends
  log and close only the affected stream. No second scheduler found.

  [Regression tests](tests/test_world_delivery.py) cover multiple landings,
  retry, recipient and close failures, throwing expiry, ashes, clock, zone
  cleanup and subsequent observer output. On cache 2796, all 2,005 regular
  Python tests and 323 Node tests passed. Live login timed out equipping
  the scimitar after a drag. No equip request appeared in the trace.
  Unchanged first login and the complete native/WebGL sequence (first login,
  Play, Escape, mobile) passed on rerun. No skips or manual gameplay.

- [x] **C2. Guarantee logout and isolate cleanup failures (1, 2, 8).**
  Reproduced stranded removal after a movement error and skipped subscribers
  after a failed friend write. Like OpenRune LogoutTabScript and
  PlayerLogoutProcess, keep requests separate from final removal. Both
  buttons, disconnects, failed admission, reconnect and shutdown already
  converge on [PlayerLogoutProcess](engine/process/player_logout_process.py).
  It now reserves removal before cancellation and consumes each entry once.
  Route reset survives throwing callbacks. Preserve Python's instance exit
  before saving and pet and sailing disposal afterwards. Bots retain their
  separate lifecycle because they have no transport or account save.

  [EventBus](engine/events/event_bus.py) isolates each subscriber only when
  requested by logout and logout-driven instance leave. Other events retain
  order and error propagation. Folded the single-use offline notification
  loop into [SocialPlugin](api/social/social.py). Failed recipients enter
  the same logout queue. No parallel handlers or changes to world delivery.

  [Failure regressions](tests/test_logout_failures.py) and [pet tests](tests/test_pet_spawn.py)
  cover cancellation, dialogue, production, timers, listener order, combat,
  traps, sailing, save order, repeated disconnects, shutdown and slot reuse.
  Fixed an initial plugin discovery failure by looking up the logout process
  only after a failed send. A queue fixture exposed a logged error for missing
  observer state. Guarded that lookup and added a no-error assertion.
  The sailing logout test now checks both shuffled player orders after a
  guest-first run exposed a rider-first assumption. Full verification on
  cache 2796 passed with
  2,012 regular Python tests, 323 Node tests and the live native/WebGL
  sequence (first login, Play, Escape, mobile). No skips or manual gameplay.

- [ ] **C2.1. Consolidate world delivery into player output and logout (1, 9).**
  Start after C2 is verified. Trace [GroundObjRegistry](engine/game/ground_obj.py)
  and [LocWorld](engine/game/loc_world.py) through [session output](net/session_output.py).
  C1's temporary `send_world_update` closes the writer directly on failure.
  Scenery updates already pass through [player post-tick](engine/process/player_post_tick_process.py),
  which isolates each observer and calls `queue_logout`.

  **OpenRune comparison.** At [the pinned revision][or], ObjRegistry records
  changes in ZoneUpdateMap, which also queues area sounds. PlayerZoneUpdateProcessor
  filters private updates and replays persistent objects on zone entry.
  PlayerPostTickProcess.tryOrDisconnect flags a failed player via forceDisconnect.
  PlayerLogoutProcess handles that flag in the logout phase. Compare
  RangedAmmunition and BurnLogEvents with their Python callers and check
  PostTickDeliveryTest for expiry and new-zone ordering.

  **Migration.** Keep mutation, expiry and C1's retirement of due drops in
  the registry. Extend [ZoneUpdateQueue](engine/game/zone_updates.py) and
  [PlayerZoneUpdateProcessor](engine/process/player_zone_update_processor.py)
  for object adds, deletes, persistent replay and transient area sounds.
  Reuse existing revision-243 encoders, per-observer error handling and C2
  logout. Retire `send_world_update` and its direct close after migrating all
  callers. Keep ordinary `send` failure semantics. Add no parallel queue
  or replacement wrapper.

  **Verify** recipient selection separately from registry ownership. Cover
  private ammunition, public ashes, targeted NPC loot, instance supplies,
  silent teardown, doors and sound range. Check pickup races, inventory
  overflow, same-tick add/remove, remaining lifetime, zone entry and rebuild.
  Assert packet order against inventory updates and tick end, no duplicate
  replay and no stale sounds. Check [WebGL ground item visibility](net/browser_server.py)
  including sailing. Adapt [C1 regressions](tests/test_world_delivery.py)
  to inject failures during observer delivery. Prove one committed drop,
  healthy observer output, continued expiry and clock advancement, zone
  cleanup and exactly one logout and close even after a second disconnect.
  Run full verification and both client integrations as required below.

#### P1 — Lifecycle, cancellation and movement

- [ ] **C3. Recover from partial room replacement (6).**
  [InstanceManager.swap_region](api/instances/instance_manager.py) allocates
  the next room before [releasing the old one](api/instances/instance_region.py).
  A release error left the session pointing at an inactive room, the new
  allocation unclaimed and old callbacks eligible to run.

  **Verify** failure at allocation, NPC cleanup, release and occupant movement.
  Check both room and session callbacks, occupants, indexes, collision, drops,
  scenery and region reuse. Prove successful swaps, recovery and teardown
  leave no leaked allocation or runnable work for a retired room.

- [ ] **C4. Respect newer skill actions during Hunter reset (2).**
  [Hunter](content/skills/hunter/hunter.py) registers `_hunter_lay` for
  [production cancellation](api/skills/production_task.py) but retains local
  cancellation for `_hunter_relay`. A stationary reset restarted trap placement
  after [Firemaking](content/skills/firemaking/firemaking.py) began, cancelling
  ignition and leaving the log on the ground.

  **Verify** both replacement orders, same-tick deadlines, movement, logout,
  item replacement and exactly-once XP and inventory effects. Keep anchored
  builds and refunds separate where their rules differ.

- [ ] **C5. Cancel the route to invalid scenery (3).**
  [Interaction validation](engine/interact/interaction_processor.py) discarded
  a replaced loc but kept walking from X 3204 to 3205 towards 3207. Compare
  OpenRune [PlayerInteractionProcessor][playerinteract] and `clearInteractionRoute`.

  **Verify** replacement before and after movement with real pathfinding,
  including item-on-loc, transformed scenery, invalid source slots and map
  flag cleanup. Preserve a newer route, unhandled walk-only clicks, moving
  targets, approach retries and unreachable feedback.

- [ ] **C6. Align step-away selection with movement (5).**
  [step_away](engine/game/movement.py) selected west without checking
  `BLOCK_PLAYERS`. Execution rejected it for two ticks while east was open.
  Compare [StepFactory][step] and the actual movement validator.

  **Verify** Firemaking, Hunter and player combat with occupied first choice,
  all sides blocked, overlapping blockers and removal. Preserve caller-specific
  direction order, forced movement and NPC pass-through rules. Cache 2796
  lacks server-only flags, so include explicit blocking fixtures.

- [ ] **C7. Decide NPC hit validity by attack type (4).**
  [Incoming hits](api/combat/hit/player_hit_processor.py) retain a deliberate
  difference from [StandardPlayerHitProcessor](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/player/src/main/kotlin/org/rsmod/api/player/hit/processor/StandardPlayerHitProcessor.kt).
  Ordinary melee and ranged hits both dealt three damage after same-object
  respawn or type change and zero after deletion. OpenRune checks source UID
  and HP for NPC melee specifically. Normal gameplay frequency is unverified.

  **Verify** melee, ranged, magic and scripted impacts across death, deletion,
  transformation, respawn and slot reuse. Check reflection, poison, impact
  callbacks and retaliation. Record the intended rule and evidence for each
  type before changing damage behaviour.

#### P2 — Ownership and duplicate scheduling

- [ ] **C8. Isolate world-owned state (6, 7, 9).**
  With two service sets, the first world's controller and post-tick phases
  ran the second world's scheduled callback and ground drop. Trace
  [GameServer](game_server.py), instance and region managers, ground items,
  [zone updates](engine/game/loc_world.py), [boats](api/sailing/boat_manager.py)
  and [bots](api/cheat/bot.py). Region, zone, boat and bot isolation
  still need independent checks.

  **Verify** interleaved worlds with overlapping slots, coordinates and names,
  then shutdown and restart one. Check callbacks, expiry, copied-zone lookup,
  area flags, zone clearing, sailing and bot cleanup. Migrate affected callers
  to existing world owners and search for remaining global access.

- [ ] **C9. Review sailing trim timing (1, 2).**
  [Trim](content/skills/sailing/sailing_trim.py) queues a four-tick loop
  start and reasserts the player sequence every fourth boost tick through
  [tick_helm](content/skills/sailing/sailing_helm.py). `register_trim_timer`
  only logs. Confirm the actual output cadence before merging any work.

  **Verify** player and helm loc animation timing separately, repeated boosts,
  sail lowering, helm release, boat transfer, disembark and logout. Remove
  only proven duplicates and unused registration calls.

### Separate client follow-up

- [ ] **B1. Audit browser modal and production replies (8, 9).**
  [BrowserWidgetActions](net/browser_widget_actions.py) rejected skill menu
  270, child 15, slot 1 despite an open modal, a granted pause event and a
  registered [native handler](api/player_output/dialogs.py). The shared bus
  only handles replies that reach it. Audit configured buttons and other
  dialogue interfaces for similar gaps before individual skill refactors.

  **Verify** the full browser-to-native path, including event recording,
  component and slot permissions, quantity selection, configured-button
  precedence, stale or duplicate replies, protection and closure. Compare
  with fresh TSPS main and record its full SHA. Exercise both clients and
  preserve server-side validation.

### Original objectives

These are the [original acceptance criteria](https://github.com/MouldyToast/Python_RS/blob/8e86ed9779e2b5c78497f4ea089694902fa53e2d/Python_RS-Engine-Refactor.md).
Recheck the relevant criteria when closing each follow-up.

- **1. Queue execution** — `engine/game/player_queue.py`. Identify which callbacks must run during delays, which must wait and which should be cancelled. Check same-tick ordering, modal closure and logout.
- **2. Resumable actions** — `engine/game/movement.py`. Compare movement scripts, dialogues and production tasks. Check interruption, replacement, stale replies and cleanup exactly once.
- **3. Interaction decisions** — `engine/interact/interaction_processor.py`. Trace approach and operation before and after movement. Exercise moving targets, missing handlers and unreachable tiles.
- **4. NPC lifecycle** — `engine/game/npc_world.py`. Follow registration, behaviour, combat, death, respawn and removal. Check that delayed work cannot act on a reused slot.
- **5. Movement and collision** — `engine/game/step_factory.py`. Trace movement restrictions and occupancy through spawn, steps, teleport and deletion. Check overlapping footprints and actors allowed to pass through.
- **6. Controllers** — `engine/process/controller_main_process.py`. Compare instance and encounter scheduling. Check room replacement, teardown and cancellation before sharing execution.
- **7. Area transitions** — `engine/process/player_main_process.py`. Trace existing area checks and coordinate conversion. Test entry, exit, instance swaps, stationary ticks and logout.
- **8. Events and discovery** — `engine/events/event_bus.py`. Compare dispatch, registration and resumable handlers. Preserve discovery, handler precedence and duplicate protection.
- **9. World cycle** — `engine/game_cycle.py`. Reconcile world scheduling, player processing order and observer updates. Verify clock boundaries, sailing, login and logout with both clients.

### Verification requirements

1. Confirm branch, current revision and pinned OpenRune
   `8151c2e9709c64511d3fbdf4f476b2b48786c338`. Read the starting file,
   apply the [handler tracing requirement](#engine-consolidation) to each
   change and record the caller map, comparison, reuse decision and plan.
2. Characterise current behaviour and add regression tests for confirmed
   defects. Exercise the owner, affected callers, registration, normal and
   interrupted paths, stale state, rollback and cleanup. Isolate mutable
   fixtures. Use `python -m unittest` for focused checks and
   `python -m tools.verify` for grouped checks.
3. Run `python -m tools.verify --full` for shared execution, queues,
   movement, persistence, verification tools or broad or uncertain impact.
   Use revision 243, cache 2796, Python 3.12+ and Node. Set both
   `OSRS_CACHE_2796` and `PYTHON_RS_TEST_CACHE` to the extracted cache.
   Keep Playwright isolated from CPU-heavy work.
4. Login, protocol, tick order and client compatibility require full suites
   plus relevant native and browser integration. Confirm both ran. Check
   first login, Play, Escape and mobile bypass in the live sequence. Verify
   visual changes in game or with the relevant profiler. Investigate failures,
   skips and empty selections without weakening coverage.
5. Search for bypasses again. Record migrated callers, removals, deliberate
   exceptions, automated and manual coverage and any remaining gaps. Keep
   unresolved tasks open. Follow AGENTS.md for diff reporting, fetch before
   publishing, verify the remote commit and files, then stop. For review or
   documentation only, check evidence, links, consistency and the diff.

### Scope retained after review

Keep item 7's Kourend, multiway, copied-zone and logout behaviour covered.
No new area hierarchy was justified. Retain specialised movement generators,
one-shot dialogue replies, combat clocks, active-region NPC simulation and
encounter guards where lifetimes differ. Avoid adding a coroutine framework,
plugin unloading or database services without a demonstrated gameplay need.
Raid features remain paused.

## Completed work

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
  can claim input before extended and plain buttons. Pause replies reaching native dispatch
  use one keyed bus per server for chat, skills, bank, construction, nexus,
  boats, parties and Teleother. B1 tracks browser input coverage. Removed the global map, duplicate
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
- [x] **9. World cycle** — Compared pinned OpenRune GameCycle, world queues,
  shuffled slots and NPC, player and zone post-tick processors. World callbacks
  share FIFO dispatch without advancing player timers. Preserve combat,
  respawn, controller and post-tick expiry boundaries. Shuffled slots drive
  gameplay and output. Admission joins output after logout and boat movement.
  Players and bots share position and mask preparation. Bots still clear before
  NPC combat and have no network output. Failed preparation hides stale players
  before unregister. Login and periodic batches commit trackers after write.
  Login drains its own tick. Regular ticks share one NPC snapshot, replay root
  scenery after successful rebuilds including sailing, and end after zones.
  Player masks survive all observers. One cleanup failure no longer blocks
  zone clearing or registry rollover. Verified contested pickup, clocks,
  slot reuse, failed writes, sailing, native startup and all four live browser
  login scenarios. All 2,004 Python and 323 Node tests passed without skips.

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
