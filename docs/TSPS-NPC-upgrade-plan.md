# Revision 243 WebGL actor upgrade plan

Use revision **243** and cache **2777**. Trace the caller and callee in pinned TSPS and preserve their module paths, symbols, ownership and execution order. TSPS `client/` corresponds to Python_RS `web/`. [Pinned TSPS source](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22)

## In progress — instance scenes and NPC ownership

**Next change.** Connect revision-243 NPC overhead speech to its live browser consumer. Trace the text block, display lifetime and clearing on removal or slot reuse against pinned TSPS. Interaction options follow separately.

- [ ] Extend static submission beyond opaque untextured faces of shape 10. Cover textured and translucent batches, other shapes, wall offsets and bridge visibility.
- [ ] Complete destination overrides, dynamic location updates, floor collision and bridge linking. Check upper-plane surfaces, cutouts, picking, culling and footprints.

### Terrain underlay blending

Ordinary square loads use the pinned TSPS `SceneBuilder.decodeTerrain` order. The render worker reads archive 5 file 0 for the square and its available neighbours into a padded scene, then builds the four terrain planes and blends their corners. The live square response still supplies scenery placements, shadow corners and scenery model and texture references. Ordinary and instance workers decode floor definitions from cache index 2, groups 1 and 4. Python decodes these groups on demand for offline exports and compatibility requests. On cache 2777 all 264 underlay and 659 overlay colour/texture pairs matched Python. Every underlay blend component matched the previous worker. Seven underlay definitions differ between the previous worker and legacy Python component calculations. Instances blend after chunk placement. Expanded offline exports and older HTTP formats keep their Python terrain path.

On cache 2777 the production square worker matched Python across all four planes of (50,50), (51,50) and (50,51): heights, colours, floor textures, overlay colours/textures/shapes/rotations, render flags, 65,712 padded underlay IDs and 50,700 blended corners. The assembled planes, texture IDs and scrolls also matched the previous worker response.

### NPC bind-model ownership

Pinned NpcModelLoader resolves transforms before caching the model by visible type ID. The cache-backed browser worker now shares the merged, recoloured and retextured mesh across plain and inherited-movement appearances of that type. The inherited movement flag remains specific to the validated child-parent pair. Failed part loads remain retryable.

The web Python NpcModelLoader module has been retired. The three server callers for static NPC JSON, skinned models and baked NPC animations now share a compatibility helper in CacheScenes. These routes still construct their bind mesh in Python. Against cache 2777, ordinary Gertrude 7284 and inherited 7284-3500 each produced 17,658 geometry floats, with animation enabled only for the inherited form. Static, skinned, transformed-player and baked-animation HTTP response bodies matched the previous commit byte for byte.

### Player design colours

The worn-player worker now applies PlayerModelLoader's body recolour stage after kit and equipment mesh merging, before lighting or pose preparation. PlayerDesignColors.json holds the signed palette entries from pinned TSPS. The worker applies both palettes in design-slot order using unsigned 16-bit face colours. Python's offline avatar export and compatibility responses read the same palette data. Colour variants share a server bind-mesh cache key; the renderer still keys the finished appearance by its full design. NPC transformations bypass player body recolouring.

On cache 2777, complete worker meshes matched compatibility responses for five appearances: default, custom male and female kits, equipment 4151 and 1127, and out-of-range colour indices. Kit selection, item-specific substitutions, mesh assembly and server-side texture preparation remain in Python. The web Python palette module has been removed.

### NPC sequence lookup on ticks

After preparing cache 2777 group 12, the browser advertises its resident archive at login. The bridge sends movement sequence IDs once per resolved asset type and continues to relay action IDs, stamps and delays. It skips Python definition lookup and the npcSequences payload for these clients. Clients without the capability retain the original definition delivery. The ECS can resolve an action on its arrival tick before a scene installs. Movement tracks bind their definitions when the movement set arrives, including sets inherited from a morph parent.

