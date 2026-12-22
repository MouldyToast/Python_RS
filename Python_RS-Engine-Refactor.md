# Python_RS engine refactor

## Reusable prompt

> Continue the engine refactor in MouldyToast/Python_RS on `rev243_refactor`.
> Follow AGENTS.md and Python_RS-Engine-Refactor.md. Work on one responsibility,
> update the roadmap, verify, push and stop.

## Current checkpoint

**Next action — C9 only.** Read [sailing_trim.py](content/skills/sailing/sailing_trim.py)
in full. Trace the player sequence and helm loc animation through tick_helm
and observer output. Compare with [pinned OpenRune][or] before editing.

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
- [x] **C2.1 (1, 9)** — Queued ground items and area sounds in player output, replayed visible stacks on entry and routed failed writes through logout. [0627f32](https://github.com/MouldyToast/Python_RS/commit/0627f32cf9f089a6fdb646790235f6f004db532b)

#### P1 — Lifecycle, cancellation and movement

- [x] **C3 (6)** — Kept ToA’s existing swap gate. Failed copies preserve the room. Partial swaps retire both rooms and retry unfinished exits and cleanup. Fault tests and full suites passed. [ae5c1d0](https://github.com/MouldyToast/Python_RS/commit/ae5c1d0efab701d7a879855442e1c4b8023a11ad)

- [x] **C4 (2)** — Registered box and net resets for production cancellation and removed duplicate clears. Anchored builds still finish or refund after movement. Replacement, payout, logout and full suites passed. [4910482](https://github.com/MouldyToast/Python_RS/commit/49104828afdc7e928f90899711c5f41ba9730a7a)

- [x] **C5 (3)** — Shared scenery and item-on-loc validation now clears only its own route and map flag before or after movement. No separate callers needed migration. Newer walks and unhandled clicks survive. Real pathfinding and full suites passed. [9993966](https://github.com/MouldyToast/Python_RS/commit/9993966c9bfc8a093aef96fec0896aaf4f3a3224)

- [x] **C6 (5)** — Firemaking, Hunter and player combat already share step_away. It now checks BLOCK_PLAYERS like normal movement. Direction order, forced walks and NPC rules remain separate. Overlap, removal and full suites passed. [082f743](https://github.com/MouldyToast/Python_RS/commit/082f7435b7fe436827ebfb8b31a037f41eb27fa6)

- [x] **C7 (4)** — All queued NPC hits share IncomingHit. Melee requires the original type. Ranged, magic and typeless rolls survive form changes. Reflection, poison and HitImpact require the original form and life. Lifecycle and full suites passed. [94889ee](https://github.com/MouldyToast/Python_RS/commit/94889ee665f44590f305e25adf404435c4a67a14)

#### P2 — Ownership and duplicate scheduling

- [x] **C8 (6, 7, 9)** — Bound controllers, regions, encounters, drops, zone delivery, observers, sailing, bots and startup registrations to each server. Removed shared live registries. Deck events retain their own cadence. Two native worlds, restart, full suites and live browser login passed. [cb7e158](https://github.com/MouldyToast/Python_RS/commit/cb7e158fdfffe788ac6cd9d651cf6e25eae10b2c)

- [ ] **C9. Review sailing trim timing (1, 2).**
  [Trim](content/skills/sailing/sailing_trim.py) queues a four-tick loop
  start and reasserts the player sequence every fourth boost tick through
  [tick_helm](content/skills/sailing/sailing_helm.py). `register_trim_timer`
  only logs. Confirm the actual output cadence before merging any work.

  **Verify** player and helm loc animation timing separately, repeated boosts,
  sail lowering, helm release, boat transfer, disembark and logout. Remove
  only proven duplicates and unused registration calls.

### Separate client follow-up

- [x] **Ladders and stairs (243, cache 2796)** — Moved captured climbs to LocTeleports. Generic climbs use ClimbLinks before legacy routes and retain the movement queue with TSPS step and reply timing. WebGL reads the synced player floor without replacing the scene. Full suites, live login, return clicks and distant rebuilds passed. [a969a0e](https://github.com/MouldyToast/Python_RS/commit/a969a0e36c56ae1be459136d1fbf683cf97a650a)

- [x] **Minimap floors (243, cache 2796)** — Moved floor URLs to OsrsClient and texture loading to TextureCache. Visible minimaps skip pending tiles. Hidden states still mask the map. Verified cold loads, cached returns, rapid floor changes and roof cutaway in WebGL. Full suites and live login passed. [0fd2e2a](https://github.com/MouldyToast/Python_RS/commit/0fd2e2ae7a49d16732042291f7005b3b688f1e10)

- [x] **Teleport and dock transitions (243, cache 2796)** — Followed TSPS 177f716f822178ab9d28b35d81b87dfc0a97e45e for terrain reuse, selective scenery updates, loading feedback and fade timing. Reused the tracked moored deck to keep the owner’s boat visible without a despawn. Verified WebGL teleports, interrupted loads, two Port Sarim round trips and full suites. First visits still require terrain builds. [fbe1788](https://github.com/MouldyToast/Python_RS/commit/fbe1788ecc79632c787f66abd06116dcf90dd96f)

- [x] **Sailing transition UI (243, cache 2796)** — TSPS 1d1fee0885d1a6822de7513d124050cbddfee533. Moved the 15-cycle travel fade behind the HUD, kept the minimap mask and separate login timing, and shared Combat restoration across deck and shipyard exits. Verified three Port Sarim round trips in WebGL, full suites and live login.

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
   Use the revision and cache pinned in [game-cache.json](web/game-cache.json).
   [First launch](README.md#game-cache) installs a missing default cache.
   Verification uses local files, Python 3.12+ and Node. Set both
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
