# Stage 2E verification · 28 December 2026

**Stage 2E accepted by the owner on 28 December 2026** at [0aad93e](https://github.com/MouldyToast/Python_RS/commit/0aad93e21efc0035114b23048f81a3512a59b213). Stage 2 is complete. Automated checks passed. The matched Windows performance comparison remains inconclusive and is included in [Stage 3 final verification](Python_RS-Instance-Implementation-Plan.md#stage-3--houses-template-rendering-and-final-verification).

## Stage 2E metadata cleanup

This follow-up to [df7ea6d](https://github.com/MouldyToast/Python_RS/commit/df7ea6dc9ff1c11fdabb43cf8ec16365204d5811) removes seven items. The [TSPS comparison](https://github.com/RSPSApp/tsps/compare/b47f4e5374ddd29a8b1a16737d0f554e92ac40b8...e316e45d24423487d07d0d6ae952303e2d88ebc5) includes renderer changes outside this cleanup. The five encounter scripts and private area core were unchanged.

- Removed `InstanceSettings.description` and `loot_multiplier`. The five registrations supplied descriptions. The setup menu reads the boss name, combat recommendation, team size and fee. No reward calculation consumed the multiplier string.
- Removed `InstanceRegion.region_ids`, `src_level` and `zoned`. Allocation iterates its input IDs directly. The zone map retains each source plane and rotation. The diagnostic plane selector and `InstanceSettings.src_level` remain in use. Updated eight positional test constructors across six files.
- Removed `ZONES_PER_SQUARE` and `region_id()`. The allocator still decodes source square IDs through `region_msx` and `region_msz`. The [region test](../tests/test_instance_region.py) checks both source squares on planes 0 and 2, then checks rotation and cleanup when a zoned copy reuses the slot.

Compared the old and new allocators using 45 square allocations covering all nonempty plane combinations and 16 zoned allocations covering all planes and rotations. All 14,368 zone mappings matched. Release cleared every registered zone. The remaining dataclass fields kept their order, types and defaults. Damage tracking, reservation and restart, deferred spawning, timers and NPC replacement are unchanged.

The multi-square regression passed before and after the change. All 66 focused tests passed. Full verification on cache 2796 passed 2,546 regular Python tests, 527 Node tests and the separate Chromium login test, with no failures, errors or skips. The login test covered first login, returning Play, Escape and mobile bypass. The earlier connected encounter runs and Windows performance status below remain separate.

<details>
<summary>Metadata cleanup diff against df7ea6d</summary>

**Production · 7 files · +3 / −21 · net -18**

| Status | File | Added | Removed |
|---|---|---:|---:|
| M | `api/instances/instance_region.py` | 3 | 14 |
| M | `api/instances/instance_settings.py` | 0 | 2 |
| M | `content/bosses/jad/instance.py` | 0 | 1 |
| M | `content/bosses/kbd/instance.py` | 0 | 1 |
| M | `content/bosses/toa/instance.py` | 0 | 1 |
| M | `content/bosses/vorkath/instance.py` | 0 | 1 |
| M | `content/bosses/zulrah/instance.py` | 0 | 1 |

**Tests · 8 files · +23 / −24 · net -1**

| Status | File | Added | Removed |
|---|---|---:|---:|
| M | `tests/test_encounter_scenes.py` | 0 | 2 |
| M | `tests/test_instance_region.py` | 15 | 14 |
| M | `tests/test_npc_activity.py` | 1 | 1 |
| M | `tests/test_placement_edit.py` | 1 | 1 |
| M | `tests/test_sailing_boarding.py` | 2 | 2 |
| M | `tests/test_sailing_build_lifecycle.py` | 2 | 2 |
| M | `tests/test_sailing_cache_definitions.py` | 1 | 1 |
| M | `tests/test_sailing_multiloc_registration.py` | 1 | 1 |

**Documentation · 2 files · +53 / −2 · net +51**

| Status | File | Added | Removed |
|---|---|---:|---:|
| M | `docs/Python_RS-Instance-Implementation-Plan.md` | 1 | 1 |
| M | `docs/Python_RS-Stage-2E-Evidence.md` | 52 | 1 |

</details>

## Stage 2E restoration review

The following review and measurements describe df7ea6d before the metadata cleanup above.

Reviewed all 33 files in [688cd1b](https://github.com/MouldyToast/Python_RS/commit/688cd1bb41d417ac759652cd485d621e0b94e33d) against its parent dddc6cb. The correction builds on [2f42e2a](https://github.com/MouldyToast/Python_RS/commit/2f42e2abeeb8c3e547ac8dfcabf90c38899ca544), preserving the intervening depth changes. The [TSPS changes since the original verification](https://github.com/RSPSApp/tsps/compare/2178e4d72288779f6312d4b579023c3620b17905...b47f4e5374ddd29a8b1a16737d0f554e92ac40b8) did not touch the five encounter scripts, private area core or browser paths. Compared the pinned OpenRune [instance implementation](https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/instances/src/main/kotlin/org/rsmod/api/instances) and [damage tracker](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/engine/game/src/main/kotlin/org/rsmod/game/damage/DamageContributions.kt).

| Removed capability | Decision and verification |
|---|---|
| Per-source damage | Restored [the entire parent file](../api/instances/damage_contributions.py), Git blob `18c00c93feb4e3b0a39ed481b64818b23815cfd3`. Normal hits and burns still credit the player in the same live area. Kill completion still clears each fight. [Tests](../tests/test_damage_contributions.py) cover player and NPC identity, rankings, caps, totals and player-only phase transfers. No loot rules changed. |
| Encounter settings | Restored descriptions, loot multiplier metadata and lifecycle options. All five registrations explicitly set `destroy_when_empty=True`. [Concurrent entry and teardown](../tests/test_encounter_scenes.py) checks those policies and immediate final departure twice. |
| Empty-room reservation and restart | The parent supported a 2,000-tick reservation by default for other settings. Restored the configurable deadline, session transitions, warning and credit reset, configured NPC replacement and cancellation. [Admission tests](../tests/test_instance_menus.py) exercise failed replacement without losing the original boss, successful restart, expiry, transfer, logout and independent loot grace. A guest keeping a room occupied never triggers a restart. |
| Deferred initial spawns | Creation now includes the owner's first attachment. A deferred group spawns once after that attachment and before payment. Failure rolls back admission and leaves funds untouched. Ordinary KBD creation continues to spawn before attachment. |
| Tick arguments and removal helpers | The controller still runs due actions, reconciles occupants and advances timers. It supplies the dispatch tick for departures. The manager accepts explicit ticks and reads the world clock when a reservation needs it. Expiry uses the existing timer pass. The old third scan, `tick_reclaim` name, duplicate removal helpers and redundant tick forwarding remain retired. `leave` returns the exit tile. `exit` owns movement and retries. |
| Copy metadata and helpers | Restored the region ID encoder, zone count, source IDs, first source plane and zoned marker with the original constructor layout. [Allocation tests](../tests/test_instance_region.py) distinguish multi-plane square copies from zoned templates. House and deck callers continue to use the zone map. The five encounters allocate no copies. |
| Other edits | Kept walk-in validation, delayed menu checks, diagnostic level selection and release on failure or disconnect. Preserved the controller order tests, guest rejoin and final departure checks. Duplicate identity assertions and outdated checkpoint instructions remain retired. |

### Restoration checks

- Ran 504 focused Python tests on cache 2796. The full suite ran 2,546 regular Python tests and 527 Node tests with zero failures, errors or skips. The separate live Chromium test passed first login, returning Play, Escape and mobile bypass.
- A connected native client and Chromium client reached Vorkath, KBD, Fight Caves, Zulrah and all 12 ToA destinations. Each solo pair was isolated. Both raid members shared one area. The browser reported the local model at each destination, zero template jobs and no page errors. All observed native rebuilds used the ordinary six-byte payload. The manager released every session and owner entry after each route. This used scripted interactions and direct raid travel, without playing each boss fight to completion.
- Ran the same KBD guest and owner sequence on dddc6cb, 2f42e2a and the correction. All three retained the original boss, 14 credited damage and the tick 100 start. A scheduled action ran on tick 106. The recorded kill took 10 ticks. Each charged 50,000 coins once, kept the guest inside after owner logout and released the last NPC and session on final logout.
- Six packed-cache route runs matched 2f42e2a for rebuild types and lengths. With one warm-up removed, median CPU time across 15 raid transfers was 5.654 ms before and 5.741 ms after. In 30 alternating pairs the medians were 6.135 and 6.255 ms. Maxima were 8.249 and 41.351 ms. The corrected build had three runs over 20 ms. A separate 100-pair repeat with garbage collection tracing measured medians of 5.955 and 5.789 ms, p95 of 8.586 and 6.605 ms, and maxima of 96.928 and 11.707 ms respectively. The baseline maximum overlapped 90.294 ms of generation 2 collection. The earlier spikes were uninstrumented and remain unexplained. No consistent slowdown was reproduced. These Linux fixtures do not establish Windows frame, tick or memory parity.

<details>
<summary>Restoration diff against 2f42e2a</summary>

**Production · 11 files · +194 / −32 · net +162**

| Status | File | Added | Removed |
|---|---|---:|---:|
| M | `api/instances/damage_contributions.py` | 59 | 6 |
| M | `api/instances/instance_manager.py` | 65 | 22 |
| M | `api/instances/instance_npcs.py` | 8 | 0 |
| M | `api/instances/instance_region.py` | 14 | 3 |
| M | `api/instances/instance_session.py` | 31 | 1 |
| M | `api/instances/instance_settings.py` | 7 | 0 |
| M | `content/bosses/jad/instance.py` | 2 | 0 |
| M | `content/bosses/kbd/instance.py` | 2 | 0 |
| M | `content/bosses/toa/instance.py` | 2 | 0 |
| M | `content/bosses/vorkath/instance.py` | 2 | 0 |
| M | `content/bosses/zulrah/instance.py` | 2 | 0 |

**Tests · 10 files · +205 / −8 · net +197**

| Status | File | Added | Removed |
|---|---|---:|---:|
| A | `tests/test_damage_contributions.py` | 44 | 0 |
| M | `tests/test_encounter_scenes.py` | 4 | 0 |
| M | `tests/test_instance_menus.py` | 130 | 0 |
| M | `tests/test_instance_region.py` | 19 | 0 |
| M | `tests/test_npc_activity.py` | 1 | 1 |
| M | `tests/test_placement_edit.py` | 1 | 1 |
| M | `tests/test_sailing_boarding.py` | 2 | 2 |
| M | `tests/test_sailing_build_lifecycle.py` | 2 | 2 |
| M | `tests/test_sailing_cache_definitions.py` | 1 | 1 |
| M | `tests/test_sailing_multiloc_registration.py` | 1 | 1 |

**Documentation · 2 files · +70 / −4 · net +66**

| Status | File | Added | Removed |
|---|---|---:|---:|
| M | `docs/Python_RS-Instance-Implementation-Plan.md` | 1 | 1 |
| M | `docs/Python_RS-Stage-2E-Evidence.md` | 69 | 3 |

</details>

## Original scope and controls

The following measurements, removal decisions and file totals describe the original 688cd1b commit. The two follow-ups above record the later changes.

| Source | Revision | Role |
|---|---|---|
| Python_RS original | [96c1f87e6e741b81c99a4242ece7b4fb9e5ab221](https://github.com/MouldyToast/Python_RS/commit/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221) | Copied encounters, packed-cache comparison |
| Python_RS parent | [dddc6cbfc3d415828d5b0256dee886eb6f428ad0](https://github.com/MouldyToast/Python_RS/commit/dddc6cbfc3d415828d5b0256dee886eb6f428ad0) | Accepted ToA with continuous foreground rendering, packed-cache and connected comparison |
| TSPS main | [2178e4d72288779f6312d4b579023c3620b17905](https://github.com/RSPSApp/tsps/tree/2178e4d72288779f6312d4b579023c3620b17905) | Scene inputs and browser behaviour for all five routes |
| OpenRune | [8151c2e9709c64511d3fbdf4f476b2b48786c338](https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338) | InstanceManager, InstanceLifecycleScript, KingBlackDragonInstance, player build and zone processors |

The candidate is the change introducing this report. The [upstream changes since Stage 2D](https://github.com/RSPSApp/tsps/compare/256bf84e3dda158285814fb0b33555cc8e3afcbe...2178e4d72288779f6312d4b579023c3620b17905) include music, player design, widgets and Echo KBD drops. The five standard area contracts and scene selection are unchanged. Compared with the initial 7188f324 audit, the browser also needs the existing map visibility filter. Stage 2E preserves the branch's RuneLite visibility-below handling, frame pacing, background throttling, streaming and animation release. No files under `web/` changed.

## Source and dispatch checks

The [TSPS server](https://github.com/RSPSApp/tsps/blob/2178e4d72288779f6312d4b579023c3620b17905/server/src/main/typescript/elvarg/net/PlayerSession.ts#L716) syncs area, checks the pin, local window, area and version, then selects the rebuild before actors and replay. In Python, content discovery registers the five scripts. [InstanceManager](../api/instances/instance_manager.py) attaches the actual player and selects private collision. NPC ownership, targets, scenery, effects and drops respect the viewer's area. Controller work runs after NPC main and before player main. Due callbacks precede reconciliation and timers. [PlayerBuildAreaProcessor](../engine/process/player_build_area_processor.py) selects the root before actor updates and zone replay.

| Encounter | TSPS plugin under server/plugins | Python entry, ownership and regression controls |
|---|---|---|
| Vorkath | bosses/vorkath/Area.Vorkath.js | Ice 31990 and the [boundary handler](../content/bosses/vorkath/instance.py) switch from public 8058 to private 8059. Nearby entry keeps the existing base. Check interrupted climbs, overlapping fights, stale attacks, replacement sleepers and return. |
| KBD | bosses/kingblackdragon/Instance.KingBlackDragon.js | [Lever 1816](../content/bosses/kbd/instance.py) keeps public access and peek separate from paid op 5. Preserve six ticks, animation release, the 50,000 coin debit, authorised guests, respawn and the outward lever. |
| Fight Caves | minigames/TzhaarFightCaves.plugin.js | [Cave 11833](../content/bosses/jad/instance.py) owns a run. Preserve 63 waves, saved progress, death, escape, one-time payout and restoration of NPC range. |
| Zulrah | bosses/zulrah/Shrine.Zulrah.js and Shared.Zulrah.js | [Boat 46242](../content/bosses/zulrah/instance.py) supports confirmation and Quick-Board. Check rotation, private clouds, collision, scrolls, drops, aborted boarding, logout and pier recovery. |
| ToA | minigames/toa/RaidState.TombsOfAmascut.js and Shared.TombsOfAmascut.js | [Entry 46089](../content/bosses/toa/instance.py) and [travel](../content/bosses/toa/toa_travel.py) use one area per party. Split arrivals, stale prompts, retries, delayed cleanup and individual returns stay with their members. Only Scabaras pins the base to (3504, 5232). |

Python retains its access, combat, payment, save, reward and dialogue rules. OpenRune supplies lifecycle precedents and has no matching raid controller. TSPS uses a raid-wide NPC range of 64 tiles. Python retains the range for the member's actual room. The [Stage 2D exceptions](Python_RS-Instance-Implementation-Plan.md#measurements-and-limits) still apply.

### Packet and scene parity

- Executed the pinned TypeScript `sceneRebuildFor` and `sceneCentreZone` in isolation with Node 24.24.0, stripping types and supplying a template class for the instance check. Compared public, five real Python sessions, identity and template cases for each old/new pair with the change flag both ways. All **128** decisions and **2,048** eight-tile-aligned centre calculations matched.
- Revision 243 uses the last delivered base for NPC and zone offsets. A move outside local 16–87 in either axis needs an ordinary packet even when the TSPS plain-area selector alone returns null. Pin acquisition and release also deliver the base. Nearby public-to-private entry needs no palette. A boat freezes the root and uses world-entity updates.
- Compared isolated TSPS ClientProtocol encoders and [decoder cases](https://github.com/RSPSApp/tsps/blob/2178e4d72288779f6312d4b579023c3620b17905/client/network/packet/ServerBinaryDecoder.ts#L419) with [revision 243](../net/rebuild_r243.py), its NPC base and the [WebGL decoder](../web/network/packet/ServerBinaryDecoder.js). Used payloads without transport framing. All 16 generated ordinary centres matched, including a forced Vorkath build and the Scabaras pin. All 16 templates with one chunk at (283, 585), four planes × four rotations, matched on centre, reload, grid and derived regions. Excluded TSPS key arrays and its extra normal reload and map-list fields. The native packet layout differs.
- [Browser relay](../net/browser_server.py) → decoder → [OsrsClient](../web/game/OsrsClient.js) clears stale scene state and dispatches ordinary squares to MapManager and RenderDataWorkerPool. [Scene drawing](../web/scene.js) consumes these squares. The separate [template path](../web/render/render/instance.js) remains for real copies. These checks used pinned source functions and two connected Python_RS clients. No full TSPS server was run.

## Original removal decisions

| Retired or checked | Current owner and deciding check |
|---|---|
| Empty-room wait, third reclaim pass, first-join respawn, restart and pending empty-session cleanup | All five registrations ended active rooms immediately. Only a fixture opted out. Creation now spawns the configured KBD group atomically. A guest keeps the existing room alive. Joining during the final leave callback fails. Rejoin with a full NPC table leaves the boss and timer intact. |
| Duplicate roster mutations, obsolete leave and join arguments, orphan settings and damage helpers | The live roster and its keys serve object identity and name checks. The owner index serves menu and party discovery. Boundary entry handles Vorkath. Only matching live players get kill credit. Keep delayed access checks, old KBD fee recovery and session-scoped work. Logout, teleport, controller and content callers use the same removal path. |
| Swap, region callback, translation, copied admission and occupant index | No production encounter caller or fallback remains. A repository search also checked tests, scheduled work and direct writes. The shared grace timer still handles loot expiry and failed cleanup retries. Kill timing remains independent. Current encounters have no finite arena limit. |
| Redundant source list, source plane and zoned marker on copy handles | [Construction](../content/skills/construction/construction.py) and [decks](../api/sailing/boat_scene.py) call `allocate_zoned`. Placement, collision, previews, rotations and release still need zone lookup. Only [diagnostic commands](../api/cheat/commands.py) call square allocation and translate a landing. The multi-plane copy API is exercised by scenery and zone tests. Private-area tests use synthetic identity and version changes as positive controls for the shared selector. No encounter requests them. The tests inspect slot counts and empty damage records directly. |
| Stranded diagnostic slots | The new disconnect check first left one live slot. Explicit free, failed jumps and [logout before saving](../engine/process/player_logout_process.py) now release only the held handle. Restore the origin only if still inside on disconnect. A later deck stays active. Level 2 now lands on the requested plane. `::instleave` uses the managed encounter exit. |

[Cross-encounter tests](../tests/test_encounter_scenes.py) admit all five concurrently twice, verify a single ordinary packet per forced build, repeat processing and teardown, and check that the public dragon survives. [Menu](../tests/test_instance_menus.py), [cycle](../tests/test_cycle_clock_and_logout.py) and [private-area](../tests/test_private_area.py) tests cover failed spawns, interruptions, replacement logins, stale membership, tick order and retry.

## Connected routes

Linux, CPython 3.12.16, cache 2796, revision 243, Chromium 149.0.7827.0 with SwiftShader, 1000 × 640 viewport, High and distance 25 requested. One fresh server start per version with fresh temporary saves. The browser and NativeClientR243 connected together. Both started each route at the approach tiles below after a scripted jump and a 1.7 s wait.

1. Use ice (2272, 4052), paid lever (3067, 10253), cave (2438, 5168), pier (2213, 3056), obelisk (3356, 9120). Dispatch the registered server actions with the quest flag, backpack funds and menu replies. Browser used Board, native used Quick-Board. Start separate private visits on the first four routes. At ToA admit the browser leader first, then the native follower into the same party.
2. For each subsequent raid row in order, invoke the existing room transition for both players, verify both physical rooms and wait for the fade to clear before advancing. Exercise managed exits after each encounter. Check that session and owner tables empty. These were server-driven transitions, including routes with incomplete gameplay. This does not establish mouse interaction or boss completion.
3. On both builds the nearby ice climb needed no native rebuild. The other 15 destinations each delivered one ordinary 6-byte opcode 25. Both final raid exits observed on the native connection also used opcode 25. Zero encounter slots at each arrival, zero opcode 99 during measured entries and transfers, zero browser instance-terrain jobs after login and zero recorded page errors. Ordinary streaming remains active.

The browser probe sampled a drawn square, unmasked world and local model at the expected tile. Seconds below run from action dispatch through the sample and a 650 ms guard. They include scheduling, gameplay waits and staggered party entry. One visit per build, with random legal landing tiles. These times cannot establish a latency change or first interactive NPC frame.

| Destination | 2E browser tile x, z, plane | NPC range | Parent s | 2E s | Δ s |
|---|---|---:|---:|---:|---:|
| Vorkath | 2272, 4054, 0 | 15 | 1.16 | 1.18 | +0.02 |
| KBD | 2271, 4680, 0 | 15 | 4.92 | 4.87 | -0.05 |
| Fight Caves | 2412, 5114, 0 | 64 | 2.58 | 2.62 | +0.04 |
| Zulrah | 2268, 3068, 0 | 15 | 1.14 | 1.31 | +0.17 |
| Nexus | 3551, 5161, 0 | 15 | 5.20 | 5.18 | -0.02 |
| Scabaras | 3522, 5279, 0 | 15 | 4.22 | 3.92 | -0.30 |
| Kephri | 3535, 5408, 0 | 15 | 3.89 | 3.37 | -0.52 |
| Het | 3698, 5279, 0 | 32 | 2.97 | 3.44 | +0.47 |
| Akkha | 3696, 5407, 1 | 15 | 3.81 | 3.44 | -0.37 |
| Apmeken | 3792, 5281, 0 | 15 | 3.17 | 3.53 | +0.36 |
| Ba-Ba | 3792, 5408, 0 | 15 | 3.57 | 3.65 | +0.08 |
| Crondis | 3954, 5281, 0 | 32 | 3.90 | 3.94 | +0.04 |
| Zebak | 3958, 5407, 0 | 124 | 3.59 | 3.57 | -0.02 |
| Wardens 1 | 3808, 5176, 1 | 32 | 3.73 | 3.65 | -0.08 |
| Wardens 2 | 3937, 5164, 1 | 15 | 3.53 | 3.48 | -0.05 |
| Tomb | 3680, 5170, 0 | 32 | 3.33 | 3.34 | +0.01 |

## Packed-cache comparison

One process per checkout, one discarded warm-up, seed 243, alternating forward/reverse order. The initial two-player and additional diagnostic runs used lower process priority alongside verification. The two-player repeat ran after verification at normal priority. The FoodTests fixture (solo, then two players with a check for identical per-member packet counts and sizes) starts at (3356, 9120), enters the nexus and processes the root. Time the 15 transfers in the connected order above, with a nexus return after each of Kephri, Akkha, Ba-Ba and Zebak. Invoke the old room swap or current party move helper, run the root processor and capture packets. After the timed section, force a distant entry for each other area from a (3200, 3200) build centre. Destroy each area and check for retained sessions and slots. Every repeat delivered the same packet sizes per build.

| Rebuild payload bytes | Original, opcode 99 | Parent, opcode 25 | 2E, opcode 25 |
|---|---:|---:|---:|
| Vorkath, forced distant | 300 | 6 | 6 |
| KBD | 300 | 6 | 6 |
| Fight Caves | 274 | 6 | 6 |
| Zulrah | 430 | 6 | 6 |
| Nexus | 300 | 6 | 6 |
| 15 transfers | 7,464 | 90 | 90 |

Process CPU milliseconds per set of 15 transfers, excluding setup, other encounters, network, NPC encoding, real tick intervals and rendering. Retain outliers. Differences use 2E minus the paired control. The parent already contained the migration. The two-player 2E maximum exceeded the parent by 2.923 ms in ten visits. That sample cannot exclude a worse tail. The change relative to the parent is small and changes sign on repetition.

| Series | Runs | Min / median / max (ms) |
|---|---:|---:|
| Original before edits | 10 | 175.731 / 206.5695 / 403.278 |
| Parent before edits | 10 | 5.698 / 5.9555 / 8.416 |
| Original | 10 | 170.115 / 203.8205 / 345.981 |
| Parent | 10 | 5.280 / 5.7405 / 7.771 |
| 2E | 10 | 5.470 / 5.8800 / 9.186 |
| Δ original | 10 | -340.090 / -197.7600 / -164.645 |
| Δ parent | 10 | -1.845 / 0.1755 / 3.484 |
| Parent repeat | 30 | 5.207 / 5.4220 / 90.282 |
| 2E repeat | 30 | 5.193 / 5.3340 / 41.489 |
| Δ parent repeat | 30 | -84.354 / -0.0510 / 35.739 |
| Two players original | 10 | 173.602 / 223.7945 / 345.527 |
| Two players parent | 10 | 10.171 / 11.3740 / 15.964 |
| Two players 2E | 10 | 10.175 / 11.2785 / 18.887 |
| Two players Δ original | 10 | -334.361 / -211.8675 / -162.347 |
| Two players Δ parent | 10 | -5.513 / -0.0440 / 3.028 |
| Two players parent repeat | 30 | 9.729 / 10.2185 / 19.254 |
| Two players 2E repeat | 30 | 9.832 / 10.3020 / 124.593 |
| Two players Δ parent repeat | 30 | -9.084 / 0.2450 / 114.634 |

<details>
<summary>Individual CPU times and paired differences, in visit order</summary>

- **Original before edits** — 175.731, 403.278, 192.165, 196.315, 187.327, 315.280, 275.868, 273.521, 187.656, 216.824
- **Parent before edits** — 6.204, 8.416, 5.847, 5.997, 5.729, 5.698, 5.914, 6.011, 6.117, 5.835
- **Original** — 199.717, 301.873, 196.652, 174.109, 170.115, 345.981, 207.273, 200.368, 218.630, 216.262
- **Parent** — 5.779, 5.940, 5.836, 5.702, 5.462, 5.343, 5.538, 7.771, 5.888, 5.280
- **2E** — 5.869, 5.772, 5.869, 9.186, 5.470, 5.891, 6.195, 5.926, 6.149, 5.547
- **Δ original** — -193.848, -296.101, -190.783, -164.923, -164.645, -340.090, -201.078, -194.442, -212.481, -210.715
- **Δ parent** — 0.090, -0.168, 0.033, 3.484, 0.008, 0.548, 0.657, -1.845, 0.261, 0.267
- **Parent repeat** — 5.487, 6.118, 5.696, 5.430, 6.191, 5.371, 5.724, 5.368, 5.254, 5.863, 5.750, 5.560, 5.706, 5.293, 5.390, 5.313, 5.245, 5.379, 5.227, 5.510, 90.282, 6.430, 5.207, 5.756, 5.533, 5.382, 5.414, 5.331, 5.258, 5.326
- **2E repeat** — 6.196, 5.336, 5.886, 5.604, 5.277, 5.427, 5.558, 5.250, 6.090, 5.279, 41.489, 6.949, 5.330, 5.253, 5.259, 5.389, 5.359, 5.278, 5.193, 5.332, 5.928, 5.289, 5.305, 5.313, 5.646, 5.378, 5.244, 5.269, 5.485, 5.264
- **Δ parent repeat** — 0.709, -0.782, 0.190, 0.174, -0.914, 0.056, -0.166, -0.118, 0.836, -0.584, 35.739, 1.389, -0.376, -0.040, -0.131, 0.076, 0.114, -0.101, -0.034, -0.178, -84.354, -1.141, 0.098, -0.443, 0.113, -0.004, -0.170, -0.062, 0.227, -0.062
- **Two players original** — 240.079, 345.527, 205.069, 177.332, 175.233, 173.602, 283.833, 243.062, 207.510, 307.679
- **Two players parent** — 10.666, 11.129, 15.773, 10.992, 10.171, 10.685, 11.619, 11.762, 15.964, 15.859
- **Two players 2E** — 12.463, 11.166, 10.260, 10.175, 12.886, 10.560, 11.931, 11.160, 11.391, 18.887
- **Two players Δ original** — -227.616, -334.361, -194.809, -167.157, -162.347, -163.042, -271.902, -231.902, -196.119, -288.792
- **Two players Δ parent** — 1.797, 0.037, -5.513, -0.817, 2.715, -0.125, 0.312, -0.602, -4.573, 3.028
- **Two players parent repeat** — 10.385, 17.596, 9.782, 10.208, 10.301, 10.062, 10.792, 10.110, 10.255, 9.857, 9.959, 10.001, 10.182, 9.729, 9.737, 10.109, 10.001, 9.738, 10.254, 12.457, 9.965, 10.758, 9.904, 10.723, 10.229, 10.568, 10.331, 19.254, 10.868, 11.420
- **Two players 2E repeat** — 10.813, 9.989, 9.902, 9.844, 9.832, 9.925, 10.307, 10.301, 10.254, 10.303, 124.593, 10.254, 10.586, 10.074, 10.720, 10.848, 10.044, 10.037, 10.279, 32.200, 10.268, 10.995, 11.020, 10.174, 10.661, 14.394, 11.235, 10.170, 10.525, 10.655
- **Two players Δ parent repeat** — 0.428, -7.607, 0.120, -0.364, -0.469, -0.137, -0.485, 0.191, -0.001, 0.446, 114.634, 0.253, 0.404, 0.345, 0.983, 0.739, 0.043, 0.299, 0.025, 19.743, 0.303, 0.237, 1.116, -0.549, 0.432, 3.826, 0.904, -9.084, -0.343, -0.765

</details>

The isolated 90.282 and 41.489 ms spikes above remain unexplained. Two additional diagnostic runs traced garbage collection at lower process priority alongside the test suite. The 30-pair parent and 2E medians were 5.536 and 5.425 ms, with maxima 7.802 and 7.999 ms. For 100 pairs they were 5.588 and 5.625 ms, with maxima 10.747 and 12.021 ms. No generation 2 collection occurred inside those timed sections. These follow-ups did not reproduce either large spike. They cannot determine the cause of the earlier samples or establish a tail improvement.

The two-player repeat produced a 124.593 ms maximum on 2E versus 19.254 ms on the parent. A further 100 alternating two-player pairs with collection tracing gave medians of 10.415 ms on the parent and 10.171 ms on 2E. Maxima were 68.923 and 20.033 ms respectively. No generation 2 collection was observed in the timed sections. The spike did not repeat on 2E. Its cause remains unknown. Each sample sums 15 scripted transfers and cannot measure individual tick or frame times.

## Verification and limits

- With both cache variables pointing to cache 2796, focused verification passed 573 Python and 95 Node tests. These included native protocol, ordinary travel, private scenery, placement and construction, sailing and world entities, scene streaming, frame pacing and isolation.
- Two tests in the first full run still mocked the removed empty-room expiry check. Both now use the real grace deadline. The cycle suite passed all five checks, including retry after an exception and callback → expiry → player ordering. The initial diagnostic disconnect failure and its fix are described above. The temporary browser probe needed a corrected Content-Length header before the control run. The two-player probe needed the common occupant view on the original checkout. Both comparisons were restarted. No probe changes shipped.
- The final `python -m tools.verify --full` passed 2,534 regular Python tests, one separate live Chromium login test and 521 Node tests with zero failures, errors or skips. The login run includes a returning account.
- Missing evidence includes a matched Windows/Edge GPU run, full combat and recovery timings, early and settled frame distributions, server tick tails, evictions, cancellations, worker and upload timings, and CPU/GPU retention over the complete matrix. Only the packed fixtures include the original build. Connected checks compared the immediate parent and 2E. No Windows performance decision follows from the Linux samples.

## Original file changes

Compared with dddc6cbf using Git name-status and numstat with rename detection. No data or WebGL files changed.

### Production · 16 files · +81 / −215 · net -134

| Status | File | Added | Removed |
|---|---|---:|---:|
| M | `api/cheat/commands.py` | 10 | 8 |
| M | `api/instances/damage_contributions.py` | 6 | 59 |
| M | `api/instances/instance_manager.py` | 31 | 66 |
| M | `api/instances/instance_menus.py` | 4 | 4 |
| M | `api/instances/instance_npcs.py` | 0 | 8 |
| M | `api/instances/instance_region.py` | 16 | 15 |
| M | `api/instances/instance_session.py` | 1 | 28 |
| M | `api/instances/instance_settings.py` | 1 | 8 |
| M | `content/bosses/jad/instance.py` | 0 | 2 |
| M | `content/bosses/kbd/instance.py` | 1 | 3 |
| M | `content/bosses/toa/instance.py` | 2 | 4 |
| M | `content/bosses/vorkath/instance.py` | 2 | 4 |
| M | `content/bosses/zulrah/instance.py` | 1 | 3 |
| M | `engine/game/teleport.py` | 1 | 1 |
| M | `engine/process/controller_main_process.py` | 1 | 1 |
| M | `engine/process/player_logout_process.py` | 4 | 1 |

### Tests · 15 files · +255 / −127 · net +128

| Status | File | Added | Removed |
|---|---|---:|---:|
| M | `tests/test_cycle_clock_and_logout.py` | 9 | 7 |
| A | `tests/test_encounter_scenes.py` | 112 | 0 |
| M | `tests/test_food.py` | 21 | 21 |
| M | `tests/test_instance_menus.py` | 77 | 61 |
| M | `tests/test_instance_swap.py` | 6 | 6 |
| M | `tests/test_jad.py` | 1 | 2 |
| M | `tests/test_kbd.py` | 6 | 6 |
| M | `tests/test_npc_activity.py` | 1 | 1 |
| M | `tests/test_placement_edit.py` | 1 | 1 |
| M | `tests/test_private_area.py` | 11 | 11 |
| M | `tests/test_sailing_boarding.py` | 2 | 2 |
| M | `tests/test_sailing_build_lifecycle.py` | 2 | 2 |
| M | `tests/test_sailing_cache_definitions.py` | 1 | 1 |
| M | `tests/test_sailing_multiloc_registration.py` | 1 | 1 |
| M | `tests/test_zulrah_encounter.py` | 4 | 5 |

### Documentation · 2 files · +216 / −20 · net +196

| Status | File | Added | Removed |
|---|---|---:|---:|
| M | `docs/Python_RS-Instance-Implementation-Plan.md` | 17 | 20 |
| A | `docs/Python_RS-Stage-2E-Evidence.md` | 199 | 0 |