A cache replay compared the old and new ECS paths for Gertrude (7284-3500) over 121 client cycles. The parent supplies idle 808 and walk 819, and the visible form has no movement set of its own. Injected action 422 with delay 3 matched frame indices, frame ticks, delay and expiry throughout. Local relay tests cover form selection, a hidden morph, a default form, and legacy versus archive-enabled delivery.

### Worker sequence definitions

Pinned TSPS Dat2CacheLoaderFactory constructs ArchiveSeqTypeLoader from the config sequence archive, and LocModelLoader looks up the sequence before transforming the model. In Python_RS, SdMapDataLoader and LocModelLoader now share a lazy ArchiveSeqTypeLoader over index 2 group 12. NpcPoseJob already receives selected frame IDs and a skeletal ID from its caller.

Cache 2777 playback fields matched the Python endpoint across 14,191 classic and 1,097 skeletal records, accounting for the TSPS end-of-mask sentinel and the absent frame-step convention (both nonpositive values disable looping back). Two real instance-terrain jobs for the rotated fireplace at (3210,3200) produced the same packed sequence 478 vertices, ranges and playback metadata as the previous worker. The new worker read group 12 once across both builds. The old worker requested sequence JSON for 478 and 481. The compressed group body was 329,982 bytes versus 275 bytes for those two responses combined. Startup now requests the raw group in parallel with the animation indices and renderer assets. The main thread splits the group before publishing the synchronous loader. It sends the same read-only bytes to each worker at initialization and when creating a replacement pool. Isolated clients share the backing buffer. The single-worker fallback receives a structured clone.

In a local startup replay with cache 2777, the compressed sequence response fell from 523,312 to 329,982 bytes. Four separate worker threads each built the rotated fireplace with the same packed output as the baseline. In a replay without an HTTP cache, the previous workers each requested group 12 after startup. Both the four-worker shared path and the one-worker copy path used only the initial group request. In 60 interleaved Node samples over decompressed input, median archive preparation through the synchronous first lookup of sequence 819 measured 1.15 ms for JSON, 1.17 ms for the shared group and 1.00 ms for the ordinary buffer. These measurements exclude network, shader compilation and drawing.

### Worker NPC definitions

RenderDataWorker initializes ArchiveNpcTypeLoader with cache index 2. It opens group 9 lazily, decodes the selected file, and provides model IDs, substitutions, scale, footprint, lighting and animation eligibility to NpcModelLoader. Contrast is stored as a signed byte and scaled once when constructing the existing geometry input. The tick bridge still resolves the active form. A child-parent asset key uses the child geometry and inherits parent movement only when the child lacks idle and walk and belongs to that parent's transform tree.

For cache 2777, the resulting render inputs matched the existing Python definition response for all 17,004 records and 1,094 child-parent combinations, including absent results. The worker's NPC job produced 17,658 geometry floats for both 7284 and 7284-3500. Only the inherited form reported animation eligibility. Loading both used one config group and nine model groups. Python's definition endpoint remains available to older clients.

### NPC model eligibility

Pinned TSPS resolves transforms in NpcModelLoader.getModel and calls NpcType.npcTypeHasModel before reading model parts. SceneRaycaster uses the same predicate for picking. The Python_RS worker now calls the matching JavaScript predicate on its resolved definition before any archive 7 lookup. Absent or empty model lists and lists containing any negative ID skip the entire model. Local loader tests cover these cases and successful multipart assembly.

The browser now evaluates the resolved form on the main thread from config group 9 and reuses the same archive bytes in its model workers. Cache-enabled sessions advertise this at login. The bridge keeps resolving the observer's morph, and older clients still receive the hidden-model flag. Server-side model builders and compatibility routes use the engine NPC definition's has_model property. The web Python NpcType module has been removed.

All 17,004 cache 2777 definitions agreed on model eligibility, including 2,616 with no drawable model list. Local worker replays used a single 485,038-byte compressed NPC group at startup in both the four-worker shared and single-worker copy paths. Group 9 previously loaded on the first worker NPC model request.

### Ordinary scenery models

