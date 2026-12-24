# Python_RS static world loading plan

**Status** — Investigation complete. Implementation and performance validation are pending.  
**Target** — [rev243_pure_python](https://github.com/MouldyToast/Python_RS/tree/rev243_pure_python), revision 243 only, Windows, free-threaded Python 3.15.2 with the GIL disabled.  
**Scope** — Server-side terrain, scenery and collision. Keep the implementation in pure Python. The project owner will run performance tests locally.

## Decision and first step

Prepare eligible static world squares before accepting players. Keep player build-area updates focused on visibility and protocol output. Continue applying dynamic scenery, actor occupancy and instance changes during gameplay.

**Start with Stage 1.** Establish which archive groups belong to the revision-243 world and what the existing indexes retain. Before enabling eager loading, remove the instance operations that scan all scenery. Otherwise, every instance creation or teardown could become more expensive as the prepared world grows.

## Evidence from the investigation

The source references below are pinned to the revisions inspected. Check for subsequent branch changes before implementation.

| Concern | OpenRune | Python_RS |
|---|---|---|
| Startup | [GameServer.prepareGame and loadMap](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/server/app/src/main/kotlin/org/rsmod/server/app/GameServer.kt#L99-L177) wait for map preparation before starting services. | [GameServer._initialize](https://github.com/MouldyToast/Python_RS/blob/59ef76ea1bbd9cef118e75b678b425ec77d1ac06/game_server.py#L60-L87) explicitly requests a radius of 80 around (3222, 3218), covering nine candidate squares. |
| Static data | [GameMapDecoder.decodeAll](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/or-cache/src/main/kotlin/dev/openrune/map/GameMapDecoder.kt) reads eligible buffers, decodes in parallel and completes terrain across all squares before applying scenery. | [GameMapLoader.load_area and load_square](https://github.com/MouldyToast/Python_RS/blob/59ef76ea1bbd9cef118e75b678b425ec77d1ac06/engine/map/map_loader.py#L375-L523) synchronously finish each square before starting the next. |
| Movement | [PathingEntityCommon.telemove](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/engine/game/src/main/kotlin/org/rsmod/game/entity/util/PathingEntityCommon.kt#L44-L79) checks destination zone validity before moving. | [PlayerBuildAreaProcessor.initialize and process](https://github.com/MouldyToast/Python_RS/blob/59ef76ea1bbd9cef118e75b678b425ec77d1ac06/engine/process/player_build_area_processor.py#L28-L83) load squares during login preparation and normal post-tick rebuilds. |
| Instances | [RegionRegistry.registerZone](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/api/registry/src/main/kotlin/org/rsmod/api/registry/region/RegionRegistry.kt#L246-L343) composes terrain and rotated scenery from prepared source zones. | [InstanceRegionManager](https://github.com/MouldyToast/Python_RS/blob/59ef76ea1bbd9cef118e75b678b425ec77d1ac06/api/instances/instance_region.py#L157-L375) can load source squares during allocation. Copy and release paths scan global placement indexes. |

OpenRune filters group IDs to 25286 or below and requires files 0 and 1. Validate Python_RS eligibility against its own archive 5 index. OpenRune's server cache contains additional packed content. The [FileStore 3.0.9 source](https://github.com/OpenRune/OpenRune-FileStore/blob/4c314fbb9b3e2dbeecd1f522fdbef620e8d4576e/filesystem/src/main/kotlin/dev/openrune/filesystem/FileCache.kt) caches recent file reads. The inspected server still decodes terrain and constructs collision at startup. No persistent collision snapshot was evident.

## Local baseline and targets

The owner supplied these Windows measurements from [gc_probe.py v3](https://github.com/MouldyToast/Python_RS/blob/59ef76ea1bbd9cef118e75b678b425ec77d1ac06/gc_probe.py#L1-L21). Times cover build-area processing. They exclude login preparation and any earlier instance creation work.

| Original scenario | Tick | Terrain decodes | Measured | Future target |
|---|---:|---:|---:|---:|
| First visit | 41 | 12 | 286.05 ms | <100 ms |
| First visit | 48 | 12 | 248.29 ms | <100 ms |
| First visit | 84 | 9 | 109.16 ms | <50 ms |
| Instance rebuild | 91 | 0 | 0.81 ms | Track separately from creation |
| Previously loaded | 67 | 0 | 0.28 ms | Preserve |

Across the three cold transitions, 629.58 of 643.50 ms went to map processing (97.8%). Terrain decoding took 227.67 ms, terrain application 177.26 ms, scenery decoding 38.17 ms and scenery placement including collision and indexing 186.48 ms. Other work took 13.92 ms. No cyclic collections were observed across 458 gameplay ticks.

These results identify where gameplay time went. Full-world startup duration, memory use and parallel speedup remain unmeasured.

## Proposed execution flow

```mermaid
flowchart TD
    A[Load definitions and archive index] --> B[Select valid static squares]
    B --> C[Read and decode bounded batches]
    C --> D[Apply terrain and retain required placement data]
    D --> E{All terrain ready?}
    E -->|No| C
    E -->|Yes| F[Apply scenery and cross-square collision]
    F --> G[Finalise indexes and validate readiness]
    G --> H[Start game services]
    H --> I[Teleport using prepared collision]
    I --> J[Update occupancy and rebuild visibility]
```

## Staged implementation

### Stage 1 — Establish coverage and correctness

- [ ] Inventory terrain groups, paired scenery files, empty scenery, missing files, non-map groups and malformed inputs. Check the boundary between static and instance coordinates.
- [ ] Record allocated zones, placement counts, wall entries, water bitsets, raw group-cache usage, peak memory and retained memory. Keep these measurements separate from normal tick timing.
- [ ] Define comparison fixtures for walkable and absent zones, roofs, bridges, water, doors, stairs, projectile blocking, multi-tile objects and walls crossing square edges.
- [ ] Capture the expected result for each fixture. Where current loading order produces inconsistent results, use explicit collision rules to resolve the discrepancy.

**Completion check** — The eligible world set is explainable, unsupported groups are accounted for and the owner has a repeatable local comparison procedure.

### Stage 2 — Bound instance work to the requested area

- [ ] In `api/instances/instance_region.py`, replace the full `list(index.items())` snapshots in `_copy_square()` with source-square enumeration. Evaluate the existing `_loc_keys_by_square` index first.
- [ ] Limit `_copy_zones()` to requested source zones. Track destination keys owned by each instance so `_release()` can remove them directly.
- [ ] Preserve the distinction between whole-square static-mask copying and rotated zone composition. Exclude transient actor occupancy from copies.
- [ ] Check multi-plane rooms, all four rotations, player-owned houses, room swaps, doors, teardown, slot reuse and repeated creation after unrelated world areas have loaded.

**Completion check** — Copy and release visit only relevant placements and leave no stale collision or scenery in reused slots.

### Stage 3 — Separate decoding, application and readiness

- [ ] Split the responsibilities of `GameMapLoader.load_square()` into reading, decoding, terrain application, scenery application and completion. Keep the current lazy caller available for comparison during this stage.
- [ ] Mark a square ready only after successful construction. Distinguish absent groups from corrupt inputs. Prevent failed or partial results from being published as ready.
- [ ] Preserve plane-1 bridge adjustment for terrain and scenery. Skip negative resolved planes. Keep coloured-only zone allocation even where the mask is zero.
- [ ] Check adjacent squares in opposite loading orders. Terrain uses `set()` and scenery can add masks across square edges. A subsequent terrain write could erase those bits. This risk was inferred from the code and needs a regression test.

**Completion check** — Decoding can run independently of live world mutation. Tests distinguish an absent zone returning -1 from an allocated walkable tile returning zero.

### Stage 4 — Prepare the complete static world at startup

- [ ] Begin with a deterministic sequential coordinator in `game_server.py` and `engine/map/map_loader.py`. Load shared definitions once, then prepare all eligible terrain before applying scenery.
- [ ] Bound temporary memory. Retain compact bridge and placement information needed for the second phase, or evaluate a second read if memory is constrained. Release temporary buffers after use.
- [ ] Finalise indexes and check failures before starting game services. Keep the world unavailable if required static data is incomplete and report affected group IDs.
- [ ] Remove ordinary gameplay dependence on static decoding. Audit login, normal rebuilds, randomised teleport landings, climb links, paired scenery, sailing, instance sources and construction templates.
- [ ] Preserve the 104-tile build area, 16-tile margin, visibility resets, NPC tracking resets, world-entity ride anchoring and dynamic rebuild packets.

**Completion check** — First visits, return trips and ordinary logins perform zero static terrain or scenery decodes. Instance templates are already available. Dynamic collision and occupancy still update normally.

### Stage 5 — Reduce retained memory

Move essential parts of this stage before Stage 4 if the Stage 1 inventory indicates that the current structures cannot support full-world loading on the target machine.

- [ ] Compare zone-local packed placements against the overlapping `static_locs`, `loc_angles` and square-key indexes. Preserve lookups by ID, shape, angle and plane.
- [ ] Compare existing collision lists against packed 32-bit arrays behind the same `CollisionFlagMap` interface. Verify flag width, signed values, missing-zone semantics and routefinding performance.
- [ ] Review the 256 MiB raw group-cache admission budget in `api/cache/cache_store.py`. Consider bypassing admission for one-time startup reads if they displace useful runtime entries.
- [ ] Preserve the separate counted `_occupants` structure and ground-plane water bitsets.

**Completion check** — Report retained and peak memory alongside startup time and movement behaviour. Keep only changes with a demonstrated benefit.

### Stage 6 — Evaluate bounded parallel decoding

- [ ] Use standard-library workers for independent buffer decoding under free-threaded Python 3.15. Start with one coordinator reading cache data and applying results.
- [ ] Keep shared seek/read handles under one owner. Workers should receive independent input buffers and return local data. Do not submit the existing mutating `load_square()` directly to a thread pool.
- [ ] Bound pending work, propagate failures and wait for the terrain phase before applying scenery. Keep shared boundary writes deterministic.
- [ ] Compare sequential and parallel startup locally using the same cache. Record worker count, batch size, startup duration, peak memory and collision equivalence.

**Completion check** — Repeated runs produce identical prepared world state. Retain parallelism only if the local results justify its complexity.

### Stage 7 — Optimise remaining measured costs

- [ ] Investigate flat tile traversal, cached bridge flags, fewer per-tile calls and batched zone writes.
- [ ] Evaluate reusing definitions for consecutive placements of one object ID and reducing temporary tuple allocations.
- [ ] Consider persistent processed data only if startup remains problematic. Define invalidation for cache changes, object definitions, collision rules and water classification before introducing it.

**Completion check** — Each retained change has an isolated local comparison and passes the same correctness checks.

## Final acceptance checklist

- [ ] Repeat the original destinations after a fresh server start and again on return. Record terrain decodes, scenery decodes and static application calls outside the build-area timer as well as inside it.
- [ ] Meet the three cold-transition targets and preserve warm performance. Report tick work and tick spacing separately against the 600 ms schedule.
- [ ] Confirm that ordinary login, walking, teleportation, sailing and instance source lookup do not trigger static decoding.
- [ ] Time instance creation, entry rebuild, exit and reclamation separately. Check collision and scenery after slot reuse.
- [ ] Verify doors, gates, stairs, bridges, water, roofs, routefinding, projectile blocking, overlapping actors, combat and simultaneous player transitions.
- [ ] Report startup duration, peak and retained memory, prepared square counts, skipped groups and any failures. Compare against the sequential reference before choosing defaults.

## Handover boundaries

This is a plan for future authorised work. No implementation or benchmarks were performed for this document. The owner will run all performance testing locally. Keep revision 243 as the sole target and leave unrelated systems unchanged.
