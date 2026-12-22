# Python_RS engine refactor

## Reusable prompt

> Continue the engine refactor in MouldyToast/Python_RS on `rev243_refactor`.
> Follow AGENTS.md and Python_RS-Engine-Refactor.md. Work on one responsibility,
> update the roadmap, verify, push and stop.

## Current checkpoint

**Next action — C2.1 only.** Read [GroundObjRegistry](engine/game/ground_obj.py)
in full. Trace the existing zone processor and every delivery caller before
changing packet timing. Follow [AGENTS.md](AGENTS.md) and compare with
[pinned OpenRune][or].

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

- [x] **C1 (1, 9)** — Retired due drops before delivery and isolated scenery expiry failures. [821897a](https://github.com/MouldyToast/Python_RS/commit/821897a3603f84eaca0b68d5512e7c96838ccc7d)
- [x] **C2 (1, 2, 8)** — Reserved logout before cancellation and isolated cleanup failures while preserving save order. [7683011](https://github.com/MouldyToast/Python_RS/commit/7683011de92a641876a3ce44efd9f1e31047f770)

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

Recheck the numbered criteria for each item before closing it.

1. **Queues** — Check which callbacks run, wait or cancel during delays, same-tick ordering, modal closure and logout.
2. **Resumable actions** — Test interruption, replacement, stale replies and exactly-once cleanup for movement, dialogue and production.
3. **Interactions** — Check approach and operation before and after movement, moving targets, missing handlers and unreachable tiles.
4. **NPC lifecycle** — Trace registration, behaviour, combat, death, respawn and removal. Reject delayed work on reused slots.
5. **Movement and collision** — Check restrictions, occupancy, overlapping footprints and pass-through rules at spawn, movement, teleport and deletion.
6. **Controllers** — Compare instance and encounter scheduling, room replacement, teardown and cancellation before sharing execution.
7. **Areas** — Verify coordinate conversion and membership on entry, exit, instance swaps, stationary ticks and logout.
8. **Events** — Trace registration, dispatch and resumable handlers. Preserve discovery, precedence and duplicate protection.
9. **World cycle** — Reconcile scheduling, player order and observer updates. Check clock boundaries, sailing, login and logout on both clients.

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

## Maintaining this handover

- Replace the checkpoint in place each session. Keep one next action and
  revalidate it against the branch on resume. Follow the first open checkbox.
- Keep investigation notes only for the active item. Before editing code or
  tests, record the revision, callers, existing handlers, OpenRune comparison,
  reuse decisions and ordered plan. Keep unresolved work unchecked.
- After verification, replace the task details with one checked line giving
  the outcome and a commit link. For a new commit, add its link on the next
  update when the SHA is available.
- Keep detailed migration evidence, exceptions, test results, benchmarks and
  transcripts in Git history. Update existing rules and objectives in place.
  Do not append session logs, completed-work sections or historical comparisons.

[or]: https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338
[step]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/route/src/main/kotlin/org/rsmod/api/route/StepFactory.kt
[playerinteract]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/game-process/src/main/kotlin/org/rsmod/api/game/process/player/PlayerInteractionProcessor.kt
