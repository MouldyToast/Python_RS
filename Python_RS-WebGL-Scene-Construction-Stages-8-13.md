# Python_RS WebGL scene construction · Stages 8–13

**Implementation handover · 26 December 2026 · Revision 243 · Cache 2796**

> **Stage 8 pushed, awaiting Windows review.** Stay on `rev243_pure_python`. Do not start Stage 9 until the owner has reviewed and explicitly accepted Stage 8.

## Current checkpoint

| Item | State |
|---|---|
| Next action | Review the owner’s [Edge capture](#windows-benchmark-after-every-stage) with the cold and pending additions. Check attribution, matched restores and pacing. Record the candidate SHA and owner decision here on the next update. |
| Python_RS source control | [Stage 7 · 658ce9ef1e88c257690d4590240acdad4b159e20](https://github.com/MouldyToast/Python_RS/tree/658ce9ef1e88c257690d4590240acdad4b159e20). Verified Stage 8 starting SHA and unchanged rendering control. |
| TSPS comparison | [e49ffe27d20851d9b316410b1c1d6d356aa18453](https://github.com/RSPSApp/tsps/tree/e49ffe27d20851d9b316410b1c1d6d356aa18453/client). Stage 8 main `3b5f7744576913dee8562570bc1f73dd0c0aa002` matches the pin in streaming2, map, MapManager, RenderDataWorker, MapSquareCache and SdMapDataLoader. Refresh main and record its full SHA each stage. Recheck changed functions against this pin. |
| Existing Windows evidence | `browser-scene-20261226-135824-60244809-compact.json` on Stage 7. Use the matching measurements below. This plan makes no new acceptance decision for Stage 7. |
| Supporting material | [Original WebGL plan and permanent checks](https://github.com/MouldyToast/Python_RS/blob/658ce9ef1e88c257690d4590240acdad4b159e20/Python_RS-WebGL-TSPS-Scene-Loading-Plan.md) and the separate `Python_RS-WebGL-TSPS-Function-Comparison.md`. This handover includes the starting symbols and decisions needed if the comparison is unavailable. |

| Stage | One responsibility | Primary Windows evidence | Status |
|---|---|---|---|
| 8 | Classify pending requests and cold construction | Complete attribution, usable control, probe overhead | **Pushed, awaiting Windows review** |
| 9 | Recover compatible stored fragments for eligible pending builds | Rebuilds, read cost, wasted work and time to draw | Open, conditional on Stage 8 |
| 10 | Use typed scenery indices | Index growth, packing time and exact output | Open |
| 11 | Pack new chunks into the destination | Copies, temporary bytes, packing time and retained memory | Open |
| 12 | Reduce temporary data during face emission | Face work on dense and sparse misses | Open |
| 13 | Reuse transformed rest models across repeated edits | Transform hits, time and retained bytes on repeated loc updates | Open, conditional on measured rework |

These stage numbers continue the WebGL project. Each change stands on its own. The owner can skip an unsupported proposal and continue from the latest accepted code. A rejected experiment must not become the next control.

## Instructions for every session

1. **Resume on the requested branch.** Reuse the checkout or clone [Python_RS](https://github.com/MouldyToast/Python_RS) with `git clone --branch rev243_pure_python https://github.com/MouldyToast/Python_RS.git`. Inspect status, origin, local HEAD and the fetched branch. Fast-forward only when safe. Preserve concurrent changes. Use the owner's explicit `rev243_pure_python` branch instruction in place of the skills-refactor branch named in AGENTS.md. No new branch, worktree, merge, force-push or external benchmark package.
2. **Read before editing.** Read AGENTS.md, the referenced skills roadmap for context, the existing WebGL plan, this checkpoint and the current stage's owners and tests. Keep unrelated skills work untouched. On first use, place this document at the repository root under its existing filename if absent. Reconcile any existing copy. Link it from the WebGL plan's next action and maintain one current checkpoint here.
3. **Trace the production call chain.** Check that the latest accepted report contains the next stage’s target workload before editing. If missing, capture only that case on the unchanged control. When possible, include it in the preceding stage’s Windows run. Refresh TSPS using `sh /workspace/references/sync-reference.sh tsps` if available, otherwise inspect upstream directly. Compare the actual TSPS caller, inputs, ownership, invalidation, failure, cancellation and cleanup with Python_RS. Record the relevant difference before changing it. Keep equivalent paths and Python_RS safeguards. Explain any departure from TSPS.
4. **Implement one stage.** Characterise the current behaviour, add focused regression coverage and migrate every affected caller. Use existing diagnostics, test infrastructure and cache 2796. Keep normal play free of diagnostic overhead as far as practicable. Do not add a second runner, a ZIP, a manual variant switch, production dependencies or a new startup command.
5. **Verify and publish.** Run the automated checks below. Update the checkpoint to “Stage N pushed, awaiting Windows review” for the candidate, recording the control SHA, TSPS SHA, decisive checks and next action. Commit the verified work and plan together on the requested branch. Fetch before pushing, resolve drift safely and reverify affected work. Push only `HEAD:refs/heads/rev243_pure_python`. Fetch again and confirm the published commit and files. Supply the candidate SHA in the delivery message. Record it in the checkpoint on the next update.
6. **Stop after the push.** Give the owner the single command below, the relevant route, what to inspect and the expected compact filename pattern. Await the Windows evidence and explicit decision. Automated checks belong to the session. The owner runs Edge and reviews visible behaviour. No subsequent stage starts automatically.
7. **Resume after review.** Record the owner's decision and a short result in the stage row. If accepted, the measured candidate becomes the next control. If inconclusive, request only the missing scenario or fix the attribution. If rejected, isolate and correct or revert the stage with an ordinary verified commit, preserving unrelated changes. Confirm the restored state before proceeding.

## Existing evidence and limits

The Stage 7 Windows report contains **224 completed restores, two pending exclusions and no recorded clean cold-miss group**. Its first loop cannot serve as a measured cold baseline merely because it was first.

| Lumbridge 50,50 | Evidence | What it supports |
|---|---|---|
| Job 1646 | Prior eviction, pending, 65 misses and rebuilds. Geometry 790.155 ms, faces 378.715 ms, buffers 108.395 ms. Aborted. | Confirms avoidable work is worth investigating. It gives no published-frame latency. |
| Job 1739 | Resident mixed update, 65 matches, geometry 223.610 ms. | Matching fragments still leaves preparation work. It is a different request class from 1646. |
| Job 2061 | Pending attempt stopped before geometry. | Track cancellations before and after expensive phases separately. |
| Job 2414 | Partial update, 65 candidates restored, 64 matched and one rebuilt. | Existing fragment recovery already works for supported edits. |

The occupied chunk count depends on placement centres. Never hard-code 65. The reported Linux hold around ten seconds is a separate readiness question. Record similar occurrences and distinguish installation from first eligible draw. Do not change frame-hold timeouts in this plan.

## Stage 8 · Make the current workload measurable

**Boundary.** Diagnostics and regression tests only. No loader policy, output, worker count, cache eligibility or scheduling changes.

**Trace.** [squareBuildInput](https://github.com/MouldyToast/Python_RS/blob/658ce9ef1e88c257690d4590240acdad4b159e20/web/scene.js#L379) → `web/render/render/streaming2.js: queueLoadMap` or `web/game/MapManager.js: reloadLocGeometry` → `web/game/worker/RenderDataWorker.js: loadCompletedSquare` → `web/render/loader/SdMapDataLoader.js: addSceneModelsByChunk`. Check `web/render/render/locs2.js: scheduleLocReload` and `web/render/render/map.js: beginLocReloadBatch` for pending ownership. Compare [TSPS request selection](https://github.com/RSPSApp/tsps/blob/e49ffe27d20851d9b316410b1c1d6d356aa18453/client/render/render/streaming2.ts#L193).

- Inspect `browser_probe.py`, `tools/browser_probe.mjs`, `tools/browser_summary.py`, existing `fragmentJobs.attempt` and `fragmentJobs.restore`, retained groups and transition records. Reuse the existing fields first. Add only missing counters or correlations. Preserve compact output, full gzip replay and old report readability.
- Correlate request, attempt, job, square, lane, revision and outcome. Distinguish timer-queued and active pending states, actual captured edits, resident group, worker eviction, seed eligibility and result, cache misses versus signature rejections, and publication versus cancellation. Record unknowns explicitly. A pending flag alone does not identify a complete edit snapshot.
- Separate a clean completed-record miss with **no reusable chunks** from a warm-model repeat, persistent restore, resident reuse and edited build. Track mesh hit/miss counts and distinguish built geometry from output actually installed. Verify that the compact report exposes the phase data needed by the later stages. Add narrow measurements with their owning stage if a control is available.
- Keep instrumentation bounded, opt-in and aggregated. Avoid per-face events, retained meshes and raw packets. Check report counts against worker totals and reproduce compact output from the full report. Add fixtures for legacy reports, evicted events, aborted jobs and zero-sample paths.

### Stage 8 evidence guide

TSPS chooses batch modes from pending sets, rechecks versions and reads stored chunks only for cacheable requests. Python_RS keeps its separate fragment lookup for supported edits, pending exclusion, cancellation acknowledgements and batch validation. The only worker changes count resident chunks at lookup and a declined seed key.

- Read `fragmentJobs.attempt` and `.restore` by matching each row to its columns within one page. `mode` belongs to the request. `timer` records the queued group from `scheduleLocReload` and `active` the resident group owned by `MapManager.reloadLocGeometry`. The first queue captures both before retries. `local` and `padded` count additions, removals and animation overrides in that order. Padded counts include local entries. Presence alone cannot prove a complete, current snapshot.
- `resident` describes the page mesh. `evicted` records a page eviction, while `chunk.resident` and `chunk.priorEviction` describe the worker lane. `chunk.noPrior` only covers bounded history. A seed hit still requires validation, restoration and signature comparison. Check `chunk.restored`, `match`, `reject` and `miss` separately.
- `cleanMiss` requires a completed-record miss, empty edit lists, no local or restored candidates and completed geometry with every observed chunk rebuilt from a miss. Split by `models` on first access per distinct mesh ID within the job. Later border hits still count in `model.hit`. Pending first reads, truncation beyond 4,096 IDs and no observations give unknown warmth. Resident reuse without dispatch stays in `retainedGroups` and grid residents.
- `outcome` describes the enclosing request. Match `installed` to the exact job and use `installMs` from request start. Follow the request ID in transition dependencies for publication, player draw and required-view draw. Geometry can finish on a discarded attempt. Keep overlapping phases separate. Missing columns, nulls and unknown classifications supply no positive evidence.
- Check `coverage.unattributedMapTotals` against `mapTotals`. An empty difference reconciles captured map replies with retained rows. A null difference means legacy totals are unavailable. Check errors, drops, sequence gaps, rollover and open work independently.

**Control check.** Cache 2796 Chromium startup built nine squares and restored nine on reload. All stored-field checks matched the control. The candidate replayed byte for byte from gzip and retained its map rows with the trace removed. Native login, the Chromium welcome journey and Node passed. Full Python verification reproduced the untouched control’s two dump-path assertions in `StartupSourceTests.test_dump_and_spawn_precedence_and_missing_sources`. Cold timing varied on software WebGL. Pending edits have fixture coverage and still need the owner’s live route.

**Windows test.** Run the standard route below. Preserve the Stage 7 controls where comparable. Establish a clean construction sample using the cold route if the ordinary profile restores everything. Use this unchanged renderer as the control for later stages.

**Pass when** each covered case can be classified, overlapping timings and missing observations are identified, compact replay agrees, and matched restores and frame pacing show no material probe regression. If the owner cannot reproduce a pending edit, record that gap. Do not assume eligibility or adopt Stage 9 based on a different path.

## Stage 9 · Recover fragments for confirmed pending edits

**Boundary.** This is a Python_RS extension. [TSPS gates its persistent read](https://github.com/RSPSApp/tsps/blob/e49ffe27d20851d9b316410b1c1d6d356aa18453/client/game/worker/RenderDataWorker.ts#L439) on completed eligibility. Python_RS already supports a separate fragment read for some edited builds. Preserve that advantage.

**Start at** [fragmentCacheKey](https://github.com/MouldyToast/Python_RS/blob/658ce9ef1e88c257690d4590240acdad4b159e20/web/game/worker/MapSquareCache.js#L92), then [loadCompletedSquare](https://github.com/MouldyToast/Python_RS/blob/658ce9ef1e88c257690d4590240acdad4b159e20/web/game/worker/RenderDataWorker.js#L319), `SceneChunkCache.restore` and `SdMapDataLoader.chunkSignature`.

1. Prove which pending ordinary snapshots contain complete, current edits including affected border inputs. If Stage 8 shows only obsolete requests, report the case for earlier cancellation separately. Do not mix cancellation policy and fragment recovery in one change.
2. Trial a fragment-only base lookup solely for verified snapshots with no local fragments, no ordinary completed key and a compatible base. Preserve all other exclusions. Keep uncertain or timer-only snapshots on the current fallback. Do not remove the blanket pending exclusion from `completedExclusion()`.
3. Revalidate record structure, square, layout and buffer views. Recompute live placement, transforms, lighting, selectors, collision and minimap. Reuse only after per-chunk comparison. Preserve version and abort checks around the asynchronous read and before publication. Never install the old base as the finished scene or persist an edited result over it.
4. Test absent, malformed and legacy bases, door-only and mixed batches, adjacent edits, changed selectors, worker eviction, an edit during the read, cancellation and restoration of the original object. Confirm fallback output matches a fresh build.

**Windows test.** Standard route plus pending checks. Report compatible bases, seed reads and elapsed time, candidates, matches, rebuilt bytes, discarded work and time to installation and draw. Compare the same ordinary pending path on both versions.

**Pass when** unchanged groups are recovered, changed groups rebuild correctly, and the read pays for itself in comparable published work or clearly reduces measured discarded work without delaying current requests. Quantify these separately. No stale door, missing tree, invalid pick or wrong collision is acceptable. Absent evidence means leave the extension unaccepted.

## Stage 10 · Write scenery indices into typed storage

**Reference.** [TSPS IndexBuffer.push and push3](https://github.com/RSPSApp/tsps/blob/e49ffe27d20851d9b316410b1c1d6d356aa18453/client/render/buffer/IndexBuffer.ts#L32) and `SceneBuffer.addModel`. Start in [Python_RS addSceneryDrawCommand](https://github.com/MouldyToast/Python_RS/blob/658ce9ef1e88c257690d4590240acdad4b159e20/web/render/buffer/SceneBuffer.js#L255) and trace `toFragment`, `appendFragment` and `buildLocGeometryData`.

- Replace the ordinary scenery index array and conversion with growable typed storage. Preserve Python_RS unsigned 32-bit output, logical length, random access, triangle ordering, byte offsets, LOD reuse and double-sided winding. Reuse existing buffer utilities where practical. Leave vertex deduplication, face emission and chunk ownership unchanged.
- Check empty buffers, exact capacity, repeated growth, indices above 65,535, overlapping source reads, transparent commands and partial refreshes. Expose only the used span. Avoid retaining or transferring excess capacity. Compare every final index, draw range and pick offset against the control.

**Windows test.** Cold route and standard edits. Compare `locBuffers`, index growth and capacity, final bytes, worker time and eligible draw. Include warm restores as a regression control.

**Pass when** index output is identical and measured packing time or temporary storage improves consistently without worsening total work, visible stalls or retained memory. If the new storage only relocates a conversion, quantify the trade-off before acceptance.

## Stage 11 · Pack new chunks directly into the destination

**Reference.** [TSPS buildChunk](https://github.com/RSPSApp/tsps/blob/e49ffe27d20851d9b316410b1c1d6d356aa18453/client/render/buffer/SceneBuffer.ts#L385), `chunkFragments`, `appendFragment` and `SceneChunkCache.fits`. Start in [Python_RS buildChunk](https://github.com/MouldyToast/Python_RS/blob/658ce9ef1e88c257690d4590240acdad4b159e20/web/render/loader/SdMapDataLoader.js#L907) and trace `addSceneModelsByChunk`, `SceneBuffer.buildLocGeometryData`, `SceneChunkCache.geometryView`, `restore`, `store` and `RenderDataWorker.terrainTransfers`.

- Write misses into the destination while isolating vertex deduplication and command state for each chunk. Preserve placement indices, local offsets, index bases, alpha ordering, LOD and interaction ranges. Rebase reused fragments exactly once.
- TSPS copies a contiguous retained range and creates subviews. Keep cache memory separate from transferable upload buffers. Check capacity before creating retention metadata when feasible. Count unique backing buffers and preserve existing limits, record compatibility and eviction.
- Test all misses, all hits, one changed group, alternating hits and misses, omitted and oversized entries, transfer by structured clone, subsequent reuse, abort halfway through a chunk and recovery on the next job. Verify no partial cache replaces a previously valid square.

**Windows test.** Cold route, then the edited return after eviction. Measure temporary buffers, bytes copied, packing time, retained bytes, peak memory where observable, moved bytes and time to draw. Compare cold misses and partial refreshes separately.

**Pass when** fewer temporary buffers or copies translate into a measurable resource or timing benefit, matched and missed chunks remain correct, and retained bytes stay bounded. Reject detached cache views, stale offsets or improvements achieved by dropping cache coverage.

## Stage 12 · Reduce allocations in face generation

**Reference.** [TSPS splitModelFaces](https://github.com/RSPSApp/tsps/blob/e49ffe27d20851d9b316410b1c1d6d356aa18453/client/render/loader/SdMapDataLoader.ts#L756), `addSceneModels`, `SceneBuffer.addModel` and `ModelFaceScratch`. The scratch pool serves selected filtered paths. TSPS still creates arrays elsewhere. Start in [Python_RS makeGeometrySteps → addSceneModel](https://github.com/MouldyToast/Python_RS/blob/658ce9ef1e88c257690d4590240acdad4b159e20/web/render/loader/SdMapDataLoader.js#L785), then inspect `addSceneModels`, `createModelGroups`, `TextureMapper.textureCoordinates` and `SceneBuffer.addSceneryDrawCommand`.

- Identify the hot loop within `locFaces`. That span includes grouping and model work. Count faces or temporary products with aggregate counters. Avoid a clock read on each face.
- Remove the measured source of temporary arrays using scalar writes or bounded scratch storage where lifetimes permit. Keep data needed for deferred alpha sorting independent. Preserve rigid opaque reuse, UVs, remaps, shading, priority compression, double-sided winding, animation and contouring. Leave index storage and model cache policy unchanged.
- Compare opaque, translucent, textured, mirrored, hidden, low-detail, roof and animated examples. Check command order, material slots, picking, bounds and animation tracks as well as buffer bytes. Ensure scratch data cannot leak across yields or jobs.

**Windows test.** Cold route with dense and sparse squares, camera rotation and door checks. Compare equivalent emitted face counts, `locFaces`, geometry time, worker elapsed time, memory evidence and draw spacing. Report allocation counts as estimates unless directly measured.

**Pass when** representative dense builds improve consistently, sparse cases remain acceptable, and visual and byte comparisons pass. A lower face count from omitted content is a failure.

## Stage 13 · Reuse immutable model preparation across edits

**Reference.** [TSPS post-load cache clearing](https://github.com/RSPSApp/tsps/blob/e49ffe27d20851d9b316410b1c1d6d356aa18453/client/game/worker/RenderDataWorker.ts#L485) preserves model caches after non-instance loc-only jobs. Full builds normally clear them. Compare `LocModelLoader.getModel` with [Python_RS getSceneModel](https://github.com/MouldyToast/Python_RS/blob/658ce9ef1e88c257690d4590240acdad4b159e20/web/rs/config/loctype/LocModelLoader.js#L64) and `SdMapDataLoader.buildGeometrySteps`.

- First distinguish the worker's 512-entry render-mesh cache in `RenderDataWorker.loadSquareLocModels` from the per-build transformed rest model in `getSceneModel`. Measure repeated transforms on the same lane after consecutive loc edits. If the bottleneck is raw mesh lookup, document it separately. Do not change both policies together.
- Proceed only with demonstrated repeat work. Reuse immutable local vertices and unmerged lighting for compatible repeated scenery edits. Bound by lifetime and bytes. Account for mesh and definition revisions, shape, orientation, mirroring, transforms, lighting inputs and any other baked state. Do not rely on type object identity across rebuilt projections.
- Keep placement positions, merged normals, hidden faces, contour heights, live animation poses and mutable state isolated. Define invalidation on incompatible inputs, full rebuild, eviction and worker disposal. Do not increase worker counts or the raw mesh limit.
- Test same and different variants, neighbouring placements, repeated edits, restoration, eviction, cancellation, changed definitions and a long loop. Verify initial cold construction and a cold return after eviction still work.

**Windows test.** Repeat the same non-door scenery edit with the square resident, then leave and return. Confirm the report actually contains recurrent loc-only jobs. Compare transformed hits and misses, `modelLookup`, `mergeModelPrep`, `normals`, worker time, retained bytes and eligible draw. A door-only loop cannot validate this stage.

**Pass when** repeated edits show less model preparation at bounded memory cost with identical outputs and no material cold regression. If reuse is negligible, keep the existing lifetime. Record that outcome and close the investigation without adding a cache.

## Windows benchmark after every stage

From the updated repository root run the existing command once for the requested capture.

```powershell
py -V:3.15t browser_probe.py
```

Open the printed URL in Edge. Keep the character, world, origin, camera, hardware, quality and automatic worker policy consistent. The Stage 7 capture used Edge 159, RTX 3060 Ti, High, 240 FPS limit, distance 25, DPR 1, 1311 × 1266 renderer size and three browser workers. Match these where practical and record differences. Preserve the owner's profile, IndexedDB and saves. Do not clear storage or manually change worker counts.

### Standard route

1. Start at `::tele 3222 3218`. Before touching scenery, repeat the loop below twice. Wait three seconds after the first playable draw at each stop. Keep the same camera.
2. Check decorations 5555 and 5556 at 3205,3220 and 3210,3211 and NPC 2854 near 3205,3209. Cross X=3264 near Y=3229 in both directions. Walk and run toward Varrock while rotating the camera. Check bridge 12696 at 3116,3198. Return to Lumbridge.
3. Open, traverse and close the same door twice. Open it again and repeat the four-stop loop twice. Check state, clicking, walkability and adjacent scenery on each return.
4. Go up and down stairs twice. Check roofs, minimap, floor icons and animations. Use `::inst`, move and rotate, then `::instfree`. Log out and back in once and let the final scene settle.

```text
::tele 3212 3428
::tele 2965 3378
::tele 2272 4049
::tele 3222 3218
```

### Targeted additions to the same run

| Case | Action | Required evidence |
|---|---|---|
| Cold construction, Stages 8 and 10–12, plus Stage 9 if it becomes the Stage 10 control | Start the standard route in a fresh, dedicated unsynced Edge profile when a cold sample is required. Match that start state on both versions. Keep the ordinary profile intact. Reload the same URL after the first settled loop for a restore control. | Confirm actual construction, local fragment state and model warmth. Look for 50,50, dense 50,54 and sparse 48,49. A destination does not guarantee a particular square was built. Compare only observed matched squares and report pages separately. |
| Pending, Stages 8–9 and 11 | After the timed loops, make a scenery edit, leave and return. Repeat with a quick departure or return while the update is active. Check a boundary gate if available. | Identify ordinary pending requests, captured edits, actual eviction and job outcome. A resident partial refresh is a different case. Keep rapid transitions separate from settled loops. |
| Repeated models, Stage 13 | Repeat a non-door change such as tree depletion and regrowth in one square, then repeat after travel. | Confirm loc-only work, lane, model state and actual edit. If natural gameplay cannot trigger the case, report the coverage gap and use an automated fixture for correctness. |

With the tab still open, press **Ctrl+C** in the probe terminal. Upload only the file labelled **UPLOAD THIS COMPACT REPORT** and notes on any pause, visual error, route deviation or missed action. Keep the matching `-full.json.gz` locally. The session should state which additions apply before the owner runs the probe.

## Automated verification and decision rules

- Use the repository's existing tests. Start with focused coverage for the stage, including `tests/scene-chunk-cache.test.mjs` where applicable. For diagnostic changes run `python -m tools.verify tests.test_browser_summary tests.test_browser_probe tests.test_game_login`. Run `python -m tools.verify --full` for these shared renderer, worker and verification changes. Check the Python, Node and browser logs, skips and actual scenario coverage. Run `git diff --check`.
- Reproduce any failure on the untouched control before calling it pre-existing. Two historical assertions in `tests.test_rev243_startup_definitions.StartupSourceTests.test_dump_and_spawn_precedence_and_missing_sources` are a lead, not an exemption. Fix new failures before publishing. Report unavailable checks honestly.
- Compare the same cache-2796 inputs before and after. Preserve geometry, draw ranges, textures, collision, heights, minimap, icons, picks, selectors, animation, roof and bridge data. Verify cancellation, supersession, late results and transfer ownership. Check special paths affected by shared helpers. Keep graphics, launch commands, dependencies, gameplay and cache formats stable.
- For every Windows comparison, verify the build SHA, settings, dropped events, incomplete jobs and sample counts. Match path, square, floor, detail, edit, cache warmth, visibility and outcome. Distinguish aborted work from published frames, and player-square readiness from the last required square. Do not add nested spans or treat CPU submission as GPU presentation.
- Report matched counts, medians, spread, worst case, absolute and percentage change, memory cost and visual findings. Treat small samples descriptively. A repeatable improvement must exceed observed run-to-run variation. If results overlap or an important case is missing, mark it inconclusive and repeat only that case. A correctness regression blocks acceptance regardless of timing.
- Use the previous **accepted** control for each incremental decision. Retain Stage 7 for historical comparison. Do not combine experimental changes, silently lower quality or advance on Linux software WebGL timing alone.

### Delivery checklist for the implementing session

Provide the pushed SHA and diff link, refreshed TSPS SHA, changed functions and rationale, per-file line changes with separate production and test/documentation totals, automated results and gaps, the Windows command and stage-specific route, and one next action. Keep the working checkpoint concise. Preserve the remaining stages. **Stop for the owner's review.**
