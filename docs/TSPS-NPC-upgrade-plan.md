# Revision 243 WebGL actor upgrade plan

Use revision **243** and cache **2777**. Follow the caller, callee and execution order in pinned TSPS. Its `client/` paths correspond to Python_RS `web/` paths. [Pinned TSPS source](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22)

## NPC updates and combat overlays

- [ ] **Next NPC change — overhead speech.** Connect the emitted text block to its live browser consumer. Verify display lifetime and clearing on removal or slot reuse. Connect emitted interaction options separately.
- [ ] Trace head icons, spot-animation slots, timed tint/fade, base-animation overrides, model/type customisation and world-view fields from revision-243 producers through `OsrsClient.applyNpcBlocksBinary`. Check receipt order, start and end cycles, clearing and observer visibility.
- [ ] Review live hitsplat and headbar placement against the NPC’s ground anchor and model height. Verify the cow defend/death fallback during a live forced miss.

## Ordinary scenery and terrain

- [ ] **Next scene-worker change — scenery placement and model selection.** Move ordinary location decoding, shape-to-model selection, multiloc variants and used texture discovery out of the live Python square builder. Compare all four planes against Python on cache 2777, starting with squares (50,50), (51,50) and (50,51).
- [ ] Move scenery shadow-corner generation to the worker. Compare shadows from walls and model footprints across shared square edges. Python still reads meshes for these shadows and for scenery animation.
- [ ] Match the TSPS packed vertex layout and native overlay HSL path. Check both native and smooth terrain rendering.

## Instance scenery and scene updates

- [ ] Extend static submission beyond opaque, untextured shape 10. Cover textured and translucent batches, other shapes, wall offsets and bridge visibility.
- [ ] Finish textured animated scenery groups, including UVs. Verify texture coordinates and playback across instance replacement.
- [ ] Complete destination overrides, dynamic location updates, floor collision and bridge linking. Check upper-plane surfaces, cutouts, picking, culling and footprints.

## Actor models and movement

- [ ] Finish worn-player composition in the worker. Kit selection, item-specific substitutions and mesh assembly still depend on Python. Check transformed-player actions when changing the shared loaders.
- [ ] Track the remaining Python bind-mesh consumers in `CacheScenes` for static NPC JSON, skinned models and baked animations. Preserve compatibility while moving live consumers.
- [ ] Compare player corner traversal and animation timing with pinned TSPS. Use the two-leg run from (3223,3218) via (3224,3218) to (3224,3217) to check speed and continuous run-pose selection for local and observed players.

## Shared cache and map streaming

- [ ] Compare phased loading in `OsrsClient.initCache`, sparse DAT2/JS5 retries, chunk distribution and persistence. Check asset availability before sign-in and on cold first use.
- [ ] Trace worker job ownership, invalidation and cancellation for custom definitions, items, models, custom and sampled animations, minimap, world-map tiles and sprite/texture export.
- [ ] Check pending-square reuse across grid generations, square-cache keys, instance refresh on cache hits, server scene-base grids, far-only detail, instance grids and separate indexed geometry sources. Coordinate view-distance changes with the terrain plan.
