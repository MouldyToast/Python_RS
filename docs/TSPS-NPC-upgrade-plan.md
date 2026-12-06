# Revision 243 WebGL actor upgrade plan

Use revision **243** and cache **2777**. Trace the caller and callee in pinned TSPS and preserve their module paths, symbols, ownership and execution order. TSPS `client/` corresponds to Python_RS `web/`. [Pinned TSPS source](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22)

## In progress — instance scenes and NPC ownership

**Next change:** pack the instance animation vertices referenced by `SceneBuffer.addModelAnimFrame`. The worker already decodes rotated terrain and scenery placements, lights static scenery, resolves observer-specific variants, and builds classic keyframes and skeletal poses. Each pose has opaque and translucent index ranges. The worker retains its native model and ordered face corners for packing. Cache 2777 fixtures include fireplace 24970, rope swing 23131 and spike 46693.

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