For live squares, SceneBuilder.build returns model IDs alongside placements. RenderDataWorker obtains archive 7 file 0 via IndexModelLoader.getModel and ModelData.decode, the same decoder used by the native actor and instance location loaders. ModelData.renderMesh preserves the original vertex indices for ordinary scenery. The worker passes those meshes to the existing square geometry pipeline. The expanded square format remains available for offline export. Python still reads meshes for scenery shadows, texture selection, scenery animation and server-composed actors.

On cache 2777, all 357 models in square (50,50) and three additional models matched the Python scenery geometry, texture mapping indices, priorities, opacity and visibility fields. Model 62931 also matched the Python bone indices and weights on all 364 vertices. Chromium submitted the ordinary tile at (3212,3202) before and after instance replacement. Suppressing its six indices changed 169 pixels both times. The visible-draw probe also checks the indexed square request and raw model 1610 read during ordinary installation.

### Player corner movement

The browser preserves validated run corners on revision 243 while using its existing 600 ms update window plus the 120 ms interpolation margin. Pinned TSPS keeps intermediate run waypoints in `PlayerMovementSync.buildRunTargetPath`. The browser bridge supplies the actual server-validated middle tile, and the client carries unfinished legs into the next update. The native walk and run packets use the original encoding. The Lumbridge corner from (3223,3218) via (3224,3218) to (3224,3217) exercises the compact native displacement, browser waypoints and continuous run-pose selection. Local and observed players share the same snapshot and movement path. The browser still uses its existing animation clock.

### Actor texture migration

Starting at `aea87235`, revision 243 and cache 2777. TSPS Dat2CacheLoaderFactory initializes SpriteTextureLoader with the texture and sprite indices. SpriteTextureLoader reads simplified definitions from archive 9 group 0 and normalizes the indexed sprite from archive 8. Python_RS now initializes this loader per RenderDataWorker cache lifetime. Native readNpcModel requests its typed RGBA layer and scroll vector. The worker copies that cached layer before premultiplication, mip generation and transferable buffer delivery. The renderer retains its existing texture-id assignments, scroll uniforms and opaque/alpha passes.

All 216 layers matched Python's RGBA SHA-256 and scroll vectors, including the 94 transparent definitions. In one cache-resident replay of the full set, Python 3.12.16 took 810 ms for raw RGBA and Node 24.22.3 took 62 ms with the production loader. The inputs had already been read into memory. A worker message replay loaded Storm Cloud 488 (texture 17, sprite 463) and Lava dragon 6593 (texture 31, sprite 476). Repeated requests and terrain jobs for squares (50,50) and (51,50) reused cached groups. All eight transferred mip levels matched the cold results byte for byte. A separate Chromium capture isolated Storm Cloud in the instance, after replacement, after ordinary exit and on re-entry. Suppressing the actor changed 1,614 pixels after replacement and 1,587 after exit.

The Chromium lava-dragon probe checks the actual visible idle and melee submissions, the assigned texture layer and the server's raw-group reads. It fails if the old actor texture endpoint supplies the target texture. Local paired runs at (3223,3218) measured packet-to-visible idle 3229.5 → 3540.0 ms and combat 287.4 → 97.8 ms. These single samples include pose scheduling. They do not establish a first-draw speedup.

Live ordinary terrain, instance floor materials and worn-player meshes now use the worker's SpriteTextureLoader. The indexed square carries used texture IDs. Both square paths read scroll vectors from archive 9 group 0 before geometry preparation. The terrain worker obtains sprite pixels from index 8 for missing GPU layers and reuses the existing mip generation and upload paths. The worn-player worker obtains textures by ID before returning the coloured bind mesh. Expanded square exports and older JSON routes still use Python in export_scene.py. The standalone cache_texture.py module has been removed.

Cache 2777 worker replays matched ordinary square (50,50) geometry, scroll vectors and all eight mip levels for each of its 23 textures against expanded JSON. A rotated instance of chunk (401,405) matched the ordinary mip chain for texture 3, with zero actor-texture JSON requests. The infernal cape (21295, texture 59) matched the compatibility mesh, scroll vector and premultiplied base layer.

