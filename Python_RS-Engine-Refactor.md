# Python_RS engine refactor

## Reusable prompt

> Continue the engine refactor in MouldyToast/Python_RS on `rev243_refactor`.
> Follow AGENTS.md and Python_RS-Engine-Refactor.md. Work on one responsibility,
> update the roadmap, verify, push and stop.

## Current checkpoint

**Next action — Item 5, movement and collision.** No implementation started.
Read [step_factory.py](engine/game/step_factory.py) in full and compare
`validated_step` with the pinned [OpenRune StepFactory][step]. Trace
`move_restrict` and `block_walk` from NPC decoding through movement and
occupancy, including player and NPC callers that bypass the shared step.

Recheck the earlier isolated observation before drawing conclusions. With
`block_walk=1`, an NPC moving from (100, 100) toward (102, 100) stepped onto
another NPC at (101, 100). The occupied tile had no `BLOCK_NPCS` flag.
Check larger footprints, pass-through actors and removing one of two
overlapping actors. Distinguish general occupancy from combat's target
avoidance and the observer zones used for NPC updates.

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
- [ ] **5. Movement and collision** — `engine/game/step_factory.py`. Trace movement restrictions and occupancy through spawn, steps, teleport and deletion. Check overlapping footprints and actors allowed to pass through.
- [ ] **6. Controllers** — `engine/process/controller_main_process.py`. Compare instance and encounter scheduling. Check room replacement, teardown and cancellation before sharing execution.
- [ ] **7. Area transitions** — `engine/process/player_main_process.py`. Trace existing area checks and coordinate conversion. Test entry, exit, instance swaps, stationary ticks and logout.
- [ ] **8. Events and discovery** — `engine/events/event_bus.py`. Compare dispatch, registration and resumable handlers. Preserve discovery, handler precedence and duplicate protection.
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
Keep session logs, benchmark tables and detailed reviews in Git history.

## Historical references

[Previous reviews, measurements and comparison notes](https://github.com/MouldyToast/Python_RS/blob/4a47d9f593b1c4d3a546b5708f0c3f4cef154b08/Python_RS-Engine-Refactor.md)
remain available if a specific question comes up.

[Client checks](https://github.com/MouldyToast/Python_RS/blob/a40a1ddc3ec9d9e3dfe29c1628e702fc5cd7eda6/PYTHON_RS_REFACTOR.md#outstanding-client-and-interface-checks)
and [gameplay notes](https://github.com/MouldyToast/Python_RS/blob/a40a1ddc3ec9d9e3dfe29c1628e702fc5cd7eda6/PYTHON_RS_REFACTOR.md#deferred-gameplay)
are preserved in Git. Revalidate only when explicitly in scope.

[step]: https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/route/src/main/kotlin/org/rsmod/api/route/StepFactory.kt
