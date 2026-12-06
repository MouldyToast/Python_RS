# Ordinary NPCs in the revision 243 WebGL client

Implementation baseline [Python_RS 6da46ac](https://github.com/MouldyToast/Python_RS/tree/6da46acb81bd4d3e1079d5b90764ba24030f8b77). Behaviour and module reference [TSPS 50f1ef1](https://github.com/RSPSApp/tsps/tree/50f1ef12fb128611b8d75fec26337095021cef22). Scope covers ordinary world NPCs as seen by a browser observer. Player transformations have their own draw path. The implementation order below is a proposal. The source comparisons describe the pinned commits.

## Next session handover at Python_RS 5806a90

Start here. The six phases below describe the original ordinary-NPC plan at 6da46ac. The pinned baseline and the chronological progress entries explain how the implementation reached 5806a90. This handover also covers the reported delay before a player character's first walk, run, combat action and other animations.

### Current implementation checkpoint — native player sequence definitions

On cache-backed startup, `prepareSceneClient` now obtains revision-243 config archive 2/12 before enabling sign-in. TSPS's oldschool path runs through `OsrsClient.runPhasedLoading`, `Dat2CacheLoaderFactory.getArchivedLoaders` and `ArchiveSeqTypeLoader`. Its player renderer uses the client's sequence loader. Python_RS now gives the renderer one client-owned loader too. Each first lookup decodes the requested native record synchronously. The transport currently carries base64-encoded cache records in a gzip JSON response. Static export mode retains its existing per-ID endpoint. The player controller still consumes skeletal mask indices and a nullable explicit loop limit.

All 15,288 cache-2777 records were compared with the existing Python animation definition decoder for playability and playback fields, normalizing the legacy mask sentinel and absent frame-step convention. The archive response was 523,312 bytes gzipped. The loader regression checks that the first sample can request a frame group immediately. First visible player walk, run and action timings remain open. Chromium could not launch in this environment.

### Frame and skeletal cache groups in the player renderer and render workers

Cache-backed startup loads the file IDs for indices 0 (frames), 1 (bases) and 22 (OSRS skeletal animations) before sign-in. Each worker receives those indices on initialization, including replacement pools after login. The player renderer and each worker own a `Dat2SeqFrameLoader` and an `IndexSkeletalSeqLoader` sharing one base loader within that context. Legacy lookup splits the packed ID, decodes the entire frame map against its bases, and publishes it once all bases are available. Skeletal lookup retains the archive by group, selects the requested file and loads its bind pose and curves. The renderer can draw another resident frame synchronously. Workers can await cold groups during pose construction.

The Python transport serves the native unpacked group payload with its DAT2 chunk table. It forwards the stored gzip payload when possible. Browser `Archive.decode` splits files using the index metadata. Cache-backed animation requests no longer need Python to construct frame transforms, matrices or curve JSON. This transport uses per-group HTTP requests and browser HTTP caching. TSPS's sparse DAT2 range store, shared-memory chunk distribution and JS5 persistence remain separate work.

Cache 2777 comparison through the HTTP routes covered 96 legacy frames from nine sequences including unarmed locomotion, combat and equipment-specific tracks. Sixteen skeletal sequences matched the existing decoder on bone curves, alpha curves and matrices at the start, midpoint and end. Two independent worker threads using the old and new transports produced identical geometry bytes for two poses each on NPCs 2790 and 497. These checks did not measure player first-visible-draw latency.

### Player movement and poses under reduced motion

The pinned TSPS client applies the OS reduced-motion query in sidebar CSS. Its in-world player draw and movement paths keep sampling animation. Python_RS had also applied the query to player rotation, step interpolation and pose selection. Removing those world-scene conditions lets local and nearby players retain their normal movement and action tracks under either preference.

Run `python -m tools.profile_player_poses --cache .runelite-offline/cache --motion reduce` from the repository root with Python Playwright and Chromium installed. Use `--chromium PATH` for an installed executable and `--motion no-preference` for the other setting. Like the NPC profiler, this starts a development server and creates a test account. It sends normal walk clicks, sets the test player's run toggle for the run leg and queues sequence 422 on the server for attack playback. Each visible result requires a sampled pose for the requested sequence, a matching GPU row or CPU buffer on the local player's draw call and a positive WebGL occlusion query. Movement and action timing starts at the corresponding browser tick receipt. Idle starts when the probe is armed after login.

One cache-2777 Chromium 158/SwiftShader run at 640 × 480 with reduced motion confirmed idle 808 (4 ms), walk 819 (946 ms), run 824 (115 ms) and attack 422 (553 ms). These are individual draws with a fresh browser context. A default-preference trial missed a visible walk before the player returned to idle. A separate default-preference run confirmed all four local poses (74, 710, 295 and 423 ms respectively). The reduced-motion fix restores pose selection; first-use timing still needs investigation.

### Default player keyframes and first visible walking pose

TSPS `PlayerRenderer` builds the pose key from the selected sequence, frame and eligible movement overlay. `PlayerInterpolation.playerInterpolation` only adds a blend when `AnimationSmoothingPlugin.smoothsPlayer` enables that sequence. The plugin defaults off. Python_RS had always loaded the next legacy frame and keyed poses by blend fraction. The default player draw now requests the current frame for each active layer and reuses its pose between frame changes. A two-group regression verifies that another cycle on the same frame reuses the CPU pose and the successor group is requested when its frame is selected. As in TSPS `PlayerAnimController.stepMovementSequence`, a cleared or unavailable movement sequence resets its counters; switching directly between valid tracks preserves phase.

Earlier first-walk measurements targeted forward sequence 819 only. The profiler now accepts forward, back, left and right tracks from the player's appearance while the actor is walking, and checks the actual drawn pose and WebGL visibility. In a cache-2777 SwiftShader run it first sampled 821 at 11.7 ms. The first confirmed visible walk used 819 at 681 ms: another 453.1 ms before selecting 819, 215.9 ms until a drawable group for it, then 0.3 ms to visible submission. This run did not confirm an earlier visible 821. Group readiness includes waits until the next renderer sample. It is not a direct measurement of HTTP or decoder time. The profiler also records Resource Timing for the first native frame group of each eligible sequence. In a reduced-motion run the first sample selected forward walk at 188.3 ms; group 10985 was requested at 188.6 ms and its response ended at 200.3 ms. The renderer first observed a drawable group at 373.3 ms and submitted the visible walk at 373.6 ms. The interval after the response may include base-group dependencies, decoding and waiting for a redraw. Next distinguish those three events and repeat with a nearby observer.

### Live movement acceptance and nearby-player verification

Jesse confirmed that player movement animations appear immediately in live play at 79c7714c. The timings above remain software-renderer observations. Use the visible-draw profiler for regressions.

The optional `--observer` mode in `tools.profile_player_poses` logs in a second account through the native-backed WebSocket gateway. Chromium remains the observer. Its probe matches the remote player slot, the selected pose and the buffer/pose row on the draw that passes a WebGL occlusion query. Local and remote checks cover idle, walk, run, attack 422, block 424 and skilling 621. Combat and skilling checks exercise animation playback. The remote actor takes a positioning walk before the measured phases, so its walk is a visibility check with potentially warm assets. Equipment checks use the server inventory equip and unequip operations for abyssal whip 4151 and require an animated draw of the requested worn appearance. A retained old model cannot pass. Equipment timers wait for the expected idle sequence and can include the end of a preceding action.

### Ordinary NPC asymmetric scaling

Pinned TSPS `NpcModelLoader.getModel` applies the NPC definition's width/height/width scale after animation. Its default `Model.scale` truncates each scaled vertex coordinate to an integer. Python_RS applied the ratios after posing but carried fractional results into scene geometry. The ordinary NPC rest, movement and action geometry now perform the same integer resize before converting to scene units. Identity scale preserves its input. For cache-2777 NPCs 13, 155, 380, 392, 461 and 601, all 69,588 emitted position components across the rest mesh and first idle pose matched the pinned TSPS scale method on identical input vertices. Of those, 65,810 had a fractional remainder under the previous formula. This comparison covers the scale stage only.

**Native worker model milestone.** Cache-backed workers now load native model groups from index 7. Each worker owns an `IndexModelLoader` and an `NpcModelLoader`. The latter assembles every required part in definition order and applies the NPC’s recolours and retextures before exposing geometry to bind-model and pose jobs. Python still supplies resolved NPC definition fields and texture pixels. Normal worn-player equipment composition remains on its existing path.

On cache 2777, native and Python-supplied bind models produced byte-identical worker pose buffers for two frames each of NPCs 2790 (legacy) and 497 (skeletal). A Chromium/SwiftShader run confirmed visible cow idle, walk and combat draws at 746, 422 and 394 ms respectively. These single-run timings establish visibility only. A loader regression covers missing-part retry, concurrent numeric/string lookups, face order and ordered colour and texture replacements.

**Populated-square checkpoint.** Square installation and drawing use `SdMapDataLoader.squareNpcInstances` and `createNpcRenderBundles`. Each installed square takes its instances from the current observer snapshot. A world-view overlay takes precedence over an explicit instance owner, followed by the NPC’s tile square. Instances group by the resolved model type, including the parent key used for morphs. A new observer snapshot invalidates the bundles. A retained square obtains the current snapshot when drawn again. A type’s shared renderer entry supplies its static buffer and its on-demand poses.

**Worker-side static square geometry.** A populated terrain job now builds each outstanding resolved NPC type once and returns its static frame with the terrain result. `addNpcStaticFrame` keeps face order within the opaque and alpha ranges. The draw path submits the corresponding range in each pass. The persistent terrain record excludes observer-specific geometry. An NPC first observed after installation can request the same frame separately. If its textures need new layer assignments, a follow-up worker job finishes its textured geometry. A failed model can retry independently of terrain and the other types.

On cache 2777 the browser observed a late-spawned cow pass from square (49, 50) to (50, 50) without appearing in both squares in any sampled frame. The first crossing trial confirmed visible idle and combat. The walk buffer uploaded before the actor returned to idle, but no visible walk pose was sampled in that trial. Repeat with `python -m tools.profile_npc_poses --cross-square --cache .runelite-offline/cache`.

**Populated scene entry verified.** Run `python -m tools.profile_npc_square_entry --cache .runelite-offline/cache` with Playwright and Chromium. The development server starts with one stationary cow at each destination. A fresh browser logs in at Lumbridge, takes a server teleport to Varrock and returns to Lumbridge in the same session. Both cows use type 2790, so entry tests a new square and a newly observed instance with a previously encountered model. The probe times from receipt of the destination position. It records square installation, the first render pass with that square available, login-overlay dismissal, and the submission time of the first static and animated draws that passed a WebGL visibility query while the session was visible. A blank static result means the probe saw no visible bind-pose draw before the animated result.

On cache 2777 with Chromium and SwiftShader, one run measured the following intervals in milliseconds:

| Entry | Square installation | Square available to draw | First visible static | First visible animated |
| --- | ---: | ---: | ---: | ---: |
| Login at Lumbridge | 2544 | 2626 | — | 16462 |
| Teleport to Varrock | 7630 | 7823 | — | 7840 |
| Return to Lumbridge | Already resident | 507 | — | 507 |

A repeat cold login installed the target square at 1771 ms, dismissed the loading overlay at 15006 ms and submitted the visible animated cow at 15470 ms. The target square alone does not release the loading overlay. These timings include software rendering and the instrumented browser. They do not isolate the cost of other foreground squares, NPC uploads or the server.

**Cold-login readiness corrected.** On the instrumented parent revision, square (50,50) installed at 2656 ms. The other three required Lumbridge squares finished by 7122 ms; the foreground window was ready at 7134 ms. `checkInitialNpcModels` continued scanning installed squares for models of types present in the initial observer snapshot. The NPC promise released the overlay at 15993 ms, another 8859 ms later. A second baseline run identified successive blocking types 3017, 3105, 2813, 2814, 3218 and finally 3217. The exact timing varies between runs.

Pinned TSPS `MapManager.isSceneReady` checks the current committed grid and its required drawable squares. The ordinary SD near footprint here is 25 tiles plus one chunk. A known-invalid square is exempt, and a failed load is deferred. `WebGLMapSquare.canRender` has zero frame delay after installation. Static NPC geometry returned with a map is part of installation. Later NPC updates do not introduce a second scene-wide barrier.

Python_RS now includes the square worker's static NPC frames in that square's installation, and releases login when the current foreground window finishes. Late NPCs continue loading through the observer path. In a revised Chromium run, the player square installed at 2514 ms and the overlay cleared at 7388 ms, the same measured millisecond as foreground readiness. The cow passed a visible animation query at 7811 ms. Entry into Varrock and the same-session revisit also produced visible animation.

### TSPS module alignment for scene readiness

Use the pinned TSPS file as the starting point for each change. Port the owning class or function into the matching path under `web/`, then update its callers, browser module route and tests in the same commit. Compare behavior at the ordinary WebGL entry point before moving the next responsibility.

| TSPS under `client/` | Python_RS | Status and comparison scope |
| --- | --- | --- |
| `game/MapManager.ts` | `web/game/MapManager.js` | Live map window, near-square selection and readiness. Compare `update`, `isMapWithin`, `requiresFullDetail`, `isTargetGridReady` and `isSceneReady`. Python_RS currently installs complete square payloads and keeps a 3×3 resident window. TSPS also handles server scene bases, far-only detail and instance grids. |
| `rs/map/MapFileIndex.ts` | `web/rs/map/MapFileIndex.js` | Tile-to-square and square-ID helpers used by the manager and NPC square selection. Archive index classes remain a separate port. |
| `tests/map-loading-regression.test.ts` | `tests/map-loading-regression.test.mjs` | Required neighbors, background work, failure, cancellation and changes of target while loading. |
| `game/worker/RenderDataWorkerPool.ts`, `RenderDataWorker.ts` and `NpcPoseJob.ts` | `web/game/worker/RenderDataWorkerPool.js`, `RenderDataWorker.js` and `NpcPoseJob.js` | Live ordinary WebGL map, actor and pose jobs now use this pool. Compare `create`, `initCache`, `runAll`, `setNpcInstances`, `queueLoad`, `loadNpcPose`, `releasePoseWorker` and `terminate`. |
| `render/render/streaming.ts`, `render/render/streaming2.ts` and `render/WebGLMapSquare.ts` | Currently split between `web/scene.js`, the worker and `web/render/WebGLMapSquare.js` | Then trace square requests, GPU installation and disposal separately. Move each to the corresponding TSPS owner and verify cold login, region entry and warm revisit. |

**Render worker checkpoint.** Startup initializes every worker. Normal builds queue on available workers. Pose requests reserve up to two workers, prefer idle workers and yield to foreground geometry. An aborted or timed-out dispatched pose retains its reservation until the worker finishes. Replacing the cache cancels waiting poses, invalidates their generation and resets worker loaders. Terrain requests carry cancellation through to the worker. Observer updates propagate compact instance records for square ownership. Per-actor bind and texture follow-up jobs retain worker affinity. The static host uses TSPS’s Chromium isolation headers and the pool uses its shared-buffer capability check and single-worker fallback.

Python_RS uses native module workers with a message bridge. It transports revision-243 groups over HTTP and returns its existing interleaved geometry. The TSPS sparse cache chunk store, custom-content registries, minimap/world-map jobs and sprite/texture ZIP exporters have separate dependencies and are still open. The next scene-loading port is square installation and disposal in the renderer streaming modules listed above.

**Resume with player and NPC draw parity.** Player follow-ups include masked action playback during movement and observer checks with the weapon still equipped during locomotion. NPC follow-ups include observer-specific morphs and textured idle-to-attack transitions.

### Start before login: cache and renderer preparation

Trace the normal startup path in `client/game/OsrsClient.ts` from `initCache` through `runPhasedLoading` to `GameState.LOGIN_SCREEN`. This is a shared dependency for the player and NPC work.

1. `OsrsClient.initCache` constructs the cache system, connects sparse JS5 group fetching when applicable, subscribes workers to new cache chunks and calls `workerPool.initCache(cache, [])` before phased loading. `RenderDataWorkerPool.initCache` passes cache access and definition archives to every worker. The initial NPC instance list is empty. Trace later instance updates into populated square builds separately.
2. During the config phase, the main client obtains model, texture, sequence definition, sequence frame and skeletal sequence loaders. Later phases initialize variables and map access, call `renderer.initCache()` and prepare overlays before entering the login screen. Follow the WebGL implementation of that renderer call into the player draw path. Sparse groups can still arrive on demand after login.
3. Compare each startup call with Python_RS at the same point before sign-in. Python_RS already prepares scene workers and its first shader, but cold model and frame requests still reach Python over HTTP. Port the verified differences in cache delivery and loader initialization under their TSPS owners, then follow the first player draw and the NPC square build below. Verify which data is available at login and which first use requests a group.

### Trace and port player animation readiness from TSPS

Start with the reported first-use delay in walking, running, combat and skilling. Follow each TSPS path from cache initialization through the first animated draw, then compare the corresponding Python_RS calls. For each difference, identify which module prepares the asset, what triggers preparation and what the draw does while it is pending.

The player renderer already has an animation controller, appearance retention and GPU/CPU pose paths. Trace these existing paths before changing them:

* **Python_RS:** `web/game/PlayerAnimController.js` selects a movement or action sequence and asks the sequence loader for its definition. `web/rs/model/seq/SeqFrameLoader.js` starts an HTTP request on a cold lookup and schedules a redraw on completion. `web/render/player/PlayerRenderer.js` resolves the renderable appearance and calls `drawGroup` and `loadSample`. A missing primary sample can leave the base visible. A ready group goes through pose-texture rows or `dynamicUpdateBuffersFor`. A cold definition followed by a cold frame group is a possible serial dependency; compare that request order with the pinned TSPS loaders.
* **TSPS:** Follow `client/game/PlayerAnimController.ts`, `client/rs/config/player/PlayerModelLoader.ts` and `client/render/player/PlayerRenderer.ts` through the active WebGL draw. Trace appearance selection, sequence/frame lookup, skeletal and legacy transforms, overlay selection, hand-item overrides, batching and fallback. Identify when the player renderer's own loaders receive cache data. The NPC worker changes alone do not establish player readiness. Port verified differences in dependency order, preserving TSPS module boundaries, names and logic.

### Browser verification after the player changes

Use the visibility-query method in `tools/profile_npc_poses.py` to verify the first animated player draw. Existing cow measurements cover an NPC spawned after login.

| Player path | Reproduce and record |
| --- | --- |
| Locomotion | From a fresh login, idle until the appearance is visible, then walk for the first time. Test the first run separately and repeat both warm. Record gait and actual sequence ID, including equipment-dependent sequences. |
| Actions | Exercise an attack, a defend or block reaction, and a non-combat action such as skilling. Include one action during movement to cover masked overlays. Record delay, cancellations, frame, and any action hand-item override. |
| Observer and appearance | Observe the same player from a second client. Distinguish the first local draw from the first remote draw. Repeat with unchanged equipment and after a slot change so appearance replacement can be measured separately. |

Timestamp input or server event, client receipt or local prediction, sequence selection, definition request/ready, frame-group or skeletal-sequence request/ready, appearance readiness, pose construction, upload and first visible draw. For GPU label poses record the texture row used by the actual draw; for CPU poses record the posed geometry buffer. A visible base model alone does not satisfy the measurement. Record fallback draws, missed short actions and the browser/cache state. Repeat the same transitions with cold and warm caches.

### Next implementation milestone within NPC phase 5

1. **Worker cache initialization.** Follow TSPS `RenderDataWorkerPool.initCache` into `RenderDataWorker.initCache` and `initWorker`. Trace delivery of revision-243 cache data, definition archives, observer-relevant NPC instances, and subsequent instance/cache updates. Initialize model, sequence-frame and skeletal loaders on every render worker. Verify that a worker which did not build the original bind model can resolve the model and current frame through its cache loaders. Record cold archive misses and cache/world changes. The current worker-ready handshake and shared pose scheduling are already implemented.
2. **Populated map-square construction.** Follow `SdMapDataLoader.squareNpcInstances`, `createNpcRenderBundles` and `addNpcStaticFrame`. Group the square's known instances by type, preserve observer-specific morph resolution, and add the opaque and applicable alpha geometry for one static frame per type. Idle and walk initially reference that frame. Resolve active animation frames on demand. Trace TSPS's refresh of cached squares as instances change so late spawns, removals and crossings keep the correct owner.
3. **Verify all three entry paths.** Test cold login into populated Lumbridge, a populated square entered without relogging, and a later spawn in an already visible square. Record square readiness, first visible static NPC and first visible animated pose separately. Verify an NPC crossing a boundary is drawn once. Repeat with a warm cache. If shared cache initialization changes, repeat the player browser checks as well.

### Work remaining after that milestone

* **Phases 1–3:** Root-world V6 application, queued movement, interaction facing and per-instance sequence counters have landed. Remaining cases include face tile/angle, instant facing and exact movement where the revision-243 producer and wire format can be verified.
* **Phase 4:** The shared bind builder, ordered materials and movement overlays have landed. Complete direct TSPS comparisons for asymmetric scale, face alpha, observer-specific morphs and textured idle-to-attack transitions.
* **Phase 5:** Reconcile combat pose residency and fallback with the map and dynamic draw paths. Check owner release, late assets, missed short walks, two observers, and transformed-player and animated-scenery regressions. Optional animation smoothing is a separate TSPS plugin.
* **Phase 6:** Complete instance ownership, picking, culling, opaque/alpha ordering and extended effects. Connect the emitted hitsplats, headbars, speech and interaction options to browser consumers, then trace each remaining block to its revision-243 producer.

## Where the paths diverge

| Responsibility | TSPS owner and behaviour | Python_RS baseline and consequence |
| --- | --- | --- |
| Observer update | Server PlayerSession calls encodeNpcSync. NpcUpdateDecoder maintains the observer’s slot list. OsrsClient applies removals, spawns, movements, then extended blocks. | NpcWorld.prepare_updates captures NpcUpdateSnapshot for the native V6 encoder. Browser relay_ticks waits for SERVER_TICK_END, iterates high_res, and reconstructs entries from live NPCs. It includes a retained action and a computed facing angle, but does not relay the full native update. A slot, its resolved model and its current action are three different identities. |
| Paths and facing | NpcMovementSync.applyNpcUpdate uses the prior server tile, ordered directions and traversal per step. applyPath keeps queued steps, clears on teleport, and converts the southwest tile to centre coordinates using size × 64 subunits. NpcEcs applies interaction, tile, angle and exact-move state. | scene.updateNpcs calls moveActor. It infers gait from the latest tile delta and interpolates one segment with a jitter margin. The relay computes faceHeading against a player’s server tile. The NPC renderer has no target identity to follow between snapshots. A two-step corner cannot be reconstructed from its endpoint. |
| Action and movement time | NpcEcs.handleServerSequence owns acceptance, restart, priority, delay and path state per instance. WebGL render/tick3 and stepNpcSequenceTrack advance distinct movement and action frames on client cycles. The draw reads those indices. | Movement uses npcSequenceClock and samplePose in drawActor, including an idle offset derived from world slot. Combat uses a separate createPlayerAnimController instance inside render/render/anim/npc.js. The event is retained across server cleanup, so ordinary NPC attacks now work. Similar restart handling does not establish equivalence for interrupted paths, late assets or offscreen timing. |
| Type and base model | NpcModelLoader.getModel resolves nested transforms against observer variables, merges model parts, applies ordered recolours/retextures, lights the base, applies sequence transforms and scales the result. DynamicNpcAnimLoader also resolves the effective geometry identity. | Ordinary movement loads _cached_npc/_build_npc; actions request the skinned _transformed_player asset and share geometry code with PlayerRenderer. resolve_npc_type resolves one child per call in the ordinary relay. The base builders, material handling and cache keys differ. Verify identical bind geometry across an idle-to-attack transition before unifying them. |
| Frame selection and first draw | Dynamic selection chooses an active zero-delay action, otherwise movement. shouldLayerNpcMovementSequence excludes idle and tests keyframe or skeletal masks. DynamicNpcAnimLoader resolves the requested frame, overlay and interpolation partner. The WebGL map path also has extra-animation and walk/idle fallbacks. | _npc_animations bakes configured movement tracks, serialises and compresses them. scene_worker loads the bundle before generating requested movement geometry. Combat independently fetches sequence/frame assets and builds requested CPU geometry. Full movement-track preparation can delay the first moving pose even when base geometry is ready. No timing estimate follows from this trace alone. |
| Residency and presentation | AsyncNpcPoseCache distinguishes actor-owned fallback from shared geometry, honours GPU residency, prefetches and invalidates outstanding work by generation. NpcRenderTemplate identifies the owning map; NpcPriorityPass handles applicable painter ordering. | npc_pose_cache.js already schedules movement uploads, retains recently shown poses and bounds memory. scene_worker_pool pins actor data to workers. Combat has separate residency and fallback. scene.js owns placement, culling, terrain grounding and translucent draws. Compare each reference branch before replacing a working optimisation. |

Reference entry points: [observer decode and application](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/game/OsrsClient.ts#L8192), [movement](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/game/movement/NpcMovementSync.ts#L28), [action acceptance](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/game/ecs/NpcEcs.ts#L1128), [movement and action stepping](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/render/render/tick3.ts#L349), [dynamic draw](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/render/render/anim/npc2.ts#L438), [map fallback](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/render/render/anim/npc.ts#L195).

Python_RS entry points: [native V6 blocks](https://github.com/MouldyToast/Python_RS/blob/6da46acb81bd4d3e1079d5b90764ba24030f8b77/api/npc/npc_info.py#L129), [browser relay and assets](https://github.com/MouldyToast/Python_RS/blob/6da46acb81bd4d3e1079d5b90764ba24030f8b77/net/browser_server.py), [drawActor](https://github.com/MouldyToast/Python_RS/blob/6da46acb81bd4d3e1079d5b90764ba24030f8b77/web/scene.js), [ordinary NPC action geometry](https://github.com/MouldyToast/Python_RS/blob/6da46acb81bd4d3e1079d5b90764ba24030f8b77/web/render/render/anim/npc.js).

## Implementation sequence

### 1. Deliver one ordered NpcInfoFrame per observer

Start with a repeatable two-observer capture around spawn, movement, combat, removal and reuse of a slot. Record server tick, observer, slot, definition, directions/traversals and extended blocks. Compare the native encoder input, emitted V6 packet and current browser message. This is the first implementation task.

Port game/sync/NpcUpdateDecoder and the NpcInfoFrame contract against actual Python_RS NPC_INFO_SMALL_V6 and LARGE_V6 buffers. Use the packet and the observer’s matching rebuild base. Verify each V6 bit width, mask and alternate byte order against Python_RS fixtures before introducing the decoder into normal login. TSPS supplies application semantics; revision 243 supplies wire layout. Pass the decoded frame into the same removal → spawn → movement → block order used by OsrsClient. Keep tick, plane, observer variables and rebuild context aligned. Test clearing one-shot server state before either browser consumes the frame.

The current V6 encoder emits ops, speech, facing, sequence, hits and headbar. Map each to a consumer. Document TSPS-only block types separately until a verified revision-243 producer and encoding exist. Gate the first switch on an exact per-observer event comparison including two consecutive identical attack IDs, cancellation and a slot reused in the same update. This phase can land with the existing graphics.

### 2. Give movement and facing to NpcMovementSync and NpcEcs

Implement the reference module boundaries under web/game/movement and web/game/ecs. Keep authoritative tile, render position, queued steps, target rotation, drawn rotation and interaction index per instance. Feed actual traversal values from phase 1. Carry morph size and map/plane context into centre calculations. Implement snap, target release/despawn, face tile, face angle and the instant flag with the matching TSPS precedence. Add exact movement when its verified producer is available.

Compare against client/tests/npc-exact-move.test.ts and npc-face-angle-hidden-models.test.ts. Replay a size-two NPC turning toward a moving player, a stationary NPC with turn speed zero, two steps around a corner, and a map-boundary crossing. Check the tile, centre and rotation at each client cycle for both observers. Retire NPC endpoint-derived gait after these cases agree.

### 3. Move animation time into the NPC tick

Port NpcEcs.handleServerSequence, clearSeq and path-delay handling together with WebGL render/tick3 and render/render/anim/npc2.stepNpcSequenceTrack. Preserve separate movement and action frame, cycle and loop counters. Keep render/render/anim/npc.resolveNpcMovementSequenceIds and shouldLayerNpcMovementSequence as the selectors. Read the movement sequence for the current traversal and rotation. Drive action timing from the received start cycle, including repeats with different restart modes, priority rejection, reset, delayed start and completion. Drawing, model arrival and camera visibility must not restart an action.

Use TSPS client/tests/npc-animation-timing.test.ts as the timing oracle. Compare a per-cycle trace of both sequence IDs, frames, delay, loop count and selection. Include an attack during movement, an unmasked action, a masked action, skeletal and legacy frames, a late frame response and two same-type NPCs fighting out of phase. Preserve the currently working revision-243 cow 2790 attack/defend/death sequences 5849/5850/5851. Remove the ordinary NPC dependency on the player action controller once the traces match.

### 4. Build a single ordinary NPC model through NpcModelLoader

Port rs/config/npctype/NpcModelLoader.getModel and applyNpcSequenceTransformations into the WebGL asset/render boundary. Reuse revision-243 cache readers. Resolve recursive morphs per observer, including the absent child, and trace parent movement fallbacks against the effective type. Preserve the reference’s merge/vertex ordering, skin and alpha labels, recolour and retexture order, lighting inputs, masked composition and final scaling. Test the same instance idle, walking and attacking with identical materials, dimensions and priorities. Check failed part loads before caching a base.

Use real cache fixtures for a multipart model, asymmetric scale, face alpha, a skeletal model and an observer-dependent morph. Compare sampled vertex positions, face alpha, materials and bounds with the pinned loader at rest and on selected frames. Keep player transformations working throughout; the ordinary NPC path should no longer request an asset through a player URL when this phase lands.

### 5. Unify requested poses, scheduling and fallback

Port render/npc/DynamicNpcAnimLoader, NpcInterpolation and AsyncNpcPoseCache with their reference keys and method boundaries. Trace render/render/init/npcAnimInit, the selected worker pool and the active WebGL frame path before wiring the loader into scene.js. Include resolved appearance, sequence/frame, overlay/frame, interpolation and applicable render context in geometry identity. Preserve the distinction between a shared frame and the last frame shown by one actor. Respect missing blend partners, cache eviction, generation changes, owner release and late worker results.

Reconcile TSPS's dynamic and map-resident draw paths explicitly. Route rest, locomotion and combat through the matching selection and fallback. Remove full-track Python movement baking from the dynamic first-draw dependency after parity is demonstrated. Benchmark cold and warm base-ready, first posed draw, requested/displayed frame, transfer bytes, main-thread pose time, worker latency and resident bytes. Exercise cold Lumbridge login, crossing into a new region without relogging, sheep near 3213,3258, and NPC 2854 in a crowded scene. Report measured values with cache state and workload.

### 6. Complete instance rendering and extended effects

Follow NpcRenderTemplate, NpcInstanceFlushController, NpcPriorityPass and the WebGL render/frame consumers for map ownership, removal, picking, culling, footprint, opaque/alpha ordering and fallback. Verify that an NPC crossing a square is drawn once and that reusing its slot cannot reuse its previous pose or effects.

Use OsrsClient.applyNpcBlocksBinary as the field-by-field checklist. First connect native hitsplats, headbars, speech and interaction options already emitted in Python_RS. Then trace head icons, spot-animation slots, timed tint/fade, base-animation overrides, model/type customisation, exact move and world-view handling to their producers and reference tests. Record the revision-243 symbol and test fixture as each becomes supported. Compare observable start/end cycles, clearing behaviour, application order and observer visibility.

## Verification and handover

For every phase, record the pinned TSPS symbol, Python_RS counterpart, input fixture and first divergent cycle or frame. Reuse the same fixture after the fix. Run the normal server/browser entry points, the Node and Python suites, and a live two-client scene before declaring visual parity. Include ordinary NPCs, a transformed player and animated scenery in the cross-path regression check. Push verified increments to rev243_WebGL.

Baseline verification for this plan: 56 Node tests and 65 Python tests passed. The source comparison establishes architectural and behavioural differences. No live TSPS-versus-Python_RS replay, visual equivalence result or performance measurement was produced for this planning pass.

### First implementation increment

The V6 NpcUpdateDecoder and BitStream now live in web/game/sync. The two-observer regression in tests/test_web_npc_update_decoder.py generates SMALL and LARGE packets with NpcInfoState after clearing the source NPC's transient fields. It checks ordered walking, repeated sequences, cancellation, speech, options, facing, hits, bars, removal and re-entry. A separate removal-plus-add buffer exercises the TSPS same-type teleport and changed-type replacement rule. The live ordinary NPC and transformed-player lookup now follows nested observer-selected definitions to a terminal model.

The browser relay still builds its live NPC list from world state. The next phase-1 change must pair each observer's native packet with its SET_ACTIVE_WORLD, SET_NPC_UPDATE_ORIGIN and rebuild base, replay the relay alongside the decoder, then switch the browser to frame application. The decoder currently covers the V6 fields emitted by Python_RS. No live two-client visual comparison has been made for this increment.

### Live root-world observer frames

The gateway reads the login rebuild footer, subsequent static and instance rebuild centres, active world/plane and NPC origin before forwarding each root NPC_INFO payload. Entity-world sections have their own slot namespaces and do not enter the ordinary root NPC decoder. Each browser login owns a fresh NpcUpdateDecoder and NpcEcs. Frame application processes removals, spawns, movement directions and sequence blocks in that order. Render metadata carries the base type and observer-selected model. The server still supplies facing and an initial retained action for NPCs entering view mid-sequence.

Two simultaneous native-backed WebSocket logins against cache 2777 produced 12 ticks each. Replaying those packets through the browser modules yielded 115 visible NPCs at the final tick and 62 movement updates per observer. Visible counts matched the observer metadata on every regular tick. This checked login, frame transport and tile application. Chromium could not launch in the test environment, so combat visuals and on-screen movement remain unverified. Next, port the queued path and sub-tile rotation logic in NpcMovementSync and NpcEcs, including target identity, teleport and morph footprint changes.

### NPC interaction facing on client cycles

NpcEcs consumes the native faceEntity block, including explicit release. For observers entering during an existing fight, the relay supplies the current interaction index. The scene resolves it against the local player, remote players or the linked NPC. The NpcClientTick rotation step samples actor centres on 20 ms cycles, prioritises the interaction over walking orientation and preserves separate target and drawn rotations. Rotation utilities follow TSPS game/utils/rotation and game/movement/NpcClientTick. Movement positions are still supplied by scene_actor's endpoint interpolation.

Compared all pairs of 2048 angles at speeds 0, 1, 32 and 127 directly against the pinned TSPS interpolateRotation. Facing matched for all integer deltas from -256 through 256 on both axes. Two live observer sessions received a scripted face-player plus sequence followed by release plus cancellation. Replaying their packets turned the NPC for the target and the bystander. These checks cover native transport and client rotation. The next movement change is the queued path in NpcMovementSync, including snap, traversal, sub-tile stepping and render interpolation.

### Queued NPC movement and render glide

The ordinary NPC path now feeds decoded directions and traversals to NpcMovementSync, retaining one active destination and up to nine pending steps. NpcClientTick advances both axes in integer sub-tile units on 20 ms cycles. Size determines the centre offset. Opcode 109 supplies isClipped for turning and queue-length speed thresholds. A spawn/reset clears the path. RenderGlide samples the two most recent cycle positions and skips large jumps.

Compared the movement implementation directly with the pinned TSPS NpcEcs.updateClient for 2,080 cycles. The comparison covered both clipping flags, sizes one and two, two rotation speeds, walk/run/crawl traversals and queue overflow. Positions, path lengths and half-cycle drawn positions agreed throughout, with the same current rotation supplied to both. Two observer packet captures each replayed 60 movement updates and settled all 112 visible NPCs at their authoritative centres. The committed regression covers a queued corner across a map-square boundary, replaying a snapshot and teleporting mid-step.

The sequence-dependent movement rules remain open: port NpcEcs sequence acceptance, path-length snapshot, movement blocking, cancellation, delay-counter catch-up and the speed-dependent movement animation selector. Compare the first divergent cycle in combat before retiring the separate action controller. The movement comparison above exercised actors without blocking actions.

### Ordinary NPC action and movement timing

NpcEcs.handleServerSequence and the client-cycle update now own the action sequence, start, delay, path length at acceptance, frame, frame cycle and loop count. Movement cancels priority-one actions before applying the packet's sequence. A blocking action holds the active step, counts delayed cycles and applies catch-up speed when multiple steps remain. Delay one can wait for the accepted path to drain. The ordinary NPC action renderer reads this state. The transformed-player path continues through PlayerAnimController. The movement pose selector now uses the clipped speed thresholds and the definition's directional run/crawl tracks.

The revision-243 sequence transport now exposes opcode 9 and applies the SeqType.post mask defaults for precedenceAnimating and priority. Each observer receives a used NPC action's sequence definition with the tick the first time it is needed. Model and pose geometry still stream separately.

Compared 480 cycles with the pinned NpcEcs and stepNpcSequenceTrack, checking path position, action ID, remaining path length, delay, frame, frame cycle, loops and movement-delay counter. The 2,080-cycle movement comparison still passes. Two live observer sessions received one definition each for a scripted 5849 attack. Browser-module replay sampled frames 0 through 19 for both and cleared the action. This was a packet and state replay, without on-screen visual verification.

Next compare movement frame/cycle/loop ownership with tick3 and stepNpcSequenceTrack. The idle/walk renderer still samples baked tracks by elapsed time. Then trace ordinary NPC model construction and action/movement overlay selection through NpcModelLoader and DynamicNpcAnimLoader.

### NPC idle and walking frame timing

NpcClientTick selects the movement sequence after stepping and rotating the NPC. The movement track stores frameIndex, animTick and loopCount per instance. Changing the sequence ID resets all three before stepping. Aliases of the same sequence preserve phase. Legacy frame advancement uses the raw frame length and strict greater-than comparison. Skeletal movement advances one frame per client cycle with animTick zero. At the end of the sequence, frameStep selects the loop tail. Opcode 8 controls loop counting and maxLoops. Actions retain their separate clear-on-finish behaviour.

Each observer receives movement sequence sets and definitions once, before the geometry is needed. The browser keeps the same actor state through scene loading. Drawing, overlay selection and pose prefetch read the cycle-selected frames. The old elapsed-time NPC pose clock and slot-based idle offset have been removed. Scenery still uses its own timeline.

The pinned TSPS stepNpcSequenceTrack matched all three counters for 46,080 synthetic cycles covering legacy, skeletal, zero-length frames, loop limits, full loops, partial loops and invalid loop offsets. Two cache-2777 observer captures each matched resolveNpcMovementSequenceIds and the TSPS counters for 38,220 actor cycles. The 480-cycle combat/path comparison also passed. Validation used packet and state replay, without on-screen comparison. Next trace ordinary NPC model construction and overlay selection through NpcModelLoader and DynamicNpcAnimLoader.

### Shared ordinary NPC bind geometry and movement overlays

The NPC model loader in web/rs/config/npctype now builds one complete bind mesh for ordinary rest, movement baking, combat and player transformations. It merges cache model parts in order, welds coincident vertices, and applies each recolour and retexture pair in definition order. A missing part fails the build before a partial mesh can be cached. Ordinary actions request the skinned model via /scene/npc/{type}/model.json. The transformed-player URL uses the same builder. The asset lookup also follows nested morph branches when validating parent movement-sequence inheritance.

The TSPS shouldLayerNpcMovementSequence rule now reads the instance's action, movement and idle sequence identities. An eligible overlay uses the movement track's current frame and definition even while the baked movement geometry is loading. Tested 162 overlay decisions against the pinned TSPS function. Cache 2777 checks compared ordinary and skinned bind vertices, faces, material mappings and priorities for 2790, 2854 and the nine-part 3217. All exported movement poses matched the corresponding bind vertex count. Pixel-level equivalence has not been measured.

Next follow DynamicNpcAnimLoader frame residency and the texture-layer upload path. Ordinary movement still requests the baked track bundle and uses a separate pose cache from combat. Compare textured idle and attack draws in the same scene before claiming material parity on screen.

### Ordinary NPC texture layers

Ordinary NPC bind and movement geometry now use the cache texture index and upload the same texture pixels and scroll vectors as the combat model. The TSPS texture array reserves layer zero and assigns each cache texture its index plus one. The worker retains those assignments across pose eviction and reload.

Cache 2777 Storm Cloud (488) used texture 17 on layer 18 for all 28 textured faces. The bind and skinned model matched on UVs, material assignments and mipmaps. All eight idle and eight walking poses retained their material assignments before and after eviction. An on-screen attack comparison remains open. Next trace frame residency and first-draw dependencies in DynamicNpcAnimLoader against the ordinary movement bundle.

### On-demand idle and walking poses

The scene now takes the requested sequence and frame from the NPC movement track. The actor worker retains the skinned bind model. DynamicNpcAnimLoader loads the shared frame archive or skeletal sequence and builds the requested geometry. Repeated frame IDs reuse the same GPU pose. The ordinary movement draw path no longer downloads the server's baked animation bundle. Combat still uses its existing renderer.

Cache 2777 checks compared every idle and walking frame for NPCs 488, 2854, 3217 and 497 with the previous bake. All 108 legacy frames matched exactly on vertex positions after porting TSPS's default integer rotation, scale and origin rules. The 260 skeletal frames matched within 8e-15 scene units. Remaining checks include browser first-draw latency, on-screen transitions, and TSPS interpolation between sampled poses.

### Default NPC keyframe display

TSPS disables Animation Smoothing by default. The standard WebGL draw uses the movement frame index or the active action frame index, with an independently selected movement overlay when the action permits it. Python_RS now draws that frame for ordinary NPCs in both face passes. The next movement frame can be prefetched while the current frame is visible. The optional TSPS smoothing plugin remains unported.

Timing replay matched TSPS across 46,080 synthetic cycles and 38,220 actor cycles from each of two observers. The updated scene shaders compiled and linked on GLES 3. Browser first-draw latency and an in-game visual comparison remain open.

### Browser verification of ordinary NPC first-pose latency

The local revision-243 server spawned cow 2790 one tile east of a signed-in player in Lumbridge, sent a one-tile walk, then sent attack sequence 5849. The browser timer starts on receipt of each corresponding game update. It ends at submission of the first sequence pose whose WebGL occlusion query subsequently confirms visible samples. Bind and cross-sequence fallback draws do not count. The test uses the normal WebSocket decoder, animation loaders, workers, scene and shaders. It exercises combat animation playback, without simulating damage or retaliation.

Before the scheduling changes, one idle measurement took 2,415 ms and the one-tile walk finished without a confirmed walking draw. TSPS AsyncNpcPoseCache.run retains a completed requested pose for its owner when the sequence still matches. Its scheduler drains pending jobs on worker completion. Python_RS now uses these rules and expires outstanding demand after 500 ms. This lets a worker serve another pose without waiting for a scene redraw or an extra animation-frame upload slot.

A complete run in Chromium 158 with SwiftShader at 640 × 480 measured 301 ms for idle, 178 ms for walking and 354 ms for combat. A second complete run measured 195 ms, 497 ms and 286 ms respectively. The cow was newly added to an already visible world, with a fresh browser profile and a reused server asset cache. These are individual observations. For a local repeat, install Python Playwright and its Chromium browser, then run:

```sh
python -m tools.profile_npc_poses --cache .runelite-offline/cache
```

An installed Chromium executable can be selected with `--chromium PATH`. Run against a development checkout and an available game port. The server creates a test player save.

### Walking pose dispatch and preparation

The earlier 496.5 ms walk recorded one packet-to-visible-draw interval. The profiler now timestamps first demand, dispatch of the specific frame that was displayed, worker reply, GPU upload, start of the draw pass and draw submission. It still verifies that the draw passed a WebGL visibility query. Worker round-trip includes transport, archive loading if needed and geometry generation. A replay on the previous commit measured 296.0 ms: 84.3 ms to first demand, 10.8 ms to dispatch, 1.1 ms for the worker, 0.1 ms to upload and 199.7 ms from upload to the visible draw. The individual stages of the original 496.5 ms run were not recorded.

TSPS RenderDataWorkerPool.initCache gives every worker cache access, definition archives and custom-content revisions. SdMapDataLoader.createNpcRenderBundles builds one static frame for both idle and walk. AsyncNpcPoseCache.prefetch requests one in-range successor of the active sequence for a plain movement pose. There is no separate preparation of a future walking sequence while an NPC idles on this path. Python_RS still delivers decoded model and frame archives over HTTP. TSPS can resolve them inside its cache-equipped worker or request a missing JS5 group.

The Python_RS movement queue now coalesces jobs per pose, promotes demanded prefetches and schedules current poses by the oldest waiting owner ahead of lookahead. It retains up to 24 queued requests. Up to two poses can use the shared pool, including two frames for one actor. The pool prefers idle workers and yields to an active scene pass. A worker can load an unfamiliar bind model and reuse it for subsequent poses. The existing terrain streaming concurrency budget is preserved.

On the updated scheduler two completed walks took 326.6 ms and 613.6 ms. The latter broke down into 310.9 ms from packet receipt to first walking demand, 65.8 ms from demand to dispatch of the displayed frame, 13.4 ms for the worker round trip, 0.1 ms for upload, 222.0 ms waiting for the display draw pass, and 1.4 ms in that pass before submission. Idle and attack took 148.1 ms and 217.3 ms in that run. This shows a render-frame wait on either side of pose preparation under SwiftShader. The measurements do not establish a reduction in total walking latency. Both revisions also had a one-tile trial without a confirmed visible walking draw. In one revised trial the walk buffer was already uploaded at 205 ms. Some Chromium trials ended in a renderer crash and produced no walk timing.
