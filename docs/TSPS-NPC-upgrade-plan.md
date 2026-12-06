# Revision 243 WebGL actor upgrade plan

**Next up is instance-scene rehoming.** Continue with static model lighting and ground contouring in `LocModelLoader.getModel`, then resolve `LocEntity` in `SdMapDataLoader` and install the drawable scene and rehome root NPCs on install and removal. Use revision 243 and cache 2777. Follow the pinned TSPS caller, callee, module ownership and execution order. TSPS `client/` corresponds to Python_RS `web/`. [Pinned TSPS source](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22)

## NPC movement, instances and effects

- [ ] **Instance and world-view ownership.** Verify instance-scene rehoming, picking, culling and footprints through frame consumers. Verify removal and slot reuse without stale poses or effects. Ordinary root-square crossings and the root-world 6011 painter pass already have coverage.
- [ ] **Extended update blocks.** Connect emitted hitsplats, headbars, overhead speech and interaction options to browser consumers. Use `OsrsClient.applyNpcBlocksBinary` to trace head icons, spot-animation slots, timed tint/fade, base-animation overrides, model/type customisation and world-view fields to actual revision-243 producers. Verify order, start/end cycles, clearing and observer visibility.

### Verified NPC packet dispatch and receipt order

`web/game/OsrsClient.js` owns native NPC dispatch. As in pinned TSPS, it decodes the packet, removes old slots, applies spawns and re-adds, applies movement, then calls `applyNpcBlocksBinary`. The actor already has its fine position and queued destinations when the extended block runs. Exact movement clears the old path, face-tile uses the current fine position, an instant angle updates current and target rotation, and a sequence captures the path length at receipt. `NpcEcs.updateClient` advances the resulting state on subsequent client cycles, including actors without a visible morph. Revision 243 retains a decoder per active world.

`test_native_blocks_apply_at_receipt_before_any_snapshot_or_tick` replays four native packets with the same receipt time and server tick. It inspects ECS state after each packet, before publishing any visible actor. The replay checks movement before sequence, exact move before facing and sequence, sequence replacement and clearing, then advances one client cycle. Overlay and interaction-option consumers remain in the extended-update item above.

### Verified NPC face-angle path

Pinned TSPS holds `NPC.setFaceAngle` until released. `PlayerSession` passes it to NPC sync. Movement is applied before `OsrsClient.applyNpcBlocksBinary` sets the ECS target rotation and, for instant turns, current rotation. `NpcClientTick` interpolates subsequent cycles. The 512 instant and 1536 gradual cases come from `npc-face-angle-hidden-models.test.ts`.

Python_RS previously sent only the three-bit add direction or an entity/reset FACE block. A stationary spawn with a configured facing and zero turn speed now sets a held angle through `Npc.set_face_angle`. The observer snapshot retains it across tick cleanup. Revision 243 uses NPC_INFO V6 mask `0x08`, a p1_alt1 mode (angle kind 2, instant bit 6), then a one- or two-byte smart angle. Entity/reset requests take precedence for that tick because V6 has one FACE slot. The browser decoder passes the angle through extended-block application to the client turn state. The packet-to-client regression in `tests/test_web_npc_update_decoder.py` checks byte layout, adjacent blocks, held/released updates, zero-speed snap and gradual rotation.

### Verified NPC face-tile path

Pinned TSPS scripts call `NPC.faceTile`. `PlayerSession` passes the one-shot tile into NPC sync. On receipt, movement enters the queue before `OsrsClient.applyNpcBlocksBinary` applies `NpcFaceTile.applyNpcFaceTile`. The turn uses the current fine position and the NPC footprint, leaves the current rotation intact, and ignores a coincident target.

Python_RS now exposes `Npc.face_tile(x, z)` to server scripts. The prepared observer snapshot retains the request after live tick cleanup. The native revision-243 FACE block (mask `0x08`) writes p1_alt1 kind Loc, two absolute smart coordinates, then smart `0x11` for a one-tile target. This follows rsprot's `setFaceCoordGrid`, `NpcFaceEncoder`, and `Face.encode`. The browser applies the decoded tile once, after building the actor path. The regression replays the 5×5 east and north cases from TSPS's `npc-exact-move.test.ts` for two observers and checks co-location, gradual rotation, adjacent sequence bytes and cleanup. Entity/reset and held-angle requests retain priority when a script requests multiple kinds in the same native FACE slot.

