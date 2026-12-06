# Revision 243 WebGL actor upgrade plan

**Next: compare the Lava dragon melee frame with pinned TSPS.** Use revision 243 and cache 2777. Follow the pinned TSPS caller, callee, module ownership and execution order. TSPS `client/` corresponds to Python_RS `web/`. [Pinned TSPS source](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22)

## Actor appearance and playback

- [ ] **Textured NPC action.** Cache-2777 Lava dragon 6593 has 120 faces using texture 31. Chromium produced visible idle and melee attack draws with its configured sequence 80. The outstanding comparison is the resulting UVs, lighting, bounds and pass selection against pinned TSPS on that attack frame. Storm Cloud 488 already covers bind and movement materials.

Two Chromium observers watched the same Gertrude spawn (type 3500). Changing varp 180 on one account replaced form 7284 with 7723, hid it, then restored 7284. The other observer continued drawing 7284. The draw probe checked the submitted pose against the selected form. Nested-child resolution has separate decoder coverage.

Live checks accepted: cows, goblins, men and rats; player idle, walk, run, fishing, woodcutting, basic melee and other tested skilling actions; and equipped remote-player movement. Projectiles were outside these checks. Existing controller tests retain masked/unmasked, skeletal, hand-item override and cancellation coverage; revisit an individual pairing if it shows a visible regression.

## NPC movement, instances and effects

- [ ] **Movement and facing.** Trace the revision-243 producer, mask and byte order for face-tile, face-angle, instant turns and exact movement. Compare `NpcMovementSync`, `NpcEcs` and `NpcClientTick`. Replay target release, teleport and morph footprint changes for both observers. Use TSPS’s `npc-exact-move.test.ts` and `npc-face-angle-hidden-models.test.ts`.
- [ ] **Instance and world-view ownership.** Trace `NpcRenderTemplate`, `NpcInstanceFlushController` and frame consumers through instance entry/exit, rehoming, picking, culling and footprints. Verify removal and slot reuse without stale poses or effects. Ordinary root-square crossings and the root-world 6011 painter pass already have coverage.
- [ ] **Extended update blocks.** Connect emitted hitsplats, headbars, overhead speech and interaction options to browser consumers. Use `OsrsClient.applyNpcBlocksBinary` to trace head icons, spot-animation slots, timed tint/fade, base-animation overrides, model/type customisation and world-view fields to actual revision-243 producers. Verify order, start/end cycles, clearing and observer visibility.

## Broader dependencies

- **Cache loading.** Trace `OsrsClient.initCache` through phased definition loading, native model/texture access, sparse DAT2/JS5 retries, chunk distribution and persistence. Include worn-player composition and pre-sign-in versus cold-first-use availability.
- **Remaining worker jobs.** Compare custom definitions, items, models, custom/sampled animations, minimap, world-map tiles and sprite/texture export. Verify real callers, invalidation and cancellation.
- **Map streaming.** Compare pending-square reuse across grid generations, square-cache keys, instance refresh on cache hits, server scene-base grids, far-only detail, instance grids and separate indexed geometry sources. Coordinate view-distance changes with the terrain plan.

## Deferred checks and regression evidence

Live timing is acceptable. Reopen queue profiling for a reproducible slowdown. Historical cases include crowded-scene admission, cold textured setup, intermittent one-step walk and boundary combat draws, sheep near (3213, 3258) and NPC 2854. Cow defend/death fallback with an unavailable frame has deterministic coverage; a live forced-miss transition is still unverified.

Run relevant tests for each change. Use a visible-draw probe for a draw or timing claim. Repeat transformed-player actions and animated scenery when changing shared loaders, residency or square ownership. Update the affected checkbox or narrow its remaining acceptance condition, then push verified changes to `rev243_WebGL`.

The previous plan contains the completed implementation record, profiler commands, full timing traces and regression cases. The checkpoint at `ea51922e` passed 107 JavaScript and 72 Python tests. [Archived plan and evidence](https://github.com/MouldyToast/Python_RS/blob/ea51922e9bfce1182c502eab93a5fa65348306ef/docs/TSPS-NPC-upgrade-plan.md)
