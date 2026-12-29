# Python_RS WebGL scene performance plan

**Plan 2 of 2 · 29 December 2026 · Revision 243 · Cache 2796 · Planning only**

Reduce the time from a scenery change, a return visit or login to the first correct frame the player can interact with. Use **RuneLite rev243 and the packed cache** to decide what the client should display and **TSPS** to compare how a browser can deliver it. Measure the result in Python_RS.

| Stage | Status | Decision required |
|---|---|---|
| [0 · Establish the baseline](#stage-0--establish-the-baseline) | Pending instance sign-off | Which problems still reproduce, what do they cost and which changes would address them? |
| [1 · Scenery construction and updates](#stage-1--scenery-construction-and-updates) | Open | Can one initial build handle replay and can edits and reversals reach correct lighting and interaction sooner? |
| [2 · Worker execution and caching](#stage-2--worker-execution-and-caching) | Open | Can independent squares progress together and can the first edit reuse restored geometry? |
| [3 · Login and scene reconstruction](#stage-3--login-and-scene-reconstruction) | Open | Can returning sessions retain valid cache access and reach visible actors and working input sooner? |

**Next action.** The [instance plan](https://github.com/MouldyToast/Python_RS/blob/4aef0648cddac7ee41ec20434e12e4ec4c0994e8/docs/Python_RS-Instance-Implementation-Plan.md) records Stage 3 implementation with [Windows checks and owner review](Python_RS-Stage-3-Evidence.md#windows-and-in-game-checks-still-open) outstanding. Record the accepted instance commit before starting Stage 0. If the branch has advanced, identify intervening changes and repeat the affected controls on the proposed starting build. Start with fire 2732 immediately before and after [renderer attachment](../web/render/WebGLOsrsRenderer.js). Stage 0 is investigation only.

## Reference and boundaries

| Question | Evidence and decision rule |
|---|---|
| What does the client do? | Trace the supplied `rev243-deob-bundle.zip` from the packet or scene caller through `direct/`. Use `classes.tsv` and `direct-methods.tsv` to resolve names and overloads. Compare `deob/` for readability. Check disputed branches against the injected class bytecode and identify RuneLite hooks separately. A missing cleaned method cannot establish that a behaviour is absent. |
| What data drives that result? | Resolve the actual cache 2796 placement, object definition, selector values, model, textures, animation and terrain at the tested tile. Record parent and selected IDs, shape, rotation, plane and neighbours. Check decoded values against the packed archives. Cache values alone cannot establish execution order. |
| How should the browser implement it? | Trace TSPS `client/` through dispatch, scene loading, workers, storage, GPU publication and cleanup. Compare equivalent Python_RS callers and failure paths. Allow different batching and data structures when they preserve the verified result. Document deliberate differences and the fixture that justifies each. |
| Does it help players? | Compare the same workload in Python_RS on Windows. A queue trace identifies work. Only a matched gameplay measurement establishes the effect on the player. |

**Review snapshot, separate from the eventual performance baseline**

- Python_RS [6ff0c3e1898c6b261bfc06517fd6c2b6d8c66211](https://github.com/MouldyToast/Python_RS/commit/6ff0c3e1898c6b261bfc06517fd6c2b6d8c66211) on `rev243_pure_python` and TSPS [a8bc382223092ff86594b4915491de254daaeb75](https://github.com/RSPSApp/tsps/tree/a8bc382223092ff86594b4915491de254daaeb75/client) on `main`. Refresh both before each stage, review the relevant diff and keep each measurement pair on one reference revision.
- The supplied `input/injected-client-1.13.10.jar` has SHA-256 `61a4e006b3f830073fd4a5830faa7f430cc1d8bba4ea4b40e9822cb105c22a94`. Check the revision argument in `direct/client.java` at 31863 and its storage in `direct/uu.java`. See `handoff_rev243_deob.md` for decompiler limitations. Keep reference files external to the repository.
- The supplied OpenRS2 cache matched [the five reference hashes](../web/game-cache.json) for archives 2, 5, 7, 8 and 9. Recheck an extracted cache with `python -m web.cache_transport --cache <directory> --cache-id 2796` and compare the output with the manifest. Record other fixture inputs independently.

Where the references disagree, reproduce the smallest affected case. Follow the revision 243 client with the same data and state, then compare TSPS and Python_RS outputs. Flag unresolved injection, GPU or decompilation differences. Do not infer a JavaScript worker policy from Java or a gameplay rule from TSPS server code.

Keep encounter routing, house construction and deck ownership with the instance plan. Preserve both clients, revision 243 decoding, cache transport, JSON saves, gameplay timing, commands and automatic server startup. Trace server producers to explain delivered input. Keep performance changes within existing loaders, queues, caches and renderers.

## Stage 0 — Establish the baseline

Use the [original investigation](https://github.com/MouldyToast/Python_RS/blob/4aef0648cddac7ee41ec20434e12e4ec4c0994e8/docs/Python_RS-WebGL-Investigation-and-Replacement-Plan.md) for historical context and its [shared Windows route](https://github.com/MouldyToast/Python_RS/blob/4aef0648cddac7ee41ec20434e12e4ec4c0994e8/docs/Python_RS-WebGL-Investigation-and-Replacement-Plan.md#outstanding-windows-verification) for repeatable controls. Record the accepted instance build, the actual starting SHA and the browser storage history. Capture all three workloads before changing production behaviour.

### Reproduce the findings

| Control | Evidence at the review snapshot | What Stage 0 must establish |
|---|---|---|
| Early scenery replay | In a focused Node check with worker replies held, adding fire 2732 just before manager attachment dispatched two map requests for (50, 50). Adding it just after attachment dispatched one. Both retained the placement. | Repeat in the browser with an unloaded square, a build in progress, a prepared upload and a resident square. Count dispatches, cancellations, actual installations, draws and correct clicks separately. Vary the arrival time across the flush and repeat with a newer edit. |
| Construction and lighting | Python_RS merges normals across a tile before converting its models. The injected client's `eu.bb` converts during traversal. | Compare model and face outputs, then time construction, merging, lighting, extraction and upload separately. Establish whether the order affects these fixtures or costs measurable time. |
| Queue contention | In a three-worker test, full builds for (50, 50), (51, 49) and (49, 51) selected one worker. Two workers were idle. | Replay those coordinates, a spread across workers and a real teleport. Record owner, queue wait, start, finish and the square that blocks visible play. |
| Restored geometry | A synthetic record with a string signature passed `validCompleted` but failed `SceneChunkCache.restore`. | Inspect actual current writes and reads across two independent worker resets. Distinguish malformed input from records users can reach. Count the fragments reused by the next edit. |
| Returning login | Startup supplies cache files when available. [Subsequent scene loads](../web/scene.js) call `initCache` without that argument. | Trace actual worker identities, file availability, sparse coordination and group requests on first login and return. Separately identify the last unmet condition between installation and interaction. |

Derive expected fragment counts and request totals from fresh builds. Use the current paired controls for timing decisions. Reconstruct an old record only when it can still reach a current reader or provides a deliberate invalid-input test.

### Matched Windows measurements

1. Set `OSRS_CACHE_2796` and `PYTHON_RS_TEST_CACHE` to the extracted cache directory. From the repository root run `py -V:3.15t browser_probe.py`. Keep the full trace and compact report. Use separate copies of identical saves and reproduce the intended IndexedDB state for each pair. Keep cold, warm, restored, modified and evicted visits separate.
2. Match the review machine where available. Record Windows and Edge versions, CPython 3.15.2 free-threaded with GIL off, 12 logical CPUs, RTX 3060 Ti, High, 240 FPS cap, DPR 1, effective distance 25, four automatic world workers, two asset workers and three browser workers. Record actual values, including viewport, render size, refresh, focus, zoom, camera, LOD, actor mix and map grid. Investigate any discrepancy between the selected distance and the loaded area.
3. Repeat an unchanged control to estimate noise. Then run at least five alternating matched pairs per primary condition. Keep visits together. Report individual paired deltas, sample count, median, range, interquartile spread and worst case. Expand noisy or ambiguous comparisons. Five visits cannot establish a latency tail.
4. Follow the action or login through server change, packet, revision, queue, worker, transfer, upload, installation, first correct draw and first successful interaction. Correlate attempt IDs with actual map mutations. Count cancelled, failed, stale and superseded work separately. Use elapsed timestamps for overlapping tasks.
5. Capture three early and ten settled seconds per view. Compare FPS, frame spacing (median, p95, p99, maximum), missed refresh intervals, CPU, server ticks, worker occupancy, draws, GPU time, uploads and retained memory after repeated returns. Use valid asynchronous GPU queries or an Edge GPU trace. Record missing coverage explicitly. Recheck suspicious results without instrumentation.

**Exit.** For each finding record the replay steps, expected result and source, observed result, cost, trace location and decision. Carry reproduced problems into their owning stage. Keep a regression check for equivalent or already-correct behaviour and skip redundant changes. Repeat unresolved controls before proceeding. A correctness defect can warrant a fix even when its timing effect is small. Report it separately from any speed claim.

## Stage 1 — Scenery construction and updates

**First trace.** At (3222, 3218, 0) in square (50, 50), build the whole square, request a cold scenery-only build, repeat unchanged, add fire 2732 (shape 10, rotation 0), then remove it. Use all four planes, smoothing off, identical neighbours and no NPC models for the loader comparison. Record ordered placements, model inputs and selector reads. Repeat with real actors in gameplay.

### Check the client result

- Follow [zone packets](../net/zone_codecs.py) through [placement reconciliation](../web/render/render/locs.js), [reload scheduling](../web/render/render/locs2.js), [streaming](../web/render/render/streaming2.js) and [installation](../web/render/render/map.js). Compare the corresponding rev243 packet and scene operations. Test duplicate adds, late discovery of the original object, unknown IDs, rotation, suppression, removal and replay. Separate server deletion from removal of a temporary replacement.
- Trace cache-backed models through [SceneBuilder](../web/rs/scene/SceneBuilder.js), [LocModelLoader](../web/rs/config/loctype/LocModelLoader.js), [ModelData](../web/rs/model/ModelData.js), [Scene.light](../web/rs/scene/Scene.js) and [SD extraction](../web/render/loader/SdMapDataLoader.js). In the bundle start at `direct/dr.java:358` and `direct/eu.java:9037`. The call `bb(-50, -10, -50)` precedes bridge linking. Follow `eu.ir` and `eu.wn` for neighbours, `eb.qs` → `eb.al` for shared normals and `eb.he` → `eb.dw` for conversion. Check both wall halves, each object footprint and the floor decoration in order.
- Compare the Java trace with [TSPS Scene](https://github.com/RSPSApp/tsps/blob/a8bc382223092ff86594b4915491de254daaeb75/client/rs/scene/Scene.ts) and Python_RS on identical input. Inspect shared arrays, face visibility, vertex normals, lit colours, texture coordinates, rotation, contour and bounds. Test large objects, upper planes, bridges and corners of the 64 × 64 browser square with six tiles of source padding. Distinguish the actual lighting border from the data needed to key a build. Compare incremental results with a clean build and independently with the client reference.

### Change only the work established in Stage 0

1. Compare [TSPS reload admission](https://github.com/RSPSApp/tsps/blob/a8bc382223092ff86594b4915491de254daaeb75/client/render/render/locs2.ts) with both attachment orders. Keep early overrides and revisions. Give the ordinary initial load responsibility for an absent square. Recheck running work, cancel obsolete prepared uploads and retry discarded results when required. Schedule an in-place edit only for an installed square. Preserve the separate instance and moving-deck paths.
2. Keep door-only, other scenery, mixed and animation-only changes distinct. Validate target, generation, revision, selectors and partial type through upload. On a mismatch recover through the existing full-build path. Release obsolete buffers and preserve the previous valid frame.
3. Optimise measured model and lighting costs without dropping surrounding geometry. Record outer elapsed time separately from nested operations. If emitted geometry or compatibility changes, handle the affected persistent format and prove recovery in this stage.
4. Repeat paired doors and gates in both directions, depletion and respawn of trees and rocks, a fire expiring over paving, and an edit at a boundary followed by travel and return. Check orientation, collision, timed reversal after a newer edit, animation, minimap, menus and next-frame picking.

**Exit.** One current installation for identical initial input in either attachment order. A newer edit must win. Demonstrate correct output through reversal, a repeatable reduction in the targeted delay and no loss of warm reuse or cold performance. Keep any unproven lighting difference open.

## Stage 2 — Worker execution and caching

Use the [TSPS pool](https://github.com/RSPSApp/tsps/blob/a8bc382223092ff86594b4915491de254daaeb75/client/game/worker/RenderDataWorkerPool.ts), [square keys](https://github.com/RSPSApp/tsps/blob/a8bc382223092ff86594b4915491de254daaeb75/client/game/worker/MapSquareCache.ts), [pending saves](https://github.com/RSPSApp/tsps/blob/a8bc382223092ff86594b4915491de254daaeb75/client/game/worker/SquareSaves.ts) and [worker](https://github.com/RSPSApp/tsps/blob/a8bc382223092ff86594b4915491de254daaeb75/client/game/worker/RenderDataWorker.ts) as browser references. Retain the Stage 1 correctness fixtures.

1. **Scheduling.** Compare [queueLoad](../web/game/worker/RenderDataWorkerPool.js) with `runSquare`, `queueSquare` and `runPinned`. Test serial execution per square, reuse of the last owner for scenery-only edits, idle-owner preference for full loads and use of another free worker when busy. Check the eligibility of full, distant, door-only, minimap, template, deck and overridden-position requests. Include one worker, competing player squares, NPC poses, queued and running aborts, worker loss and failure cleanup.
2. **Identity.** At review, [Python_RS](../web/game/worker/MapSquareCache.js) uses source format 12, terrain format 62 and completed prefix v1 with the terrain format inside the key. TSPS uses its own format 39. Derive compatibility from the actual data read and written. Check settings, reference hashes, definition changes, NPC inputs, selectors, ordered placements, moved objects, padded neighbours and region replacements. Keep partial results from overwriting a clean base. Assess modified and distant whole-square reuse separately.
3. **Recovery.** Follow [loadCompletedSquare](../web/game/worker/RenderDataWorker.js) through [chunk validation](../web/render/loader/SceneChunkCache.js), transfer and upload. Compare the whole-record path with Python_RS's independent fragment lookup. Verify typed signatures, offsets, indices, commands, shared buffers, minimap layers, collision, textures and refreshed actors. A valid displayed mesh may have no reusable fragments. Keep or retire the extra lookup based on the first edit after eviction and correctness under changed input.
4. **Persistence.** Test a fresh fill followed by two separate losses of worker state. After each restore run an unchanged edit, a changed edit and its reversal. Count eligible, restored, matched and rebuilt fragments against the actual fixture. Repeat with a malformed record, changed selector, edit during a pending save, aborted transfer and genuine sparse failure. Confirm safe fallback, bounded retention and recovery on the next visit. Version only incompatible outputs. No manual database clear or larger cache budget.

**Exit.** Demonstrate reduced blocking under contention and faster first edits where compatible data exists. Compare clean population cost, travel, warm repeats, NPC poses, retained bytes and post-eviction recovery. Require the same visible and interactive result as fresh construction.

## Stage 3 — Login and scene reconstruction

Trace [application startup and closeSession](../web/game/OsrsClientApp.js), [initWorkerCache](../web/game/OsrsClient.js), [loadScene and disposal](../web/scene.js) and [worker binding](../web/game/worker/RenderDataWorker.js). Compare [TSPS client lifetime](https://github.com/RSPSApp/tsps/blob/a8bc382223092ff86594b4915491de254daaeb75/client/game/OsrsClient.ts) and [session cleanup](https://github.com/RSPSApp/tsps/blob/a8bc382223092ff86594b4915491de254daaeb75/client/render/render/session.ts). Use the rev243 packet sequence and cache-backed scene state for the expected world.

| Boundary | Verify |
|---|---|
| Application and cache | Keep valid files, indices, palette, config groups, texture information and sparse coordination available to live workers. On real cache replacement or worker loss, bind the correct generation before dispatch. Check one live subscriber and rejection of late chunks. |
| Session | Cancel old sockets, callbacks, poses and uploads. Clear transient placements, actors, minimap resources, UI, audio, interactions and GPU state at the appropriate lifetime. Replay delivered variables, position, templates, players, NPCs, ground items and scenery. Reuse Stage 1 admission and Stage 2 compatibility checks. |
| Input delivery | Compare complete local files, normal sparse operation and genuinely missing groups. Trace [CacheIndex](../web/rs/cache/CacheIndex.js) through lookup, range or group fetch, decompression, split and decode. Verify zero avoidable group requests for locally available data. Preserve real fallback and retry. Correlate slow requests with server queue and response times. |
| Visible play | Timestamp player square, last required neighbour, material upload, grid publication, Welcome dismissal, [frame hold](../web/render/render/frame/render.js), actor assets and poses, first correct draw and first working click. Record the last unmet condition. Separate deliberate user wait from client delay. |

**Exit.** Compare first login, clean return and edited return under matched cache conditions. Also supersede an in-flight restore, log out during upload, reconnect after failure, switch caches and replace a worker. Show a faster edited return through visible actors and working input with clean and initial logins preserved. Reject stale meshes, actors, interactions and callbacks. Measure the remaining delay after the last required upload even if all avoidable requests disappear.

## Shared regression checks

Keep the [earlier renderer evidence and measurements](https://github.com/MouldyToast/Python_RS/blob/6ff0c3e1898c6b261bfc06517fd6c2b6d8c66211/docs/Python_RS-WebGL-Scene-Performance-Plan.md#scene-depth-precision) for comparison. The following controls cover the current behaviour and outstanding hardware checks. Repeat affected cases within the stage that touches them.

| Area | Replay and inspect |
|---|---|
| Ordinary travel | Follow the [Windows route and permanent fixtures](https://github.com/MouldyToast/Python_RS/blob/4aef0648cddac7ee41ec20434e12e4ec4c0994e8/docs/Python_RS-WebGL-Investigation-and-Replacement-Plan.md#windows-browser-route) before and after edits. For minimap differences follow `direct/client.java` terrain and scenery passes `hg` and `si`, wall drawing `ud`, then overlays `nz` and world entities `qt`. Check bridge 12696, roofs, linked planes, distant detail, [map visibility](https://github.com/MouldyToast/Python_RS/blob/4aef0648cddac7ee41ec20434e12e4ec4c0994e8/docs/Python_RS-Hide-Unrelated-Maps.md), [minimap walls, sprites and sailing](Python_RS-Minimap.md), actor poses, menus and clicks. Verify [static world counters](../README.md#outstanding-static-world-checks). |
| Encounters and houses | Repeat Vorkath entry, combat and exit at pitch 235, the widest ordinary zoom (script value 128) and yaws 2004 and 980. Include both KBD routes, Fight Caves resume, Zulrah, a ToA room change and interrupted travel. Rotate a house preview, cancel, build, edit doors, change floor, exit and re-enter. Check instance isolation, local coordinates and restoration of the ordinary world. |
| Sailing | Board a raft, skiff and sloop. Test the first click, helm grip, hold, turn, trim, stop and disembark. Check player and equipment occlusion, deck motion, root camera restoration, minimap and picking. Compare fixed poses and moving views. Preserve [rev243 whole-player depth and face ordering](TSPS-NPC-upgrade-plan.md#sailing-player-priority-and-occlusion) without body-part masks. |
| Scene depth precision and ordering | Preserve separate view and projection in the WebGL draw path. Compare near and distant origins while rotating at house (6484, 76, 1), (3311, 6068, 2), (3312, 6064, 2), (1699, 9983, 0) and (1759, 3790, 0). Check basement bleed, gem wall, yellow trim, terrain, actor and projectile priority. Some software captures still differed. Verify on hardware. |
| Scenery face order | At (1700, 9982, 0), trace object 28870 through shape 9 to model 31584. Compare opaque source order and signed bias against RuneLite GPU 1.13.10 `SceneUploader.uploadStaticModel`. Check merged and shared translucent draws against the [same filter](../web/render/buffer/SceneBuffer.js) before comparing near and far views. |
| Full-tile floor coverings | At (1860, 5242, 0), (1859, 5243, 0), (3311, 6068, 2), (3312, 6064, 2) and (1759, 3789–3791, 0), rotate and sweep script zoom from 128 to 896. Record the viewport and pixel scale using the [rev243 camera calculation](Python_RS-Minimap.md#zoom-and-viewport-projection). Cross detail boundaries both ways. Inspect the [fitted floor faces](../web/render/loc/FloorDecorationFit.js), cracks, terrain visibility, heights and picks. |
| Animated scenery | Trace `direct/dc.java:640–676` through the selected composition to `oa.we`. Check the four pyramid entrances near (3288, 2789, 0), parent 26624 and variant 20987, opening, removal, animation override and restore. Check weighted cactus 1396 near (3211, 2953, 0) and Bloodwood near (2596, 7779, 0) and (2700, 7824, 0). Compare pose, bounds, contour and picking in ordinary and rotated scenes. Verify live playback separately from forced selectors. |

## Verification and acceptance

Use [project verification](../AGENTS.md#verification-and-delivery). These are starting suites for future implementation. Stage 0 records the existing coverage and gaps.

| Stage | Focused checks under `tests/` |
|---|---|
| 1 | `test_loc_transitions.py`, `test_zone_loc_map.py`, `test_web_loc_updates.mjs`, `test_web_shared_scene.mjs`, `test_web_scene_normals.mjs`, `test_web_ordinary_locs.mjs`, `test_web_scene_streaming.mjs` |
| 2 | `test_web_completed_square.mjs`, `scene-chunk-cache.test.mjs`, `test_web_terrain_cache.mjs`, `test_web_scene_streaming.mjs`, `test_web_asset_workers.py` and Stage 1 replay |
| 3 | `test_web_cache_startup.py`, `test_web_sparse_dat2.mjs`, `test_web_asset_workers.py`, `test_web_scene_frame_hold.mjs`, `test_web_welcome_login.py`, `test_web_npc_animation_cache.mjs` and both earlier workloads |
| Shared | `test_web_helm_rendering.py`, `test_web_scene_depth.py`, `floor-cover.test.mjs`, `test_web_scenery_animation.mjs`, `test_web_pyramid_doors.py`, `test_web_instance_terrain.mjs`, `test_web_minimap_scenery.py`, `test_web_minimap_sailing.py` and `python -m tools.profile_terrain_draw` |

For implementation, add regression coverage for confirmed defects. Follow producers, callers, workers, consumers, fallback and disposal together. Remove superseded paths after checking all callers. Run focused checks, `python -m tools.verify --full` and the affected native and browser integrations. Report skipped checks, failures and missing hardware evidence.

Compare each candidate with its accepted predecessor and the Stage 0 baseline. Keep the accepted instance build as a control if different. Before closure repeat all three workloads and the shared route. Record full SHAs, cache lineage, settings, input order, trace paths, visual comparisons, paired measurements, resource trends, retired paths and justified differences.

- **Pass** when the verified client result is preserved or corrected, the targeted performance gain is repeatable and adjacent controls show no reproducible regression. Document already-correct cases with evidence. Keep hardware performance acceptance with the owner.
- **Inconclusive** when a decisive fixture, trace or matched measurement is missing or noisy. Repeat the affected case and keep it open.
- **Fail** on a reproducible regression. Identify the first divergence, fix or revert it and repeat the failed and neighbouring controls before advancing. Preserve detail, visibility, gameplay timers and readiness throughout.
