# Python_RS WebGL map loading and scene building

**Implementation handover · Revision 243 · Planning only**

Use [TSPS client at a9988abc](https://github.com/RSPSApp/tsps/tree/a9988abcad324ebf8cd134a4b7540079e04939ef/client) as the behavioural reference. The comparison used [Python_RS at b92e190e](https://github.com/MouldyToast/Python_RS/tree/b92e190e7ee28fc4cf2b3a5b5b0fc5a06ac49268/web) on `rev243_pure_python`. Compare the current branch with that baseline before editing. Keep the pinned TSPS revision stable throughout the migration.

## Objective

For each ordinary full-detail square, follow TSPS from request through WebGL installation. Check the completed square first. On a miss, build one padded scene per successful attempt and derive terrain geometry, scenery, collision, lighting, minimap imagery and icons from it. Keep the browser's local collision for movement reconstruction. The separate OpenRune server startup project handles authoritative world collision.

Keep the integrated JavaScript client, existing revision-243 assets and Python server protocol. Match TSPS module names, call order, input fields, invalidation rules and special cases wherever the equivalent exists. Document any unavoidable platform difference against the relevant reference function. The stages below describe a migration sequence. The linked TSPS code defines the final behaviour.

## What prompted the work

The current [streaming path](https://github.com/MouldyToast/Python_RS/blob/b92e190e7ee28fc4cf2b3a5b5b0fc5a06ac49268/web/render/render/streaming2.js#L10-L66) requests a decoded source square, returns it to the main thread, then submits a geometry job. The [source worker](https://github.com/MouldyToast/Python_RS/blob/b92e190e7ee28fc4cf2b3a5b5b0fc5a06ac49268/web/game/worker/RenderDataWorker.js#L541-L599) and [geometry worker](https://github.com/MouldyToast/Python_RS/blob/b92e190e7ee28fc4cf2b3a5b5b0fc5a06ac49268/web/game/worker/RenderDataWorker.js#L371-L476) have separate persistent lookups. A completed mesh hit can therefore arrive after source preparation.

| Ordinary cold build with all nine archives present | Python_RS baseline | TSPS reference |
|---|---|---|
| Terrain archive traversals | Up to 18 across source and minimap builds | Up to 9 for the shared scene |
| Scenery record traversals | Up to 36 across core, shadows, optional borders, collision and minimap | Up to 9 in the shared scene |
| Main-thread handoff | Prepared source returns before the geometry job | One scheduled map job returns completed data |
| Missing minimap floor after installation | Separate request | Separate request |

These are code-derived bounds for one ordinary build without retries. They count archive passes, not network requests or elapsed time. Adjacent TSPS builds can still revisit the same source archive. Browser performance has not been measured. The earlier server build-area timings cannot establish WebGL speedups.

## Reference execution flow

```mermaid
flowchart TD
    A[MapManager selects square] --> B[Snapshot input and schedule worker]
    B --> C{Eligible completed square with matching variables?}
    C -->|Yes| D[Restore chunks and refresh NPCs]
    C -->|No| E[Build one padded scene]
    E --> F[Place scenery and apply collision and shadows]
    F --> G[Finish tiles, lighting and bridge links]
    G --> H[Build geometry, collision output and minimap from scene]
    H --> I{Complete and eligible?}
    I -->|Yes| J[Persist before filtering textures]
    I -->|No| K[Skip persistent write]
    D --> L[Filter uploaded textures and return data]
    J --> L
    K --> L
    L --> M[Validate request and install current result]
```

This diagram covers successful ordinary builds. A sparse-cache miss can trigger a retry. Cancelled, stale or failed jobs must never replace the current scene.

## Stage 1 — Establish the browser baseline

**Migration work specific to Python_RS.** Keep profiling opt-in and separate from the server probe. The owner will perform performance testing locally.

- [ ] Trace [MapManager.loadMapSquare](https://github.com/MouldyToast/Python_RS/blob/b92e190e7ee28fc4cf2b3a5b5b0fc5a06ac49268/web/game/MapManager.js#L258-L291), [squareBuildInput](https://github.com/MouldyToast/Python_RS/blob/b92e190e7ee28fc4cf2b3a5b5b0fc5a06ac49268/web/scene.js#L370-L398), both worker operations and installation. Record square coordinates, plane, request generation, worker, operation, update kind and cache outcome.
- [ ] Count terrain decoder calls and scenery archive traversals by consumer. Separate missing assets, sparse retries, cancellations and obsolete results from completed builds.
- [ ] Record worker queue wait, source preparation, worker messaging, scene construction, geometry packing, collision, minimap preparation and rasterisation, IndexedDB reads and writes, WebGL uploads and frame times. Separate elapsed wall time from overlapping worker work.
- [ ] Compare a cold browser with a warm server, a return to a resident square, an evicted square restored from IndexedDB, continuous running across boundaries, a floor change, a door update, a tree depletion and an instance entry. Keep the route, cache revision, settings and camera consistent.

**Completion check** — A trace can explain why a square loaded, which passes ran, and how long the user waited for the first correct frame. Preserve the original trace for comparison.

## Stage 2 — Match TSPS request scheduling and completed-square lookup

Follow [streaming2.queueLoadMap](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/render/render/streaming2.ts#L193-L304), [RenderDataWorkerPool.queueLoad](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/game/worker/RenderDataWorkerPool.ts#L153-L176), [RenderDataWorker.load](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/game/worker/RenderDataWorker.ts#L430-L504) and [MapSquareCache](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/game/worker/MapSquareCache.ts#L44-L173).

- [ ] Snapshot coordinates, current minimap level, maximum level, rendering options, NPC inputs, loaded texture IDs, replacements, overrides and partial-build flags before dispatch. Keep build inputs stable during the job.
- [ ] Submit one ordinary map job. Pin eligible full and loc-only jobs to the same worker using `((mapX * 31 + mapY) >>> 0) % workerCount`. Match TSPS exclusions for instances, overridden render positions, door-only, minimap-only and distant-only jobs. Keep jobs serial on a selected worker.
- [ ] Run the completed-square check before decoding or materialising a Python_RS source square. Apply the eligibility and key rules below. Validate recorded variable reads on a hit.
- [ ] On a valid hit, restore available chunk fragments, refresh current NPC placements when enabled, remove already-uploaded textures from the outgoing result and return immediately. Let missing minimap floors use the separate request path.
- [ ] On a miss, use the build path in Stages 3–5. Preserve cancellation, generation checks and the sparse-cache retry boundary. Recheck the active request before installing its output.

**Completion check** — A valid finished hit performs zero source-square builds, terrain opcode passes and placement decodes. No scene payload travels from a source worker through the main thread into a second geometry worker.

## Stage 3 — Implement the shared scene in TSPS order

Use [SdMapDataLoader.load](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/render/loader/SdMapDataLoader.ts#L1778-L1825), [SceneBuilder.buildSceneSteps](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/rs/scene/SceneBuilder.ts#L256-L339), [decodeLocs](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/rs/scene/SceneBuilder.ts#L616-L724) and [addLoc](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/rs/scene/SceneBuilder.ts#L839-L1230). Preserve the following order.

1. Allocate four levels. Use a 64 × 64 core and six source tiles on each side for a 76 × 76 scene. Set the base to the square origin minus six on each axis.
2. Determine intersecting archives from the padded bounds. Decode each available terrain archive into the scene. Record missing terrain and fill empty areas in the following pass using TSPS bounds.
3. Traverse the intersecting scenery archives once each. Resolve local coordinates, definitions, dimensions, transforms, rotations, suppressions and moved placements. Apply shape-specific collision and shadow contributions during placement. Keep the neighbouring scenery needed for shared normals.
4. Apply terrain overrides, add tile models and calculate tile minimum levels.
5. Set floor collision before bridge demotion. Light model-bearing scenes on their original planes using the TSPS vector `(-50, -10, -50)`.
6. Apply bridge links, retaining the original base tile for culling, then calculate tile minimum levels again.
7. Follow [post-build extra loc handling](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/render/loader/SdMapDataLoader.ts#L1965-L2039). Inject extra placements with animation overrides and repeat lighting when required. Detect sparse asset misses before packing geometry.

Preserve the distinction between placement collision and floor collision. Check the actual TSPS plane handling for each path to avoid applying a bridge offset twice. Retain cancellation checks and cooperative build steps.

**Completion check** — A successful ordinary full build with no retries visits each intersecting terrain and scenery archive once. A six-tile border remains present even when a neighbouring mesh is absent.

## Stage 4 — Derive rendering, collision and minimap data from the same scene

Follow [geometry packing](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/render/loader/SdMapDataLoader.ts#L2161-L2208), [minimap extraction](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/render/loader/SdMapDataLoader.ts#L2513-L2555) and [completed output](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/render/loader/SdMapDataLoader.ts#L2734-L2758).

- [ ] Generate terrain, scenery and door buffers using the reference mode conditions. Preserve picking, height textures, object surface heights, animation tracks, roof metadata and interaction information.
- [ ] Return the prepared scene's collision maps as `collisionDatas`. Restore them on the installed square. Keep actor occupancy separate from static reconstruction and preserve occupancy when replacing live scenery collision.
- [ ] Rasterise the requested minimap floor directly from the current scene using the correct border. When the floor is unspecified, or the request is an instance or overridden render position, follow the TSPS all-floor branch. Extract minimap and world-map icons for each applicable level.
- [ ] Retire ordinary-build calls to [buildSquareCollision and buildMinimapScene](https://github.com/MouldyToast/Python_RS/blob/b92e190e7ee28fc4cf2b3a5b5b0fc5a06ac49268/web/rs/scene/SceneBuilder.js#L421-L496) and [buildLocBorders and buildSquareShadows](https://github.com/MouldyToast/Python_RS/blob/b92e190e7ee28fc4cf2b3a5b5b0fc5a06ac49268/web/rs/scene/SceneBuilder.js#L498-L592) once their outputs match. Preserve any separate callers until their corresponding TSPS path is covered.
- [ ] Remove the redundant reconstruction in [loadMinimapScene](https://github.com/MouldyToast/Python_RS/blob/b92e190e7ee28fc4cf2b3a5b5b0fc5a06ac49268/web/render/loader/SdMapDataLoader.js#L58-L89). In the current cache-backed path even empty update lists can supply a truthy object. Simply skipping that branch could lose the padded minimap border.

**Completion check** — No extra terrain decode for the initial minimap, no independent scenery archive scan for collision, shadows or normals, and no second generic scene for icon-only extraction. Verify the image and collision outputs before deleting the old calls.

## Stage 5 — Match cache lifetime, chunk reuse and partial modes

### Persistent square cache

Use [MapSquareCache.isCacheable, shouldStore and cacheKey](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/game/worker/MapSquareCache.ts#L44-L130) and [readSquare and writeSquare](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/game/worker/MapSquareCache.ts#L228-L285).

- [ ] Require explicit persistence and integer coordinates. Exclude doors, loc-only reloads, minimap-only work, instances, overridden render positions and extra locs or NPCs. Reject relevant overrides, moved endpoints, spawns, terrain edits and replacement regions intersecting the padded footprint. Follow the source for malformed keys.
- [ ] Match cache identity, format, coordinates, maximum level, rendering options, NPC type set, definitions and animation settings. Keep full and distant geometry distinct. Track the variables actually read by a build and compare them on lookup. A requested minimap plane alone must not split otherwise shared geometry.
- [ ] Build eligible misses with the full texture set. Store only complete results with data and no worker definition decode failures. Persist data, variable reads and eligible chunk views before filtering textures or transferring buffers.
- [ ] Match the reference's bounded access-based eviction and revision invalidation. Its default maximum is 256 completed entries, subject to policy. Storage unavailability must allow normal building.
- [ ] Move consumers of the Python_RS `square:` source data to the completed result or worker-owned inputs. Retire the normal two-stage persistent lookup once all consumers are covered. Invalidate incompatible local entries during migration. Keep independent archive caching where it preserves reference behaviour.

### Chunk and mode rules

Follow [SceneChunkCache](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/render/loader/SceneChunkCache.ts), [addSceneModelsByChunk](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/render/loader/SdMapDataLoader.ts#L993-L1094), [build mode selection](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/render/loader/SdMapDataLoader.ts#L1778-L1796) and [GameRenderer.requestMinimapImage](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/game/GameRenderer.ts#L92-L134).

| Mode | TSPS behaviour to preserve |
|---|---|
| Full ordinary | Seed worker-local 8 × 8 scenery chunks after lighting. Reuse matching packed fragments and persist eligible chunk views. |
| Loc-only | Keep model loading and neighbouring normal merging. Skip terrain and door geometry packing. Refresh collision, interaction data and icons. Retain the minimap raster and keep decoded model caches for the next loc reload. |
| Door-only | Takes precedence over loc-only. Use the no-model scene mode, refresh the door group and required metadata, and skip terrain packing and icon extraction. |
| Missing minimap floor | Deduplicate by current source and plane. A separate no-model scene is valid here. Rasterise the requested floor only and reject stale results. |
| Instance | Use the 13 × 13 grid of eight-tile chunks, 104 × 104 with no ordinary border. Reuse source archives and terrain row offsets during composition. Preserve rotations and destination collision. |
| Far-only | Exclude partial updates, minimap-only builds, instances and overridden render positions. Use the TSPS compact output and separate cache key. |

Verify [instance scene construction](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/rs/scene/SceneBuilder.ts#L1955-L2144) against [Python_RS instance handling](https://github.com/MouldyToast/Python_RS/blob/b92e190e7ee28fc4cf2b3a5b5b0fc5a06ac49268/web/rs/scene/SceneBuilder.js#L52-L136). Preserve working instance behaviour while moving ordinary squares to the shared builder.

**Completion check** — A cross-square gate updates together, a depleted tree reuses unchanged fragments, a missing floor triggers one pending request per source and plane, and changes to relevant variables or nearby placements cannot restore stale data.

## Stage 6 — Match streaming and distance policy

Use [MapManager](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/game/MapManager.ts#L943-L993) and [SceneryPolicy](https://github.com/RSPSApp/tsps/blob/a9988abcad324ebf8cd134a4b7540079e04939ef/client/render/SceneryPolicy.ts).

- [ ] Prioritise required full-detail visible squares, then optional visible squares. Publish the foreground together when ready. Honour retention settings and allow one offscreen preload at a time after foreground readiness when enabled.
- [ ] Use TSPS distance to the square bounds and its strict threshold `distance > Math.max(96, settings.detailDistance + 64)`. Preserve exclusions for missing settings, instances, an unavailable controlled player and world-entity views.
- [ ] Follow `syncSceneryDetail()` for scan timing, target-grid eligibility, upgrade priority, the extra 64-tile downgrade margin and repeat-request suppression. Promote approaching squares before they become playable.
- [ ] Check rapid direction changes, teleporting during pending loads, plane changes and returning to previously evicted areas. Never publish a stale square or allow distant geometry to satisfy a required full-detail load.

**Completion check** — Required foreground squares take priority. No persistent holes, delayed detail promotion, edge flicker or repeated rebuilds at the distance threshold.

## Stage 7 — Validate parity and remove superseded paths

- [ ] Compare the same route and settings before and after each stage. Report counts separately for resident reuse, IndexedDB hits, cold misses, sparse retries, partial reloads and missing minimap floors.
- [ ] Check bridge decks and undersides, roof cutaways, water edges, wall shading, rotated scenery, ground objects, minimap colours and icons, animated scenery, NPC animation continuity and tile picking.
- [ ] Test running around corners, blocking walls, projectiles, doors, gates spanning square edges, tree depletion and restoration, stairs, sailing and rotated instances. Compare collision masks on all planes, including borders.
- [ ] Confirm that stale jobs, failed assets and incomplete definitions do not poison persistent entries. Verify a cold restart, a warm restart, storage-disabled operation and cache revision changes.
- [ ] Report local frame-time distributions, visible transition delay, memory and cache size alongside build counts. Make no speedup claim from traversal counts alone.
- [ ] Remove redundant ordinary source jobs, cache formats and repeated consumers only after identifying remaining callers. Keep a record of source mappings, test outcomes, unresolved differences and the exact branch revision tested.

## Next session

Begin with Stage 1 and the current branch comparison. Keep the server startup migration separate. The target is TSPS's per-build scene reuse and completed-square caching. Avoid introducing a global decoded-world cache, a new server-to-browser map format or extra workers as a substitute for matching the reference lifecycle. No repository changes or performance tests were made for this handover.