### NPC combat overlays

Revision 243 NPC damage enters through api/combat/hit/npc_hit_processor.py. NpcInfoState.encode_tick writes the hitmark mask 0x10000 (type, damage, delay and maximum as smarts) and the static headbar mask 0x1000000 (id, zero transition, zero delay, fill byte). NpcUpdateDecoder and OsrsClient.applyNpcBlocksBinary register these against the current spawn on the 20 ms client clock. The selected NPC in scene.js supplies the ground anchor and model height. The final screen-space WebGL pass draws the cache sprites and plain-11 damage digits after the scene translucency pass.

Pinned TSPS routes OsrsClient.applyNpcBlocksBinary through render/render/overlays4 registration, overlays2.addHitSplatOsrs, ui/devoverlay/HitsplatOverlay and HealthBarOverlay. The ordinary producer uses styles 16 and 12, whose default transforms select hitmarks 28 and 26. Headbar 0 has 30 segments. Cache 2777 also supplies the water hitmark graphics used by ToA. The native packet regression checks delay, damage digits, fill, expiry and same-type reuse of slot 42 with active effects. Shader linkage and cache asset reads were checked separately. Live visual placement awaits manual review.

### Verified root NPC ownership

Pinned TSPS render/render/instance.ts calls OsrsClient.rehomeNpcs at the successful scene swap and removal. Python_RS resolves the destination mesh at that boundary, refreshes root actor and worker ownership, and selects model bundles, tile candidates and draws from the installed grid. A single destination mesh owns the instance; for the split destination grid the tile selects its installed mesh. Overlay actors keep their world-view ownership. Movement and new spawns use the current owner.

Chromium drew cow 2790, root slot 7 at (3211,3202), from instance square 12850. Hiding only that slot changed 248 pixels on installation and replacement, and 675 in the ordinary scene after exit. Focused tests exercise owner changes, removal and reuse of the same slot, preserved identity across replacement, cleared action and interaction state on reuse and independent overlay ownership.

### Verified animated instance scenery

Cache 2777 fireplace 24970 uses untextured model 2251 and sequence 478. Source (3205,3221) on plane 0 is offset (5,5) in chunk (400,402). Rotation 2 into destination chunk (401,400) anchors its 1×3 footprint at (3210,3200). SdMapDataLoader bakes the four keyframes in cycle order, including intermediate skeletal-group transforms. SceneBuffer packs separate opaque and alpha ranges. The installed square retains a GPU buffer and selects ranges on the 500 ms loop. Replacement transfers the playback epoch for matching placement, orientation and sequence at the atomic swap.

The terrain Chromium workflow sends two rebuild-region packets, compares isolated fireplace pixels at two sequence times and requires the original epoch and pixel masks on the replacement. Textured animated groups, including their UVs, remain open.

### Verified static instance scenery

Cache 2777 defines Flower (blueflower, loc 1187) with model 1610. Plane 0, region (50,50), chunk (401,400), offset (6,3), footprint 1×1. Pinned SceneBuilder adds chunk rotation to source orientation and rotates the anchor using its footprint. SdMapDataLoader groups lit models for SceneBuffer.addModel. In Python_RS, SceneBuilder.addLoc and Scene.light supply the transformed model to SdMapDataLoader.instanceTerrainSquares. SceneBuffer.addOpaqueLoc packs its baked corner shades. The terrain worker appends the placement after terrain, WebGLMapSquare installs the shared buffer and the scenery draw uses gl.drawArrays(TRIANGLES).

| Template | Destination | Rotation | First vertex | Vertex count | Chromium pixels changed (inclusive bounds) |
| --- | --- | ---: | ---: | ---: | --- |
| 6573184 | 3214,3203 | 0 | 438 | 174 | 69 (449–464, 300–310) |
| 6573186 | 3211,3201 | 1 | 438 | 174 | 92 (435–451, 384–396) |

