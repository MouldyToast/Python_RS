# Python_RS engine refactor

## Reusable prompt

> Continue the engine refactor in MouldyToast/Python_RS on `rev243_refactor`.
> Follow AGENTS.md and Python_RS-Engine-Refactor.md. Work on one responsibility,
> update the roadmap, verify, push and stop.

## Verification maintenance

- **Scope** — Test infrastructure only. Reviewed at `44c08af9` and integrated
  with `d0b172ee`. TSPS main checked at `0eacf46bd3cd348ff46cc6c105a904888464d47e`.
  No gameplay migrations or client changes.
- **Findings** — A broken Chromium launcher, overlapping runs, a renderer
  crash and delayed server ticks complicated diagnosis. Client rotation,
  cape actions, server state and WebSocket observations can arrive separately.
- **Changes** — Preflight Chromium, serialize browser verification per user,
  release discovery resources before live login and separate browser and
  server CPU use on Linux where available. Wait for the expected state and
  retain packet, tick and client diagnostics. Focused scenarios are in
  AGENTS.md. Full verification still requires all four logins in order.
- **Checks** — At `44c08af9`, 323 Node and 1,912 Python tests passed,
  including the 500 s live sequence. Focused Play passed in 242 s.
  At `d0b172ee`, 323 Node and 1,918 regular Python tests passed. The live
  test exposed an early cape click. After waiting for the destination and
  inventory, focused Play passed in 194 s. One interrupted rerun had no
  verdict. The complete shared-account sequence then passed in 458 s
  (first 178 s, Play 156 s, Escape 58 s, mobile 43 s). All 1,919 Python
  tests accounted for across stages, zero skips. No manual playtest.

## Current checkpoint

### Item 4 — Encounter teardown

- **Trace at `76c73078`** — Death start ends the encounter before animation
  and disengagement. Death finish and Hunter despawn with a deadline.
  Pets and instance removal delete permanently. Group rollback, replacement,
  grace, region swap and destruction clear members through InstanceNpcs.
  It drops ownership before world deletion. Zulrah also closes directly on
  death and instance end. A throwing close callback left the slot, zone and
  region occupied, lost the respawn and stranded the next member and region
  allocation on destruction.
- **Reference** — At [OpenRune][or] `8151c2e9709c64511d3fbdf4f476b2b48786c338`,
  NpcRegistry.del releases the slot before delete handlers. NpcMainProcess
  isolates NPC failures. NpcDeathScript, NpcDeath and NpcRepository separate
  deletion from timed respawn. WardensEncounter schedules Osmumten's own
  despawn. No matching Jad healer or Zulrah script found at the pin.
- **Plan** — First reproduce callback failure, re-entry and stale group
  work in tests. Commit world removal and any reservation before callbacks,
  isolate close errors and finish independent hazard cleanup. Bind Jad's
  poll and the two-tick ghost removal to the original lives. Preserve KBD
  membership across respawn, wave timing and region cancellation. Recheck
  callers and run full verification.
- **Changes** — NpcWorld now releases both spatial indexes, active and
  pending work, changed state and the live slot before closing the encounter.
  Timed despawn reserves the slot first so a nested delete can cancel the
  return. No outer writes can clobber a replacement. InstanceEncounter
  logs callback exceptions after retiring its timeline and registry entry.
  Closing twice remains harmless. Death animation, disengagement and group
  cleanup continue. Zulrah attempts all owned cloud removals before the
  snakelings even if an earlier removal fails. A failed effect is logged
  without retrying against a potentially reused region.
- **Callers** — Jad now polls only a live member of the wave's recorded
  lives. Removed its unused HP fallback. Wardens checks the ghost's life
  and live membership at the same two-tick deadline. No raid feature changes.
  Vorkath, Zebak and Crondis already use life tokens. InstanceNpcs retains
  ownership across KBD respawns and drops it on permanent removal. Its
  snapshot traversal and the existing region guards still apply. No second
  cleanup queue or per-caller exception handlers were needed.
- **Verification** — All six new regressions failed before the fix. All 55
  focused tests passed afterwards. Separate fault injection with active and
  pending work verified repeated deletion, replacement, region swap, grace
  through expiry and destruction, including a queued return. Full checks
  with cache 2796 passed all 1,952 Python tests including the four-login
  Chromium sequence (146.5 s) and 323 Node tests. Zero skips. Boss failures
  used isolated fixtures. No manual playtest.

