# Python_RS static world loading plan

**Status** — Production accepted through Stage 7E. The four-worker automatic cap remains in place. Diagnostic cleanup is complete. See the [remaining manual checks](#final-acceptance-checklist) and [current commands](README.md#verify-startup-and-gameplay).

**Target** — [rev243_pure_python](https://github.com/MouldyToast/Python_RS/tree/rev243_pure_python), revision 243 only, Windows, free-threaded Python 3.15.2 with the GIL disabled.  
**Scope** — Server-side terrain, scenery and collision. Keep the implementation in pure Python. The project owner will run performance tests locally.

## Decision and first step

Prepare eligible static world squares before accepting players. Keep player build-area updates focused on visibility and protocol output. Continue applying dynamic scenery, actor occupancy and instance changes during gameplay.

**Stage 1.** Establish which archive groups belong to the revision-243 world and what the existing indexes retain. Before enabling eager loading, remove the instance operations that scan all scenery. Otherwise, every instance creation or teardown could become more expensive as the prepared world grows.

## Evidence from the investigation

The source references below are pinned to the revisions inspected. Check for subsequent branch changes before implementation.

| Concern | OpenRune | Python_RS |
|---|---|---|
| Startup | [GameServer.prepareGame and loadMap](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/server/app/src/main/kotlin/org/rsmod/server/app/GameServer.kt#L99-L177) wait for map preparation before starting services. | [GameServer._initialize](https://github.com/MouldyToast/Python_RS/blob/59ef76ea1bbd9cef118e75b678b425ec77d1ac06/game_server.py#L60-L87) explicitly requests a radius of 80 around (3222, 3218), covering nine candidate squares. |
| Static data | [GameMapDecoder.decodeAll](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/or-cache/src/main/kotlin/dev/openrune/map/GameMapDecoder.kt) reads eligible buffers, decodes in parallel and completes terrain across all squares before applying scenery. | [GameMapLoader.load_area and load_square](https://github.com/MouldyToast/Python_RS/blob/59ef76ea1bbd9cef118e75b678b425ec77d1ac06/engine/map/map_loader.py#L375-L523) synchronously finish each square before starting the next. |
| Movement | [PathingEntityCommon.telemove](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/engine/game/src/main/kotlin/org/rsmod/game/entity/util/PathingEntityCommon.kt#L44-L79) checks destination zone validity before moving. | [PlayerBuildAreaProcessor.initialize and process](https://github.com/MouldyToast/Python_RS/blob/59ef76ea1bbd9cef118e75b678b425ec77d1ac06/engine/process/player_build_area_processor.py#L28-L83) load squares during login preparation and normal post-tick rebuilds. |
| Instances | [RegionRegistry.registerZone](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/api/registry/src/main/kotlin/org/rsmod/api/registry/region/RegionRegistry.kt#L246-L343) composes terrain and rotated scenery from prepared source zones. | [InstanceRegionManager](https://github.com/MouldyToast/Python_RS/blob/59ef76ea1bbd9cef118e75b678b425ec77d1ac06/api/instances/instance_region.py#L157-L375) can load source squares during allocation. At that revision copy and release scanned global placement indexes. Stage 2 replaces these scans below. |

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

These results identify where gameplay time went. The Stage 1 and 1A results below measure offline sequential preparation. Stage 5 records the measured sequential baseline. Stage 6 records the first measured parallel speedup.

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

**Checkpoint** — The [offline probe](gc_probe.py) and [synthetic fixtures](tests/test_static_world.py) are ready. The owner’s Windows baseline is recorded below. At this stage production still loaded one square at a time on demand.

- [x] Inventory the revision-243 index, distinguish non-map data and define static eligibility.
- [x] Instrument loading, placement indexes, cache retention, memory growth and cyclic GC.
- [x] Exercise walkable and absent zones, roofs, bridges, water, doors, gates, stairs, projectile masks, multi-tile objects, neighbouring squares, failed loads and retries.
- [x] Review the local report for actual file availability, empty scenery, failures, timings, peak and retained memory. Decide whether storage work must precede eager loading.

#### Run from the project root in PowerShell

```powershell
git switch rev243_pure_python
git pull --ff-only origin rev243_pure_python
py -V:3.15t gc_probe.py world --cache cache
```

Upload the single `rsprox-py\logs\gc-world-<timestamp>-<pid>.txt` printed by the command. Check for Python 3.15.2 and `GIL=0` in the header. No GC or GIL settings change. For comparisons, use a fresh process, the same interpreter and cache, and record whether the OS file cache was warm. There is no network, browser, server or game cycle. The existing gameplay command remains `py -V:3.15t gc_probe.py web --cache cache`. Run the small fixtures separately with `py -V:3.15t -m unittest tests.test_static_world tests.test_zone_loc_map`.

#### Coverage and eligibility

The [cache 2796 archive 5 index](https://archive.openrs2.org/caches/runescape/2796/archives/255/groups/5.dat) matches the [pinned reference hash](web/game-cache.json). It declares **2,964 groups**. Of these, **2,963** have files 0–4 with square coordinates spanning X 15–65 and Z 19–196. These are candidate bounds with gaps. The [existing fixed-cache audit](tests/test_cache_2796_maps.py) identifies group 25287 as 38 three-byte files and expects 5,069,551 decoded scenery records before filtering. Those are comparison values, not results of a new full-world run.

- Enumerate the index in ascending ID order. Disk index length includes holes. Do not count holes as missing maps. Unpack the two 8-bit coordinates and exclude the [instance area](api/instances/instance_region.py) starting at tile X 6400 (square X 100). Both tile axes are 14-bit. OpenRune’s 25286 cutoff is unnecessary here.
- Check archive 5 and 2 reference hashes before trusting their group CRCs. Reject mismatched references. Check each container, decompression length and file split. Identify the non-map group by its payload layout. A short terrain file alone indicates malformed data. Terrain needs at least 32,768 bytes for four 64×64 planes. File 1 must exist. A zero-byte file or single zero terminator is empty. A nonzero single byte is malformed.
- File counts describe the index, including non-map entries. Each group gets one row. `valid_static` and `decoded` count completed squares only. `skipped` includes non-map, reserved and unsupported groups. `failed` includes missing groups/files, malformed data and incomplete placements. Errors and unsupported groups give a nonzero exit. An aborted report is partial. Review any failures before using totals. Phase counts include work done in staging even if that square is discarded. Only completed squares contribute to readiness.

#### Reading the measurements

| Field | Interpretation |
|---|---|
| `wall_ms` | Elapsed from cache setup through the last group, including checks, progress and row writes. Excludes final summary and process teardown. |
| `setup_ms` | Included in wall time. Loads the maps index and location definitions once before the first square. |
| `loader_ms` | Sum of exclusive phases except `checks`. The cumulative value includes setup and unsuccessful attempts. Per-square statistics and the ten slowest IDs use successful rows only. Median averages the middle pair. P95 and p99 use nearest rank. |
| `read unpack split` | Production group reads, decompression and group splitting, including nested calls during setup. |
| `terrain tiles locs place defs rest` | Terrain decode, collision application, scenery decode, scenery placement with collision and indexes, definition loading excluding timed children, and remaining timed work including wrapper overhead. |
| `checks outside_timers_ms` | Validation and counting inside hooks, then time outside measured blocks such as reporting. Together with `loader_ms` they account for wall time up to rounding. GC pauses overlap these times. |
| `rss peak_rss growth private_commit` | Windows working set, process lifetime peak working set, change from initial working set and private committed memory in MiB. Sampled before cache setup, after definitions, every 200 groups and at completion. Retained memory keeps the world, definitions and raw cache live after hooks and handles close. No forced collection or heap tracing. |
| Counts and sizes | Placements and walls count applications, including duplicate keys. Dictionary counts are unique entries. Square buckets and their key references are separate. Water and raw group payload bytes exclude container overhead. Shallow dictionary estimates exclude keys, values and nested allocations. Do not add them to RSS. |

#### Defects reproduced in Stage 1 and corrected in Stage 3

1. Later terrain writes erased movement and projectile bits from an adjacent wall and the neighbouring footprint of a multi-tile object. The roof bit survived. Both lazy orders now produce the terrain-first result.
2. The loader inserted into `_loaded_squares` before reading. Missing or corrupt files and interrupted loads could suppress retries. Stage 3 records readiness last. The diagnostic retains `marked_without_completion` as a regression check.

### Stage 1A — Pack static scenery before Stage 2

**Checkpoint** — The [packed index](engine/map/zone_loc_map.py) and [regression tests](tests/test_zone_loc_map.py) are implemented. The Windows comparison for [6985e5d](https://github.com/MouldyToast/Python_RS/commit/6985e5df081c6bee63142aa01a62dcf8b119f17b) passed. No startup preload, parallelism, collision storage, water or raw cache changes.

#### Baseline and reconciliation

The owner ran [2900e2a](https://github.com/MouldyToast/Python_RS/commit/2900e2a0f57d571c8bc47c30256cdb593f7a5a0a) on Windows with Python 3.15.2, GIL disabled, cache 2796. All 2,963 static squares loaded with 427 empty scenery files. Group 25287 was the only non-map. There were no failures. Wall time was 46.849 s, including 17.269 s decoding terrain, 14.065 s applying it, 2.126 s decoding scenery and 11.537 s placing it. Working set grew from 35.88 MiB to 109.81 MiB after setup and 2,277.34 MiB retained. Peak was 2,277.59 MiB and private commit was 2,375.84 MiB. GC pauses totalled 1,912.534 ms with a maximum of 361.146 ms.

| Stage 1 measure | Expected comparison |
|---|---|
| 5,069,551 decoded minus 4,997,782 applied | 71,769 exclusions. All 71,769 were bridge filler resolving below ground. Missing definitions were zero. Stage 3 made any missing definition a load error. |
| 4,997,782 applied minus 4,997,024 unique keys | 758 repeated keys after plane resolution. Apply collision for every occurrence. Keep the last geometry at each (x, z, plane, ID) in first-key order. |
| 833,473 walls minus 833,276 unique wall keys | 197 repeated wall keys, already included in repeated placement keys. Preserve the last wall even when the latest geometry is a non-wall. |
| Other invariants | 2,536 scenery squares, 256,587 collision zones, 13,016,341 terrain writes, 63,934 definitions, 1,662 water bitsets. |

#### OpenRune comparison and Python design

[GameMapBuilder](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/or-cache/src/main/kotlin/dev/openrune/map/GameMapBuilder.kt) builds one primitive byte-to-int map per zone. [LocZoneKey](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/or-cache/src/main/kotlin/org/rsmod/game/loc/LocZoneKey.kt) packs 3 bits per tile axis and 2 for layer. [LocEntity](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/or-cache/src/main/kotlin/org/rsmod/game/loc/LocEntity.kt) uses 24 ID, 5 shape and 2 angle bits. [ZoneLocMap](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/or-cache/src/main/kotlin/org/rsmod/game/map/ZoneLocMap.kt) allows one entry per tile and layer. [LocZoneStorage](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/or-cache/src/main/kotlin/org/rsmod/game/map/LocZoneStorage.kt) separates map and spawned scenery.

Python_RS keeps ID-specific lookups. Across 46 selected cache squares, 58 later placements used a different ID on an occupied tile and layer. Eleven repeated keys changed geometry. A direct comparison against the Stage 1 loader matched all 150,918 indexed placements, 38,560 wall keys, iteration order, 6,062 collision zones and water bitsets. These are functional checks on a subset.

- Store one 64-bit record per unique key. It includes the 14-bit local coordinate with resolved plane, ID, latest shape and angle, and independent wall geometry. A temporary key-to-offset dictionary lasts one square. Each 8×8×1 zone references its records by 32-bit offsets. A second compact offset array preserves wall ordering. No permanent per-placement tuples or wall dictionaries are needed for cache data.
- `loc_angles` and `static_locs` are mutable views. Point reads inspect one zone, so lookup work depends on zone density. Runtime copies and furniture edits retain normal Python values. `LocWorld` uses the immutable source square for an unchanged key and the replacement object for edits, keeping delayed actions sensitive to identical-looking replacements. Dynamic swaps and expiry remain separate.
- Nearby stairs merge matching zone offsets in source order. House room and preview scans use zone enumeration. Stage 2 extends local reads to instances, the legacy wall fallback and Crondis. Global partner matching and bot discovery remain independent of instance creation and teardown.

#### Local comparison

The owner reran the offline probe on the same Windows build and cache 2796. All 2,963 eligible squares decoded with no failures. Placement counts and 256,587 collision zones matched. The 71,769 exclusions were all below ground, with zero missing definitions. The 758 repeated keys include 197 repeated wall keys. Across 176,899 scenery zones the packed payload measured 60.37 MiB, or 77.81 MiB including array capacity. These are overlapping structure measurements, separate from process memory.

| Windows measurement | Stage 1 | Stage 1A |
|---|---:|---:|
| Retained RSS | 2,277.34 MiB | 708.53 MiB |
| Peak RSS | 2,277.59 MiB | 708.78 MiB |
| Private commit | 2,375.84 MiB | 710.66 MiB |
| Sequential preparation | 46.849 s | 46.575 s |
| GC collections | 25 | 13 |
| Total GC pause | 1,912.53 ms | 301.85 ms |
| Maximum GC pause | 361.15 ms | 88.07 ms |
| Maximum square | 404.487 ms | 110.659 ms |

Retained RSS fell 68.9% (1.53 GiB). Leave collision storage, water and raw cache unchanged.

### Stage 2 — Bound instance work to the requested area

**Checkpoint** — [InstanceRegionManager](api/instances/instance_region.py) uses the [packed indexes](engine/map/zone_loc_map.py). Loading remained sequential and lazy through Stage 3.

- Whole squares enumerate the requested square in each view independently. This preserves distinct last-wall and last-placement values for repeated IDs. Copy static collision on the requested planes only, excluding actor occupancy.
- [OpenRune RegionRegistry](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/api/registry/src/main/kotlin/org/rsmod/api/registry/region/RegionRegistry.kt#L246-L343) reads the source zone, rotates terrain flags and rebuilds collision from translated locs. Python_RS reads each distinct source zone and plane once per allocation, reuses it for repeated templates and keeps empty house templates walkable. The destination coordinates are already materialised here, so only anchors shifted outside the rectangle need extra ownership records.
- Runtime keys belong to destination zone buckets. Release removes current entries on all four planes, including later furniture swaps. No second list of every copied loc is needed. A sequence number on runtime entries preserves ordering across zone and square boundaries for stairs and Crondis spear pairing. Only standalone dictionary fixtures use filtering in place of the production indexes.
- [OpenRune teardown](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/api/registry/src/main/kotlin/org/rsmod/api/registry/region/RegionRegistry.kt#L399-L477) clears border collision and registered zones. The previous Python rectangle could miss a rotated multi-tile anchor or the other side of a wall. Both normal free and partial-copy rollback now clear the slot, its isolated collision border, larger copied footprints and shifted anchors before reuse.
- Dynamic scenery, visual overlays and pending reverts have local indexes. A gate spanning multiple zones is discarded once. Persistent replay asks for one zone and keeps its delivery filter, including sailing root scenes. The existing transient event queue, ground item lifecycle and tick scheduler remain separate.

#### Functional checks

[Locality tests](tests/test_instance_scenery.py) reject global iteration of either production view. They cover unrelated loaded squares and live slots, repeated templates, all rotations and planes, terrain and projectile flags, runtime replacements, partial failures, oversized footprints, reuse, deck stairs, overlays, gate expiry and encounter ordering.

On Linux Python 3.12, 136 focused checks passed with 19 skips, and 72 selected cache-backed checks passed using a subset of cache 2796. Nine direct comparisons with the Stage 1A region manager matched ordered placements, walls, zone mappings and collision for Crondis, Zebak, the raft, skiff and sloop, and four rotations of a multi-plane template. After release the new manager restored the source indexes and collision in all nine cases.

Full Python discovery ran 2,373 tests with 201 skips. The only failures were two assertions in `StartupSourceTests.test_dump_and_spawn_precedence_and_missing_sources`, reproduced on the unmodified Stage 1A checkout. The test patches `config.__file__` while the fallback resolves from `PROJECT_ROOT`. No production launch, full-world load or performance run was performed here.

#### Windows acceptance before Stage 3

From the repository root on `rev243_pure_python` run

```powershell
git pull --ff-only origin rev243_pure_python
py -V:3.15t -m unittest tests.test_instance_scenery tests.test_zone_loc_map tests.test_instance_region tests.test_instance_swap
py -V:3.15t gc_probe.py web --cache cache
```

1. Enter and rebuild a house with rotated rooms and stairs. Change furniture and operate doors on multiple levels.
2. Swap raid rooms, including Crondis. Check wall clipping, projectile blocking and hazards.
3. Board and disembark a sloop. Check both deck zones and the surrounding root scene.
4. Leave, visit unrelated areas, then recreate instances. Check for stale geometry, collision, scenery changes or delayed reverts in reused slots.

The existing `py -V:3.15t gc_probe.py world --cache cache` remains the offline static comparison. It does not create instances. The owner confirmed Stage 2 is working.

### Stage 3 — Separate decoding, application and readiness

**Checkpoint** — Stage 3 retained [GameMapLoader](engine/map/map_loader.py) as the lazy coordinator until the Stage 4 startup migration. Decoding takes independent inputs as in [OpenRune GameMapDecoder](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/or-cache/src/main/kotlin/dev/openrune/map/GameMapDecoder.kt#L68-L179). All application remains sequential.

- [x] `read_map_buffer(mx, mz)` reads a single indexed archive 5 group. It checks the container, CRC, decompressed size and file table. `MapBuffer` holds only terrain and scenery. An unindexed hole, coordinates outside the static range or the 38-file non-map layout return no buffer. A missing indexed group or file is an error.
- [x] `decode_map(buffer)` needs neither the cache nor a loader. It returns a `DecodedMap` with tile flags, placements and any ground-plane water bitset. The decoder requires complete tiles, heights, scenery positions and terminators. It accepts the observed terrain trailer and both valid forms of empty scenery.
- [x] `apply_square(decoded)` stages terrain and scenery in a temporary collision map and packed square. Both use the same plane-1 bridge rule and skip negative planes. A coloured tile with zero flags allocates walkable ground. A completely absent zone still reads as -1.
- [x] `_complete_square` publishes packed views, water and collision before marking readiness. Failed reads, malformed inputs, missing definitions and interrupted construction leave the square retryable. `is_square_ready(mx, mz)` is independent of collision allocation. A neighbouring wall can allocate a zone before its own map arrives.

`load_square` returns true for a completed or already ready square, false for an absent or excluded square, and raises `MapDataError` for invalid indexed data. I/O exceptions propagate. `load_area` counts only new completions. The raw group cache and reference lifetime are unchanged. Restart after replacing corrupt files on disk so cached bytes and indexes are refreshed.

#### Order and ownership

The temporary collision map uses the existing zone lists. [CollisionFlagMap.merge_static](engine/routefinder/collision_map.py) transfers fresh zones and combines overlapping static masks with bitwise OR. Terrain can use `set` on private tiles without clearing adjacent scenery in live zones. Counted actor occupancy stays separate. The shared collision map and both live index objects retain their identity. No decoded tile grid or placement list is retained by the loader.

#### Functional evidence

- On Linux Python 3.12, 110 focused tests and 73 selected cache-backed tests passed. [Synthetic tests](tests/test_static_world.py) cover independent decode, malformed inputs, injected application and publication failures, retries and idempotence. [Cache 2796 edge tests](tests/test_cache_2796_maps.py) check groups 7534/7790 and 12850/12851 in both orders.
- Across 50 selected cache groups, both orders matched a terrain-first reference across all 6,355 collision zones. The former lazy path lost flags on 43 tiles in ascending order and 59 in descending order. The new path preserved the corresponding placement order, 155,435 placement keys, 39,601 wall entries and 29 water bitsets.
- Python discovery before adding the final cache-edge fixture ran 2,378 tests with 201 skips. Only the same two pre-existing startup-path assertions failed. The new cache-edge fixture passed separately. No full-world or performance runs were made here.

#### Windows Stage 3 baseline

The owner verified cache 2796 with 2,963 valid, decoded and ready squares. There were no failures, incomplete squares, premature completions or missing definitions. Counts matched Stage 1A. Sequential loading took 46.093 s, retained and peak RSS were both 707.95 MiB, private commit was 710.08 MiB, total GC pause was 292.94 ms and the slowest square took 107.182 ms.

### Stage 4 — Prepare the complete static world at startup

- [x] [GameServer._initialize](game_server.py) waits for [GameMapLoader.prepare_world](engine/map/map_loader.py) before publishing the loader, creating instances, spawning actors or starting network services. It follows OpenRune’s global terrain and scenery order, running both passes sequentially in ascending group order.
- [x] Verify the pinned archive references and group CRCs. Load shared definitions once. Apply all terrain to the fresh collision map. Hold encoded scenery, 4,096 bytes of plane-1 flags per nonempty square and final water bitsets between passes. Release each source as the second pass decodes and places one square. Merge scenery collision and publish packed indexes and readiness through the Stage 3 completion path.
- [x] Log progress every 500 entries and at each pass end. Log elapsed time and totals on success. Missing, malformed, unsupported or incomplete required groups prevent world readiness. Startup closes the cache and aborts, reporting up to ten group errors. Discard a failed loader and restart with repaired data.
- [x] Login and rebuilds, movement, teleport landings, climbing, sailing and construction use prepared data. Paired transitions search the sorted ID ranges of packed squares plus runtime edits. Bot discovery reads nearby zones. Full and rotated instance copies use Stage 2 local enumeration. Only standalone, unprepared loaders can still load partial instance templates.
- [x] Preserve the 104-tile build area, 16-tile margin, visibility and NPC resets, world-entity ride anchoring and rebuild packets. Runtime scenery and counted occupancy remain live.

#### Functional verification

[Synthetic coverage](tests/test_static_world.py) checks phase order, cross-square flags, bridge and water resolution, dynamic removal and replacement with an actor present, incomplete startup, cache cleanup and prepared instance reuse with cache access forbidden. On 50 selected cache 2796 squares, both passes matched the reverse-order Stage 3 path across 6,355 collision zones, 155,435 placement keys, 39,601 wall entries and 29 water bitsets. Prepared source copies and release matched the earlier region manager for Crondis, Zebak, all three boats and all four rotations of a multi-plane template.

#### Windows results for Stage 4

The owner ran [d70c89d](https://github.com/MouldyToast/Python_RS/commit/d70c89d1f4653c239dc17accaf19690930a956fd) with cache 2796 on Windows, revision 243, free-threaded CPython 3.15.2, GIL disabled.

| Measurement | Stage 3 | Stage 4 |
|---|---:|---:|
| World loading | 46.093 s | 45.286 s |
| Retained RSS | 707.95 MiB | 723.98 MiB |
| Peak RSS | 707.95 MiB | 724.29 MiB |
| Private commit | 710.08 MiB | 745.36 MiB |
| Terrain decode / apply | 17.543 / 13.551 s | 17.589 / 12.915 s |
| Scenery decode / apply | 2.007 / 11.270 s | 1.992 / 10.748 s |
| GC pause total / maximum | 292.94 / 87.96 ms | 264.50 / 85.32 ms |
| Maximum square | 107.182 ms | 115.909 ms |

Coverage matched Stage 3. Of 2,964 archive 5 groups, 2,963 were valid, decoded and ready. Group 25287 was the sole non-map. There were 427 empty scenery files, 256,587 collision zones, 13,016,341 applied terrain tiles, 5,069,551 decoded placements, 4,997,782 applied placements, 4,997,024 unique keys, 833,473 applied walls, 833,276 unique wall keys, 176,899 scenery zones and 1,662 water bitsets. `world_ready=1`. Failures, incomplete squares, malformed or unsupported groups, premature completions and missing definitions were all zero.

Over 154 ticks in 91.6 s, eight normal rebuilds peaked at 0.35 ms and one instance rebuild took 0.77 ms. Median/p95/p99 work was 5.00/10.80/25.50 ms. The first tick took the maximum 62.43 ms. The longest interval was 613.39 ms with none at or above 625 ms. There were no collections and `static map calls since first tick scan=0 square=0 terrain=0 tiles=0 locs=0 place=0`. This confirms the measured rebuilds avoided static loading. Specific destinations, gameplay scenarios and instance slot reuse still need individual confirmation.

### Stage 5 — Reduce retained collision memory

**Accepted.** Scenery was completed in Stage 1A. Leave the packed scenery indexes, raw cache admission (11.39 MiB payload), ground-plane water (0.81 MiB payload), GC settings and global preparation order unchanged.

#### Storage and access

- [OpenRune’s bundled rsmod CollisionFlagMap](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/engine/routefinder/src/main/kotlin/org/rsmod/routefinder/collision/CollisionFlagMap.kt) uses 256×256×4 nullable page references. Each allocated square/plane page has 64 nullable zone slots. Synchronized first allocation creates a zeroed `IntArray(64)`. Reads use the low three X bits plus the low three Z bits shifted by three. Missing pages or slots read as −1. Add uses OR starting at zero, remove uses AND with the inverted mask and skips absent zones. Deallocation clears the slot. Map-level `copyFrom` shares tile arrays.
- [GameMapDecoder](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/or-cache/src/main/kotlin/dev/openrune/map/GameMapDecoder.kt) writes terrain then applies loc flags. [LocRegistryNormal](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/api/registry/src/main/kotlin/org/rsmod/api/registry/loc/LocRegistryNormal.kt) and pathing entities edit the same map. [RegionRegistry](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/api/registry/src/main/kotlin/org/rsmod/api/registry/region/RegionRegistry.kt) rotates roof and blocked terrain, reapplies translated locs and releases region and border zones. [RouteFinding](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/engine/routefinder/src/main/kotlin/org/rsmod/routefinder/RouteFinding.kt) and StepValidator read masks directly through indexed access.
- [CollisionFlagMap](engine/routefinder/collision_map.py) keeps the sparse 11+11+2 bit zone dictionary, tile index, single-owner construction and independent instance copies. No production callers access the zone buffers directly. Ordinary zones copy a zeroed 64-element `array('I')`. JVM signed Int uses the sign bit for roofs. Python exposes positive `ROOF=0x80000000`, `LOC_ROUTE_BLOCKER=0x40000000` and a union of defined masks of `0xc03fffff`. Unsigned four-byte elements also preserve positive `0xffffffff`. Python array reads produce Python integers and writes convert and range-check them. The cost of these operations needs local testing.
- A missing read still returns −1 without allocation. Stage 4 removal on a missing zone computes `-1 & ~mask` and allocates the zone. An out-of-range write (including explicit −1) switches only that zone to a list until release. Merging preserves such masks in either direction. Unusual platforms without a four-byte unsigned int use lists. Ordinary AND, OR, XOR and masked inversion require no sign conversion. Occupancy stays separately counted and is excluded from static copies. No production benchmark switch or route algorithm changes.

#### Retention and estimates

Stage 4 increased retained RSS by 16.03 MiB, peak RSS by 16.34 MiB and private commit by 35.28 MiB. The terrain pass temporarily holds up to 2,536 × 4,096 bytes (9.91 MiB) of bridge data plus encoded scenery and water. Pending entries are popped before placement. Grids, placement tuples and position dictionaries are local. Staged maps transfer zones and clear their dictionaries. Only final water, packed placements, collision, definitions, readiness, archive metadata and budgeted raw cache references belong to the prepared loader. The probe releases hooks and partial timings, keeping numeric summaries and the live loader/cache.

In a synthetic four-square probe on both versions, weak references showed all four map buffers, terrain grids, pending records, placement lists and staged collision maps released after preparation. Only the live collision map remained among the tracked objects. No forced collection. This cannot attribute the Windows delta. Two-pass allocation order, allocator retention, diagnostic overhead and ordinary run variation remain possible. The reports do not establish a leak.

At 256,587 zones (16,421,568 positions), 64-bit Linux CPython 3.12 gives the illustrative shallow estimates below. Use the Windows probe for local sizes. These are overlapping object sizes and must never be added to RSS.

| Component | Stage 4 lists | Stage 5 ordinary arrays |
|---|---:|---:|
| Dictionary capacity and keys, estimated | 10.00 + 6.85 MiB | 10.00 + 6.85 MiB |
| Slots or packed payload | 125.29 MiB | 62.64 MiB |
| Zone headers | 13.70 MiB | 19.58 MiB |
| Zone containers including payload | 568 B each, 138.99 MiB | 336 B each, 82.22 MiB |
| Dictionary, keys and containers | 155.84 MiB | 99.07 MiB |

The estimated container saving is **56.77 MiB** before separate list mask integers. Many slots share zero and other cached integers. The probe samples at most 1,024 sorted zones, excludes cached integers and flag constants, deduplicates by identity and projects the remaining bytes. Other sharing across the sample boundary and nonuniform density limit this estimate. The 48 selected squares are not a representative world sample. Counted actor entries are reported separately. Capacity, allocator rounding and process residency vary by build.

#### Functional verification

[Storage tests](tests/test_collision_storage.py) compare list writes, complete snapshots, signed edge cases, occupancy, cross-square scenery, bridges, rotations, reuse, steps, sight lines and waypoint sequences. [Static world tests](tests/test_static_world.py) cover interruption and readiness. On 48 available cache 2796 groups, Stage 4 and the candidate matched all 6,198 zone keys and 396,672 masks, 74,376 movement checks, 6,198 line-of-sight checks, all four route outcomes, three four-plane square copies and four multi-plane rotations through release. See Windows acceptance below.

#### Windows acceptance for Stage 5

The owner accepted [e0f4487](https://github.com/MouldyToast/Python_RS/commit/e0f4487cf4966b44dfbe0294e8f8e6e490907fb2) on Windows with revision 243, cache 2796, CPython 3.15.2 and the GIL disabled. Retain packed collision. Retained RSS fell about 54% from Stage 4 and 85.4% from Stage 1.

| Measurement | Stage 4 | Stage 5 A | Stage 5 B |
|---|---:|---:|---:|
| World loading | 45.286 s | 45.592 s | 45.748 s |
| Retained RSS | 723.98 MiB | 331.78 MiB | 331.38 MiB |
| Peak RSS | 724.29 MiB | 331.78 MiB | 331.82 MiB |
| Private commit | 745.36 MiB | 387.76 MiB | 361.07 MiB |
| GC pause total | 264.50 ms | 154.52 ms | 140.81 ms |
| Maximum GC pause | 85.32 ms | 26.03 ms | 26.49 ms |
| Maximum square | 115.909 ms | 77.756 ms | 77.508 ms |

All Stage 4 coverage counts and zero-error checks above matched. Both runs reported readiness, 2,963 completed squares, 256,587 packed zones, zero list zones, 16,421,568 four-byte positions, 65,686,272 payload bytes, 86,213,232 zone container bytes and 59,528,184 estimated container bytes saved. Both produced the **Stage 5 sequential collision baseline** `c165cb6ea62c61baa8be185859dcca5564f9f10300a9dd022b72cc9c7d17328c`.

| Five-run workload | Median ms | Median operations/s |
|---|---:|---:|
| Read | 110.041 | 1,861,131.3 |
| Add/remove | 76.445 | 1,607,438.6 |
| Step size 1 | 56.720 | 722,145.1 |
| Step size 2 | 66.400 | 616,864.7 |
| Step size 3 | 84.599 | 484,168.2 |
| Short route | 43.584 | 4,588.8 |
| Long route | 55.460 | 144.2 |
| Blocked route | 100.891 | 29.7 |
| Alternative | 104.415 | 28.7 |

Short and long routes succeeded, the blocked destination failed and nearest fallback succeeded. The equivalent Stage 4 benchmark and full-world mask comparison were not run. Exact differences remain unknown. This does not block Stage 6.

Gameplay covered 102 ticks in 60.4 s. Median/p95/p99 work was 5.00/10.80/15.00 ms with a 61.44 ms first-tick maximum. Median/maximum intervals were 599.70/618.86 ms, none at or above 625 ms. Six normal rebuilds peaked at 0.30 ms and one instance rebuild took 0.75 ms. Zero GC collections and `static map calls since first tick scan=0 square=0 terrain=0 tiles=0 locs=0 place=0`.

### Stage 6 — Evaluate bounded parallel decoding

**Windows scaling verified.** Stage 5 spent 17.629 s decoding terrain, 12.998 s applying terrain, 1.932 s decoding scenery and 11.085 s applying scenery. Terrain accounted for about 67% of startup. The sequential control remains available for comparisons.

#### Ownership and ordering

[OpenRune GameMapDecoder](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/or-cache/src/main/kotlin/dev/openrune/map/GameMapDecoder.kt) reads cache buffers before dispatching decode work on `Dispatchers.Default` using Kotlin coroutines 1.10.2. Its tile and loc decoders use independent cursors. It waits for the complete terrain pass before loc placement. [GameMapBuilder](https://github.com/OpenRune/OpenRune-Server/blob/8e0825edbba63aa2921b8b854b81ba8c4d3b23aa/or-cache/src/main/kotlin/dev/openrune/map/GameMapBuilder.kt) uses a concurrent zone map and the collision map synchronizes first allocation. Python_RS preserves the global barrier with private results and ordered publication. It avoids keeping a world of decoded tuples or relying on concurrent read-modify-write operations on shared masks.

- [x] [GameMapLoader.prepare_world](engine/map/map_loader.py) with `workers=0` runs the direct sequential path. A positive integer up to 64 creates one standard-library thread pool for both passes. The server selects its production count at startup. The offline probe uses its own explicit `--workers` value.
- [x] Only the coordinator owns cache index and data handles, decompression, splitting, definition loading, pending inputs, live collision, indexes and readiness. Each job handles one square. At most twice the requested thread count can be outstanding, including completed results awaiting their turn. The Stage 4 inter-pass collection still holds encoded scenery, bridge columns and water, without decoded grids or placement lists.
- [x] Terrain workers decode and apply into private packed zones. The coordinator consumes futures in increasing group order and merges every terrain result before submitting scenery. Scenery workers read the preloaded definitions and build private packed indexes and collision. The coordinator uses the existing completion path for index registration, water, boundary OR merges and readiness. Occupancy remains separate.
- [x] Read, data and placement errors are reported in archive order and prevent world readiness. Unexpected exceptions and interrupts cancel queued jobs and join running workers. The pool is shut down before the loader becomes ready. Discard a failed loader. No gameplay loading or background pool survives startup.
- [x] Automate the worker sweep, full-world validation, repeat handling and consolidated diagnostics.
- [x] Compare sequential and threaded configurations on Windows and select a conservative production default.
- [x] Verify automatic selection and measured gameplay criteria on Windows.

#### Verification

[Threading tests](tests/test_parallel_world.py) force later squares to finish first, check the admission bound and cache owner, compare ordered output and check bridge lowering, duplicate keys, water, occupancy and cross-square collision. Failure cases include missing inputs, malformed terrain and scenery, missing definitions, interruption, failed publication and altered collision digests.

On a 48-group cache 2796 subset, the unchanged Stage 5 loader matched 0, 1, 2, 4 and 8 workers and a repeated 4-worker run. All 6,198 zones and 396,672 masks, 151,531 placement keys, 39,436 wall entries, packed record and offset order and 27 water bitsets matched. A further 74,376 movement and 6,198 sight checks matched for the repeated four-worker build. These functional checks used GIL-enabled Linux CPython 3.12. They establish neither Windows throughput nor full-world equivalence.

#### First four-worker Windows result

**Retain the parallel architecture.** The owner ran [4d768e8](https://github.com/MouldyToast/Python_RS/commit/4d768e87f336652295486ecb9cb8a53591e359c3) using free-threaded CPython 3.15.2, GIL disabled, revision 243, cache 2796 and 12 logical CPUs. Four workers reduced elapsed preparation by 59.65% (2.48×) against the two-run Stage 5 average. Retained RSS increased by 9.46 MiB and peak RSS by 19.86 MiB. The separate scaling comparison follows below.

| Measurement | Stage 5 average | Stage 6, four workers |
|---|---:|---:|
| World loading | 45.670 s | 18.427 s |
| Terrain pass | 30.999 s | 12.521 s |
| Scenery pass | 13.597 s | 4.996 s |
| Retained RSS | 331.58 MiB | 341.04 MiB |
| Peak RSS | 331.80 MiB | 351.66 MiB |
| Private commit | 374.42 MiB | 384.49 MiB |
| GC collections | 12 | 12 |
| Total GC pause | 147.66 ms | 231.95 ms |
| Maximum pause | 26.26 ms | 41.49 ms |

The outstanding job limit and observed maximum were both eight. Stage 6 pass times include reporting. The earlier Stage 5 pass counters excluded checks. Worker and coordinator intervals overlap, so use wall time to assess speedup.

| Phase | Jobs per thread (2,963 total) | Busy | CPU | Merge | Publication | Wait |
|---|---|---:|---:|---:|---:|---:|
| Terrain | 733, 736, 744, 750 | 99.5% | 95.5% | 118.228 ms | — | 11,637.939 ms |
| Scenery | 724, 736, 742, 761 | 81.6% | 74.4% | 746.495 ms | 21.233 ms | 4,003.502 ms |

All comparable Stage 5 coverage counts matched, including 2,963 ready squares, 63,934 definitions, 256,587 packed zones, zero list zones, 16,421,568 positions, 13,016,341 applied tiles, 5,069,551 decoded placements, 4,997,782 applications, 4,997,024 unique keys, 833,473 walls, 833,276 unique wall keys, 176,899 scenery zones and 1,662 water bitsets. Readiness and the Stage 5 collision check both passed with zero failures, incomplete squares, missing definitions, malformed groups or premature completions.

| SHA-256 | Four-worker value | Verification |
|---|---|---|
| Collision | `c165cb6ea62c61baa8be185859dcca5564f9f10300a9dd022b72cc9c7d17328c` | Matches Stage 5 |
| Scenery | `6322405a9c9071c41430033dda2cfb6da185d0acae6585fbc980cf58ba753e6c` | Stage 6 sweep confirmed sequential equivalence |
| Water | `48472478e0012fe24c736d81a1a6a9b3294626bee826b2f3cf1263879d91ed96` | Stage 6 sweep confirmed sequential equivalence |

#### Automated scaling comparison

To reproduce the sweep, run from the project root. The probe prints the path to one `rsprox-py/logs/gc-world-compare-*.txt` report.

```powershell
py -V:3.15t gc_probe.py world --cache cache --compare-workers
```

- [gc_probe.py](gc_probe.py) launches **0, 1, 2, 4, 6, 8 and 12** workers one process at a time with the same executable, GIL mode and absolute cache directory. Zero is direct sequential preparation. One exercises the thread pool. Each child discards the per-square text table and returns the ordinary diagnostic summary and unrounded metrics. The parent records run order, process IDs, progress, any differences and two comparison tables in one file.
- The first control must pass the revision 243/cache 2796 full-world checks and match the accepted collision, scenery and water hashes. Every subsequent run must reproduce all control coverage counts, readiness and all three hashes. Failures, incomplete squares, an exceeded job bound or missing Windows metrics invalidate a run. A bad first control stops the comparison. A later bad control suppresses ranking. Any invalid run gives a nonzero exit status and excludes its entire worker count. Ctrl+C keeps the partial report.
- For close results, append `--repeat 3` to the same command. Each repeat reverses the previous order. Ranking uses median preparation wall time and speedup uses the same invocation's sequential median. Memory, GC and phase columns show medians of individual measurements, including each run's maximum GC pause. Outstanding jobs use the largest observation. The terminal reports retained and peak RSS deltas against sequential and seconds saved per extra worker between adjacent valid counts. Smaller positive savings indicate diminishing returns.
- Wall time excludes interpreter startup and post-load hashing. Worker busy and CPU percentages divide summed job wall time and thread CPU time by configured workers × pass duration, including diagnostic checks inside jobs. Coordinator wait includes retrieving the next ordered result. Read, unpack, split, wait, merge and publication overlap worker activity. Do not add them to elapsed time. Keep background load stable and allow for filesystem cache warmth.
- [Comparison tests](tests/test_worker_comparison.py) exercise seven child interpreters on a tiny disk fixture, failed preparation, changed counts and hashes, medians, invalid repeats, interruption and report consolidation. Individual `--workers N` and `--collision-runs N` diagnostics remain available separately.

#### Windows scaling results and production choice

The owner ran [1cf4c69](https://github.com/MouldyToast/Python_RS/commit/1cf4c69786e5b583ff7b62c8910a4c1f7f8eafaa) once per count on Windows CPython 3.15.2, GIL disabled, 12 logical CPUs, revision 243 and cache 2796. All seven configurations passed readiness, coverage, zero-error and full collision, scenery and water hash comparisons. The collision hash also matched Stage 5.

| Workers | World preparation | Speedup vs Stage 6 sequential | Result |
|---:|---:|---:|---|
| 0 | 45.384 s | 1.00× | PASS |
| 1 | 45.928 s | 0.99× | PASS |
| 2 | 25.017 s | 1.81× | PASS |
| **4** | **15.340 s** | **2.96×** | **PASS** |
| 6 | 13.353 s | 3.40× | PASS |
| 8 | 13.205 s | 3.44× | PASS |
| 12 | 15.396 s | 2.95× | PASS |

Two to four workers saved 9.677 s. Four to six saved 1.987 s and six to eight saved 0.148 s. Twelve took 2.191 s longer than eight. The fastest observed run used eight workers, retaining 354.39 MiB RSS (+21.39 MiB versus this sweep's control) and peaking at 369.20 MiB (+36.01 MiB). One run per count cannot establish how repeatable the small six-to-eight difference is.

**Cap automatic selection at four.** On this machine four workers reduced loading time by 66.41% against the 45.670 s Stage 5 average. The cap trades 2.135 s against the fastest observed run for a smaller thread pool and at most eight outstanding jobs. The earlier 18.427 s four-worker run measured memory separately. Other machines can have different tradeoffs.

- [GameServer](game_server.py) resolves the [optional override](README.md#static-world-startup) once, before preparation. Explicit integers from 0 to 64 take precedence, including zero for sequential loading. Invalid values fail startup.
- Without an override, an enabled or undetectable GIL selects zero. Otherwise use `os.process_cpu_count()`, falling back to `os.cpu_count()` only when the process API is absent. Unknown capacity or at most one CPU selects zero. Higher counts select `min(4, available_logical_cpus)`.
- No startup benchmarking. The loader joins the pool before readiness and before handing the map to instances, scripts, network listeners or ticks. The [startup tests](tests/test_parallel_world.py) exercise both selection modes, invalid values, the handoff and diagnostic output using a small disk fixture.

#### Integrated gameplay accepted

The owner ran `py -V:3.15t gc_probe.py web --cache cache` on Windows CPython 3.15.2 with the GIL disabled, revision 243 and cache 2796. The report confirmed `Static world preparation workers=4 source=automatic`. Accept the measured Stage 6 criteria and the automatic production configuration. Individual manual gameplay scenarios remain unconfirmed unless separately reported.

| Gameplay measurement | Stage 5 | Stage 6 |
|---|---:|---:|
| Duration | 60.4 s | 91.6 s |
| Ticks | 102 | 154 |
| Median work | 5.00 ms | 5.10 ms |
| P95 work | 10.80 ms | 11.00 ms |
| P99 work | 15.00 ms | 26.30 ms |
| Maximum work | 61.44 ms | 64.79 ms |
| Median interval | 599.70 ms | 599.50 ms |
| Maximum interval | 618.86 ms | 631.50 ms |
| Intervals ≥625 ms | 0 | 1 |
| Maximum route work | 7.28 ms | 5.66 ms |
| Maximum normal rebuild | 0.30 ms | 0.40 ms |
| Instance rebuild | 0.75 ms | 0.78 ms |
| Maximum instance creation | 5.89 ms | 5.79 ms |
| GC collections / pauses | 0 / 0 ms | 0 / 0 ms |

Eight normal jump rebuilds, one other normal rebuild, one instance rebuild and five jumps without a rebuild occurred. Throughout gameplay the probe reported `static map calls since first tick scan=0 square=0 terrain=0 tiles=0 locs=0 place=0`.

Monitor tick tails in future runs. Tick 1 spent 64.79 ms mainly in NPC processing and cleanup. Tick 19 spent 26.30 ms including 19.50 ms in player packet processing. Tick 5 had a 631.50 ms interval without GC overlap. These observations do not establish a regression or justify tick-loop work.

### Stage 7 optimisation history

Stages 7A–7D below describe the historical controls, comparison methods and decisions. The comparisons were retired after Stage 7E. For the final results, see [Stage 7E](#stage-7e--production-accepted).

### Stage 7A — Terrain processing

**Accepted.** [60db2fc](https://github.com/MouldyToast/Python_RS/commit/60db2fcb48ecb8fee7a939b056273a1b37991292) is the Stage 6 reference. The four-worker sweep took 15.340 s. The independent 18.427 s run retained 341.04 MiB and peaked at 351.66 MiB. Its terrain pass took 12.521 s with workers 99.5% busy and 95.5% CPU utilisation. Stage 5 sequential decoding and application cost 17.629 s and 12.998 s respectively. The comparison used fresh Stage 6 controls.

#### Reference and scope

[OpenRune GameMapDecoder](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/or-cache/src/main/kotlin/dev/openrune/map/GameMapDecoder.kt) uses the [InlineByteBuf](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/or-cache/src/main/kotlin/dev/openrune/map/util/InlineByteBuf.kt) overload of [MapTileDecoder](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/or-cache/src/main/kotlin/dev/openrune/map/tile/MapTileDecoder.kt). [MapTileSimpleDefinition](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/or-cache/src/main/kotlin/dev/openrune/map/tile/MapTileDefinition.kt) ORs flags into one byte per tile in level, x, z order. The decoder waits for terrain before placing scenery. Its [CollisionFlagMap](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/engine/routefinder/src/main/kotlin/org/rsmod/routefinder/collision/CollisionFlagMap.kt) allocates zones on first write, including zero masks. Only plane 1 controls bridge lowering for all four planes. Discard negative resolved levels.

Python_RS already uses a flat bytearray. Keep revision 243 unsigned opcodes, signed overlay IDs, strict truncation errors and ground water classification. Keep the two passes separate so the complete bridge plane is available before ground collision. Keep pending scenery, cache ownership, packed storage, bounded scheduling, failure handling, ordered merges and gameplay unchanged.

#### Isolated candidates

[Production terrain](engine/map/terrain.py) uses both changes. The historical probe installed identical timing hooks after selecting each implementation. No server switch or benchmark runs at startup.

| Variant | Decode | Application |
|---|---|---|
| `stage6` | Accepted | Accepted |
| `decode` | Flat cursor and flag accumulation | Accepted |
| `apply` | Accepted | Zone-local writes |
| `both` | Flat cursor and flag accumulation | Zone-local writes |

- Decode traverses the 16,384 packed indexes once, reads big-endian opcodes directly, combines rule bits locally and writes flags at most once per tile. Only ground tiles with a nonzero final overlay require a water predicate. A later zero overlay preserves accumulated colour.
- Application reads the plane-1 view by local index. Two immutable 4,096-byte tables map that index to a zone and its collision slot. Temporary references for current and lower planes avoid repeated dictionary lookups. A first nonempty tile allocates its resolved zone, even when its mask is zero. Existing zones are reused. Tile writes retain assignment semantics and the coordinator retains the cross-square OR merge.

[Terrain tests](tests/test_terrain.py) cover flag combinations, one-byte heights, water edges, repeated overlays, truncation, bridge columns, plane transitions, zone boundaries, existing collision, occupancy, failure and restoration. [Comparison tests](tests/test_worker_comparison.py) cover one report, isolated processes, matching controls, repeats and invalid data. A functional Linux CPython 3.12 check on 48 cache-2796 squares matched all 786,432 tile bytes and ground water. All eight scenarios matched 6,198 ordered zones with 396,672 masks, 151,531 placement keys, 39,436 wall keys, packed records and offsets, 27 water bitsets and square readiness.

#### Windows results and acceptance

The owner ran the historical terrain comparison on Windows CPython 3.15.2, GIL disabled, 12 logical CPUs, revision 243 and cache 2796. All eight runs passed coverage, readiness and the three accepted full-world hashes.

| Workers | Variant | World s | Terrain s | Scenery s | RSS MiB | Peak MiB | Private MiB | GC total / max ms |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | Stage 6 | 45.391 | 30.927 | 13.932 | 333.39 | 333.77 | 360.57 | 154.891 / 26.624 |
| 0 | Decode | 37.993 | 23.467 | 14.028 | 333.33 | 333.77 | 360.52 | 146.174 / 26.443 |
| 0 | Apply | 35.421 | 20.914 | 14.002 | 333.57 | 334.45 | 360.46 | 144.644 / 26.468 |
| 0 | Both | 28.060 | 13.554 | 13.997 | 334.18 | 334.35 | 361.22 | 147.612 / 27.032 |
| 4 | Stage 6 | 15.684 | 10.536 | 4.628 | 343.40 | 354.34 | 356.39 | 193.490 / 37.128 |
| 4 | Decode | 11.254 | 6.143 | 4.615 | 343.51 | 354.82 | 387.32 | 183.604 / 33.885 |
| 4 | Apply | 13.641 | 8.563 | 4.573 | 343.06 | 352.59 | 387.93 | 169.290 / 29.628 |
| 4 | Both | 9.211 | 4.050 | 4.654 | 341.06 | 354.75 | 384.74 | 166.101 / 32.507 |

Both changes together reduced sequential preparation by 38.18% and four-worker preparation by 41.27% (6.473 s). Four-worker terrain time fell about 61.56%. Retained RSS fell 2.34 MiB and peak rose 0.41 MiB. Private commit rose 28.35 MiB. Monitor that separately in later comparisons. This single observation does not establish a leak. Each run recorded 12 GC collections.

- [x] Promote both changes together. Use the same production functions for sequential startup, worker jobs and partial-square tools. Keep the four-worker cap.

### Stage 7B — Scenery application

**Accepted and promoted.** [ec733ea](https://github.com/MouldyToast/Python_RS/commit/ec733ea7cd1d48a7a4dbfb9cc1e18288663ac87c) was the production control. At four workers, scenery took 4.654 s of 9.211 s wall time versus 4.050 s for terrain. Workers spent an aggregate 2.094 s decoding scenery and 12.621 s applying placements. Busy time was 81.9% and CPU utilisation was 73.9%. The coordinator spent 644.687 ms merging scenery collision and 17.025 ms publishing. These measurements overlap. Keep merging and publication unchanged.

#### Reference and scope

[OpenRune MapLocListDecoder](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/or-cache/src/main/kotlin/dev/openrune/map/loc/MapLocListDecoder.kt) reads increasing object IDs, then coordinate deltas within each ID. [GameMapDecoder.putLocs](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/or-cache/src/main/kotlin/dev/openrune/map/GameMapDecoder.kt) lowers columns from plane 1, resolves definitions, writes zone geometry and applies collision per placement through [CollisionFlagMapExtensions](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/or-cache/src/main/kotlin/org/rsmod/game/map/collision/CollisionFlagMapExtensions.kt). [LocRegistry](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/registry/src/main/kotlin/org/rsmod/api/registry/loc/LocRegistry.kt) delegates runtime changes to normal and region registries. Preserve Python_RS's separate last-wall and last-general records, multiple IDs per tile, and missing-definition checks before bridge exclusions.

A structural check of 48 cache-2796 squares found 152,817 decoded placements in 7,686 consecutive ID runs. Of 50,658 blocking footprints, 45,411 were one tile and 45,942 blocked projectiles. These counts motivate testing the application loop first. Keep the decoder's tuple list and the diagnostic coverage traversal identical across cases. Packing or streaming that input would also change how the probe counts skips and times the two phases.

Production uses the combined case. It binds [the placement loop](engine/map/map_loader.py) for sequential, worker and partial-square callers, uses [static additions](engine/routefinder/loc_collision.py) derived from the existing wall rules and updates [packed records](engine/map/zone_loc_map.py). LocWorld, boat scenes and instances still use reversible `toggle_loc`.

| Variant | Change relative to the Stage 7A control |
|---|---|
| `stage7a` | Previous placement loop, collision and packed records |
| `definitions` | Reuse the definition and its five collision fields over consecutive IDs. Resolve bridge flags directly and bind the placement calls locally. Count every missing placement. |
| `collision` | Combine movement, projectile and route bits per footprint tile. Use direct single-tile writes and derive wall offsets from the existing directional rules. Apply every placement before coalescing lookup keys. |
| `index` | Use one dictionary insertion or lookup per key and one initial packed record write. Preserve order and independent wall offsets, including nonconsecutive duplicates. |
| `combined` | Apply all three changes together. |

#### Functional checks

- [x] All ten variants and worker-count combinations matched the Stage 7A control on the same 48-square subset, including all 6,198 ordered collision zones, 396,672 masks, 151,531 placement keys, 39,436 wall keys, packed records, offsets, readiness and 27 water bitsets.
- [x] [Scenery tests](tests/test_scenery_application.py) compare 64 shapes, four angles, blocking combinations, rectangular footprints, boundary walls, bridge lowering, repeated keys, malformed files, missing definitions, occupancy, runtime edits, rotated rooms and reuse. [Diagnostic tests](tests/test_worker_comparison.py) exercise fresh children, consolidated reporting, rejected runs and repeat ordering.
- [x] Accept all three changes in production. The original loader and all five comparison modes matched again after promotion on the 48-square subset at both worker counts.

#### Windows comparison and acceptance

The owner ran the historical scenery application comparison at [ea006ae](https://github.com/MouldyToast/Python_RS/commit/ea006ae23be451b9005a6b98ce1edb53677e40d5) on Windows CPython 3.15.2, GIL disabled, 12 logical CPUs, revision 243 and cache 2796. All ten runs passed the coverage checks and all three Stage 6 hashes above. Each recorded 12 collections and a maximum of zero or eight outstanding jobs respectively. Savings use unrounded times at the same worker count. Scenery decode and application are aggregate exclusive milliseconds.

| Workers | Variant | World s | Saved s | Terrain s | Scenery s | Scenery saved s | Decode ms | Apply ms | RSS MiB | Peak MiB | Private MiB | GC total / max ms |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | stage7a | 28.218 | +0.000 | 13.727 | 13.941 | +0.000 | 1892.31 | 10895.80 | 334.13 | 334.13 | 361.36 | 150.996 / 26.706 |
| 0 | definitions | 26.303 | +1.915 | 13.425 | 12.372 | +1.569 | 1893.65 | 9331.43 | 333.48 | 333.67 | 360.77 | 144.346 / 26.965 |
| 0 | collision | 25.350 | +2.868 | 13.435 | 11.411 | +2.530 | 1888.98 | 8376.77 | 333.78 | 334.09 | 360.64 | 143.931 / 26.808 |
| 0 | index | 27.173 | +1.045 | 13.413 | 13.248 | +0.693 | 1895.37 | 10207.00 | 334.49 | 334.49 | 333.02 | 145.404 / 26.911 |
| 0 | combined | 23.170 | +5.047 | 13.391 | 9.283 | +4.658 | 1881.66 | 6263.27 | 333.92 | 334.11 | 361.21 | 144.888 / 27.087 |
| 4 | stage7a | 9.200 | +0.000 | 4.058 | 4.637 | +0.000 | 2117.44 | 12567.62 | 343.40 | 354.34 | 357.74 | 169.318 / 41.924 |
| 4 | definitions | 8.449 | +0.751 | 4.051 | 3.896 | +0.741 | 2086.50 | 9930.92 | 345.98 | 358.21 | 357.57 | 158.776 / 35.143 |
| 4 | collision | 8.476 | +0.724 | 3.987 | 3.982 | +0.655 | 2104.12 | 10519.20 | 345.74 | 357.24 | 389.30 | 179.559 / 30.128 |
| 4 | index | 8.964 | +0.236 | 4.059 | 4.395 | +0.242 | 2099.05 | 11792.06 | 344.80 | 357.21 | 358.37 | 198.045 / 36.075 |
| 4 | combined | 7.540 | +1.660 | 4.091 | 2.947 | +1.690 | 2095.28 | 6809.34 | 343.95 | 353.98 | 378.66 | 185.740 / 33.249 |

Sequential terrain writes directly, with zero wait, merge and publication time. Coordinator work overlaps parallel jobs. Neither worker sums nor merge savings can be added to elapsed pass times.

| Workers | Variant | Pass | Busy % | CPU % | Wait ms | Merge ms | Publish ms |
|---:|---|---|---:|---:|---:|---:|---:|
| 0 | stage7a | scenery | - | - | 0.000 | 566.403 | 14.171 |
| 0 | definitions | scenery | - | - | 0.000 | 564.468 | 13.988 |
| 0 | collision | scenery | - | - | 0.000 | 562.299 | 14.019 |
| 0 | index | scenery | - | - | 0.000 | 562.116 | 14.077 |
| 0 | combined | scenery | - | - | 0.000 | 561.588 | 13.782 |
| 4 | stage7a | terrain | 99.4 | 97.5 | 3503.363 | 78.476 | 0.000 |
| 4 | stage7a | scenery | 81.9 | 76.0 | 3773.973 | 651.570 | 16.805 |
| 4 | definitions | terrain | 99.4 | 97.3 | 3478.050 | 78.295 | 0.000 |
| 4 | definitions | scenery | 80.3 | 73.8 | 3048.410 | 639.658 | 16.605 |
| 4 | collision | terrain | 99.3 | 97.4 | 3433.976 | 78.681 | 0.000 |
| 4 | collision | scenery | 82.4 | 73.8 | 3124.876 | 647.895 | 17.007 |
| 4 | index | terrain | 99.1 | 97.6 | 3513.635 | 78.131 | 0.000 |
| 4 | index | scenery | 81.9 | 73.9 | 3536.668 | 649.882 | 16.980 |
| 4 | combined | terrain | 99.2 | 97.3 | 3524.471 | 80.266 | 0.000 |
| 4 | combined | scenery | 79.8 | 72.1 | 2095.022 | 642.770 | 16.499 |

Combined preparation fell 17.89% sequentially and 18.04% at four workers (1.660 s). Four-worker scenery fell 36.45% and aggregate application fell 45.82%. Against the Stage 5 sequential average of 45.670 s, 7.540 s is about 6.06× faster (83.49% less time).

Four-worker retained RSS rose 0.55 MiB and peak fell 0.36 MiB. Monitor private commit (357.74 to 378.66 MiB), total GC pauses (169.318 to 185.740 ms) and maximum pause (41.924 to 33.249 ms). One run per case cannot establish a leak or sustained GC regression.

### Stage 7C — Coordinator collision merging

**Control** — [07dceac62f35239f9e5793d27009646f68c669c8](https://github.com/MouldyToast/Python_RS/commit/07dceac62f35239f9e5793d27009646f68c669c8) is the clean Stage 7B production reference. The observed four-worker pass merges sum to 723.036 ms from the rounded phase values. The report's unrounded aggregate displays 723.037 ms. Neither is a forecast of recoverable elapsed time.

#### Ownership and reference

- [OpenRune GameMapDecoder](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/or-cache/src/main/kotlin/dev/openrune/map/GameMapDecoder.kt) reads buffers first, awaits parallel decodes and all terrain writes, then applies locations before publishing built zones. The pinned or-cache build uses OR2 FileStore 3.0.9, Kotlin coroutines 1.10.2 and fastutil 8.5.16. GameMapBuilder uses concurrent zone lookup and primitive byte-to-int layer maps. CollisionFlagMapExtensions applies rotated footprints and directional walls to a shared mask map.
- [OpenRune CollisionFlagMap](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/engine/routefinder/src/main/kotlin/org/rsmod/routefinder/collision/CollisionFlagMap.kt) synchronises first allocation of 64-slot pages and zeroed 64-tile arrays. Missing reads return −1. Its copyFrom shares tile arrays. Keep the terrain barrier and allocation semantics here. Synchronising allocation alone cannot protect Python read-modify-write operations against concurrent cross-square contributions.
- [GameMapLoader](engine/map/map_loader.py) owns reads, bounded submission and ordered publication. Sequential terrain writes directly. Threaded terrain returns a private map from `_build_terrain` for `_prepare_terrain`. Threaded scenery returns a second private map from `_build_scenery`. Sequential scenery creates it in `_prepare_scenery`. Partial tools stage both passes together. All scenery paths reach `_complete_square`, which registers packed views and water, merges, then marks the square ready. Failed publication rolls back those registrations. Any required failure blocks world readiness and the pool shuts down before handoff.
- [merge_static](engine/routefinder/collision_map.py) transfers new buffers, including allocated zero zones, and ORs existing flags into the incoming buffer before a single dictionary update. An existing list forces list promotion. Only the staging dictionary is cleared. Occupancy stays independent. Transfer the incoming buffer by identity except when list promotion is required. Leave replaced live buffers untouched and finish computing all overlaps before publication.

#### Candidate selection

A structural observation on 48 cache-2796 squares found 4,723 fresh terrain zones and no terrain overlap. Scenery transferred 1,475 fresh zones and overlapped 3,710, including 1,549 entirely zero existing zones. Of 237,440 overlapping slots, 60,914 existing and 91,991 incoming masks were nonzero, 115,045 had two zeros and all 91,991 nonzero incoming masks changed the result. Only 649 incoming overlap zones had at most eight nonzero slots. This subset is not a world estimate.

Test disjoint batches, skipping existing zero masks and whole-buffer OR independently, then test combinations. Tracking touched incoming tiles would add per-placement worker updates, allocation, retention across queued results and cleanup. It would still require carrying existing-only flags into the incoming buffer or copying live data. Keep workers and temporary representations unchanged. Collect full-world counts separately, verify equivalence and await Windows measurements.

#### Offline cases and comparison

The probe installed merge candidates only in isolated comparison processes before attaching the common timing hooks. Server startup and gameplay used Stage 7B with the existing automatic four-worker cap and explicit overrides. No worker writes to live collision.

| Case | Operation under test |
|---|---|
| `stage7b` | Original Stage 7B merge. Transfer new zones and iterate all 64 existing masks on overlap. |
| `skip_zero` | Skip scalar writes where the existing mask is zero. A zero incoming mask still needs existing flags. |
| `packed` | Treat two packed zones as equal-length byte sequences. OR two unsigned integers and write exactly the original byte length back through a view of the incoming array. Matching byte order on both conversions preserves every bit and bitwise OR cannot carry into adjacent tiles. Use scalar Python OR for any list overlap. |
| `packed_zero` | After reading the existing packed zone, skip conversion of the incoming zone and the write if the entire existing zone is zero. |
| `disjoint` | Test the batch keys for overlap before transfer. Update and clear directly on disjoint batches. Fall back to Stage 7B for mixed batches, including cross-square contributions. |
| `merge_all` | Combine the disjoint batch test with `packed_zero` on mixed batches. |

Each round runs six cases at zero and four workers in fresh children with the same interpreter, GIL mode, absolute cache directory and instrumentation. Append `--repeat 3` to reverse the second round and return to forward order for the third. The initial sequential control must pass the revision-243 baseline, including all three exact SHA-256 values recorded above. Every subsequent child must match every control count and hash. Any invalid repeat excludes that case at its worker count. An invalid matching control prevents ranking for that count. Differences appear in the report and failures give a nonzero exit status.

Rank by median world preparation time against the same worker count's control. The combined merge statistic takes the median of per-run terrain plus scenery merge times. Report worker busy and CPU percentages, coordinator waits and publication separately. Check elapsed savings alongside retained and peak RSS, private commit and GC. Faster merges can coincide with slower loading.

After all timed rounds, one additional four-worker Stage 7B child inspects inputs before each merge. It validates the same coverage and hashes and reports counts only. Sequential terrain bypasses merging. The two modes submit equivalent scenery in archive order. Densities and changes use overlapping slots only. Redundant means the incoming mask adds no flags to the live mask. Redundant nonzero excludes zero inputs. Disjoint batches include empty batches. New zones and their nonzero masks are counted separately.

#### Functional verification and next action

- [x] On Linux CPython 3.12.16 with the GIL enabled, production Stage 7B and all 12 timed case configurations matched the saved pre-promotion snapshot on 48 cache-2796 squares. Compared all 6,198 ordered collision zones (396,672 masks), packed records, wall and zone offsets, 151,531 placement keys, 39,436 wall keys, 27 water bitsets and readiness. The structural child reproduced the independent counts above.
- [x] [Collision cases](tests/test_collision_merge.py) check signed, wide and unsigned masks, buffer identity and independent occupancy, interruptions, missing readiness, cross-boundary geometry and rotated reuse. [Scheduling tests](tests/test_parallel_world.py) force out-of-order completion. The historical comparison ran 13 real children on a tiny disk fixture to check validation, repeat order, rankings and reporting.
- [x] Stage 7B passed 94 focused tests. Stage 7C passed 105. Both passed 389 Node tests. Python discovery ran 2,429 then 2,440 tests with 202 skips each. The same two dump-path precedence assertions in `StartupSourceTests` failed at both stages and on the untouched baseline. With only a subset available, the complete-cache launcher could not run. Node verification and Python discovery ran separately. Full-world performance and gameplay remain local Windows checks.
- [x] Windows comparison complete. Promote only `packed_zero` in [CollisionFlagMap.merge_static](engine/routefinder/collision_map.py).

#### Windows acceptance

The owner ran the historical collision merge comparison on Windows free-threaded CPython 3.15.2, GIL disabled, 12 logical CPUs, revision 243 and cache 2796 at [c5a1dd3](https://github.com/MouldyToast/Python_RS/commit/c5a1dd34e3757fcdab8b60c401f5fa373e7b6e35). All twelve timed runs and the separate structural pass matched the full coverage baseline and all three hashes. Each timed run recorded 12 collections.

| Workers | Variant | World s | Terrain s | Scenery s | Combined merge ms | RSS MiB | Peak MiB | Private MiB | GC total / max ms |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | stage7b | 23.763 | 13.983 | 9.253 | 569.185 | 334.29 | 334.48 | 360.70 | 151.112 / 26.687 |
| 0 | skip_zero | 22.995 | 13.487 | 9.013 | 404.367 | 334.52 | 334.83 | 361.11 | 143.226 / 26.593 |
| 0 | packed | 22.994 | 13.705 | 8.795 | 189.559 | 334.46 | 334.64 | 361.15 | 142.934 / 27.424 |
| 0 | packed_zero | 22.691 | 13.447 | 8.748 | 159.700 | 334.07 | 334.50 | 360.45 | 143.705 / 28.166 |
| 0 | disjoint | 23.290 | 13.597 | 9.201 | 563.015 | 334.53 | 334.97 | 360.97 | 141.601 / 26.466 |
| 0 | merge_all | 22.693 | 13.416 | 8.774 | 160.930 | 334.64 | 334.64 | 360.95 | 141.811 / 26.561 |
| 4 | stage7b | 7.558 | 4.147 | 2.913 | 723.699 | 347.79 | 359.35 | 389.50 | 174.427 / 31.693 |
| 4 | skip_zero | 7.487 | 4.108 | 2.879 | 548.631 | 344.51 | 354.02 | 358.01 | 194.311 / 36.958 |
| 4 | packed | 7.451 | 4.143 | 2.805 | 319.640 | 343.45 | 356.96 | 386.75 | 187.865 / 37.888 |
| 4 | packed_zero | 7.347 | 4.048 | 2.797 | 288.451 | 345.63 | 358.51 | 386.48 | 191.441 / 37.149 |
| 4 | disjoint | 7.434 | 4.034 | 2.897 | 705.891 | 346.42 | 357.53 | 379.21 | 187.652 / 38.636 |
| 4 | merge_all | 7.349 | 4.053 | 2.787 | 275.179 | 344.54 | 358.27 | 378.05 | 166.968 / 34.974 |

The accepted implementation cuts merge time by 71.94% sequentially and 60.14% with four workers. Sequential merge savings of 409.486 ms explain only part of the observed 1.071 s elapsed difference. Four-worker merging saved 435.248 ms (terrain 74.185 ms and scenery 214.266 ms remaining). Elapsed time fell 211 ms (2.79%). Retained RSS, peak RSS and private commit fell by 2.16, 0.84 and 3.02 MiB respectively. Both total and maximum GC pauses rose. Monitor these single observations. Worker totals overlap, including 11.128 s terrain decode, 4.837 s terrain application, 2.116 s scenery decode and 6.659 s scenery application.

All 2,963 terrain batches were disjoint, with 224,420 transfers and zero overlapping zones. Of 2,963 scenery batches, 864 were disjoint. Scenery transferred 32,167 zones and overlapped 112,471, of which 36,691 had entirely empty existing masks. Among 7,198,144 overlapping positions, 4,274,077 existing masks and 4,073,427 incoming masks were zero (2,832,905 both zero). Incoming flags changed 3,122,657 positions and were redundant at 4,075,487, including 2,060 nonzero inputs.

**Decision.** Keep the simpler packed operation with the empty-existing shortcut. Adding the disjoint batch check finished 2 ms slower at both worker counts despite a lower four-worker merge time. There is no demonstrated elapsed benefit. New and overlapping packed zones still transfer by identity. The coordinator prepares all results privately before updating its dictionary and clearing the staged entries. List overlaps retain exact unbounded integer OR.

### Stage 7D — Temporary scenery decoding allocations

**Control** — [e4c863189a1d3e4857a5b8f73ed6f831095f1efe](https://github.com/MouldyToast/Python_RS/commit/e4c863189a1d3e4857a5b8f73ed6f831095f1efe) is the accepted Stage 7C production loader. Keep the public tuple decoder, partial-square tools, terrain, static collision, packed indexes, runtime edits, scheduling and readiness unchanged.

[OpenRune MapLocListDecoder](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/or-cache/src/main/kotlin/dev/openrune/map/loc/MapLocListDecoder.kt) reads increasing IDs with InlineByteBuf.readIncrShortSmart and resets the coordinate accumulator per ID. It preallocates a fastutil LongArrayList and appends MapLocDefinition values. GameMapDecoder.putLocs iterates packed longs after the terrain barrier. Kotlin's 17-bit ID and 5-bit shape masks would narrow Python inputs. Keep full IDs, 14-bit positions, all eight attribute bits and strict end checks. Python lists hold references and packed integers still need boxing.

Both sequential and threaded paths call `_decode_scenery` then `_stage_locs` with private collision and indexes. The 48-square subset contained 343,381 encoded bytes, 152,817 placements in 7,686 ID runs and 131,558 one-byte coordinate deltas. Linux CPython 3.12 shallow size sums across squares were 13,447,896 bytes for six-field tuples and 1,298,144 bytes for their lists. The largest square had 9,716 placements (940,184 combined bytes). These are cumulative container sizes, excluding referenced integers, separate from retained RSS. Avoid a counting prepass for list sizing.

#### Comparison cases

The diagnostic installed the alternatives only in comparison children. Each decoder reads incremental ID deltas using the existing smart reader. The candidates inline one-byte coordinate deltas and use the standard reader for two-byte deltas, preserving error offsets on truncation.

| Case | Temporary representation and application |
|---|---|
| `stage7c` | Previous tuple list and placement loop. |
| `cursor` | Stage 7D production. Same tuple list and application. Isolates the common one-byte read without constructing a helper return tuple. |
| `grouped` | Materialise ID runs with one list of 22-bit position/attribute integers per run. Read the definition once for each nonempty run. |
| `streamed` | Consume the same run generator and application loop incrementally. Avoid the outer list and release earlier runs during processing. This isolates materialisation cost relative to grouped. |
| `fused` | Process the smart stream directly in the placement loop. Avoid temporary placement lists, tuples and packed per-placement integers. |

All cases preserve the final packed index and call the same static collision operation on every applied occurrence. Empty ID runs need no definition. Missing definitions count before bridge exclusion. The deferred paths validate skipped records, coordinate bounds, both terminators and trailing bytes before any publication. A failed square discards its private collision and records. An empty stream publishes no index. A nonempty stream lowered entirely below ground still registers an empty square.

#### Measuring equivalent work

- One invocation produces one timestamped report. Each round launches five fresh processes at zero workers and five at four with the same Python executable, GIL mode, cache and hooks. Optional `--repeat 3` reverses the second round. The first control must pass the accepted revision-243 counts and all three SHA-256 digests above. Each subsequent run must match every control count and hash. An invalid repeat excludes that case at its worker count. An invalid control suppresses its ranking. The report records mismatches.
- For this comparison only, a common counted square records each applied wall at insertion, including repeated keys. This replaces the ordinary probe's second traversal of decoded tuples in **every** case. All decoding, placement, coverage counting and temporary allocation occur during preparation. As before, final checksums are calculated afterwards. The common counter adds work to application and one field per indexed square in these probes. Compare against the fresh Stage 7C control within the report.
- `scenery_s` measures the elapsed pass, including checks, waits, merging and publication. `combined_ms` is the median of per-run sums of exclusive decode and application work. Those sums overlap across workers. Only the three materialised cases report separate decode and application work. For streaming and fusion the split would mislabel deferred decoding as application. Use the world-time ranking, then examine scenery time, memory, GC and coordinator costs. Prefer Stage 7C if gains are inconsistent or too small to justify added complexity.

#### Verification and next action

- [x] [Decoder tests](tests/test_scenery_decoding.py) cover empty and repeated IDs, extended smart deltas, high IDs and shape bits, boundary positions, every prefix of a multi-run stream, trailing data, bridges, wall ordering, cross-square collision, occupancy, missing definitions, rollback and worker interruption. The historical comparison tests checked ten fresh children, one report, alternating order, split timing labels and invalid repeats.
- [x] A deterministic local comparison of 2,300 generated streams matched Stage 7C results or error messages across all cases. A truncated two-byte coordinate originally lost its byte offset in the inline reader. The standard two-byte path now has a regression test.
- [x] With the 48-square cache-2796 subset on Linux CPython 3.12.16, all ten configurations matched the saved snapshot of 6,198 ordered collision zones (396,672 masks), packed geometry, offsets, 151,531 keys, 39,436 wall keys, 27 water bitsets and readiness. The instrumented comparison also matched the ordinary probe's complete coverage and hashes, including 152,817 decoded placements, 1,275 exclusions and 39,447 wall applications.
- [x] Promotion passed 105 focused tests and the diagnostic update passed 115. Both passed 389 Node tests. Python discovery ran 2,440 and 2,450 tests respectively, each with 202 skips and the same two existing dump-path assertions in `StartupSourceTests`. The complete-cache launcher requires more than the subset, so Node checks and Python discovery ran separately. These are functional checks only.
- [x] Promote the cursor into [decode_locs](engine/map/map_loader.py) for sequential and parallel scenery, partial-square tools and direct consumers. Verify public tuples, malformed inputs, bridge handling and ordered snapshots against that reference.

#### Windows acceptance

The owner ran the historical decoding comparison at [0bb13e7](https://github.com/MouldyToast/Python_RS/commit/0bb13e7233a10e3552b9a0178ab0307f16b5be27) on Windows CPython 3.15.2, GIL disabled, revision 243, cache 2796 and 12 logical CPUs. All ten runs passed full coverage and all three hashes. Compare against the same report's Stage 7C control because the wall-counting instrumentation changed. Each recorded 12 GC collections. The decode, apply and combined columns are aggregate work. The pass and world columns are elapsed time.

| Workers | Case | World s | Terrain s | Scenery s | Decode ms | Apply ms | Combined ms | RSS MiB | Peak MiB | Private MiB | GC total / max ms |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | stage7c | 23.278 | 13.784 | 8.980 | 1908.03 | 6699.68 | 8607.71 | 334.51 | 334.70 | 361.21 | 144.990 / 26.718 |
| 0 | cursor | 22.254 | 13.493 | 8.260 | 1165.40 | 6720.41 | 7885.80 | 334.44 | 334.75 | 332.98 | 154.184 / 32.588 |
| 0 | grouped | 22.360 | 13.437 | 8.412 | 949.19 | 7101.11 | 8050.29 | 334.00 | 334.19 | 361.23 | 150.088 / 27.017 |
| 0 | streamed | 22.362 | 13.455 | 8.415 | - | - | 8102.51 | 333.59 | 333.72 | 361.22 | 142.489 / 26.765 |
| 0 | fused | 23.163 | 13.771 | 8.882 | - | - | 8490.42 | 332.18 | 333.17 | 330.72 | 154.556 / 30.962 |
| 4 | stage7c | 7.796 | 4.139 | 3.144 | 2301.16 | 8034.31 | 10335.47 | 343.70 | 352.95 | 377.17 | 168.113 / 34.884 |
| 4 | cursor | 7.334 | 4.154 | 2.673 | 1352.07 | 7371.86 | 8723.93 | 346.39 | 357.96 | 379.23 | 165.787 / 35.403 |
| 4 | grouped | 7.310 | 4.106 | 2.701 | 1085.29 | 7768.84 | 8854.13 | 344.07 | 356.30 | 379.32 | 179.555 / 36.536 |
| 4 | streamed | 7.246 | 4.064 | 2.672 | - | - | 8798.67 | 342.38 | 353.27 | 377.04 | 174.535 / 39.887 |
| 4 | fused | 7.133 | 4.078 | 2.544 | - | - | 8383.30 | 339.89 | 352.20 | 375.30 | 194.880 / 42.771 |

**Accept cursor only.** Sequential preparation fell 4.40% and four-worker preparation fell 5.93%. Scenery elapsed fell 720 ms and 471 ms respectively. Decode work fell from 1,908.03 to 1,165.40 ms sequentially and from 2,301.16 to 1,352.07 ms across four workers. Four-worker retained RSS rose 2.69 MiB, peak rose 5.01 MiB and private commit rose 2.06 MiB.

Cursor retains the public tuple list and separate decoding, application and publication. It reads one-byte coordinate deltas directly, keeping the original two-byte reader and extended ID accumulation. Fused finished 201 ms faster at four workers but 909 ms slower sequentially. Streamed and cursor differed by only 1 ms of four-worker scenery elapsed. These single runs do not justify extra production representations or fused validation and placement.

### Stage 7E — Production accepted

The production reference is [4479f7f](https://github.com/MouldyToast/Python_RS/commit/4479f7f1d0f2659f3a2d26f2d7639ffab2079a19). The owner accepted the four-worker automatic cap after reviewing the final measurements.

#### Production review

| Stages | Verified behaviour |
|---|---|
| 1A, 2 | [ZoneLocMap and LocIndex](engine/map/zone_loc_map.py) retain packed static records and wall offsets with separate runtime changes. [InstanceRegionManager](api/instances/instance_region.py) copies local squares or rotated zones and clears the slot and collision border on release. A ready world serves instance sources without reading the cache. |
| 3, 4 | [GameMapLoader](engine/map/map_loader.py) separates decoding, application and publication. As in OpenRune's GameMapDecoder, the global terrain pass finishes before scenery starts. A square becomes ready after its indexes, water and collision are published. Invalid data or incomplete coverage fails startup. Both launchers wait for [GameServer](game_server.py) to finish preparing the world before accepting players. A failed server discards the loader and closes its cache. |
| 5, 7C | [CollisionFlagMap](engine/routefinder/collision_map.py) transfers new zones and combines overlapping packed masks with whole-buffer OR, skipping existing zero buffers. Signed or wide masks use lists. Actor occupancy remains separate. |
| 6 | The coordinator alone reads the cache, admits at most two jobs per worker and consumes private results in group order. The pool spans both passes. Its shutdown cancels queued work and joins running workers even on interruption. World readiness follows shutdown. Zero workers uses the direct path. |
| 7A, 7B, 7D | The [terrain reader](engine/map/terrain.py) and zone writes feed packed collision. The scenery cursor reads common coordinate deltas directly. Temporary tuples survive through placement within a square. Consecutive IDs reuse the definition. Every placement contributes collision before the final index is used, including duplicate keys. |

The production import graph has no dependency on the profiler or candidate modules. Single-square tools still use the public decode and application APIs. Runtime scenery needs reversible collision operations. These paths have distinct callers. Between passes the loader retains encoded scenery, bridge data where needed and water bitsets. The review found no extra production decoder, benchmark switch or persistent placement list to remove.

#### Functional evidence before cleanup

- [x] Linux CPython 3.12.16 with the GIL enabled, cache 2796 subset. Direct preparation at 0, 1, 2, 4, 6, 8 and 12 workers matched the saved 48-square snapshot, including 6,198 ordered collision zones, 396,672 masks, packed records, offsets, 151,531 placement keys, 39,436 wall keys and 27 water bitsets. The ordinary probe matched coverage and all three subset hashes across the same counts, including 152,817 decoded placements and 39,447 applied walls.
- [x] [Worker tests](tests/test_worker_comparison.py) import the launchers with diagnostics blocked and run seven fresh production children with historical modules blocked. [World tests](tests/test_parallel_world.py) verify automatic and explicit selections. A two-cycle web probe fixture exercises real normal and instance rebuilds, creation and teardown with network output stubbed and cache reads blocked. All six static counters remained zero. The hooks and GC callbacks were restored.
- [x] Focused Python run completed with 307 passes and 21 skips. Separate runs using the subset passed 30 door and map checks and four construction stair checks. All 389 Node tests passed. Python discovery ran 2,453 tests with 202 skips and the same two pre-existing dump-path failures in `StartupSourceTests`. The fixture patches `config.__file__` while the resolver uses `PROJECT_ROOT`. The complete extracted cache was unavailable here.

#### Final Windows results

The owner ran the [worker sweep](#automated-scaling-comparison) and integrated web profiler at [a1f95b0](https://github.com/MouldyToast/Python_RS/commit/a1f95b0ce5cdb2d3f47a1ac002db2951f38a392e) on Windows CPython 3.15.2 free-threaded, GIL disabled, 12 logical CPUs, revision 243 and cache 2796. Each worker count ran once. All seven passed the accepted coverage and three SHA-256 checks, with 2,963 ready squares, one non-map group skipped and zero failures. The sweep used ordinary production probe accounting throughout.

| Workers | World s | Speedup | Terrain s | Scenery s | RSS MiB | Peak MiB | Private MiB | GC count | GC total ms | GC max ms |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 22.154 | 1.00× | 13.628 | 8.015 | 335.09 | 335.22 | 361.28 | 12 | 147.274 | 26.831 |
| 1 | 22.245 | 1.00× | 13.769 | 7.976 | 330.81 | 334.88 | 359.32 | 12 | 144.831 | 26.708 |
| 2 | 12.007 | 1.85× | 7.176 | 4.335 | 339.36 | 347.26 | 369.61 | 12 | 182.748 | 40.706 |
| **4** | **7.197** | **3.08×** | 4.085 | 2.610 | 346.27 | 358.21 | 380.22 | 12 | 196.833 | 46.214 |
| 6 | 5.793 | 3.82× | 3.139 | 2.152 | 352.34 | 367.39 | 392.86 | 12 | 149.583 | 27.421 |
| 8 | 5.662 | 3.91× | 3.139 | 2.024 | 361.92 | 373.24 | 470.11 | 12 | 188.805 | 40.339 |
| 12 | 5.401 | 4.10× | 2.985 | 1.913 | 368.89 | 392.66 | 417.33 | 12 | 196.214 | 42.749 |

**Keep the automatic cap at four.** Six workers saved 1.404 s over four on this machine, with an additional 6.07 MiB retained and 9.18 MiB peak. Six is a reasonable manual option on a higher-capacity host. Twelve saved another 0.392 s over six while peak RSS rose a further 25.27 MiB. One host provides insufficient evidence to raise the default. Automatic selection remains sequential with the GIL enabled or fewer than two available CPUs, including unknown capacity. Otherwise it uses up to four. See [startup and overrides](README.md#static-world-startup).

#### Stage 1 to Stage 7E

| Measurement | Stage 1 sequential | Stage 7E four workers | Reduction |
|---|---:|---:|---:|
| World preparation | 46.849 s | 7.197 s | 84.64% |
| Retained RSS | 2,277.34 MiB | 346.27 MiB | 84.79% |
| Peak RSS | 2,277.59 MiB | 358.21 MiB | 84.27% |
| Total startup GC pause | 1,912.53 ms | 196.83 ms | 89.71% |

The 6.51× overall speedup spans changes to storage, preparation, algorithms and concurrency. The same-sweep speedup from 0 to 4 workers was 3.08×. The original baseline predates the terrain ordering and readiness corrections.

#### Integrated gameplay

The 60.4 s web sample reported `Static world preparation workers=4 source=automatic`. Across 102 ticks, work was 5.10 ms median, 12.30 ms P95, 18.60 ms P99 and 58.14 ms maximum on tick 1. Intervals were 599.50 ms median and 614.06 ms maximum, with none at or above 625 ms. There were no GC collections. Seven jumps triggered normal rebuilds taking at most 0.25 ms. Three jumps needed no rebuild.

`static map calls since first tick scan=0 square=0 terrain=0 tiles=0 locs=0 place=0`

The measured checks passed. This sample contained no instance rebuild. Stage 6 recorded instance activity, and the automated tests cover rotated reuse. Final manual coverage remains open below.

#### Diagnostic cleanup and verification

- Removed the four historical modules, alternative installation, insertion counters, structural merge pass, phase comparisons and their CLI options. Their measurements remain above and the old source is available in [the pre-cleanup tree](https://github.com/MouldyToast/Python_RS/tree/a1f95b0ce5cdb2d3f47a1ac002db2951f38a392e). The [remaining commands](README.md#verify-startup-and-gameplay) instrument production directly. Neither launcher requires the probe.
- Migrated production assertions for [terrain](tests/test_terrain.py), [scenery decoding](tests/test_scenery_decoding.py), [application](tests/test_scenery_application.py) and [collision merging](tests/test_collision_merge.py). Consolidated overlapping rotation and teardown checks. [Worker tests](tests/test_worker_comparison.py) retain fresh child processes, invalid coverage, changed hashes, alternate order, medians, interruption and single-report checks.
- After cleanup, all seven worker counts matched the saved ordered 48-square snapshot and all 53 pre-cleanup probe fields, including three subset hashes. Individual sequential and four-worker reports and all nine collision and routing workloads with five repeats passed on this subset. The web fixture and both launcher hook tests passed. Windows measurements above were obtained before cleanup.
- Linux Python discovery ran 2,438 tests, down from 2,453 after retiring experiment-only cases and consolidating duplicate coverage. The same 202 cache-dependent tests skipped. The same two assertions failed in `StartupSourceTests.test_dump_and_spawn_precedence_and_missing_sources` at lines 56 and 65. The test patches `config.__file__` while path resolution uses the previously initialised `PROJECT_ROOT`. The focused suite passed 292 with 21 skips. All 34 separate cache-subset checks and 389 Node tests passed.

## Final acceptance checklist

- [x] Accept full-world validation and the four-worker production configuration. Record preparation, retained and peak memory, GC, coverage and checksums.
- [x] Verify effective automatic selection, tick work, intervals, normal rebuilds and zero static loading during the recorded web sample.
- [ ] Revisit the original cold destinations and repeat warm visits. Confirm the three targets against the same routes. Check login, walking across boundaries and teleports while monitoring cumulative static calls.
- [ ] Manually verify instance creation, rotated copies, entry, exit, teardown, slot reuse and re-entry. Check collision and scenery after reuse and record creation, rebuild and reclamation separately.
- [ ] Exercise sailing, construction, doors, gates, stairs, bridges, water, roofs, routefinding, projectile blocking, overlapping actors, NPC behaviour, combat and simultaneous transitions. Confirm static counters remain zero.

## Handover boundaries

The optimisation experiments and diagnostic cleanup are complete. The owner controls remaining Windows gameplay verification and any eventual branch merge.