The diagnostic splits the opaque batch around just that flower. Both restored frames matched byte for byte. Each flower adds 6,264 vertex bytes per installation and reuses the square buffer each frame.

### Verified terrain draw

Revision 243, cache 2777, plane 0. Region 12850 (50,50), source chunk (401,400), offset (4,2). The ordinary export at (3212,3202) has overlay shape 1, rotation 3, overlay RGB 7166763 and floor RGB 7890955. The packet puts the source chunk at destination chunk (6,6) with scene origin (3160,3152). Both templates decode underlay 50, overlay 22 and height −240. Rotation 1 changes the overlay rotation to 0.

| Capture | Template | World tile | Local tile | Six uint32 indices at byte offset | Changed pixels (inclusive x, y) |
| --- | --- | --- | --- | ---: | --- |
| Ordinary | — | 3212,3202 | square 12,2 | 19128 | 169 (421–445, 337–354) |
| Instance | 6573184 | 3212,3202 | scene 52,50 | 816 | 664 (421–461, 337–367) |
| Rotated | 6573186 | 3210,3203 | scene 50,51 | 456 | 859 (358–399, 354–393) |
| Ordinary after exit | — | 3212,3202 | square 12,2 | 19128 | 169 (421–445, 337–354) |

The terrain workflow uses the cache server, worker pool, server rebuild encoders, `OsrsClient.applyServerPacket` and renderer installation. The diagnostic locates each tile's triangles in the expanded picking mesh, omits just those indices from the bound element buffer and restores them at the same camera and timestamp. All four restored captures match their original frames pixel for pixel at 800×600. Ordinary scenery occludes part of the selected terrain tile.

**Cold instance entry and exit.** A fresh browser page replays revision-243 game messages through the login UI against the live cache server. Source tile (3212,3202), template 6573184, maps to (6436,34) with the player at (6436,36). Cache index 5 has no ordinary group for destination square (100,0). The scenario checks that entry makes zero ordinary-square requests and waits for the installed instance before exposing the session. With the application canvas, suppressing the six indices at byte offset 816 changed 543 pixels. The normal rebuild and position update returned to (3212,3204); suppressing the source tile at offset 19128 changed 139 pixels. Each restoration reproduced its capture. These are browser rebuild tests; the game server separately redirects stale instance-space account saves to their spawn.

**Pinned TSPS.** In `client/render/loader/SdMapDataLoader.ts`, ordinary regions enter `SceneBuilder.buildSceneSteps`. Instance templates enter `buildInstanceSceneSteps`, which selects source-plane records and rotates tile offsets and overlays at their destination. Both finish in `client/rs/scene/SceneBuilder.ts` with `addTileModels`, minimum levels, floor collision, scenery lighting, bridge links and recomputed minimum levels. `Scene.calculateTileLights` supplies corner lights and `SceneTileModel` selects underlay/overlay faces. `render/buffer/SceneBuffer.ts:addTerrainSteps` visits terrain by chunk and calls `render/loader/FarScene.ts:addTerrainCell`; draw ranges carry an index byte offset and element count. `SdMapDataLoader.load` transfers packed vertices, indices, height and material data. `render/render/instance.ts:doInstanceSceneBuild` queues the completed instance for replacement. `render/render/streaming.ts` stages the upload. `render/WebGLMapSquare.ts:createWorldVertexArray` binds attribute 0 as three unsigned integer words (12-byte SD stride) and a uint32 element buffer. The main opaque draw binds `SceneUniforms`, map position, world-entity transform, model info, height map, texture array and materials. `render/DrawBackend.ts` submits selected ranges. `render/shaders/main.vert.glsl` transforms the vertex and emits clip-W-weighted HSL. `main.frag.glsl` uses per-pixel HSL for the untextured native-banding setting and samples the texture array for textured faces. The measured numerical offsets above belong to Python_RS.