**Next action** — Start item 5 at `engine/game/step_factory.py` and trace
movement restrictions and occupancy for overlapping and pass-through actors.

### Item 4 — NPC combat ownership

- **Trace at `4d92402d0f8aaf8f3b611645c4fa84c933688563`** — NPC main
  resolves deaths, burns, aggression, retaliation, pending hits, toxins and
  swings. Controllers run before player impacts. PvNCombatScript receives
  session logout before slot release. Bot removal calls the same cleanup.
  Death finish clears live engagements only. Disengagement can leave an
  aggressor, last attack or encounter attacker behind. Vengeance can record
  an attacker without a pending retaliation. Hunter owns teasing and pursuit
  separately. Its logout handler releases the original beast.
- **Reference** — At [OpenRune][or] `8151c2e9709c64511d3fbdf4f476b2b48786c338`,
  NpcQueueProcessor dispatches NpcRetaliateScript. NpcExtensions resolves
  player UIDs. NvPCombat.setAttackVars, NvPCombatScript and PvNCombatScript
  use UIDs for single combat. PlayerLogoutProcessor publishes logout.
  NpcDeathScript and NpcDeath resolve the aggressor before hiding or
  deleting the actor. StandardPlayerHitProcessor checks the source and HP.
  Python keeps its existing attack deadlines and ordinary damage rule.
- **Baseline and plan** — 95 focused tests passed. One contact among 51
  NPCs caused 51 logout cleanups. A forced same-object respawn inherited
  single-combat access and passed VorkathSpecial.active. First cover these
  cases and player replacement, then share attack ownership and single-combat
  checks, scope logout to recorded NPC lives and bind delayed encounter work
  to its original life. Recheck callers and run full verification.
- **Changes** — Melee, projectile and scripted attacks now record one
  NPC life and combat identity through `CombatState.record_npc_attack`.
  Player attacks, manual spells and Shield Slam share single-combat checks.
  NPC swings check their own multiway tile. Protection still includes tick
  eight for players and expires on tick eight for NPCs. A form change
  preserves ownership. Slot reuse and a new generation do not.
- **Departure** — Engagement, retaliation (including thieving guards),
  scripted swings, encounter hits and Hunter teasing record one life token
  per contacted slot until logout. These tokens retain no NPC objects and
  never wake a sleeper. Resolve only matching lives, including dying actors.
  The last attack and current target can belong to different sessions
  sharing one player index. Clear each by its own identity. Death finish
  keeps its narrower live engagement scope. Hunter still controls pit
  movement and trap release.
- **Delayed work** — Vorkath wake, specials and spawn chase check the
  original life. Zulrah expiry and teardown now share snakeling removal.
  Forced respawns exercise the guards even though both instances normally
  delete defeated actors. The registry closes Zulrah's timeline on removal.
  KBD membership intentionally spans respawns. Retain player retaliation
  and click checks by form, pending hits and Dark Lure by life, and burn
  and toxin clocks with attribution by online combat identity. Ordinary
  incoming damage can still land from a returned source object. Reflection,
  poison and impact callbacks require the original generation.
- **Verification** — One contact among 51 now caused one cleanup and an
  untouched session caused none. A missing combat definition left ownership
  and delay unchanged. No remaining whole-world departure scan or numeric
  aggressor NPC checks found. With cache 2796, all 323 Node and 1,946
  Python tests passed, including nine new regressions and the four-login
  Chromium sequence (149 s). Zero skips. A separate native server started
  with 28,623 NPCs. Attacked a stationary goblin (3029) via the client,
  confirmed retaliation, queued another response 12 ticks out, disconnected
  and reused slot 1 for a different account. Verified cleanup and no inherited
  combat or damage through tick 22. Automated coverage only. Boss edge cases
  used isolated fixtures. No manual playtest.

### Earlier item 4 work

