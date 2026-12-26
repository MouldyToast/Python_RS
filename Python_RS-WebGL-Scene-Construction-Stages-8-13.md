# Python_RS WebGL scene construction · Stages 8–13

**Implementation handover · 26 December 2026 · Revision 243 · Cache 2796**

> **Stage 9A accepted. Stage 9B pushed, awaiting Windows review.** Stay on `rev243_pure_python`. Stop for the owner's performance tests and independent review.

## Current checkpoint

| Item | State |
|---|---|
| Next action | Review the [Stage 9B Windows capture](#stage-9b-windows-route) against the accepted rendering control. Check actual deferrals, publication, recovery, subsequent work and pacing before deciding. Record the candidate SHA and owner decision here on the next update. |
| Python_RS control | [Stage 8 · 0c859aa7f75c4f02d5f75c1c2801fa6a3e8b74a7](https://github.com/MouldyToast/Python_RS/tree/0c859aa7f75c4f02d5f75c1c2801fa6a3e8b74a7). The [accepted Stage 9A checkpoint](https://github.com/MouldyToast/Python_RS/commit/21199f51da78504e427a5b7c700132db9d41d49d) has identical production code. |
| TSPS comparison | [Stage 9B main · 4d7d3fcf9b836d4f4b1cd44092f86bf7b2fae873](https://github.com/RSPSApp/tsps/tree/4d7d3fcf9b836d4f4b1cd44092f86bf7b2fae873/client). All 13 client files compared below match [the Stage 9A reference](https://github.com/RSPSApp/tsps/tree/893bdc81f936410403a334711b3a5b9ac19b56df/client) byte for byte. |
| Windows evidence | Stage 8 `browser-scene-20261226-172317-fe2973fe-compact.json` and Stage 7 `browser-scene-20261226-135824-60244809-compact.json`. Still need a clean Windows construction control before comparing cold work. |
| Supporting material | [Original WebGL plan and permanent checks](https://github.com/MouldyToast/Python_RS/blob/658ce9ef1e88c257690d4590240acdad4b159e20/Python_RS-WebGL-TSPS-Scene-Loading-Plan.md) and the separate `Python_RS-WebGL-TSPS-Function-Comparison.md`. This handover includes the starting symbols and decisions needed if the comparison is unavailable. |

| Stage | One responsibility | Primary Windows evidence | Status |
|---|---|---|---|
| 8 | Classify pending requests and cold construction | Attribution and restore controls established | **Accepted with clean cold baseline outstanding** |
| 9A | Investigate pending admission and cancellation | Four aborted ordinary attempts, one expensive resident case | **Accepted · Option A** |
| 9B | Defer redundant admission for proven resident door-only and loc-only changes | Compare duplicate work, later cache warmth and actual publication | **Pushed, awaiting Windows review** |
| 9 · original proposal | Recover compatible stored fragments for eligible pending builds | Requires evidence of necessary, publishable pending work | Deferred |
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

**Control check.** Cache 2796 Chromium startup built nine squares and restored nine on reload. All stored-field checks matched the control. The candidate replayed byte for byte from gzip and retained its map rows with the trace removed. Native login, the Chromium welcome journey and Node passed. Full Python verification reproduced the untouched control’s two dump-path assertions in `StartupSourceTests.test_dump_and_spawn_precedence_and_missing_sources`. Cold timing varied on software WebGL.

**Accepted with follow-up.** The Windows capture reconciles 268 retained requests, 265 map replies and 253 completed restores with zero unattributed map totals or missing terminal records. All four pending ordinary attempts aborted. No clean cold group was established. Use the [dedicated Edge profile route](#targeted-additions-to-the-same-run) on the accepted control before comparing cold construction. A pending job with cold models is a different workload.

## Stage 9A · Pending stream admission and cancellation

**Finding.** A placement edit immediately makes the resident source stale to streaming. The renderer owns a queued reload for 25 ms by default, but the manager only blocks a new stream once the resident reload becomes active. A scan during that gap can start a full build. The eventual resident refresh leaves that build running. A later revision invalidates its result without interrupting its worker.

### Production order on the Stage 8 control

1. Zone packets flow through `inboundWorld.js`, `OsrsClient` and `WebGLOsrsRenderer` to `onLocDel` / `onLocAddChange`. They change the removal and addition maps before `locs.js → scheduleLocGeometryUpdate` advances the primary square’s placement revision. `locs2.js → scheduleLocReload` independently increments the per-square reload version and coalesces groups in `pendingLocReloadMaps`. A border edit can also queue a neighbour’s loc reload without changing its placement revision.
2. `scene.js → updateMapStreaming → MapManager.update → updateMapLoads` can rescan after fractional movement on the same grid. An unchanged frame can return early. Upload readiness, other completions and retries can also rescan. [isTargetMapReady](https://github.com/MouldyToast/Python_RS/blob/0c859aa7f75c4f02d5f75c1c2801fa6a3e8b74a7/web/game/MapManager.js#L326) requires a current source **before** calling `scene.js`’s `canReuseMap`. Its pending exception covers reload and selector checks only after the mesh and source agree. `loadMap` sees no active `pendingLocReloads` yet. With a free slot it starts `loadMapSquare` with a fresh `pendingBuild` descriptor even if a mesh exists.
3. `installSquare → streaming2.js → queueLoadMap` bypasses variant reuse for ordinary builds. [squareBuildInput](https://github.com/MouldyToast/Python_RS/blob/0c859aa7f75c4f02d5f75c1c2801fa6a3e8b74a7/web/scene.js#L379) supplies `pendingChange`, local and padded edits, variables and materials. `snapshotMapInput` clones these before queuing. There is no `locUpdate` on this path. Full builds have square affinity in `RenderDataWorkerPool.queueLoad`. Door jobs may use another worker. The worker may already have evicted a square still drawn by the page.
4. On timer flush the renderer clears the queued entries. `refreshLocGeometry → map.js → beginLocReloadBatch` orders members by map ID and starts each in a microtask. [MapManager.reloadLocGeometry](https://github.com/MouldyToast/Python_RS/blob/0c859aa7f75c4f02d5f75c1c2801fa6a3e8b74a7/web/game/MapManager.js#L636) refreshes a far square or cancels a pending far build. With no mesh or recent source in-grid it calls `refreshGrid(key)`, aborting the stream and queuing a rescan. With both resident it replaces any prior partial controller, promotes differing groups to full and takes separate ownership. It never cancels the normal full-detail stream in this case.
5. [scene.js reloadLocGeometry](https://github.com/MouldyToast/Python_RS/blob/0c859aa7f75c4f02d5f75c1c2801fa6a3e8b74a7/web/scene.js#L437) snapshots the compact source inputs with the chosen group. Resident validators require the same mesh, recent source availability, current version, live selectors and valid ownership. All prepared members must pass together at the frame boundary. Failure or supersession can veto the batch. Still-current members can request full refresh, and a thrown batch failure triggers a grid refresh. `loadLocMap` dispatches door or scenery installation. Success updates revisions, source, animation state and byte accounting. Cleanup releases only the matching owner.
6. [Ordinary publication](https://github.com/MouldyToast/Python_RS/blob/0c859aa7f75c4f02d5f75c1c2801fa6a3e8b74a7/web/render/render/streaming2.js#L46) checks ownership, detail where applicable, placement and reload revisions, then selector reads when available. It rechecks after the worker, around materials and at queued upload. It does **not** require the previous mesh identity or check whether a refresh already satisfied the request. An unchanged revision can install twice. A stale owned stream calls `refreshGrid(key)`. `loadMapSquare` then reports an aborted parent even if the worker already replied. `streaming.js` discards invalid prepared buffers. Grid changes retain compatible required builds, cancel obsolete ones and invalidate border work. Eviction aborts resident updates. Suspension and disposal release outstanding ownership.

**Dependency boundary.** For a current full-detail compact resident whose only change is a door, the resident path uploads needed textures and replaces door geometry, bounds, collision and tile interaction metadata. It keeps terrain, terrain picks, regular scenery, animation buffers and existing minimap/icons. It updates minimap source registration as needed. Visibility alone adds no full-build requirement here. Loc and mixed batches can replace regular scenery and tracks, with mixed work also updating doors. Neighbour lighting, independent detail changes, stale selectors, missing sources, failed updates, separate border work and special views cannot be assumed covered by a door.

**Snapshot boundary.** `[1,1,0]` means one addition, one removal and no animation override. Padded counts include local entries. `touchesSquare` covers −6 through 69, including movement destinations, while normal-border notification uses the interior of that padding outside the square. Equal counts and revision numbers establish neither identity nor completeness. The placement counter is global, reload versions are per key, and selector or animation changes can advance only the latter. A clone freezes what arrived so far. It contains no end-of-edit marker or complete neighbour revision vector. Later edits and retirement of unmatched removals matter. Keep all live checks.

### Worker and cancellation

[loadCompletedSquare](web/game/worker/RenderDataWorker.js#L319) uses `MapSquareCache.completedExclusion` before any persistent hit. Pending ordinary inputs are excluded before testing edit lists. With no local fragments, `fragmentCacheKey` also declines a pending ordinary build. Supported edited retries can read a validated base, restore checked subviews through `SceneChunkCache.restore` and still recompute live inputs.

The worker prepares the padded 3×3 source, projects placements, resolves selectors and builds terrain input. `SdMapDataLoader.buildGeometrySteps → makeGeometrySteps → addSceneModelsByChunk` groups lit models, compares layout and signatures, emits faces and packs misses, then appends fragments. The worker stores the finished chunk set **before page validation**. Door-only work bypasses regular chunks. The full path also produces terrain picks, doors, collision, animations, minimap and materials. The attempt releases its shared scene in `finally`. A discarded page result can still warm or evict worker data.

- Queued cancellation removes the job without dispatch. Active cancellation rejects the consumer promptly and posts `cancelLoad` by message ID. The pool keeps the worker reserved until its original request settles or the worker stops. A late reply cannot publish or release a newer owner.
- Worker `onmessage` aborts the matching `mapBuilds` controller. Cache reads, source preparation, geometry, later phases and the final send have checks. `BuildSteps.run` checks around generator steps, yields to the message loop via `MessageChannel` at a step boundary after an 8 ms budget and closes the generator on exit. Synchronous preparation, normals, grouping or packing can exceed that budget. The original load sends a result or error and drops the controller. A successful reply removes the pool abort listener before the page resumes validation.

### Windows evidence and limits

- **1535 / 1536**, resident Lumbridge 50,50. Grid 9’s required view had already drawn at 62,495.000 ms. The ordinary request began at 65,915.955 ms with timer `door`, active `none`, placement/timer/reload 2/2/2 and local/padded [1,1,0]. Door 1538 on worker 0 installed in 228.295 ms from its own start. Its parent finished first (`browser_report.complete` appends in terminal order and `browser_summary.fragment_jobs` preserves that order). Worker 1 message 424 returned normally at 67,200.495 ms. Parent 1535 aborted at 67,200.765 ms without installation. **No active cancellation was sent to this worker.** The compact record lacks the rescan caller and failed predicate. Revision 4 on Job 1562 makes supersession plausible. Its edit time and the precise instant of invalidation are unproven.
- **1801 / 1989**, non-resident after eviction, queued full edits. Active cancellation preceded the parent terminal by 0.450 / 0.240 ms and the late failed reply by 20.650 / 12.125 ms. Both stopped before geometry. These intervals include message handling and unwinding. **2090** ended in the queue without a worker. Replacements **1825 / 2021 / 2125** at the respective same revisions 18 / 22 / 26 installed with 65 matches, zero rebuilds and existing seed reads of 31.515 / 45.535 / 43.755 ms.
- **Gross opportunity for one equivalent admission.** After worker eviction, 1536 had zero local fragments, 365 model misses and 22 hits. Its 1,275.725 ms worker elapsed included 357.230 ms source preparation and 807.570 ms geometry (394.730 ms faces, 110.830 ms buffers). It rebuilt 65 chunks / 8,783,988 bytes and transferred 11,047,455 bytes. Stage 7 Job 1646 rebuilt the same amount in 790.155 ms of geometry. These are overlapping costs on discarded builds. Neither is a measured frame delay or guaranteed saving. Job 1722 later matched 65 chunks on worker 1 with 365 first model hits. Deferral may move cost to that later update.

### Controlled cache 2796 reproductions

Two isolated Chromium 149 sessions used the existing login harness, automatic two-worker pool and browser probe with temporary in-memory event tracing. After nine squares settled, invoke renderer delete/add at door 12348 (3207,3217), rotate once and advance the manager position by 0.125 tile before the normal flush. These controlled inputs exercise the renderer directly. Job IDs are local to each session. The second session covers the non-resident return, edit during geometry, rapid return and mixed border cases. Times illustrate ordering on software WebGL.

| Variation | Observed order and final publication |
|---|---|
| Resident after worker eviction | Stream 450 captured the same 2/2/2 and [1,1,0] case. Door 452 installed, a second edit advanced to 4, door 454 installed. Stream 450 still rebuilt 65 chunks / 8,783,988 bytes with 700.725 ms in geometry. Its normal reply reached the stale check at `streaming2.js:103`. Parent aborted, original mesh current at 4. |
| Stable edit and stationary control | Door 481 then ordinary 477 both installed at 6, replacing the mesh. Without a rescan only door 515 installed at 10, keeping the mesh. |
| Edit during geometry | A second edit at geometry start cancelled the prior partial. Door 475 installed revision 6. Ordinary 471 spent 363.475 ms in geometry at revision 4, then failed validation. |
| Explicit targeted refresh during geometry | From cancel send for 500, delivery took 8.430 ms, controller abort 8.595 ms, generator exit 8.675 ms and late reply 10.630 ms. Replacement 502 dispatched only afterwards and installed. A separate synchronous generator step in 450 took 140.835 ms. The explicit trigger isolates responsiveness. Ordinary edits do not send it. |
| Remove mesh and source before edit | Non-resident timer flush aborted 466 before geometry. The failed reply freed the lane. Retry 468 restored and matched 65 chunks and installed revision 2. |
| Rapid departure and return | After removal, shift the manager grid to 3400,3400 and back before flush. Departure cancelled 477, flush cancelled return 489, then 491 installed revision 8. |
| Mixed edit across X=3264 | Add loc 1276 at 3263,3225 with the door change. Ordinary 495 installed first (65 matches, one rebuild). Mixed 497 and neighbour 499 became obsolete. Neighbour 51,50 had zero local edits, one padded addition and placement revision 0. Its full retry 503 installed. This order can separate neighbour publication from the ordinary swap. |

### TSPS comparison and decision

In TSPS `WebGLOsrsRenderer`, `locs` and `locs2`, edit sets identify the groups. Scheduling advances the reload version and discards prepared stream results. A missing map relies on the in-flight version check or restarts discarded work. Only residents get the timer. [MapManager.loadMap](https://github.com/RSPSApp/tsps/blob/893bdc81f936410403a334711b3a5b9ac19b56df/client/game/MapManager.ts#L430) rejects ordinary resident admission unless forced. The visible full-detail loop explicitly forces far-to-near promotion. `map` orders a batch and calls `streaming2.queueLoadMap` with its ID. Pending sets select the partial mode. After awaiting the worker, changed versions or replacements cause retry. `streaming` and `map` handle prepared results, batch completion and whole-square fallback when a partial loses its resident.

TSPS `RenderDataWorkerPool` supports cancellation, but this caller supplies no signal. `RenderDataWorker` gates persistent lookup through `MapSquareCache` eligibility. `BuildSteps`, `SdMapDataLoader` and `SceneChunkCache` support cooperative construction and chunk reuse. There is no equivalent pending seed extension. The decisive difference is earlier admission control. Python_RS needs its own readiness, cancellation and publication protections.

| Option | Decision |
|---|---|
| A · Defer admission | **Accepted for a bounded trial.** Avoid starting the duplicate while a qualified resident door refresh owns the change. A successful refresh satisfies the demand. A later edit makes the old snapshot stale immediately, even if observed only after reply. |
| B · Redirect or coalesce | The existing timer already coalesces edits. Attaching a stream to the batch would couple independent abort, upload and publication lifetimes. |
| C · Earlier cancellation or more yields | Useful for proven supersession after admission. More yields alone cannot help 1536 without a cancellation message. Cancelling every stream at flush could discard required work. |
| D · Pending fragment recovery | Same-version pending streams can publish, but the demonstrated resident duplicate needs no second build. No necessary pending publication with missing fragments was demonstrated. Reconsider only if one survives the admission decision with provably current border inputs. |
| E · Keep behaviour | Default for uncertain cases and fallback if a narrow trial cannot guarantee progress or show a net benefit. |

## Stage 9B · Defer ordinary admission for resident placement edits

**Scope.** The control reproduced the same duplicate stream for doors, tree depletion and regrowth, fire placement and removal, rock depletion and respawn, and consecutive non-door changes. Gathering calls `swap_if_live` for the replacement and timed restoration. Firemaking calls `place_loc` with timed removal. Both reach the renderer as ordinary zone additions and deletions. TSPS [add](https://github.com/RSPSApp/tsps/blob/4d7d3fcf9b836d4f4b1cd44092f86bf7b2fae873/client/render/render/locs.ts#L525) and [delete](https://github.com/RSPSApp/tsps/blob/4d7d3fcf9b836d4f4b1cd44092f86bf7b2fae873/client/render/render/locs2.ts#L232) also classify by geometry group and use the same resident scheduling path. TSPS rejects normal resident loads more broadly.

**Shared rule.** In Python_RS both partial paths keep the existing terrain. `SceneBuilder.decodeRegionLocs` derives terrain shadows from raw cache placements. The loc path recomputes model lighting, ordinary scenery, tracks, collision, tile metadata and icons. The door path keeps the regular scenery. The renderer uploads required materials against its fixed cache texture slots. No skill or object ID determines admission.

- [scheduleLocGeometryUpdate](web/render/render/locs.js) and [scheduleLocReload](web/render/render/locs2.js) track the placement interval and prior reload version independently. Only uninterrupted like-group changes on interior tiles qualify. A newer compatible edit can carry the original interval across an unfinished deferred refresh. A mixed, unknown, border, selector or animation reload breaks the chain.
- [MapManager.loadMap](web/game/MapManager.js) checks after normal slot and readiness checks. [pendingPlacementReload](web/render/render/streaming2.js), supplied by [scene.js](web/scene.js), requires a live timer and matching owner, versions, prior mesh and recent source, compact cache layout, full-detail terrain resources, same upload host and current selector reads. Readiness stays false until publication. Explicit refreshes, missing residents, failed-load retries, detail changes, special views and independent border work retain ordinary admission.
- The timer hands deferred keys to the existing sorted batch. Unclaimed keys rescan after the handoff microtasks. The final owner rescans even outside a grid transition. A failed or vetoed deferred refresh in the grid returns to ordinary admission without also launching a second recovery. Supersession transfers responsibility and rejects stale results. Suspension and disposal release the bookkeeping. Worker cancellation, affinity, frame holds, cache keys, fragment recovery and geometry are unchanged.

**Probe interpretation.** A skipped admission has no worker job to annotate. Page `counts` therefore includes bounded `stream.deferred.door` and `stream.deferred.loc` totals, counted once per deferred timer request even on repeated scans. `stream.deferred.ready` and `stream.deferred.recheck` classify readiness at owner release. `stream.deferred.unclaimed` counts missing handoffs. Revisions can coalesce and a retry may still be needed. These counters cannot be subtracted to infer saved jobs. Match actual installs, ordinary attempts and fallback work using Stage 8 records. A door job skips the chunk lookup, so confirm eviction from surrounding same-lane evidence where available.

**Minimap check.** Across squares 50,50 and 51,50 all 42 populated field hashes matched the stationary control at 11 checkpoints, including geometry, collision, picking, animation identifiers, floor images and icons. Compared with the moving control, only the 50,50 floor-zero PNG differed at the nine interior checkpoints. The duplicate full load rerasterised it. Stage 5C and [TSPS partial refresh](https://github.com/RSPSApp/tsps/blob/4d7d3fcf9b836d4f4b1cd44092f86bf7b2fae873/client/render/loader/SdMapDataLoader.ts#L2513) retain the static floor and update dynamic icons. Both boundary checks matched the moving control too.

**Decision evidence.** [Focused regressions](tests/test_web_loc_admission.mjs) cover eligibility, both supersession orders, failure, veto, cancellation, lost ownership, suspension and transition progress. In paired cache 2796 Chromium runs, four interior door and seven ordinary loc scenarios went from 11 duplicate streams to zero. All 11 final partials installed. A separate non-resident retry still recovered 65 fragments. The following mixed edit rebuilt 65 chunks instead of one after the first door stopped warming that lane. This cost shift and the small software WebGL samples make a Windows comparison essential. Keep the clean cold baseline outstanding.

## Stage 9 · Original fragment recovery proposal (deferred)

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

### Stage 9B Windows route

Use the standard route above in the ordinary Edge profile. After the four-stop loop has put pressure on worker caches, return to Lumbridge and let the required squares settle. Open, walk through and close the same interior door repeatedly while moving. A stationary open is a useful control. Repeat after a quick departure and return. A teleport can evict the renderer too, so verify residency and worker history independently.

Then deplete a nearby tree, watch the stump and regrowth, light a fire and wait for removal. Test rock depletion and respawn where practical. Include consecutive changes, a subsequent mixed change and the X=3264 boundary crossing. Check doors, route blocking, picking, animations, ground, static minimap door lines, dynamic icons and seams. Finish with the ordinary four teleports and a settled return. Note the order and any pauses. Upload the compact report and retain the full trace. A missing deferral or unconfirmed worker eviction leaves that case inconclusive.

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
