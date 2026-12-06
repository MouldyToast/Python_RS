# Revision 243 WebGL actor upgrade plan

**Start with cold first-pose dispatch and combat fallback.** Square requests, GPU upload preparation and square disposal for the ordinary renderer are now in the corresponding TSPS modules. Use the existing visible-draw probes to separate time waiting for a worker from time waiting for a draw.

Use the pinned TSPS WebGL path as the code, module and naming reference. Python_RS uses the revision-243 wire format and cache 2777. Paths under TSPS `client/` correspond to Python_RS `web/`. This plan covers ordinary NPCs, the player renderer that shares their assets, and their outstanding dependencies. [TSPS reference](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22) · [Audited Python_RS revision](https://github.com/MouldyToast/Python_RS/tree/7b5fbd55394c2d1f29a73efeebfe3a70e16e5b34) · [Earlier implementation history and measurements](https://github.com/MouldyToast/Python_RS/blob/7b5fbd55394c2d1f29a73efeebfe3a70e16e5b34/docs/TSPS-NPC-upgrade-plan.md)

## Remaining work in execution order

### 1. Cold first pose, combat residency and fallback

In the worker-port Chromium/SwiftShader run the overlay cleared at 6.08 s, the cow first appeared at 6.53 s and its first visible animated draw was at 15.51 s. A separate one-step boundary trial uploaded the walking pose before the cow returned to idle but never showed a walking frame. The earlier login-overlay fix addressed a different interval.

Trace `render/npc/AsyncNpcPoseCache`, `DynamicNpcAnimLoader`, `game/worker/NpcPoseJob`, `render/render/init/npcAnimInit` and the map and dynamic paths in `render/render/anim/npc` and `npc2`. Ordinary movement already requests frames on demand. Combat still uses a separate geometry cache. On a missing combat frame, the action renderer now tries the same spawn, model, action and movement-overlay family first, then a resident combat pose from the same spawn and model shown within 150 ms, then its base. Regression coverage includes family priority, grace expiry, eviction and slot reuse. Crossing between movement-worker and combat geometry remains open. Compare the appearance, action frame, movement-overlay frame and render-context keys, actor-owned last pose, missing partners, eviction, owner release, slot reuse and late results. Preserve the default keyframe display. Optional smoothing belongs to the TSPS interpolation/plugin path.

**Late-spawn idle demand.** On the pinned TSPS WebGL path, `render/render/draw.addUnbatchedNpcRenderData` associates a server-linked NPC absent from the batch with its visible owner map. The opaque and alpha frame passes call `render/render/anim/npc2.resolveUnbatchedNpcGeometry`, which requests the selected frame from `DynamicNpcAnimLoader.getFrameGeometry` before trying the base. Python_RS previously skipped the entire bundle until its bind GPU buffer existed. The movement resolver now accepts the prepared model dimensions and material layers while the bind upload is pending. It still relies on the CPU model result. The previous cold Chromium run on 83766e97 with added probes took 1,237 ms to first demand (bind requested at 1 ms, returned at 673 ms, upload at 961 ms) and 5,542 ms to visible idle.

The revision-243/cache-2777 cow profiler now distinguishes first dispatch from the dispatch supplying the visible buffer. On Chromium 158/SwiftShader in a fresh Lumbridge session, first demand preceded bind upload (69.6 vs 70.0 ms from packet). First dispatch followed demand by 302 ms, the drawn buffer's dispatch by 6,353 ms, and visible idle took 6,864 ms. In the separate boundary session, first demand preceded bind upload at 1,759 ms, first dispatch followed demand by 12 ms, and the drawn buffer's dispatch followed demand by 2,655 ms. Visible idle/walk/combat took 4,755/602/651 ms. A second cow in that same session showed idle in 541 ms. Both boundary squares drew their expected owner without duplication. One Lumbridge single-step trial uploaded the walk at 526 ms but the next observed draw was already idle at 937 ms. Keep the missed walk open. These timings verify ordering and show substantial run-to-run variation.

Next trace the first requested frame through worker admission, busy returns, retry, replacement by a later frame and publication to the same spawn. Record cache-group response times on that request and identify which request supplies the first visible draw. Compare the CPU bind/material dependency for a late type with the TSPS loader. The original 3.35 s interval has no intermediate timestamps and cannot be attributed retrospectively.

For a cold and warm run record packet receipt, first demand, queue dispatch, cache-group response, worker completion, GPU upload and visible draw of the same frame. Compare the first divergent stage with TSPS before changing scheduling. Cover two same-type NPCs fighting out of phase, cow 2790 sequences 5849/5850/5851, sheep near (3213, 3258), and NPC 2854 in a crowded scene. Record transfer and resident bytes when changing the cache.

### 2. Remaining NPC appearance and player playback checks

| Case | Reference and acceptance |
| --- | --- |
| Observer-dependent NPC morph | Compare `NpcModelLoader.getModel` and effective appearance selection for two observers with different vars. Exercise a nested child, an absent child and inherited movement. Verify an old pose cannot appear on the replacement. |
| NPC materials, lighting and alpha | Bind, walk and action share a model builder. Storm Cloud 488 already has matching material, UV and mipmap checks for bind and movement. Compare a visible textured idle-to-attack transition with TSPS, including lighting, face priorities, alpha, bounds and opaque/alpha ordering. Keep asymmetric integer scale and legacy/skeletal frame fixtures as regressions. |
| Player action during movement | Follow `game/PlayerAnimController` and `render/player/PlayerRenderer`. Compare masked and unmasked actions, legacy and skeletal frames, hand-item overrides and cancellation. Verify the selected action and movement partner on the actual draw. |
| Equipped remote player | Keep the weapon equipped through a nearby player's first walk and run. Record the worn appearance, selected equipment-specific sequences and visible poses. Existing equip/unequip and potentially warm remote walking checks do not establish this case. |
| Shared-path regressions | Repeat transformed-player action and animated-scenery checks after changing shared loaders, residency or square ownership. Compare both observers where they can see different state. |

### 3. Remaining movement, instance and effect semantics

- **Movement and facing.** Compare face-tile, face-angle, instant turns and exact movement with `NpcMovementSync`, `NpcEcs` and `NpcClientTick`. Identify the revision-243 producer, mask and byte order first. Replay target release, teleport and morph footprint changes on both observers. Reference fixtures include TSPS `npc-exact-move.test.ts` and `npc-face-angle-hidden-models.test.ts`.
- **Instances and presentation.** Follow `NpcRenderTemplate`, `NpcInstanceFlushController`, `NpcPriorityPass` and the frame consumers for instance and world-view ownership, rehoming, picking, culling, footprint and painter ordering. Ordinary root-square crossing already has a live check. Verify instance entry/exit, removal and reuse of a server slot without inherited poses or effects.
- **Extended blocks.** Use `OsrsClient.applyNpcBlocksBinary` as the field checklist. Connect emitted hitsplats, headbars, overhead speech and interaction options to their browser consumers. Trace head icons, spot-animation slots, timed tint/fade, base-animation overrides, model/type customisation and world-view fields to actual revision-243 producers. Record application order, start/end cycles, clearing and observer visibility for each supported field.

### 4. Remaining cache, worker and map capabilities

The active worker modules use HTTP cache groups, Python-supplied resolved NPC fields and texture pixels, and Python_RS interleaved geometry. Their matching names make direct comparison possible. The following TSPS capabilities still have dependencies of their own:

- Trace `OsrsClient.initCache` and phased loading for definition archives, native model and texture access, sparse DAT2/JS5 misses, chunk distribution and persistence. Include normal worn-player composition. Verify what is available before sign-in and what a cold first use fetches.
- Port the corresponding registry and worker methods for custom definitions, items, models, custom and sampled animations, then the minimap, world-map tile and sprite/texture export jobs. Exercise their real callers, invalidation and cancellation.
- Compare TSPS carry-forward of compatible pending square payloads across grid generations as well as square-cache keys and instance refresh on cache hits, server scene-base grids, far-only detail and instance grids. Python_RS currently keeps a 3×3 resident window and caches terrain separately from observer geometry. Coordinate view-distance changes with the separate terrain plan.

## Completed scope to retain as regressions

| Area | Verified scope |
| --- | --- |
| Ordinary root NPC updates | Native SMALL/LARGE V6 observer frames, ordered application, queued steps, interaction-facing rotation and per-instance movement/action counters. Existing two-observer captures verify transport and cycle state. |
| Animation and bind data | Native sequence definitions before sign-in, frame/base/skeletal groups in renderer and workers, worker index-7 NPC models, ordered merge/recolour/retexture, missing-part retry and asymmetric integer scale. Sampled legacy and skeletal worker geometry was compared against the previous path. |
| Map and worker modules | `game/MapManager.js`, `game/worker/RenderDataWorkerPool.js`, `RenderDataWorker.js` and `NpcPoseJob.js` serve ordinary WebGL jobs. Cache initialization, shared scheduling, pose reservations, cancellation, generation replacement and single-worker fallback are covered. |
| Ordinary square installation and disposal | `render/render/streaming2.queueLoadMap` prepares the worker request. `render/render/streaming` queues completed results. `WebGLMapSquare.prepareLoad` and `MapGeometryUpload.step` prepare the current interleaved terrain buffer before replacement. The player square publishes first. Regressions cover partial cancellation, write failure, replacement and ownership of a reused height texture. TSPS's separate indexed geometry sources remain part of the geometry-format work. |
| Ordinary square draw and login | Per-square instance ownership, shared static model per resolved type, opaque/alpha ranges and foreground readiness. Chromium confirmed late spawn, boundary ownership without duplicate draws, populated login, Varrock entry and Lumbridge revisit. |
| Player baseline | Default keyframes and movement phase, local movement with reduced motion, visible local and nearby idle/walk/run/action playback, and equip/unequip appearance changes. Live feedback confirmed immediate player movement animation. |

## Verification and handover

Use the matching TSPS symbol and the same revision-243 fixture on both sides. Record the first divergent cycle, buffer or visible draw and the exact commit tested. For browser timings state the cache state, observer and renderer. The worker-port checkpoint passed 86 JavaScript tests and 71 Python tests.

From the repository root, the existing checks are:

```sh
node --test tests/*.mjs
python -m unittest discover -s tests
python -m tools.profile_npc_square_entry --cache .runelite-offline/cache
python -m tools.profile_npc_poses --cache .runelite-offline/cache --cross-square
python -m tools.profile_player_poses --cache .runelite-offline/cache --observer
```

The profilers use a development server, Playwright, Chromium and test accounts. Use `--chromium PATH` for a locally installed Chromium executable. After each verified increment, push to `rev243_WebGL` and update only the affected open item and regression evidence.
