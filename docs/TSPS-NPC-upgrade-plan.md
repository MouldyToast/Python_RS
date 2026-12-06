# Revision 243 WebGL actor upgrade plan

**Next up is NPC exact movement.** Trace the server offsets and cycle bounds through the browser decoder and client tick. Use revision 243 and cache 2777. Follow the pinned TSPS caller, callee, module ownership and execution order. TSPS `client/` corresponds to Python_RS `web/`. [Pinned TSPS source](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22)

## NPC movement, instances and effects

- [ ] **Movement and facing.** Trace the revision-243 producer, mask and byte order for exact movement. Compare `NpcMovementSync`, `NpcEcs` and `NpcClientTick`. Replay target release, teleport and morph footprint changes for both observers. Use TSPS’s `npc-exact-move.test.ts`.
- [ ] **Instance and world-view ownership.** Trace `NpcRenderTemplate`, `NpcInstanceFlushController` and frame consumers through instance entry/exit, rehoming, picking, culling and footprints. Verify removal and slot reuse without stale poses or effects. Ordinary root-square crossings and the root-world 6011 painter pass already have coverage.
- [ ] **Extended update blocks.** Connect emitted hitsplats, headbars, overhead speech and interaction options to browser consumers. Use `OsrsClient.applyNpcBlocksBinary` to trace head icons, spot-animation slots, timed tint/fade, base-animation overrides, model/type customisation and world-view fields to actual revision-243 producers. Verify order, start/end cycles, clearing and observer visibility.

### Verified NPC face-angle path

Pinned TSPS holds `NPC.setFaceAngle` until released. `PlayerSession` passes it to NPC sync. Movement is applied before `OsrsClient.applyNpcBlocksBinary` sets the ECS target rotation and, for instant turns, current rotation. `NpcClientTick` interpolates subsequent cycles. The 512 instant and 1536 gradual cases come from `npc-face-angle-hidden-models.test.ts`.

Python_RS previously sent only the three-bit add direction or an entity/reset FACE block. A stationary spawn with a configured facing and zero turn speed now sets a held angle through `Npc.set_face_angle`. The observer snapshot retains it across tick cleanup. Revision 243 uses NPC_INFO V6 mask `0x08`, a p1_alt1 mode (angle kind 2, instant bit 6), then a one- or two-byte smart angle. Entity/reset requests take precedence for that tick because V6 has one FACE slot. The browser decoder passes the angle through extended-block application to the client turn state. The packet-to-client regression in `tests/test_web_npc_update_decoder.py` checks byte layout, adjacent blocks, held/released updates, zero-speed snap and gradual rotation.

### Verified NPC face-tile path

Pinned TSPS scripts call `NPC.faceTile`. `PlayerSession` passes the one-shot tile into NPC sync. On receipt, movement enters the queue before `OsrsClient.applyNpcBlocksBinary` applies `NpcFaceTile.applyNpcFaceTile`. The turn uses the current fine position and the NPC footprint, leaves the current rotation intact, and ignores a coincident target.

Python_RS now exposes `Npc.face_tile(x, z)` to server scripts. The prepared observer snapshot retains the request after live tick cleanup. The native revision-243 FACE block (mask `0x08`) writes p1_alt1 kind Loc, two absolute smart coordinates, then smart `0x11` for a one-tile target. This follows rsprot's `setFaceCoordGrid`, `NpcFaceEncoder`, and `Face.encode`. The browser applies the decoded tile once, after building the actor path. The regression replays the 5×5 east and north cases from TSPS's `npc-exact-move.test.ts` for two observers and checks co-location, gradual rotation, adjacent sequence bytes and cleanup. Entity/reset and held-angle requests retain priority when a script requests multiple kinds in the same native FACE slot.

## Broader dependencies

- **Cache loading.** Trace `OsrsClient.initCache` through phased definition loading, native model/texture access, sparse DAT2/JS5 retries, chunk distribution and persistence. Include worn-player composition and pre-sign-in versus cold-first-use availability.
- **Remaining worker jobs.** Compare custom definitions, items, models, custom/sampled animations, minimap, world-map tiles and sprite/texture export. Verify real callers, invalidation and cancellation.
- **Map streaming.** Compare pending-square reuse across grid generations, square-cache keys, instance refresh on cache hits, server scene-base grids, far-only detail, instance grids and separate indexed geometry sources. Coordinate view-distance changes with the terrain plan.

## Deferred checks and regression evidence

Live timing is acceptable. Reopen queue profiling for a reproducible slowdown. Historical cases include crowded-scene admission, cold textured setup, intermittent one-step walk and boundary combat draws, sheep near (3213, 3258) and NPC 2854. Cow defend/death fallback with an unavailable frame has deterministic coverage; a live forced-miss transition is still unverified.

Run relevant tests for each change. Use a visible-draw probe for a draw or timing claim. Repeat transformed-player actions and animated scenery when changing shared loaders, residency or square ownership. Update the affected checkbox or narrow its remaining acceptance condition, then push verified changes to `rev243_WebGL`.

The previous plan contains the completed implementation record, profiler commands, full timing traces and regression cases. The checkpoint at `ea51922e` passed 107 JavaScript and 72 Python tests. [Archived plan and evidence](https://github.com/MouldyToast/Python_RS/blob/ea51922e9bfce1182c502eab93a5fa65348306ef/docs/TSPS-NPC-upgrade-plan.md)

### Running a visible-draw check

Open **Actions → WebGL visible draw → Run workflow**, select `rev243_WebGL` and choose the NPC scenario. From an authenticated CLI, run `gh workflow run webgl-visible-draw.yml --ref rev243_WebGL -f scenario=lava-dragon`. GitHub prepares Chromium and cache 2777, starts an isolated server and logs in with a fresh browser profile. The default checks Lava dragon 6593 idle and melee. The cow, paired-combat and cross-square options exercise the existing movement and combat probes. A missing visible pose fails the job. Download the profiler log from the run artifacts.
