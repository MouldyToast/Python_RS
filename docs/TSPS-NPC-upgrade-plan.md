# Revision 243 WebGL actor upgrade plan

**Start with square installation and disposal.** The ordinary WebGL path already uses the TSPS-named map manager, render pool and worker. The next comparison is how a completed worker result becomes a drawable square and what happens to its buffers when the square is refreshed, replaced or evicted.

Use the pinned TSPS WebGL path as the code, module and naming reference. Python_RS uses the revision-243 wire format and cache 2777. Paths under TSPS `client/` correspond to Python_RS `web/`. This plan covers ordinary NPCs, the player renderer that shares their assets, and their outstanding dependencies. [TSPS reference](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22) · [Audited Python_RS revision](https://github.com/MouldyToast/Python_RS/tree/7b5fbd55394c2d1f29a73efeebfe3a70e16e5b34) · [Earlier implementation history and measurements](https://github.com/MouldyToast/Python_RS/blob/7b5fbd55394c2d1f29a73efeebfe3a70e16e5b34/docs/TSPS-NPC-upgrade-plan.md)

## Remaining work in execution order

### 1. Square installation, replacement and GPU disposal

Trace TSPS `render/render/streaming2.ts` from the worker request, `render/render/streaming.ts` through queued and pending map uploads, and `render/WebGLMapSquare.ts` through preparation, installation and disposal. Compare with `installSquare` in Python_RS `web/scene.js`, `web/render/WebGLMapSquare.js` and `web/game/MapManager.js`. Move responsibilities to the matching modules as each path is ported.

Verify cold login, region entry without relogging, warm revisit, cancellation during upload, and replacement while the old square is drawable. Check that superseded results cannot publish, resources are released once, and actor and scenery buffers remain valid. Keep the verified login condition: when the required foreground squares are drawable, later observer updates do not hold the overlay.

### 2. Cold first pose, combat residency and fallback

In the worker-port Chromium/SwiftShader run the overlay cleared at 6.08 s, the cow first appeared at 6.53 s and its first visible animated draw was at 15.51 s. A separate one-step boundary trial uploaded the walking pose before the cow returned to idle but never showed a walking frame. The earlier login-overlay fix addressed a different interval.

Trace `render/npc/AsyncNpcPoseCache`, `DynamicNpcAnimLoader`, `game/worker/NpcPoseJob`, `render/render/init/npcAnimInit` and the map and dynamic paths in `render/render/anim/npc` and `npc2`. Ordinary movement already requests frames on demand. Combat still has separate residency and fallback. Compare the appearance, action frame, movement-overlay frame and render-context keys, actor-owned last pose, missing partners, eviction, owner release, slot reuse and late results. Preserve the default keyframe display. Optional smoothing belongs to the TSPS interpolation/plugin path.

For a cold and warm run record packet receipt, first demand, queue dispatch, cache-group response, worker completion, GPU upload and visible draw of the same frame. Compare the first divergent stage with TSPS before changing scheduling. Cover two same-type NPCs fighting out of phase, cow 2790 sequences 5849/5850/5851, sheep near (3213, 3258), and NPC 2854 in a crowded scene. Record transfer and resident bytes when changing the cache.

### 3. Remaining NPC appearance and player playback checks

| Case | Reference and acceptance |
| --- | --- |
| Observer-dependent NPC morph | Compare `NpcModelLoader.getModel` and effective appearance selection for two observers with different vars. Exercise a nested child, an absent child and inherited movement. Verify an old pose cannot appear on the replacement. |
| NPC materials, lighting and alpha | Bind, walk and action share a model builder. Storm Cloud 488 already has matching material, UV and mipmap checks for bind and movement. Compare a visible textured idle-to-attack transition with TSPS, including lighting, face priorities, alpha, bounds and opaque/alpha ordering. Keep asymmetric integer scale and legacy/skeletal frame fixtures as regressions. |
| Player action during movement | Follow `game/PlayerAnimController` and `render/player/PlayerRenderer`. Compare masked and unmasked actions, legacy and skeletal frames, hand-item overrides and cancellation. Verify the selected action and movement partner on the actual draw. |
| Equipped remote player | Keep the weapon equipped through a nearby player's first walk and run. Record the worn appearance, selected equipment-specific sequences and visible poses. Existing equip/unequip and potentially warm remote walking checks do not establish this case. |
| Shared-path regressions | Repeat transformed-player action and animated-scenery checks after changing shared loaders, residency or square ownership. Compare both observers where they can see different state. |

### 4. Remaining movement, instance and effect semantics

- **Movement and facing.** Compare face-tile, face-angle, instant turns and exact movement with `NpcMovementSync`, `NpcEcs` and `NpcClientTick`. Identify the revision-243 producer, mask and byte order first. Replay target release, teleport and morph footprint changes on both observers. Reference fixtures include TSPS `npc-exact-move.test.ts` and `npc-face-angle-hidden-models.test.ts`.
- **Instances and presentation.** Follow `NpcRenderTemplate`, `NpcInstanceFlushController`, `NpcPriorityPass` and the frame consumers for instance and world-view ownership, rehoming, picking, culling, footprint and painter ordering. Ordinary root-square crossing already has a live check. Verify instance entry/exit, removal and reuse of a server slot without inherited poses or effects.
- **Extended blocks.** Use `OsrsClient.applyNpcBlocksBinary` as the field checklist. Connect emitted hitsplats, headbars, overhead speech and interaction options to their browser consumers. Trace head icons, spot-animation slots, timed tint/fade, base-animation overrides, model/type customisation and world-view fields to actual revision-243 producers. Record application order, start/end cycles, clearing and observer visibility for each supported field.

### 5. Remaining cache, worker and map capabilities

The active worker modules use HTTP cache groups, Python-supplied resolved NPC fields and texture pixels, and Python_RS interleaved geometry. Their matching names make direct comparison possible. The following TSPS capabilities still have dependencies of their own:

- Trace `OsrsClient.initCache` and phased loading for definition archives, native model and texture access, sparse DAT2/JS5 misses, chunk distribution and persistence. Include normal worn-player composition. Verify what is available before sign-in and what a cold first use fetches.
- Port the corresponding registry and worker methods for custom definitions, items, models, custom and sampled animations, then the minimap, world-map tile and sprite/texture export jobs. Exercise their real callers, invalidation and cancellation.
- Compare TSPS square-cache keys and instance refresh on cache hits, server scene-base grids, far-only detail and instance grids. Python_RS currently keeps a 3×3 resident window and caches terrain separately from observer geometry. Coordinate view-distance changes with the separate terrain plan.

## Completed scope to retain as regressions

| Area | Verified scope |
| --- | --- |
| Ordinary root NPC updates | Native SMALL/LARGE V6 observer frames, ordered application, queued steps, interaction-facing rotation and per-instance movement/action counters. Existing two-observer captures verify transport and cycle state. |
| Animation and bind data | Native sequence definitions before sign-in, frame/base/skeletal groups in renderer and workers, worker index-7 NPC models, ordered merge/recolour/retexture, missing-part retry and asymmetric integer scale. Sampled legacy and skeletal worker geometry was compared against the previous path. |
| Map and worker modules | `game/MapManager.js`, `game/worker/RenderDataWorkerPool.js`, `RenderDataWorker.js` and `NpcPoseJob.js` serve ordinary WebGL jobs. Cache initialization, shared scheduling, pose reservations, cancellation, generation replacement and single-worker fallback are covered. |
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