**Python_RS.** Ordinary cache input comes from `web/export_scene.py`. An instance uses `web/rs/scene/SceneBuilder.js` for chunk decoding, destination blending and tile material selection before scenery lighting. `web/render/loader/SdMapDataLoader.js` supplies the square inputs. Both reach the worker's `terrain` operation, `makeGeometry`, `SceneBuffer.addTerrain` and `indexTerrain`. The worker transfers unique vertices, uint32 indices, expanded pick faces and the height texture. Both use `installSquare`, `queueStreamMapData`, `WebGLMapSquare` and the same draw loop. The instance swaps the visible meshes only after its new squares install. Geometry outlives each frame. Python_RS retains its 36-byte position/RGB-or-HSL/UV/layer layout at offsets 0/12/24/32. `scene.js` binds that VAO and EBO, sets the square offset and view-projection matrix and submits `drawElements(TRIANGLES, count, UNSIGNED_INT, 0)`. The vertex shader decodes packed underlay HSL to RGB before interpolation. Blended corner hues can cross packed palette rows and produce bright stripes with per-pixel HSL lookup. Pinned TSPS covers this in `terrain-corner-hues.test.ts` and selects RGB interpolation for smooth terrain. Startup now loads avatar and texture metadata independently of any square. The renderer suspends normal streaming on instance entry. One installed scene owns its destination meshes; compatible refreshes may install while newer builds are pending, and an older completion cannot displace a newer installed build. Python_RS still partitions that scene into 64-tile GPU submeshes. Exact TSPS packed vertex layout and native overlay HSL remain open.

**Local measurements.** On the same ordinary square, terrain vertex-plus-index upload fell from 948,132 bytes (26,337 expanded vertices) to 746,040 bytes. Either isolated instance went from 13,824 to 11,040 bytes. These are per installation. Steady terrain draws reuse both buffers. In a separate terrain-only Node replay (25 paired trials, ten warm-ups), median CPU build and packing times in ms were 12.13 → 11.78 ordinary, 0.58 → 0.57 unrotated and 0.34 → 0.32 rotated. That ordinary replay used clamped square borders. Chromium SwiftShader timer queries on eight draws measured 1.09 → 1.39 ms unrotated and 1.35 → 1.65 ms rotated; the ordinary query did not return a valid sample in that run. The upload reduction is repeatable. The timings do not establish a frame-time improvement.

## Open — NPC extended updates

- [ ] Connect emitted overhead speech and interaction options to their browser consumers.
- [ ] Trace head icons, spot-animation slots, timed tint/fade, base-animation overrides, model/type customisation and world-view fields from actual revision-243 producers through `OsrsClient.applyNpcBlocksBinary`. Verify receipt order, start/end cycles, clearing and observer visibility.

## Open — shared dependencies

- **Cache loading.** Compare `OsrsClient.initCache` and its callers for phased definitions, native models and textures, sparse DAT2/JS5 retries, chunk distribution and persistence. Check worn-player composition and asset availability before sign-in and on cold first use.
- **Worker jobs.** Trace custom definitions, items, models, custom and sampled animations, minimap, world-map tiles and sprite/texture export. Check invalidation and cancellation at the callers.
- **Map streaming.** Compare pending-square reuse across grid generations, square-cache keys, instance refresh on cache hits, server scene-base grids, far-only detail, instance grids and separate indexed geometry sources. Coordinate view-distance changes with the terrain plan.

## Verification and deferred checks

Run focused tests for packet and client-state changes. Use Chromium or the visible-draw profiler for rendering and timing claims. Repeat transformed-player actions and animated scenery checks when changing shared loaders, residency or square ownership. [Visible-draw workflow](https://github.com/MouldyToast/Python_RS/actions/workflows/webgl-visible-draw.yml)

First-pose timing is acceptable. Reopen profiling only for a reproducible slowdown. The cow defend/death fallback has deterministic coverage; its live forced-miss transition remains unverified. [Completed work and regression evidence](https://github.com/MouldyToast/Python_RS/blob/ca4750d1d92e353a2939a5eb429564c2a3b771a9/docs/TSPS-NPC-upgrade-plan.md)
