# Revision 243 WebGL actor upgrade plan

Use revision **243** and cache **2777**. Trace the caller and callee in pinned TSPS and preserve their module paths, symbols, ownership and execution order. TSPS `client/` corresponds to Python_RS `web/`. [Pinned TSPS source](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22)

## In progress — instance scenes and NPC ownership

**Next change:** verify visible ordinary and instance terrain before packing instance animation vertices or rehoming NPCs. Use ordinary → unrotated instance → rotated instance → ordinary and compare tile-only suppression captures.

Cache 2777 fixture: plane 0, region 12850 (50,50), world (3212,3202), source chunk (401,400), offset (4,2). The ordinary export has overlay shape 1, rotation 3, overlay RGB 7166763 and floor RGB 7890955. At destination chunk (6,6) in scene-local units, template 6573184 decodes to tile (52,50) and template 6573186 to (50,51). Both decode underlay 50, overlay 22 and height −240. The rotated overlay has rotation 0. Ordinary tile verified in Chromium at 800×600 with the player at (3212,3204). Omitting vertices [4782,4788) from the installed square changed 169 pixels (inclusive bounds x=421–445, y=337–354). Restoring the range reproduced the complete frame. The terrain workflow scenario repeats the check and saves all three frames. Instance captures and the return from the instance remain open.

Pinned `client/render/loader/SdMapDataLoader.ts` selects `buildSceneSteps` or `buildInstanceSceneSteps`. Both call `addTileModels`, set minimum levels and floor collision, light scenery in model mode, apply bridge links and recompute minimum levels. `SceneBuffer.addTerrainSteps` consumes the finished scene. `WebGLMapSquare` binds packed interleaved vertices and unsigned 32-bit indices with per-batch draw ranges. Python_RS ordinary terrain currently passes the `web/export_scene.py` square through the worker’s `terrain` operation, `makeGeometry`, `installSquare`, `WebGLMapSquare` and `drawBuffer` (36-byte interleaved vertices, `drawArrays`). The `instance-terrain` operation returns a decoded scene to `loadInstanceScene`, which only assigns `host.instanceTerrain`. Port destination tile-model construction and connect the installed geometry to frame traversal before claiming a shared draw path.

- [ ] Complete instance geometry and playback. Pack the vertices and UVs, build terrain tile models, expand smoothed animation frames where TSPS does, and submit the geometry for drawing.
- [ ] Complete destination overrides, dynamic location updates, collision-map application and bridge linking.
- [ ] Install and remove the built scene, including entry without an ordinary centre square. The template grid updates at packet receipt. Rehome root NPCs when the renderer installs or removes the scene.
- [ ] Verify overlay placement, picking, culling and footprints through the frame consumers. Exercise removal and slot reuse for stale poses or effects. Verify visible instance draws in Chromium.

## Open — NPC extended updates

- [ ] Connect emitted hitsplats, headbars, overhead speech and interaction options to their browser consumers.
- [ ] Trace head icons, spot-animation slots, timed tint/fade, base-animation overrides, model/type customisation and world-view fields from actual revision-243 producers through `OsrsClient.applyNpcBlocksBinary`. Verify receipt order, start/end cycles, clearing and observer visibility.

## Open — shared dependencies

- **Cache loading.** Compare `OsrsClient.initCache` and its callers for phased definitions, native models and textures, sparse DAT2/JS5 retries, chunk distribution and persistence. Check worn-player composition and asset availability before sign-in and on cold first use.
- **Worker jobs.** Trace custom definitions, items, models, custom and sampled animations, minimap, world-map tiles and sprite/texture export. Check invalidation and cancellation at the callers.
- **Map streaming.** Compare pending-square reuse across grid generations, square-cache keys, instance refresh on cache hits, server scene-base grids, far-only detail, instance grids and separate indexed geometry sources. Coordinate view-distance changes with the terrain plan.

## Verification and deferred checks

Run focused tests for packet and client-state changes. Use Chromium or the visible-draw profiler for rendering and timing claims. Repeat transformed-player actions and animated scenery checks when changing shared loaders, residency or square ownership. [Visible-draw workflow](https://github.com/MouldyToast/Python_RS/actions/workflows/webgl-visible-draw.yml)

First-pose timing is acceptable. Reopen profiling only for a reproducible slowdown. The cow defend/death fallback has deterministic coverage; its live forced-miss transition remains unverified. [Completed work and regression evidence](https://github.com/MouldyToast/Python_RS/blob/ca4750d1d92e353a2939a5eb429564c2a3b771a9/docs/TSPS-NPC-upgrade-plan.md)
