# Python_RS WebGL scene performance plan

**Plan 2 of 2 · 27 December 2026 · Revision 243 · Cache 2796 · Planning only**

**Goal** — Make scenery changes visible sooner, recover usable geometry after worker loss and reach an interactive world sooner on return. Follow TSPS through each operation, including the order of work and the conditions under which it does nothing. Measure from the player's action through the first correct frame.

| Status | Stage | Required outcome |
|---|---|---|
| Open | 1 · Scenery construction and updates | One installation for unchanged initial input. Correct, faster edits and reversals with TSPS placement and lighting. |
| Open | 2 · Worker execution and caching | TSPS square scheduling and compatible restoration. The first edit after a return benefits from stored geometry. |
| Open | 3 · Login and scene reconstruction | Workers retain the active cache through session changes. Correct initial and returning scenes reach visible, interactive play without duplicate work. |

**Start after the three-stage instance plan passes.** Its accepted build becomes the first control. Reproduce the findings below on that build before editing. If it already resolves one, retain the proof and regression case and omit the redundant change. The first trace is a scenery update arriving immediately before [setMapManager](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/render/WebGLOsrsRenderer.js#L197).

## Scene depth precision

The camera keeps separate view and projection matrices for WebGL. A combined
matrix rounded to 32 bits can lose the depth difference between nearby
surfaces after a long teleport. A house at (6432, 32) illustrates the problem.
In cache 2796 the basic wood basement cap on loc 13051 reaches 479 model
units. The lawn and parlour floor sit at 480. Both draws have priority layer
one. Changing the camera angle used to expose the basement through both.

[Camera follow](../web/render/render/camera2.js) still selects the player or
helm target. [cameraView](../web/camera.js) supplies both matrices.
[The draw loop](../web/scene.js) uploads projection once per frame and
switches the view and eye together for each moving deck.
[WorldEntityAnimator](../web/render/WorldEntityAnimator.js) includes placement
and idle motion in the deck's model-view matrix. Returning to the root restores
the camera view. CPU culling, sorting and overlays still use the combined
matrix. Picking keeps the camera ray and deck transform.

The [scene shader](../web/render/render/init/shaders.js) follows TSPS
[frame uniforms](https://github.com/RSPSApp/tsps/blob/3a30f1d58723eb9a093615397bb66c626e5b4d95/client/render/render/frame/render.ts#L673-L675)
and [main.vert.glsl](https://github.com/RSPSApp/tsps/blob/3a30f1d58723eb9a093615397bb66c626e5b4d95/client/render/shaders/main.vert.glsl#L155-L178).
It transforms positions into view space, subtracts the depth bias because
Python_RS uses positive forward Z, then projects. Projectiles use their own
priority bands. NPCs shift before floor tracing. Player equipment changes
only the depth of the grounded position. Masked vertices in sailing helm poses retain
their geometric depth. Full-tile covers keep the original clip W to preserve their edges.

### Verification

Run `python -m tools.verify tests.test_web_scene_depth` with cache 2796.
The [shader test](../tests/test_web_scene_depth.py) checks actor and scenery
priorities and draws two packed grids with the house's one-unit separation.
Across 36 angles the old shader exposed 2,213 basement pixels in the central
32 × 32 samples. The separate transforms exposed zero. Clearing depth and
drawing the basement alone verifies that it covers the sample.

A separate Chromium 149 SwiftShader check drew cache-backed scenes at
640 × 400. For each of 12 headings at 30° intervals, compare the same
camera, time and geometry with the scene origin near the player and far
away. Use pitch 0.75 radians and distance 11 tiles for ordinary maps,
25 for the house. The distant origin was (3200, 3200) for ordinary maps
and (2944, 3200) for the house. The table counts pixels differing by at
least 25 in any RGB channel, summed across the 12 pairs per build.

| Location | Surface | Combined | Separate |
|---|---|---:|---:|
| House (6484, 76, 1) | Lawn and parlour | 58,882 | 1,201 |
| (3311, 6068, 2) | Upper floor | 1,374 | 559 |
| (3312, 6064, 2) | Floor near the railing | 1,217 | 608 |
| (1699, 9983, 0) | Waterline and gem wall | 6,561 | 1,293 |
| (1759, 3790, 0) | Yellow path trim | 15,391 | 1,818 |

These counts measure sensitivity to the render origin. They include edge
rounding and other scenery. The house pattern disappeared. Some differences
remain on the gem wall and yellow trim. For example, loc 27658 has overlapping
plank and trim faces at the same height with face priorities zero and one.
Keep the TSPS priority values. Recheck these locations during camera motion
on hardware before declaring all flicker resolved.

The [terrain profiler](../tools/profile_terrain_draw.py) passed 80 floor-cover
views, both shoreline controls and instance replacement and exit. A separate
raft and sloop check at headings 0, 256, 512 and 1024 verified each deck's
model-view uniform and restoration of the root view. Suppressing either deck
changed the visible frame. Restoring both reproduced the original pixels.

## Full-tile floor coverings

Renderer correction independent of the performance stages. TSPS
[`b9517810372b169fcb917151fa8b0aec111146eb`](https://github.com/RSPSApp/tsps/blob/b9517810372b169fcb917151fa8b0aec111146eb/client/render/loader/FarScene.ts)
draws terrain cells and orders model layers in the vertex shader. On uneven
ground, a contoured decoration can intersect the two terrain triangles.
Increasing the global bias also moves projected edges.

For ordinary ground-level scenes, [FloorCover](../web/render/loader/FloorCover.js)
requires a static, opaque, untextured sheet over a plain tile. Its projected
faces must cover the tile once and its four outer edges must meet the actual
terrain corners. Only the matching visible full-detail command may select the
shorter terrain index range. Preserve clip W for this draw. Keep the full
range for culling, detail changes and mismatched scenery refreshes. Picking,
ground heights, collision, the minimap and instance templates retain their
existing data. Terrain format 58 rebuilds cached geometry automatically.

On revision 243, cache 2796, the static scan and renderer agreed on 1,646
tiles, all on the War floor. Of these, 208 had a physical intersection.
[Regression tests](../tests/floor-cover.test.mjs) cover eligibility and
fallbacks. The [terrain profiler](../tools/profile_terrain_draw.py) checks
both a touching tile and a sloped tile. For Windows acceptance, rotate near
(1860, 5242, 0) and (1859, 5243, 0), zoom from 5 to 48 and walk across the
detail transition in both directions. Check that terrain stays visible
when scenery drops out and the pattern returns without cracks.

## Weighted animated scenery

**28 December 2026 · Renderer correction on `rev243_pure_python`.** The
control `acfe2cf` applied the full terrain slope to every vertex of animated
opcode 81 models. [TSPS Model.contourGround](https://github.com/RSPSApp/tsps/blob/e1821266fa7d304ae803071fb47089303bf4a06c/client/rs/model/Model.ts)
supports height weighting on the CPU. The GPU choice in
[PR 11061](https://github.com/RSPSApp/tsps/pull/11061) still has only two modes.

Ordinary and instance animation builders now pass the destination terrain
to the existing model loader for type 2. It applies the visible definition's
weight after posing and rotation. Each placement keeps its own local vertex
heights, including rest frames. The draw adds the centre height once and
picking uses the same contour. Rigid and full slope models retain shared
poses. Older transformed animation tracks rebuild once while static
fragments remain reusable. No shader or cache data edits are required.

**Checks against cache 2796.** The 63,934 definitions yielded 24 visible
weighted parent and model combinations with a default sequence. Six select
cactus 1396 (parameter 20,480). Six Bloodwood trees each select three
variants 40798–40800 (parameter 256).

- Compared the same posed coordinates and heights with the TSPS CPU method.
  All 384 poses matched over 71,070 used vertices, including a flat cactus
  control. Checked the picking meshes and 390,690 indexed WebGL corners.
- Captured 28 paired views in Chromium 149 with SwiftShader. Checked the
  first pose at all 12 placements in all four instance rotations, plus
  cache upgrade, warm restore, eviction and rebuild at (3211, 2953, 0).
- The full suite passed with 531 Node and 2,548 Python tests including
  live login. No skips. The pyramid door retained its draw counts and
  buffer sizes through animation override, clear and restore.

**Next check.** Inspect the cactus near (3211, 2953, 0) and Bloodwood
trunks near (2596, 7779, 0) and (2700, 7824, 0) on a hardware GPU.
The captures set selectors directly and cover software WebGL.

## Animated scenery contouring

Independent renderer correction against
`a9c562c057c8acd9e5c59b696d2a6b60903860f2` on `rev243_pure_python`.

The southern pyramid door at (3288, 2789, 0) already rises 240 cache units
along its east edge. On the control, the animation track for parent 26624
and visible variant 20987 had offset `[25, 0, 38]` and ground plane 0.
Terrain rose from 80 to 320 along the same edge, doubling the slope.
The corrected track uses `[25, 152/128, 38]` with no vertex height sampling.
The sill and upper frame are visible at the original rotation.

**Intentional TSPS difference.** At
[`1af6fe8a98e5107a55cc04ff1fe371627e95240e`](https://github.com/RSPSApp/tsps/tree/1af6fe8a98e5107a55cc04ff1fe371627e95240e),
[SceneLocs](https://github.com/RSPSApp/tsps/blob/1af6fe8a98e5107a55cc04ff1fe371627e95240e/client/render/loc/SceneLocs.ts#L209-L241)
chooses the parent's GPU mode and
[addLocEntities](https://github.com/RSPSApp/tsps/blob/1af6fe8a98e5107a55cc04ff1fe371627e95240e/client/render/loader/SdMapDataLoader.ts#L1431-L1472)
copies it after resolving the model. The revision 243 trace from RuneLite
injected client 1.13.10 shows `dc.ag` resolving the composition before
`oa.we` tests its contour flag. Python_RS now uses that order in
[sceneryAnimations](../web/render/loader/SdMapDataLoader.js) for shared
builds, exported squares and animation refreshes. Both draw passes and
culling bounds use the same track. The parent still owns placement,
selector and packet identity. Rest poses already use the selected model.
Instance tracks retain their own centre height and local coordinate system.

**Scope.** Scanning the 63,934 definitions in cache 2796 found 1,740
distinct parent/variant pairs with a model, a default sequence on either
definition and opposite contour flags. Of these, 25 select rigid models,
1,709 select full contouring and six select the same weighted cactus
(1396). These counts describe definitions. Actual placement varies by map.

**Storage.** Both finished mesh caches can bypass track construction.
Unmarked entries containing an animated transform are rebuilt once on
a full read, even when the old and new flags happen to agree. The cache
keeps untransformed entries, source squares and fragment-only reads.
The resident geometry key already includes the resolved ID, plane and
offset. No per-frame validation or manual cache clear is needed.

**Verification.** Chromium 149 with SwiftShader, revision 243, cache 2796.

- [Pyramid regression](../tests/test_web_pyramid_doors.py) drives selectors
  2371–2374 through 0 → 1 → 2 → 0 → 3 → 0 in one browser scene. All twelve
  visible forms stayed rigid. North and east used 272 units, south and west
  152. Raycasts returned Search on all closed doors and Enter on the open
  west door, with Search on the other open doors. Opening and absent
  forms had no action. Selector 3 removed all four tracks.
- At (3288, 2788, 0), 800×600, camera distance 5, pitch 0.45 and yaws
  π, π + 0.6 and π + 1.2, the twelve unrelated tracks on square (51, 43)
  kept their IDs, offsets, bounds and buffer sizes. Reported square bytes
  matched at 16,530,802 closed or open, 16,607,386 opening and 16,486,834
  absent. An IndexedDB record from the control rebuilt on the next visit.
  Fresh workers restored the corrected track and rebuilt it after eviction.
  The saved square held 64 fragments. A separate single-chunk instance
  retained a rigid 20987 in each of four template rotations.
- [Synthetic placements](../tests/test_web_scenery_animation.mjs) cover
  the inverse contour, matching flags, a rotated unequal footprint, bridge
  picks, explicit overrides, bounds and resident reuse. Ordinary animation
  still treats all positive contour types as vertex sampling. Weighted
  opcode 81 on animated models and changing the placement footprint to
  the variant's dimensions would be separate rendering changes.

**Animation and workload.** With one browser worker, both builds submitted
one map job for the pyramid square, none for the unchanged draw and one
per replayed `LOC_ANIM` packet. The default 4339 loop allowed a random
start. A packet for 4338 selected eight frames and a rest pose, −1
removed the animation track and explicit 4339 restored the 18-frame
loop without a random start. Packet precedence stays unchanged. The
RuneLite trace starts shape 10 with the parent's 4338, so compare opening
playback separately before changing defaults.

At yaw π + 0.6 both warm draws issued seven `drawElements` and two
`drawArrays` calls, with no `bufferData` or `bufferSubData` calls during
that draw. Six eight-draw GPU queries gave per-draw medians of 22.14 ms
(range 18.30–30.77) on the control and 21.98 ms (16.38–23.77) after the
change. These software measurements do not establish a speedup.

The full suite passed 529 Node tests, 2,547 regular Python tests and
the live four-login sequence with no skips. The terrain profiler passed
all 24 Stronghold floor views, ordinary and rotated templates, fireplace
replacement, roof visibility, NPC ownership, interrupted replacement,
cold instance entry and exit, and shoreline checks.

**Remaining checks.** Compare the four entrances in Windows gameplay at
different pitches and LOD boundaries, including the opening sequence.
Follow the matched Windows measurements below and revisit the Stronghold
floor at (1860, 5242, 0) and ordinary and rotated house floors. The browser
fixtures drive selectors directly. They do not establish live quest
progression, RuneLite playback parity or hardware performance.

## Scene depth ordering

Renderer checkpoint independent of the performance stages. Control
`dddc6cbfc3d415828d5b0256dee886eb6f428ad0`, TSPS
[`ed7412a75651ac54c7fec90a9773fac13285fbd8`](https://github.com/RSPSApp/tsps/blob/ed7412a75651ac54c7fec90a9773fac13285fbd8/client/render/shaders/main.vert.glsl#L157-L179).

The comparison used revision 243 and cache 2796. Stage 2E landed as
`688cd1bb41d417ac759652cd485d621e0b94e33d` during verification, with no
renderer changes. The full suite includes that commit.

| Draw | Depth rule |
|---|---|
| Terrain | Use the draw level, including linked and VIS_BELOW surfaces. Keep source planes for heights, LOD and picks. Only coalesce compatible ranges. |
| Scenery and ground items | Move view Z towards the camera by `0.001 × (plane + (model priority & 7) + face band)`. Floor decorations use 3, wall decorations and item stacks use 10, other locs use 1. Items use the bridge-aware sample plane. |
| Effects | Use the [projectile bias](https://github.com/RSPSApp/tsps/blob/ed7412a75651ac54c7fec90a9773fac13285fbd8/client/render/shaders/includes/priority-depth.glsl) of 0.015 per band plus 0.01 for band 7. The fishing cape water surface uses layer 1. |
| Actors | NPCs keep their plane and floor treatment. Players retain screen position, with ordered torso trim and up to three additional opaque decal ranks on worn equipment. Preserve the [sailing helm occlusion exception](TSPS-NPC-upgrade-plan.md) for hands, sleeves and feet. |

Python_RS combines its view and projection matrices. Subtracting the projected
view-depth shift from clip Z and W handles decks and the main world alike.
Both passes read packed placement headers directly. Separate draws select
the layer per batch, animation or stack, including after alpha sorting.
Instance and ground-item vertices use the same per-model face bands as
packed scenery. Older completed animations retain the shape and plane in
their key. Recovered 8×8 fragments with empty rest-pose headers take the
layer from the matched placement without changing their vertex or index
buffers. No cache version change, new worker job or geometry invalidation
is needed for depth ordering.

### Depth verification

- Chromium 149 with SwiftShader, 24-bit depth, 512×512 isolated geometry,
  eight yaws and three pitches. At (1860, 5242, 0) terrain won 15,208
  covered samples in 20 of 24 control views and zero in the candidate.
  Both builds had zero at the sampled house grass decoration (1804, 5699, 0).
- In the full scene, standing at (1860, 5241, 0), suppressing only the two
  terrain triangles under decoration 20655 changed 16,836 pixels across
  21 of 24 control views. The candidate changed zero pixels in all 24.
  Every restored frame matched. The cache-2796 profiler also passed with smooth terrain enabled.
  Index counts, buffer sizes and per-view scenery submissions matched.
  Five eight-draw GPU timer samples after warmup ranged from 14.64 to
  18.08 ms (median 17.60) on the control and 13.02 to 23.15 ms (median
  15.67) on the candidate. The candidate had the slower worst sample.
- Direct cache comparisons of all face layers and decal ranks matched TSPS
  for 12 player appearances, including helm and cape together, Lederhosen
  trim, a shield and a banner. The WebGL regression reads clip coordinates
  and opacity from the linked production shader using transform feedback.
- `python -m tools.verify --full` passed 527 Node tests, 2,535 regular
  Python tests and the live login sequence, with zero skips.
- `python -m tools.profile_terrain_draw` used the same updated draw hook,
  raw player plane and return-to-world readiness checks on both builds.
  All 11 captures kept identical index ranges, upload sizes and indexed
  scenery submission counts. Checks covered ordinary and rotated scenes,
  fireplace animation, roof toggles, NPC ownership, interrupted replacement,
  cold instance entry and exit, shorelines and equipment reversal.
- Each timing below is one eight-draw GPU query on a software renderer.
  Ordinary, rotated and cold instance timings in ms went from 54.46 to 50.19,
  2.97 to 3.08 and 6.44 to 5.43 respectively. These samples do not establish
  a performance improvement or Windows acceptance.
- Windows follow-up covers camera rotation at the Stronghold floor and the
  reported house floor, the south Pyramid Plunder door at (3288, 2789, 0),
  deck equipment, bridges and LOD boundaries. The door keeps its cache
  orientation. The sampled grass did not reproduce the reported house issue.

## Reference and boundaries

The original [WebGL investigation](Python_RS-WebGL-Investigation-and-Replacement-Plan.md) supplies the scenery and login evidence in §§5–6, shared responsibilities and unresolved causes in §§7–8, remaining work in §9 and acceptance rules in §10. [Instance implementation](Python_RS-Instance-Implementation-Plan.md) owns encounter routing, full template construction and the deck path. Retest those paths here whenever shared work changes.

- **Python_RS baseline** — [rev243_pure_python at 96c1f87e](https://github.com/MouldyToast/Python_RS/commit/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221). Record the actual post-instance commit separately.
- **TSPS reference** — [main at f5c93c7c](https://github.com/RSPSApp/tsps/commit/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac). The [diff from the instance audit](https://github.com/RSPSApp/tsps/compare/7188f32436c94ee2ea534e70b695fd0f3bc1c78a...f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac) leaves the cited WebGL implementation and producer paths unchanged. Source links below pin this review. Refresh both branches before each stage, inspect relevant changes and record full SHAs. Keep each measurement pair on a single reference revision.
- **Implementation rule** — Compare the actual producer, caller, worker, consumer, fallback and disposal path. Port missing TSPS behaviour and correct ordering in the same stage as its callers. Preserve equivalent behaviour. Remove superseded paths after checking direct, inherited and late callers. Keep revision 243 decoding, cache transport, save compatibility, both clients, existing commands and the four-worker server startup path. Document unavoidable native integration differences with traces and tests. Do not introduce a second scheduler, cache, rendering service or launcher.

## Acceptance rules for all three stages

**No regression can be passed to the next stage.** Capture all three workloads before Stage 1. For each subsequent comparison retain the original baseline, the accepted instance build and the immediately preceding accepted build. Track pre-existing findings separately from changes introduced during the stage. If a change crosses a stage boundary, resolve every consequence before accepting that change.

### Matched Windows measurements

Use the [shared Windows route and fixture matrix](Python_RS-WebGL-Investigation-and-Replacement-Plan.md#outstanding-windows-verification) for both control and candidate. Stage 1 owns the outstanding visual edits and warm comparisons, Stage 2 owns worker, cold-build, restoration and retention evidence, and Stage 3 owns returning publication and final travel checks. Repeat shared checks immediately wherever a stage changes their inputs or consumers. Verify [server static-map counters](../README.md#outstanding-static-world-checks) during gameplay.

Use the existing [browser probe](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/browser_probe.py) from the repository root.

```powershell
py -V:3.15t browser_probe.py
```

Match the investigation environment where possible. Record Windows 11, CPython 3.15.2 free-threaded with GIL off, 12 logical CPUs, Edge version, RTX 3060 Ti, High, 240 FPS cap, effective distance 25, DPR 1, four automatic world-preparation workers, two asset workers and three browser workers. Pin viewport, render dimensions, refresh rate, focus, zoom, camera, LOD, quality, actor mix, server state and archive contents. Record deviations. The old settings showed 25 while ordinary grid traces recorded 90. Verify the effective workload on both sides and keep historical 90 observations separate.

| Repeatable control | What to capture |
|---|---|
| Scenery | Square (50, 50), same ordered placement list and neighbours. Perform the same action and reversal. Separate warm, unchanged, cold, compatible restored, legacy, modified nonresident and evicted inputs. Capture each affected square through its first correct draw and click. |
| Worker and cache | Repeat uncontended and busy queues. Compare fresh fill, compatible restore, first subsequent edit, two worker-state losses, eviction, travel and return. Preserve input order, cache lineage, variables, worker identity and storage state. |
| Login | Match first and second login at (50, 50) with identical replay and cache class. Separately run clean restored, edited return, superseded revision, complete local files, sparse input and genuine fallback. Preserve replay order relative to renderer attachment. |
| Shared gameplay | Check ordinary movement, boundary crossing, bridge and door, minimap, actor poses and interaction. Repeat Plan 1's Vorkath entry and exit, settled combat, ToA room change, rotated house build and edit, and deck boarding and first click. Use pitch 235, zoom 48, yaws 2004 and 980 for matched Vorkath views. |

- Begin with an unchanged-control repeat to estimate noise, then five alternating matched pairs per primary condition. Keep repeats within a visit together. Report individual results, paired differences, sample count, median, range, interquartile spread and worst case. Expand ambiguous conditions. Five entries cannot establish a reliable latency tail.
- Trace action → server change → packet receipt → affected revisions → enqueue → worker start and finish → transfer → upload → installation → first correct visible frame and interaction. Include failed, cancelled, superseded and abandoned attempts separately. Use timestamps on the critical path. Timers may overlap or nest. Preserve established attempt IDs and confirm installation against actual map mutations.
- Measure three early and ten settled seconds per view. Record FPS, median, p95, p99 and maximum frame spacing, gaps beyond one and two refresh intervals, CPU and server tick work, draw groups, worker queues, mesh counts, retained bytes and actual heap/GPU memory where available. Distinguish released bytes from net retention. Use asynchronous GPU queries, discarding disjoint samples, or an Edge GPU trace. Label missing evidence unknown. Confirm suspicious effects without instrumentation.
- Set `OSRS_CACHE_2796` and `PYTHON_RS_TEST_CACHE` to the extracted cache. Run the focused suites listed for each stage, then `python -m tools.verify --full`. Exercise native and browser integration and compare real reference fixtures. Record skipped coverage, visual differences and unavailable captures. Local timings diagnose costs. Windows gameplay determines performance acceptance.

**Pass** requires TSPS-equivalent results, repeatable improvement in the targeted slow workload and no reproducible regression in any affected control, including cold costs, tails, resource retention and graphical fidelity. Already-resolved cases require demonstrated parity. Faster component timers, fewer jobs or one good median are insufficient.

**Stop** if required evidence is missing, a result is ambiguous, or any regression appears. Repeat the matched control, locate the first divergence, compare TSPS and its downstream consumers, fix or revert the responsible change, then repeat the failed case, primary workload and adjacent controls. A revert leaves an unmet goal open. Escalate a demonstrated unavoidable fidelity or performance conflict with paired evidence. Never lower detail, alter gameplay timers, hide a delayed frame or relax readiness to pass.

## Stage 1 — Scenery construction and updates

**Owns** replay, admission, placement, model work, lighting and correct publication. A loc is a placed scenery object. A resident square is one already installed in the renderer. Only a resident square can receive an in-place edit.

### Establish the controls

Use the [historical Stage 10 build](https://github.com/MouldyToast/Python_RS/commit/73f2773e7a51b751d6f3ae0a20bc111fc8731498) and Stage 13 as anchors. The table shows historical Windows request durations in milliseconds for installed loc-only updates at (50, 50), with 64 matched fragments and one rebuilt. The broad row is a median. A and B are individual observations.

| Original workload | Stage 10 | Stage 13 | Observed increase |
|---|---:|---:|---:|
| Zero first model misses, broad subset | 191.485 | 211.340 | 19.855 |
| A · local counts 4,3,0 · one first miss | 205.510 | 252.880 | 47.370 |
| B · local counts 5,3,0 · zero first misses | 191.485 | 202.100 | 10.615 |

Recover matching payloads and repeat A and B. Counts alone cannot establish identical input. Preserve differences in timer definitions across the old builds. Compare total request and action-to-visible times, including reversal. Report an unavailable historical match explicitly and keep that comparison open.

For the controlled loader comparison use revision 243, square (50, 50), plane 0 with all levels, smoothing off, identical archives, empty overrides and no NPC models. Run whole build → cold loc-only → warm unchanged → add fire 2732 at (3222, 3218), shape 10, rotation 0 → remove. Record ordered placement and model tuples, model misses, tile visits, merge attempts, conversions, signature matches, changed bytes and retained output. Separately test real actors in gameplay.

### Trace each change through its reversal

| Gameplay | TSPS → Python_RS | Checks |
|---|---|---|
| Doors and gates | [Doors](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/server/plugins/objects/Doors.plugin.js) → [door mechanics](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/content/generic/locs/door_mechanics.py) and [state](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/api/locs/door_state.py#L36) | Both directions, orientation, partner slot, clipping, manual reversal and timed restoration after a newer edit. |
| Gathering | [Woodcutting](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/server/plugins/skills/Woodcutting.plugin.js#L1409) and [Mining](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/server/plugins/skills/Mining.plugin.js#L762) → [gathering completion](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/api/skills/gathering_loc.py#L254) | Distinguish reward from depletion. Replace only a live tree or rock, then restore the right placement on respawn. |
| Temporary fire | [Firemaking](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/server/plugins/skills/firemaking/Logs.Firemaking.js#L324) → [fires](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/content/skills/firemaking/fires.py#L4) | Add, expire, drop ashes, reveal paving, preserve a differently rotated surface on the same tile. |
| Generic changes and revisit | [ObjectManager](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/server/src/main/typescript/elvarg/game/entity/impl/object/ObjectManager.ts) and [PacketSender](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/server/src/main/typescript/elvarg/net/packet/PacketSender.ts#L1415) → [loc_world](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/engine/game/loc_world.py#L326), [zone processing](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/engine/process/player_zone_update_processor.py) and [codecs](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/net/zone_codecs.py) | Add, delete, replace, revert, re-enter and replay. Separate transient removal from suppression of a cache object. |

### Implementation order

1. **Reconcile before scheduling.** Follow [TSPS packet dispatch](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/network/serverConnection/handlers/inboundWorld.ts), [loc changes](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/render/render/locs.ts#L525) and [reconciliation](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/render/render/locs2.ts#L195) through [Python_RS dispatch](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/network/serverConnection/handlers/inboundWorld.js), [locs](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/render/render/locs.js#L114) and [locs2](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/render/render/locs2.js#L99). Match known slots by tile, level, shape and rotation. Preserve replaced IDs, unknown-ID and instance rules, late discovery and unchanged replay. Apply the [border rule](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/rs/scene/SceneNormals.js#L7) at edges and corners. The loc border extends to local −5 through 68. Cache keys also account for the full six-tile source padding.
2. **Give initial loading one owner.** Match [GameRenderer](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/game/GameRenderer.ts#L280) and [scheduleLocReload](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/render/render/locs2.ts#L425). Keep early overrides and revisions even without a manager. Cancel prepared obsolete uploads. Retry a discarded completed nonresident load when needed. Let an in-flight ordinary build recheck its version. Queue a timed edit only for a resident. Preserve the existing flush, group changes by door, other loc or mixed full build, promote conflicting work and keep animation-only changes on their valid live track. Remove the detached timer path. Stage 3 must reuse this rule.
3. **Match model construction and lighting.** Follow [SceneBuilder](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/rs/scene/SceneBuilder.ts) → [getModel](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/rs/config/loctype/LocModelLoader.ts#L202) → [copy](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/rs/model/ModelData.ts#L2286), [mergeNormals](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/rs/model/ModelData.ts#L143) and [light](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/rs/model/ModelData.ts#L2895) → [tile traversal](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/rs/scene/Scene.ts#L985) → [SD extraction](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/render/loader/SdMapDataLoader.ts#L2168). Compare [Python_RS construction](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/rs/scene/SceneBuilder.js#L251), [loader](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/rs/config/loctype/LocModelLoader.js#L19), [model data](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/rs/model/ModelData.js#L1842), [scene lighting](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/rs/scene/Scene.js#L132) and [output](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/render/loader/SdMapDataLoader.js#L1253). Match aliases, mutable face types, normals, texture mapping, native UVs, bounds, contouring, rotation and immediate per-tile merge then conversion. Replace proven generic-copy and reconstructed occupancy differences with the reference operations and retire redundant work together.
4. **Preserve surrounding data.** Build the 64 × 64 core with six tiles per side across four planes. Retain neighbour and upper-plane lighting, large-object footprints, wall pairs and floor decorations. Use the door-only base path where eligible. Ordinary loc edits still require surrounding models. Light the base, link bridges, apply live extras and relight when required. Preserve selector reads, animation, exported models, typed geometry, minimap and picking. Fragment matches occur after placement and lighting.
5. **Publish safely.** Compare [streaming](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/render/render/streaming2.ts#L252) and [batch resolution](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/render/render/map.ts#L193) with [Python_RS streaming](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/render/render/streaming2.js) and [installation](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/render/render/map.js#L104). Validate intended resident, source, revision and partial type. Resolve in map order. Recover with a whole build on mismatch. Keep the last valid view during upload. Release temporary buffers on failure, supersession, travel and logout. Check colour, animation, collision, bridge height, next-frame pick IDs, menus, textures and minimap against clean construction.

**Stage 1 gate**

- [ ] Replay fire 2732 immediately before and after manager attachment. The audit reproduced three requests and two `addMap` calls before attachment, versus one of each afterward. Require one current installation for unchanged input in both orders. Test newer valid revisions, missing residents, partial failure and replacement during upload.
- [ ] Explain merge and conversion cost under matched input. Earlier warm runs counted 9,144 merges and 2,347 conversions on both clients, yet outer `Scene.light` medians were 79.03 ms in Python_RS and 32.09 ms in TSPS. Recheck with an outer timer and separate nested profiling. Matching counts alone cannot close the gap.
- [ ] Demonstrate faster warm edits and reversals, close the matched historical A/B deficit and verify unchanged 65/65 reuse. Recheck restored edits, all shared controls and both attachment orders. If output changes invalidate records, handle versioning and recovery **here** before acceptance.
- [ ] Run `test_loc_transitions`, `test_zone_loc_map`, `test_web_loc_updates`, `test_web_shared_scene`, `test_web_scene_normals`, `test_web_ordinary_locs`, `test_web_scene_streaming` and the common verification. Compare [TSPS native lighting order](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/tests/loc-normals-native-order.test.ts) and [model equivalence](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/tests/model-merge-normals-equivalence.test.ts).

## Stage 2 — Worker execution and caching

**Owns** square scheduling, persistent compatibility, fragment recovery and transfer to the renderer. Establish the order of work with actual worker IDs. A completed mesh can display correctly while the next edit rebuilds every fragment.

### Follow the TSPS worker and record lifecycle

1. **Schedule eligible work.** Compare [TSPS runSquare, queueSquare and runPinned](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/game/worker/RenderDataWorkerPool.ts#L169) with [Python_RS queueLoad](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/game/worker/RenderDataWorkerPool.js#L194). Replace the fixed coordinate hash for eligible builds. Serialise the same square. A loc-only repeat stays with its last owner when known. A full build reuses an idle owner or takes an available worker. Preserve the bounded owner history, square priority, exclusive worker reservation, release after failure and cancellation. Recheck both queued and started aborts.
2. **Respect eligibility.** Follow TSPS's multi-worker SD loader predicate with integer coordinates. Exclude instances, overridden render positions, door-only and minimap-only requests. Far-only work is excluded unless loc-only. Keep the moving deck separate. Compare full builds, immediate edits, contention, worker loss, minimap, poses and travel. Match [worker input holding](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/game/worker/WorkerInputUpdates.ts), sparse retries and [cleanup](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/game/worker/RenderDataWorker.ts#L486). Retain decoded models for ordinary loc-only repeats and clear as TSPS does after other work. Keep scene builder state exclusive.
3. **Version emitted results.** Follow [TSPS format and key rules](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/game/worker/MapSquareCache.ts#L25) in [MapSquareCache.js](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/game/worker/MapSquareCache.js#L3). Python's terrain format 54 admitted earlier layouts across historical Stages 11–13. TSPS format 35 is its own namespace. Apply the version rule to the affected Python format on geometry, lighting, signature or layout incompatibility. Retire legacy signature acceptance for the current format. No per-record migration, manual database clear, additional cache or increased retention.
4. **Separate cacheability from scheduling.** Match [sceneChanges and isCacheable](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/game/worker/MapSquareCache.ts#L67) for whole squares. Include relevant padded edits, move destinations, region replacements, sorted lookups and ordered placements. Reject unlocatable changes. Verify cache identity, definition epoch, settings, NPC type set, selector reads and far-only keys. Keep partial, minimap, template, override-position and extra-NPC exclusions. Python currently excludes additional cases. Trace each difference, including pending changes, without assuming it explains the measured latency.
5. **Restore usable data.** Follow [SquareSaves](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/game/worker/SquareSaves.ts), [worker read and write](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/game/worker/RenderDataWorker.ts#L456) and [geometryView](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/render/loader/SceneChunkCache.ts#L44). Settle relevant saves, validate variable reads, restore matching chunks, refresh NPC positions and skip textures already loaded. Store complete, decodable eligible builds with all required textures and compatible geometry views where TSPS supplies them. Far-only records omit those views. Keep on-demand minimap floors working.
6. **Audit native publication.** Trace [loadCompletedSquare](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/game/worker/RenderDataWorker.js#L343), [chunk validation](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/render/loader/SceneChunkCache.js#L121) and [transfer](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/game/worker/RenderDataWorker.js#L680). Verify typed signatures, vertex and index ranges, offsets, command lists, selector reads, collision, bridge heights, actors, icons, materials and menus. Check structured cloning and transfer for detachment, incorrect aliases or excess backing storage. Compare the independent [stripped partial seed](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/game/worker/RenderDataWorker.js#L391) with TSPS's matching whole-record restoration. Remove the extra lookup when callers follow the reference. If a valid native use case then regresses, resolve it here or stop with paired evidence.

### Restoration matrix

| Input at (50, 50) | Required observation |
|---|---|
| Historical Stage 12 record with incompatible chunks | Reproduce the old repeated acceptance and 65 rebuilds on each fresh worker. The candidate must miss the incompatible layout, safely rebuild once and subsequently use the new compatible record. |
| Fresh current fill → fresh worker A → fresh worker B | Read the same stored record after each independent loss of resident state. Verify all 65 eligible fixture fragments restore and match on an unchanged loc-only build. Check the first changed edit separately with the known 64 + 1 workload. |
| Selector change, modified square or moved object | Reject stale geometry. Compare output to clean construction. A partial update cannot overwrite the clean base. A matching completed result alone cannot prove chunk reuse. |
| Eviction, pending write, transfer interruption, sparse failure or worker error | Check safe recovery, cancellation, order, resource release and absence of repeated incompatible reads. Include actual browser storage, full travel returns and repeated warm edits. |

**Stage 2 gate**

- [ ] Show a repeatable improvement on the first edit after compatible restoration. Recheck Stage 1 A/B, unchanged warm edits, cold population, properly keyed modified returns, door and neighbour edits, post-eviction recovery and worker contention. Report the cost and bytes of repopulating a new namespace separately.
- [ ] Measure queue waits, owner changes, build and upload times, player-square blocking, NPC pose latency, memory and retained geometry. The audit's 261 incompatibility observations count events. Establish actual record identities before assigning causes. No new tail, cold-start, travel or login regression is acceptable.
- [ ] Run `test_web_completed_square`, `test_web_terrain_cache`, `test_web_scene_streaming`, `test_web_asset_workers`, Stage 1 cases and common checks. Use actual typed views in current fixtures and keep old layouts as deliberate stale inputs. Replace tests tied to the old hash or seed with scheduling and output assertions. Compare TSPS [format](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/tests/map-square-cache-format.test.ts), [cache](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/tests/map-square-cache.test.ts), [chunks](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/tests/scene-chunk-cache.test.ts) and [saves](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/tests/square-saves.test.ts).

## Stage 3 — Login and scene reconstruction

**Owns** application cache lifetime, session reset, initial attachment, returning resource acquisition and the last delay before visible play. Preserve Stage 1's admission rule and Stage 2's storage contract.

### Follow the complete application and session lifecycle

| Boundary | Required work |
|---|---|
| Application startup | Match [TSPS app pool lifetime](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/game/OsrsClientApp.tsx#L247) and [cache initialization](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/game/OsrsClient.ts#L7369). Trace [Python_RS startup](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/game/OsrsClientApp.js#L92) and [initWorkerCache](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/game/OsrsClient.js#L479). Bind the loaded cache to the application and cache generation. Retire the repeated [four-argument initialization](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/scene.js#L86) that omits files on return. Preserve world-map variable setup, palette, index metadata, transparent textures, config groups and NPC inputs. |
| Session teardown | Match [resetWorld](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/game/OsrsClient.ts#L9548), [clearSessionCaches](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/render/render/session.ts#L194), [clearMaps](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/render/render/map.ts#L429) and [renderer cleanup](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/render/render/session.ts#L305) at their respective lifetimes. Check [closeSession](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/game/OsrsClientApp.js#L368) and [scene disposal](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/scene.js#L1514). Cancel old sockets, callbacks, uploads and stale generations. Clear transient overrides, region replacements, actors, pose jobs, interactions, sound, UI, minimap URLs, loader state and GPU objects at the correct boundary. Preserve valid application files and sparse coordination. |
| True worker or cache replacement | Inspect [pool initialization](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/game/worker/RenderDataWorkerPool.js#L94) and [worker binding](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/game/worker/RenderDataWorker.js#L194). Supply the current files, index metadata, sparse availability and coordinator before accepting work. Check exactly one live subscriber, cache switches, late old chunks, worker loss and application teardown. Track descriptor and worker identity. An initialization event alone cannot prove a new worker exists. |
| Input replay and admission | Trace [login and showPosition](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/game/OsrsClientApp.js#L199), [renderer attachment](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/scene.js#L1336) and [TSPS streaming](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/render/render/streaming2.ts#L279). Reapply current variables, position, players, NPCs, ground items, scenery and template state in the reference order. Consume matching early teleport results only for eligible normal streams. Check definition epoch, neighbour region replacements, generation, reload and placement revisions through upload. Reject a revision-42 restore superseded by 49. Reuse Stage 1's resident rule for both attachment orders. |
| Resource delivery | Follow [DAT2 loader](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/rs/cache/loader/Dat2CacheLoaderFactory.js), [CacheIndex](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/rs/cache/CacheIndex.js#L38), [model acquisition](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/rs/config/loctype/LocModelLoader.js#L19) and [decode](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/rs/model/ModelLoader.js#L3). Keep native HTTP fallback for genuinely unavailable groups, sparse range loading, retry and recovery. Distinguish archive lookup, fetch, decompression, splitting and decode. If a wait persists, correlate the slow browser request with server queue, asset worker, read and response timestamps. |
| First visible play | Trace [enterWhenReady](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/game/OsrsClientApp.js#L127), [waitForInitialWorld](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/scene.js#L1402), [map publication](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/render/render/map.js#L104) and [frame hold](https://github.com/MouldyToast/Python_RS/blob/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221/web/render/render/frame/render.js#L45). Measure materials ready, upload queue, player square, last required neighbour, grid publication, Welcome mask, held frame, player and NPC assets, poses, first eligible draw and first visible interactive frame separately. Identify the final unmet condition. Preserve a correct held frame, readiness checks and stale-result rejection. Avoid speculative preloading or a new upload scheduler. |

### Reproduce and resolve the two separate waits

- **Getting the correct scene installed.** Replay full files / omitted files / omitted files / full files in four fresh worker states, same (50, 50) whole build, empty model state, no edits or NPCs. The historical local test saw 383 first misses each time and 0 / 422 / 422 / 0 individual group requests, including 354 model groups in each omitted run. Confirm zero avoidable per-group requests in the complete local case. Check real returning sessions and sparse fallback separately. This count does not predict elapsed time.
- **Getting from installation to play.** Historical initial and edited returning player installs took 403.000 and 2,801.330 ms under different cache conditions. Last-required-install to eligible-view gaps were 2,060.420 and 980.455 ms. Replay matched inputs. Check whether neighbour (49, 49) waits behind the player square despite ready materials. Resolve persistent delays through the first correct actor frame. Model lookup includes acquisition, and group requests overlap. Neither subtracting decode nor summing HTTP durations identifies the cause.

**Stage 3 and final gate**

- [ ] Compare first login, clean return, edited return, newer revision during restore, before/after attachment, aborted upload, sparse retry, actual cache switch, worker loss, connection failure, logout during load and late old replies. Assert one live consumer, one installation per unchanged initial input and no stale actor, mesh or interaction.
- [ ] Run `test_web_cache_startup`, `test_web_sparse_dat2`, `test_web_asset_workers`, `test_web_scene_streaming`, `test_web_completed_square`, `test_web_scene_frame_hold`, `test_web_welcome_login`, actor and pose cases plus the common checks. Compare TSPS [early scene use](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/tests/early-scene-loads.test.ts), [readiness](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/tests/near-player-scene-readiness.test.ts) and [slow worker startup](https://github.com/RSPSApp/tsps/blob/f5c93c7cd4cfa2936aab42b51d40f7e0a51c16ac/client/tests/render-worker-slow-start.test.ts).
- [ ] Prove a faster matched edited return through visible actors and working input. Preserve initial and clean restored login. Resolve material post-install delay within this stage. Repeat the complete Stage 1 and 2 matrices, ordinary travel and Plan 1 controls against both the predecessor and project baselines. A transport fix alone cannot close this stage.

## Evidence required to close the plan

For every stage retain build and reference SHAs, exact input sequence, cache lineage, client and settings, trace locations, automated and in-game results, individual paired measurements, correctness comparisons, resource trends, retired paths and justified native differences. Record **pass**, **failed** or **inconclusive** with the supporting evidence. Only a pass advances the plan.

| Original investigation responsibility | Closure evidence |
|---|---|
| §5 and §9.2 items 1–3 · gameplay, residency, model and tile work | Stage 1 attachment regression, ordered placement and lighting comparisons, matched A/B changes and reversals. |
| §5 and §9.2 items 4–5 · workers, records and publication | Stage 2 worker traces, format transition, two fresh restorations, correct next edit, native metadata and transfer checks. |
| §6 and §9.3 items 1–3 · cache, teardown and reveal | Stage 3 binding and transport controls, revision checks, last required upload through visible actors. Stage 1 owns the duplicate-admission fix. |
| §§7–8, 10–11 · shared risks, unresolved evidence and sequencing | Accepted Plan 1 baseline, immediate adjacent checks, matched Windows runs and final cumulative comparison. No unresolved regression, unexplained material delay or missing decisive check is carried into a later plan. |
