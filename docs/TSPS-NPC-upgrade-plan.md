# Revision 243 WebGL actor upgrade plan

Use revision **243** and cache **2777**. Trace the caller and callee in pinned TSPS and preserve their module paths, symbols, ownership and execution order. TSPS `client/` corresponds to Python_RS `web/`. [Pinned TSPS source](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22)

## In progress — instance scenes and NPC ownership

**Next change.** Connect NPC overhead speech and interaction options to their browser consumers.

- [ ] Extend static submission beyond opaque untextured faces of shape 10. Cover textured and translucent batches, other shapes, wall offsets and bridge visibility.
- [ ] Complete destination overrides, dynamic location updates, floor collision and bridge linking. Check upper-plane surfaces, cutouts, picking, culling and footprints.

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

## Verified player corner movement

Revision 243, cache 2777, plane 0. Lumbridge loc 10778 (`pvpw_armourstand_bush`, shape 10, rotation 1) occupies (3223,3217). The server rejects the direct diagonal from (3223,3218) to (3224,3217) and routes through (3224,3218). A run confirms only (3224,3217) at traversal 2. Two walking ticks confirm (3224,3218) and (3224,3217) at traversal 1. The Chromium scenario checks actual player draw offsets with WebGL occlusion queries and verifies both legs for the local run, the local walk and the observed remote run. Run it with `python -m tools.profile_player_movement --cache PATH` or the `player-corner` visible-draw scenario.

Pinned TSPS `PlayerSyncManager` applies effective traversal before `PlayerMovementSync.receiveUpdate`. A run endpoint goes through `buildRunTargetPath` and `OsrsRouteFinder32.findRouteSize1` using the scene collision callback. `applyPath` trims the queue to the confirmed origin, and `PlayerEcs` consumes fine-coordinate steps on 20 ms client cycles. Python_RS carries effective traversal through the prepared browser snapshot for both observers, including control overrides and a run with only one valid step. Native `PLAYER_INFO` keeps its original displacement encoding. The browser's size-one finder reads a 5×5 window of live server collision flags on the destination plane for each run. The player ECS uses the reconstructed turns and retains pending confirmed steps when the next snapshot arrives early. Focused checks cover open diagonals, changing collision flags, idle and early walk updates, exact movement, plane changes and teleports. The original reported tile was unspecified. Live door transitions and instance corners still lack dedicated Chromium scenarios.

For movement animation, pinned TSPS selects the directional pose using the rotation at the start of the client cycle. The web player queue now records that yaw before turning and signals confirmed movement so interruptible actions clear. A replay against the pre-corner implementation produced identical native `PLAYER_INFO` bytes and endpoints for straight runs, corner runs, single-step runs, control walks and control runs. Those packet checks do not exercise RuneLite's renderer.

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