- **Item 4, active regions** — Implemented from
  `4f8f7d984cf9343455a24d43b5018aae561406be`, following TSPS main
  [92f61bbb076669d94121e8e7d3c9c497b7c52b25](https://github.com/RSPSApp/tsps/blob/92f61bbb076669d94121e8e7d3c9c497b7c52b25/server/src/main/typescript/elvarg/game/World.ts#L635-L718).
  `ActiveRegionIndex` and the mechanics collection, late sync and reset rules
  match the experiment's reference
  `4f8e85ebc07aa126b75e1a69f43ab755a519cfbc`. TSPS now also holds players
  for unsettled deaths and rewards. [OpenRune][or] at
  `8151c2e9709c64511d3fbdf4f476b2b48786c338` uses global NPC pre/main/post,
  NpcRegenProcessor, wander modes and queued NpcRetaliateScript and
  NpcDeathScript. Python keeps its existing phase and cancellation rules.
- **Selection** — GameCycle supplies live sessions after input and routes.
  World callbacks and due respawns still precede selection, even when empty.
  NpcWorld indexes registration, steps, exact moves, jumps, plane changes,
  in-view teleports, removal and respawn in 64-tile regions alongside
  eight-tile zones. A registered observer wakes its region and eight
  neighbours on the same plane. The sea root, active decks (including
  partial squares), online pets, extended views and registered encounters
  join by slot. A queued disconnect remains until the existing logout pass.
  Python has no separate combat hold, cross-floor setting or SDK bot
  observer. Player, boat and login moves after NPC main affect sync
  immediately and simulation on the next turn. Idle wander and its random
  draws pause.
- **Work owners** — Replaced both recurring registry walks with one sorted
  collection and cleanup of active and changed lives. Publish before combat,
  validate identity and generation, and discard work on removal. CombatState
  marks engagement and retaliation. CombatSystem reads pending targets from
  human and participating bot hits, burn stacks and toxin records without
  advancing them. Bots remain outside network views. Hit, death, drain,
  freeze, approach, Dark Lure and hunter producers notify the world. Recheck
  routes, chase, retreat, deadlines, injury and stat recovery until complete
  or cancelled. Historical aggression alone cannot keep a region awake.
  Python has no separate HOME coordinator. A healthy sleeper restores the
  101-state regeneration phase on wake, without replaying turns. Its stored
  clock may be stale while asleep.
- **Sync** — Retained the snapshot optimisation from `4f8f7d98`. Live zones
  admit late additions and exclude removals before the shared snapshot.
  They also serve hunter, thieving and ancient magic independently of AI.
  No extra collection or second mechanics turn. Migrated combat display,
  pets, hunter, thieving, boss effects and the pose profiler to tracked
  one-shot writes. Vorkath's rising animation is set on fresh registration,
  already covered by that turn's cleanup. Preserve exact range, persistent
  facing, native masks, browser decoding and commit after successful write.
  TSPS holds freed slots until reset. Python keeps its existing slot reuse
  and checks object and generation in both scheduling and observer state.
  Use the display and activity helpers for new offscreen writers.
  At this revision logout still scanned the registry. The combat ownership
  pass above replaces that scan.
- **Earlier snapshot pass** — From `3fb40491`, restricted copying to the
  union of observer zones following [RSProt 243](https://github.com/blurite/rsprot/blob/e780c51395c4ef7dc648662b57507f72c87124d7/protocol/osrs-243/osrs-243-model/src/main/kotlin/net/rsprot/protocol/game/outgoing/info/npcinfo/NpcInfoProtocol.kt#L142-L186).
  Passed 323 Node and 1,922 Python tests across runs, native and four WebGL
  logins. Matched 24 packets against full snapshots. Snapshot median fell
  from 142.91 to 0.44 ms in that earlier comparison.
- **Active-region verification** — Passed 323 Node tests (24.24.0), all 1,936
  regular Python tests on rerun (3.12.16) and the full Chromium first,
  Play, Escape and mobile login test (143 s). No skips across these runs.
  The 132 focused checks on 3.15t include 15 new activity tests. Covered
  boundaries, disconnects, cancellation, offscreen work, consecutive turns
  without sync, recovery against 750 continuous turns, slot reuse and
  teardown. Fixed a test migration that changed magic's slot 7. All 170
  magic tests then passed. Replaced an unrestricted mock in the Redemption
  test with a registered NPC and checked reflected damage wakes it after
  cleanup. All 18 stats tests passed. Both versions log interface and
  clientscript `__firstlineno__` symbol errors on 3.15t.
- **Gameplay** — Automated real native login, movement, rebuilds and NPC
  updates. Matched 12 packets across two observers against full snapshots.
  Chromium walked 3200 → 3199 → 3200 at z=3218. Sent the attack through
  the browser socket with boosted accuracy and a stationary spawned goblin.
  Verified retaliation and death on the server, hitsplat, health bar, removal
  and clean respawn in client state and reviewed damage and respawn images.
  In another native session, a real bot outside the observer region left
  an idle NPC asleep. A queued three-turn hit woke it, landed for one and
  left recovery active after bot removal. Pet, deck and encounter selection
  edges used test doubles. No manual playthrough or live boss, sailing or
  pet session.

### Active-region measurements

Six fresh OsrsServer launches with the real browser bridge, cache 2796,
28,623 NPCs, seed 703, matched GC settings, two asset workers and 600 ms
scheduler. B is the clean base above, C the candidate. Checked source paths
and method hashes with passive timings only. Shared Linux 6.18.64 x86-64,
nine CPUs visible, CPython 3.15.3 free-threaded with GIL off after imports
and startup, Chromium 149 with software WebGL. Windows 3.15t remains untested.
One rendered client completed ten walks per run. All eleven additional
authenticated sockets moved, saw NPCs and arrived at their respective towns
on each run. Peak server RSS was 1,206–1,216 MiB B and 1,208–1,210 MiB C.

Each cell gives cycles / median / nearest-rank p95 / maximum / count over
600 ms. Wall times in ms exclude scheduler sleep. Workload labels exclude
joins. Each route block requested 24 ticks. B3's first 12-session cycle
still had the preceding label. The nine teleport cycles are separate.

| Run | Solo | Short | Long | Distributed | Teleport |
| --- | --- | --- | --- | --- | --- |
| B1 | 30/65.52/111.91/112.70/0 | 24/80.96/101.20/113.79/0 | 24/136.40/198.67/320.51/0 | 24/81.40/99.57/100.84/0 | 9/87.08/1764.44/1764.44/1 |
| C1 | 30/5.75/12.25/12.99/0 | 24/19.64/33.24/33.63/0 | 24/73.52/191.50/205.43/0 | 24/32.39/61.99/67.43/0 | 9/27.69/2966.18/2966.18/1 |
| C2 | 32/6.00/10.86/20.88/0 | 24/19.42/28.79/29.93/0 | 24/64.32/136.84/212.87/0 | 24/33.62/44.77/46.37/0 | 9/32.59/2105.43/2105.43/1 |
| B2 | 31/79.18/156.54/317.55/0 | 24/87.32/122.98/155.27/0 | 24/151.89/266.53/366.60/0 | 24/87.29/105.05/105.77/0 | 9/88.72/2144.92/2144.92/1 |
| B3 | 31/77.15/119.41/125.45/0 | 23/94.13/114.44/119.38/0 | 24/125.38/190.75/322.13/0 | 24/96.37/114.38/116.40/0 | 9/96.51/1708.50/1708.50/1 |
| C3 | 31/5.66/16.97/18.76/0 | 24/18.16/30.53/36.09/0 | 24/68.41/126.66/171.28/0 | 24/29.12/36.21/38.57/0 | 9/32.56/2014.82/2014.82/1 |

Pooled cycle times and phase medians in ms. NPC main includes selection.
CPU measures server process time. Phase medians need not add to the total.

| Load | Build | Cycles | Wall median/p95 | NPCs | CPU | NPC main | Selection | Cleanup | Snapshot | Routes | Protocol prep |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Solo | B | 92 | 76.39/130.34 | 28623 | 70.31 | 47.06 | — | 25.31 | 0.28 | 0.00 | 0.35 |
| Solo | C | 93 | 5.83/13.92 | 632 | 5.23 | 2.21 | 0.67 | 0.74 | 0.25 | 0.00 | 0.33 |
| Short | B | 71 | 88.37/117.47 | 28623 | 82.37 | 46.50 | — | 26.65 | 0.42 | 0.75 | 0.62 |
| Short | C | 72 | 19.10/30.53 | 632 | 17.63 | 2.27 | 0.66 | 0.74 | 0.40 | 0.76 | 0.55 |
| Long | B | 72 | 137.29/266.53 | 28623 | 123.32 | 48.26 | — | 26.17 | 0.48 | 45.86 | 0.63 |
| Long | C | 72 | 68.29/171.28 | 632 | 58.51 | 2.14 | 0.68 | 0.66 | 0.41 | 46.72 | 0.53 |
| Distributed | B | 72 | 87.49/105.77 | 28623 | 81.28 | 46.47 | — | 25.68 | 1.71 | 0.30 | 0.57 |
| Distributed | C | 72 | 31.83/46.54 | 2434 | 29.63 | 10.53 | 2.87 | 4.43 | 1.83 | 0.36 | 0.61 |
| Teleport | B | 27 | 89.54/1764.44 | 28623 | 82.76 | 48.05 | — | 24.67 | 1.69 | 0.01 | 0.61 |
| Teleport | C | 27 | 31.18/2105.43 | 2434 | 28.00 | 10.37 | 2.84 | 4.14 | 1.82 | 0.01 | 0.56 |

No steady cycles exceeded 600 ms. Every group teleport exceeded it once.
The worst cycle rose from 2,145 to 2,966 ms. Player protocol preparation
including rebuilds took 1,998 and 2,886 ms respectively. NPC main took
75 and 40 ms. The other C peaks were 2,105 and 2,015 ms. Routes took
197 of 213 ms on C's slowest long-route cycle. Timing and random paths vary.
Startup checks all registration notifications once (46–75 ms first C
cycle with zero observers). No change to loading, routing or tick cadence.

Isolated NPC main plus cleanup in ms, matched seeds, synthetic positions
in separate populated worlds. Four settling turns then sixteen measured.
Nearest-rank p95 equals maximum here. No cycle exceeded 600 ms.

| Positions | C NPCs | B first | C first | B median/max | C median/max |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 632 | 50.33 | 45.1 | 46.26/50.37 | 0.83/1.00 |
| 12 towns | 2434 | 43.68 | 6.14 | 45.06/47.51 | 3.67/4.02 |
| 200 | 15003 | 44.33 | 44.89 | 45.84/56.57 | 38.95/70.43 |
| 1,610 occupied spawn regions | 28623 | 50.74 | 82.96 | 43.99/50.62 | 91.66/155.65 |
| Return to 1 | 633 | 42.96 | 34.7 | 43.65/152.63 | 0.83/1.01 |

A separate registry comparison checked occupancy every turn and selection
between consecutive turns at each load. Ten fresh fully active turns matched
baseline state hashes for positions, direction, health, regeneration and life.
Idle sleep changes random draws and later distribution. Dense selection,
sorting, lifetime checks and cleanup add work when nothing can sleep.
Returning to one position must recheck the previous collection once.
No density switch or inferred crossover.

Update this section in place. If work spans sessions, keep the item unchecked.
Record the reviewed revision, caller map, OpenRune comparison, plan, changes,
gameplay migrations, removals, retained mechanisms and reasons, remaining
callers, checks and next action. Revalidate against the branch on resume.

When verified, check the item and leave a short outcome beside it, including
any deliberate exceptions and test results. A decision to keep existing behaviour
needs evidence. Leave the next unchecked item for the next session. Preserve
completed items and use Git for detailed history. Follow [AGENTS.md](AGENTS.md)
for setup, constraints and verification.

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

## Gameplay review for reopened items

Review these candidates in item order. Keep each item's findings here until
its review is complete, even when the current checkpoint changes.

### 1. Queue execution — gameplay decisions

- **Shared scheduling** — The player queue owns replacement, cancellation
  and consumption. Replacing a key moves it to the end. A stale entry already
  due cannot consume its replacement. Unnamed callbacks remain independent.
  Logout during action or timer dispatch now ends player main before the
  next phase. Both paths failed in isolated tests before the fix. Current
  logout requests normally originate outside these callbacks.
- **Alchemy** — As in [OpenRune][or] AlchemyScript, low and high casts share
  one replaceable key. Removed the player field, polling method and duplicate
  spell lookup. The shared deadline handler runs at the original player_tick
  listener position. Input precedes queue countdown, so a relative delay
  could fire a tick early. UI close cancels the key. Casting still checks
  the current delay, slot, costs and inventory space.
- **Doors and sailing** — Locked-door replies, sail transitions, chart
  completion and shipyard facility edits replaced local tokens or callback
  identities with queue keys. Immediate replies supersede delayed ones.
  Position, boat, allocation, busy state and material checks stay in content.
  No matching sailing queue scripts were found at the pinned revision.
- **Retained execution** — Cargo ownership continues through dialogue close,
  spyglass sequences own camera restoration, trim uses boost state and login
  restores a validated ride across nested passes. Movement, gate walks,
  teleports, tablets and UI claims already use the queue and need protection,
  payment or modal checks. Dark Lure uses NPC world time and spawn identity.
  Prayer, wine, map and shop timers retain their post-listener phase.
- **Combat** — OpenRune PlayerRetaliateScript queues a target UID and computes
  flinch. Python selects the last due target, validates its lifetime and
  applies incoming hits after timers and before interaction. Running these as
  ordinary FIFO callbacks would change target selection and impact ordering.
  NPC combat retains its earlier world phase. No remaining migrations identified
  for item 1. Review multi-stage skill actions under item 2.

### 2. Resumable actions — gameplay decisions

- **Stationary actions** — Held log ignition, portable trap setup and
  portable/net reset now use `production_task.advance_stationary`. Removed
  `_FmTask`, `_LayTask`, the reset tuple and three local polling branches.
  Check the standing tile and plane every player_tick, then clear ownership
  before calling content with the actual tick. As in [OpenRune][or]
  BurnLogEvents, held input can precede the tick pass. Absolute deadlines
  also handle setups started after it. Movement leaves floor items intact.
  Ignition and laying require the original object before placing scenery
  or awarding XP. Both still register for production cancellation. Reset
  retains hunter's own cancellation on build or logout. Anchored builds
  survive movement and own refunds. No matching Hunter skill module found.
- **Interaction waits** — Hunter pit dismantle, trap dismantle and check/reset,
  farming patch work, runecrafting, stalls and pickpocketing now share
  `waiting_for_action`. Each operation still validates its target and sets
  its own delay. PlayerInteractionProcessor and Python's interaction pass
  recheck live operations. FarmingService, RunecraftAction and ThievingScript
  use delayed operations. Python preserves patch repeats, one batch per
  altar click and theft rolls in content. Farming growth uses wall time.
- **Separate clocks** — As in Fishing and StarMiningScript, gathering has
  animation deadlines independent of reward rolls. Fishing's interaction
  owns spot identity, lost reach and bait checks. A delayed roll can run
  late. Mining and woodcutting recheck tools and depletion on live scenery.
  Combat retains its approach range. These need more than a countdown.
- **Magic and protection** — SpellTeleportScript stages home travel and
  DegrimeScript waits twice. Python home travel owns its damage and delay
  checks, visual cleanup and landing-only cooldown. Degrime pays once,
  waits for protection to lift at both stages and rechecks herbs before XP.
  Dream pays and awards casting XP up front, then heals independently until
  movement, full health or death. No matching Dream script found. None can
  use a single stationary deadline. Repeating recipes still use production
  cycles and boat-local anchors. Movement scripts close on interruption
  or hand off to forced walks. Dialogue resumes only the current prompt.

### 3. Interaction decisions — gameplay decisions

- **Follow and player spells** — The dispatcher still offers player
  operations to scripts first. Follow and spell approaches now resolve the
  visible player through the same registry and check the original session,
  readiness, plane, visibility, HP and death state on continuation. Player
  spells also require the original caster and plane. Player main passes the
  live registry to the interaction processor after combat queues. Invalid
  follows stop even under protection. Only unprotected follows reroute.
  [OpenRune][or] PlayerInteractionProcessor checks UID and uses followCoord
  without dispatching an operation. Python keeps adjacent pathfinding and
  stops sending map clears while idle. Death, telejump and logout clear
  follow. Selecting a spellbook can still preserve it.
- **Reach and combat** — Removed the dispatcher's two walk helpers.
  Follow, unhandled NPC options and scenery use `walk_to`. Click and
  operation checks share collision reach. Climb links, dock reach,
  approaches and combat use one footprint distance calculation. Player
  attacks now use the same edge distance as NPC ranged chase. As in
  Interactions, PlayerInteractionProcessor, NpcInteractionProcessor,
  PvNCombatScript and NvPCombatScript, retain separate melee contact,
  line of sight and attack checks. NPC chase uses size-aware validated
  steps, overlap escape, freeze and leash rules. It cannot take the player
  route. Counter NPCs, exact tiles and boat roots retain special reach.
- **Magic** — Player click replacement, NPC cancellation and rejecting
  player targets for NPC-only spells share `cancel_approach`. As in
  DarkLureSpell, rejection stops combat before messaging. It leaves an
  unrelated walk intact when no combat target exists. Utility casting
  uses `cancel_target` plus production cancellation, clearing only a
  pathing interaction's route. Degrime explicitly stops follow and walking
  after payment. Attack impacts and already queued hits keep their timing.
- **Missing handlers** — OpenRune resets engine approach to -1 and emits
  a default message at operation range. Python deliberately keeps ordinary
  unbound NPC and scenery clicks as one walk to the clicked footprint.
  They never chase or dispatch and an empty path ends silently. Missing
  NPCs are ignored at input. Bound interactions retain live target checks
  and unreachable feedback. Item-on-scenery keeps its existing default
  handler. No outstanding item 3 migrations identified.

## Deferred work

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