### Verified NPC exact movement

Pinned TSPS scripts call `NPC.exactMove`. The NPC moves to its destination immediately. `PlayerSession` sends offsets back to the origin, two client-cycle delays and a facing angle. A same-type teleport re-add preserves the observer slot. After movement sync, `OsrsClient` applies `NpcExactMove`, then `NpcEcs` clears old steps and advances the glide before ordinary path stepping.

Python_RS exposes `NpcWorld.exact_move` so relocation also updates the zone index. The prepared snapshot carries the one-shot block to each observer. Revision 243 NPC_INFO mask `0x400` follows speech and precedes facing. The four signed offsets use p1, p1_alt1, p1_alt2 and p1_alt1. The start delay, end delay and rotation use p2_alt3, p2 and p2_alt3. The decoder anchors delays to the receiving client cycle. The packet-to-client test reproduces the pinned 5×5 four-tile glide with small and large packets, checking re-add identity, queue clearing, midpoint, facing and arrival after 30 cycles. An ECS test covers a delayed start and nonzero end offsets. These are client-state checks.

### Verified combat target release

Pinned TSPS `PlayerSession` supplies the NPC interaction index. `ClientProtocol.encodeNpcSync` sends an active lock on add and changes to each retained observer. `OsrsClient.applyNpcBlocksBinary` sets the ECS interaction index before `NpcClientTick` resolves the local or remote target. Python_RS previously supplied a late observer's combat target through browser metadata. NPC_INFO V6 now carries it from the prepared NPC snapshot, including for late observers. Explicit FACE requests retain priority.

The packet-to-client regression uses `npc_force_engage` and `clear_npc_player_combat`. One observer is the target, the other enters range a tick later. Both turn east, receive the native FACE reset (mask 0x08, payload 0x98), and retain their heading when the released player moves west. The steady tick emits no additional lock.

### Verified ordinary NPC teleports

Pinned TSPS `NPC.telejump` and `teleportInView` relocate the server NPC. The observer encoder removes and re-adds a retained slot with the jump bit set or clear. For the same type, `OsrsClient` measures distance from the last server tile. `NpcMovementSync` appends one absolute walk target within eight tiles on each axis when jump is clear. A jump or a longer correction snaps to the destination and clears the path, preserving the actor and its active sequence.

Python_RS exposes the two same-plane operations on `NpcWorld`, which owns zone membership. The prepared relocation reaches both revision-243 NPC_INFO encoders. The packet-to-client replay checks small and large packets, the eight- and nine-tile boundary, a short jump, and one observer losing and regaining the NPC while the other keeps the same slot. A fresh actor starts at its destination without inheriting the old sequence. Tests inspect actor and queue state.

### Verified observer morph size and footprint

Pinned TSPS `OsrsClient` creates the NPC ECS slot from the binary spawn type. `NpcMovementSync` uses its size for the actor centre and queued fine-coordinate destinations. Observer variables select the effective model type separately. `ActorFootprint.npcFootprint` reads the ECS type's footprint, falls back to the ECS size and returns zero during an active exact move.

Python_RS now uses the spawn definition for size, turn speed and grounding footprint. Previously the observer's selected child supplied size, so a child-size change caused `applyPath` to discard the queued steps. The two-observer relay and client-cycle regression keeps a 2×2 NPC moving east while one observer switches between 1×1 and 5×5 models and the other keeps the 5×5 model. Both retain their in-flight positions, two queued destinations and configured footprint. This verifies actor state and footprint inputs.

### Verified client world-view ownership and worker updates

Pinned TSPS `OsrsClient.spawnNpcBinary` assigns the view on add and transfers a retained actor when a re-add changes its view. `SdMapDataLoader` gives a world overlay precedence over the tile owner in `NpcRenderTemplate`. Python_RS now carries the decoded view through `NpcEcs` to the square filter. A decoded-frame replay covers root → overlay → root and slot reuse, including release of old sequence and interaction state. The scene uses `game/npc/NpcInstanceFlushController` to snapshot and serialize worker instance updates. Its delayed-worker test verifies that a newer removal supersedes a queued entry and that teardown cancels a queued flush.

The relay now forwards the active boat section from `net/player_info.py`, retaining its entity-local NPC origin independently of the root rebuild base. Pinned TSPS passes world-view context into `NpcUpdateDecoder` before applying removals, spawns and movement. V6 uses separate native observer lists per active world. The browser keeps those lists separate and qualifies non-root actor keys because two boats can use the same HP NPC slot. The relay follows the emitted WORLDENTITY_INFO_V7 membership, supplies the boat definition's HP NPC metadata, and sends ordered decoder resets at rebuild and removal. A native-payload replay through the relay and browser verifies two rafts and a root NPC sharing one slot, a moving retained boat, op-0 removal and count-trim teardown. Overlay scene placement, instance rehoming, picking, culling and live draws are still open.

The browser relay preserves root REBUILD_REGION_V2 and REBUILD_NORMAL_V2 in order with NPC info. A native encoder-to-browser replay covers a rotated source chunk, deduplicated region and XTEA key, instance state at NPC receipt and normal rebuild teardown in the same batch. Pinned TSPS installs the template grid in ClientState on receipt and rehomes NPCs later, when the renderer installs its built scene. The renderer now queues the terrain phase through the render worker pool and `SdMapDataLoader.load`. `SceneBuilder.buildInstanceSceneSteps` reads index 5 terrain and location archives, indexes terrain rows, decodes rotated chunks into four 104×104 planes and fills missing ground edges. A normal rebuild invalidates pending terrain. Chromium ran the worker against cache 2777 over HTTP and all 4,096 ground heights for square (50, 50) matched the Python cache decoder. Tests cover all four rotations, overlays, flags, destination-relative upper heights and cancellation. The resulting terrain fields are intermediate CPU data. Scenery model construction, lighting, GPU geometry, scene swap (including entry without an ordinary center square) and NPC ownership at install/removal remain open.

After terrain edge filling, `SceneBuilder.decodeInstanceLocs` reads the cache location stream in template order. It rotates each anchor using the source orientation and definition footprint, checks destination bounds, and records shape, final orientation and bridge-adjusted collision level. A Chromium worker build of cache 2777 square (50, 50) matched 1,039 plane-1 placements against an independent rotated-footprint calculation. `decodeInstanceLocs` now calls `SceneBuilder.addLoc` to compute entity centers and footprint-averaged terrain heights on the height plane, independently of bridge collision. Its placement records carry the ordered model shapes and rotations, including both corner-wall parts, paired diagonal decorations and the shape-11 request for shape 10. Focused tests cover these inputs and scene-edge sampling. Destination overrides, dynamic loc updates, collision-map application, model construction and visible drawing remain open.

Instance `SceneBuilder.addLoc` now constructs a `LocEntity` per model part for locations with a cache sequence, transforms, or a prepared rope-swing sequence. The worker receives the decoded config fields on its first instance build with locations. Revision-243 definitions 23131 and 23132 have model 2269 and length 6; pinned TSPS prepares sequence 497 for their shape-10 placements. Preparation leaves seqId at -1 until playback. Tests cover paired rotations, explicit sequence and stop provenance, transform-only locations and the shape filter. Dynamic model resolution remains open.

Static instance placements now call `LocModelLoader.getModel` from `SceneBuilder.addLoc`. The worker fetches index-7 parts, mirrors before merging and applies decoration offsets, rotation, recolor/retexture, resize and translation in pinned order. Shape 11 applies its final diagonal turn after the definition transforms. Repeated placements share the resulting unlit mesh within their instance build. Cache 2777 checks matched all vertices, winding and face colors of loc 5556/model 5569 (diagonal decoration) and loc 12696/model 13529 (mirrored corner wall) against the independent Python mesh decode and rotation calculation. Lighting, contouring and later GPU submission remain open.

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
