# Python_RS WebGL scene architecture and performance plan

**31 December 2026 · rev243_pure_python · Stage 0 · 0A complete · 0B partial**

Build a browser-native version of the RuneLite revision 243 client and its enabled GPU renderer. Preserve their existing optimisations, processing order and ownership wherever WebGL permits. Judge success by **time to the first correct interactive frame**, sustained rendering cost, frame pacing and bounded resources across repeated edits, travel and login.

**Resume 0B once [B2](benchmarks.md#delivery-checkpoints) is verified and closed.**
Collect and review the [five Windows reversal visits](../../README.md#diagnostics)
for paired doors, gate, tree, copper and the mixed reversal during travel.
Start at [scene_transitions.exercise and review](../../tools/scene_transitions.py).
Join packets and server edits to the first eligible draws and picks.
Check whether the mixed reversal request was still running at departure.
Compare with the [separate Linux controls](../evidence/webgl-measurements.md#ordinary-reversals).
Keep all four Windows archives including the [successful healthy retry](../evidence/webgl-measurements.md#windows-healthy-walk-result).
Refresh both heads against [0A](../evidence/webgl-controls.md).
Keep [remaining checks](../evidence/webgl-measurements.md#evidence-limits-and-decision)
open before 0C. Stage 0 permits no production edits.

[Instance Stage 3](../evidence/houses-and-instances.md) remains accepted and
closed. Keep [52d0d375](https://github.com/MouldyToast/Python_RS/commit/52d0d37505c7375ee4c28b74e5419c98b70beec6)
as the implementation control. No further hardware checks or separate
playtested SHA are required for that decision.

This is the single roadmap for WebGL scene architecture and performance. Numbers below belong to this plan only. Earlier WebGL stages, instance stages and player investigation numbers are historical labels. Use the feature documents for their evidence and regression details.

| Stage | Checkpoints | Decision |
|---|---|---|
| [0 · Reference controls and baselines](#stage-0) | 0A–0E | Establish comparable inputs, correct output and where time goes. No production changes. |
| [1 · Client and GPU parity](#stage-1) | 1A–1H | Settle the semantics that later work must preserve. |
| [2 · Incremental scenes and GPU publication](#stage-2) | 2A–2J | Avoid unnecessary static and per-frame work while retaining correct ownership. |
| [3 · Workers and persistence](#stage-3) | 3A–3E | Separate cache lifetime, scheduling, recovery and storage costs. |
| [4 · Transitions, travel and login](#stage-4) | 4A–4E | Reuse compatible products and identify the last blocker to play. |
| [5 · Cumulative acceptance](#stage-5) | 5A–5E | Verify parity, time, lifetime and retirement, then record the owner's decision. |

## Reference hierarchy

| Authority | Apply it this way |
|---|---|
| RuneLite revision 243 client | Search `named/src/` in the current revision 243 archive first. Check `named/mapping/` and [verify the original path](../../AGENTS.md#client-and-rendering-references) in `direct/`. Trace the actual packet, world view, scene, terrain, model, animation, camera, visibility and interaction callers. Include CPU caches, skipped work and execution order. Resolve disputed branches and omitted bridges against `input/injected-client-1.13.10.jar`. |
| [RuneLite GPU 1.13.10](https://github.com/runelite/runelite/tree/06b65dc29131b8e3eb831b4443fb9ab1bb90ee8f) | Follow the enabled callbacks into `runelite-gpu-1.13.10.zip` for uploads, persistent storage, invalidation, overlap reuse, projection, clipping, passes, sorting, depth, bias and disposal. When software drawing differs, the active GPU path wins. Distinguish flags actually enabled from optional hooks. |
| [OpenRS2 cache 2796](../../web/game-cache.json) | Decode actual definitions, model parts, sequences, skeletons, textures, sprites, terrain and placements. Record selectors, parent and selected IDs, rotation, plane, neighbours and live overrides. Derive expected models independently of the browser's merged mesh. |
| [TSPS 0A snapshot](https://github.com/RSPSApp/tsps/tree/bfae92146d73a2ba92b31cd4fc500665437cb2aa/client) | Compare browser techniques for WebGL, typed arrays, workers, IndexedDB, compatibility and cleanup. A TSPS approximation cannot override a verified client or GPU decision. Java provides no browser scheduling or persistent-store policy. |
| Python_RS | Matched captures establish fidelity, cost and acceptance. Preserve demonstrably beneficial equivalent paths. For any departure document the WebGL constraint or measured benefit, alternatives, regression fixture and fallback. Investigate RuneLite's existing solution before proposing a new algorithm. |

The [control manifest](../evidence/webgl-controls.md#fixed-inputs) fixes
Python_RS `6b8bca7e28efd729df045d7c4552d8cee1153404` and TSPS
`bfae92146d73a2ba92b31cd4fc500665437cb2aa` for the 0A inspection.
[Branch comparisons](../evidence/webgl-controls.md#reconcile-branch-history)
separate the earlier review pins and the original, accepted 2E and
pre-house controls. Refresh both branches for every checkpoint. Keep each
comparison pair on fixed references. Include ground-item spell targeting
on the item's own tile, flattened views, suppression, actor lift and picking.

[GameRenderers](../../web/game/GameRenderers.js) selects WebGL2. The TSPS WebGPU preference and NPC label shader are browser design choices. Neither is a migration requirement. Preserve the single-draw fallback and verify the actual enabled backend.

Keep supplied references outside Git. The injected JAR SHA-256 is `61a4e006b3f830073fd4a5830faa7f430cc1d8bba4ea4b40e9822cb105c22a94`. Revision 243 passes from `Client.init` (`client.java:31863`) to `GameEngine.startThread` (`uu.java:409`). Check the GPU archive's `SHA256SUMS`. The five reference hashes (2, 5, 7, 8, 9) matched the extracted archive via `python -m web.cache_transport --cache <directory> --cache-id 2796`. Check other fixture archives separately. Preserve licences and the separate map-area importer pin.

[Source traces A–G](../reference/webgl-scene.md#source-traces) give the starting
files, callers and comparison points for every row. The [measurements](../evidence/webgl-measurements.md)
include original review pins, edits, restores, login and [crowd controls](../evidence/webgl-measurements.md#crowded-player-controls).

### What changed since the investigation

The [review base](https://github.com/MouldyToast/Python_RS/tree/17286dda2e527757dcb79666322f512be83c1678) already included C2 zoom and viewport (`0f44b732`), fitted floor triangles (`965269a1`), C3 pitch (`5ea69edd`), consistent shared and merged scenery ordering (`0593f71b`) and shared boat overlap (`17286dda`). Use [the intervening changes](https://github.com/MouldyToast/Python_RS/compare/17286dda2e527757dcb79666322f512be83c1678...e97b342e9728aa77dd2a93e5d019381580108a7c) to qualify older captures.

| Change | Current disposition |
|---|---|
| `8d584d4b` | Owner visually verified scenery depth and floors on hardware. Keep the exact regression views below. No general depth rewrite or repeated acceptance investigation without new evidence. Actor and projectile checks remain distinct. |
| `332c6f5b` | Bridge cutouts now retain linked scenery. Source format stayed 14, terrain moved 66 → 67 for linked walls and signed sprite slots. Retain reload, partial edit and minimap-only paths. |
| `7aa4dc98`, `297998a2` | Float poses for players and instance steering, consistent picking, client slot assembly, wearable offsets, recolours and shared vertex ownership. Preserve ordinary scenery and NPC precision rules separately. |
| `5378d0b3`, `4ce64228` | Active model-view arithmetic, heading and priority buckets now apply to local and observed players on land and decks. The helm-only description is obsolete. Preserve mode 2, raw alpha and unsigned player bias. The old player batch, label pose and pose texture modules and registrations were removed. Profilers and actor tests moved with them. |
| `e97b342e` | Landmark lists now merge across squares in scene order. Keep the widget tests. [Sailing, camera and minimap corrections](../reference/minimap-camera.md#sailing-and-nested-world-views) are implemented. Live matched comparisons remain separate. |

Retain [player evidence](../reference/webgl-actors.md#steering-and-player-regressions) and [minimap evidence](../reference/minimap-camera.md). Keep the [low-pitch raft comparison](../reference/webgl-actors.md#low-pitch-raft-report) separate from crowd costs. Retain shoulder, Bandos and ordinary-player fixtures for matched retests. No general NPC mode migration is established by those changes.

## Checkpoint contract

Each of the 38 rows defines a separate checkpoint. Work on one authorised row at a time. If its scope requires multiple sessions, record what remains and resume the same row. Its trace letters incorporate the current behaviour, exact source anchors, RuneLite optimisations and TSPS comparison in the [source traces](../reference/webgl-scene.md#source-traces). Read the starting file in full. Follow [project instructions](../../AGENTS.md) and record the working map and decision before edits. Trace every equivalent producer, dispatch, consumer, failure, abort, retry, stale reply, rollback, allocation, replacement and release. Include exports, minimap-only, far-only, templates, decks and non-cache inputs where applicable. Keep protocol, JSON saves, gameplay clocks, server decisions, both clients and automatic startup intact.

**Dependencies** name the minimum evidence needed. Finish the whole Stage 0 control set before production changes. Select subsequent work by measured cost or confirmed defect. Independent work such as 3A need not wait for unrelated graphics questions. Freeze admission policy during scheduler comparisons. Do not narrow invalidation with unresolved placement, lighting or animation dependencies, or change storage before its pass and visibility rules are known.

**The last column defines where each checkpoint ends.** Apply the [measurement rules](#matched-windows-measurements), affected [fixtures](#regression-matrix) and [decision rules](#verification-and-acceptance) to every row. Remove the stated obsolete logic only after proving the replacement, in the **same checkpoint**, with all callers migrated and a fresh search for bypasses. Keep required fallbacks. Where no change is justified, retire nothing and record why. Update only the relevant status and one next action. Verify the remote after an authorised push.

Follow [one responsibility at a time](../../AGENTS.md#one-responsibility-at-a-time)
after each row. A verified decision to keep existing behaviour qualifies
as a completed checkpoint. Before starting another row, verify the previous
row's commit on the remote, recheck dependencies and refresh references.
Keep traces, measurements, test results, acceptance decisions and commits
separate for every row. Compare each candidate with its accepted predecessor
and fixed Stage 0 controls. A combined result cannot establish either
checkpoint's contribution.

Stop if required evidence is missing or inconclusive, a regression or
required decision remains open, or full verification would be at risk.
Leave unfinished work open with the exact next check.

### Optional checkpoint pairs

These five pairs are suggestions. A session may cover other related rows
and continue beyond two checkpoints under the same contract. The checks
below apply even when the rows run in separate sessions.

| First | Second | Before starting the second checkpoint |
|---|---|---|
| 1D | 1E | Settle depth, bias and picking first. Hold that result fixed while comparing transparency and pass order. |
| 2G | 2H | Verify face order and index lifetime through deferred draws. Confirm 1F–1H are complete. Hold 2G fixed for entity ordering. Consider separate sessions for substantial corrections. |
| 3C | 3D | Verify restore and first edits after both worker losses. Hold the selected format and restore behaviour fixed while measuring save scheduling. |
| 4D | 4E | Require completed 4C and verified first, clean and edited login results from 4D. Separate post-install waits from restore and publication costs. |
| 5D | 5E | Finish the retirement audit and obtain the owner's decisions for the outcomes being closed. Never infer hardware acceptance. |

## Stage 0

### Reference controls and performance baselines

Investigation only. No production changes or retirement. For each measurement keep input, expected result and source, observed result, cost, trace path, event loss and decision. Establish noise and missing coverage before drawing conclusions.

Follow the [joint checkpoint order](benchmarks.md#joint-checkpoint-order).
After B2, finish 0B before B3. Then coordinate B4 with 0C, B5 with 0D
and B6 with 0E. Verify and accept each row separately. B7 follows repeated
use across sessions and is outside the Stage 0 exit criteria.

Carry the 0B evidence through B3. Before starting 0C, verify that both
attachment orders can be traced per edit through presentation and interaction.
Distinguish duplicates from newer revisions before attributing time and bytes.

| ID · trace | Requires | Work and fixtures | Stop with |
|---|---|---|---|
| 0A · A–G · Complete | Instance Stage 3 accepted | [Reference controls](../evidence/webgl-controls.md) fix branch, archive, client, GPU, storage, worker and probe identities. Packed CRCs and resolver checks distinguish the reader and configuration gaps. | Evidence only. Existing owners and fallbacks retained. No timed baseline or retirement. |
| 0B · A B C · Partial | 0A | Run the flowerbed and real fire sequences below in both attachment orders. Vary arrivals across flush, build, prepared upload, residency and worker loss. | Per-edit requests, revisions, cancellations, installs, correct draws and clicks. Windows confirmed duplicate installs, pose-dependent fire picks, stale residency after forced loss and lower draws of retained logs. Windows also confirmed failed same-tab login after worker loss, recovery on restart and linked paving restoration. Both explicit walks succeeded on healthy reconnect. Keep the earlier Attack defaults separate. Linux exercised reversals. Verify Windows reversals, presentation, native parity and remaining controls. |
| 0C · B C F | 0B | Attribute complete, loc-only, door, mixed and boundary batches. Track pre-match, match, post-match, transfer, upload and next draw separately. | A reconciled time and byte breakdown including bypasses, actual lighting, retained buffers and reversals. No storage choice. |
| 0D · A F G | 0A | Run the Windows route, collision and spread schedules, first login, clean and edited returns, two resets and evictions. Compare local, sparse and missing groups. | Paired queue, acquisition, save, restore, grid, pose and input baselines with the last known blocker per visit. |
| 0E · B D E G | 0A | Capture matched client and browser commands, geometry, pixels, depth and interaction for the visual matrix, houses and crowds. Include fixed and moving views, [both live raft looks and validated crowd controls](#required-comparisons-by-checkpoint). | A reference set separating accepted cases, observed differences and missing live evidence. Close Stage 0 only with 0B–0D accounted for. |

## Stage 1

### RuneLite rendering architecture and correctness parity

Classify each case as equivalent, deliberately different with verified output, confirmed defect or unresolved. Correct only confirmed defects. For each correction compare elapsed cost and frame distributions with 0C–0E and report any trade-off separately. An unresolved dependency blocks only the work that relies on it.

| ID · trace | Requires | Compare and measure | Stop when verified and retire only proven duplication |
|---|---|---|---|
| 1A · A | 0B | Replay shape 9, same-layer swaps, rotations, unknown IDs, suppression, late discovery and temporary overlays. Compare slot contents, packets, flags, picks and edit latency. | Explain each displaced and restored object through replay. Remove only redundant identity or suppression rules. Isolate server gameplay changes for explicit review. |
| 1B · B C | 1A | Compare initial and live results for walls, 36339/36341, decorations, borders and upper planes. Count normal merges, shared arrays, hidden faces, colours, shadows, UVs, bounds and conversions. | Match expected lighting and contours through reversal. Retire redundant lighting passes only if output and timing support it. |
| 1C · A B | 1A | Compare inactive, animated, transformed and overridden states on fire, pyramid doors and weighted fixtures. Track frame phase, geometry ownership, timer cancellation and preparation time. Follow textured rest → animation → rest through rotated instance replacement. Compare UVs, mirrored corners, alpha groups and playback. Identify a live nonzero texture mapping type before extending `TextureMapper`. | One eligible model and uninterrupted valid animation per identity. Remove redundant builds and stale timers. |
| 1D · D E | 0E | Compare clip coordinates, screen coverage, bias, precision, equal-depth ties and pick rays at near and distant origins. Sweep accepted floor views and synthetic negative bias. Time GPU and CPU separately. | Record a coherent depth decision. Preserve accepted floor fitting and separate transforms. Remove only adjustments made unnecessary by proven parity. |
| 1E · C D | 1D | Trace shared and merged opaque and translucent faces, texture cutouts, direct buffers, callback and native commands. Compare masks, blending, ordered face IDs and pixels across 16 tiles, zones, planes and tint. Count draws and GPU time. | Correct intersections without state leakage. Retire superseded queue rules only for migrated paths. |
| 1F · D E | 0E, 1D–1E for pass changes | Protect all-player sorting. Confirm both [live captures](../evidence/raft-helm.md#live-reproduction) still match the unchanged baseline. Recapture if affected inputs changed. Isolate deck composition from skeletal rounding, then compare cycle 206 and the controlled 3,840 orders. Compare independent cache vertices, face IDs, colour, depth and alpha, plus pose and sort cost. | Record first divergence or bounded non-reproduction. Retire only a demonstrated workaround. No general player rewrite or crowd optimisation here. |
| 1G · D E | 1E | Trace `NPC.getDrawMode` (`di.az`), 6011, rat, transformations, spot effects, projectiles and temporary models. Compare eligibility, order, intersections, CPU sort time and uploads. | Preserve each valid fast path. Remove the NPC exception only if general mode selection reproduces its pixels and cost is acceptable. |
| 1H · D G | 0E | Compare client frustum, range bounds, roofs, linked planes, map filtering, minimap, nested tint and interaction with stationary and moving views. Count rejected indices, CPU cost and missed picks. | No visible holes or hidden targets. Keep implemented bridge, landmark and overlap results. Remove only proven redundant visibility tests. |

## Stage 2

### Incremental scene construction, geometry ownership and GPU publication

Treat static updates and crowded frames as independent workloads. Prefer avoiding unnecessary work before changing storage. Keep the current combined implementation if alternatives lose on measured cost or correctness.

| ID · trace | Requires | Experiment and fixtures | Stop when verified and retire in this row |
|---|---|---|---|
| 2A · A C | 0B–0C | Compare both attachment orders and a newer revision. Let ordinary initial loading consume absent-square replay once where proven. Separate running, prepared and installed owners. | One current install per identical initial input, latest edit wins, less wasted work and no slower cold path. Remove duplicate flush or retry scheduling. |
| 2B · A–D G | 1A–1C, 1H, 2A | Map each old and new dependency below. Compare predicted dirty sets to actual changes over edges, four rotations, mixed gates and reversals. Measure false positives and misses. | Zero missed products. Retain conservative rebuild on unknowns. Retire overlapping invalidation rules only where covered. |
| 2C · B C F | 2B | Reuse proven unchanged source, model preparation, normal, extraction and grouping products earlier. Replay cold, repeated, transformed and restored edits. Count avoided reads, conversions, copies, bytes and elapsed work. | Both correctness controls agree or have an explained resolution. Demonstrate faster edits without warm, cold or retention loss. Remove superseded full work for eligible edits. |
| 2D · A C | 2A, stable batch inputs | Compare direct and budgeted preparation before grouped publication. Delay one member, supersede, fail, abort and log out mid-upload. Measure textures, allocations, worst frames and next correct draw. | Consistent adjacent squares and atomic metadata, no stale installs or leaks, better pacing without slower interaction. Remove the superseded bypass if replaced. |
| 2E · C D G | 1D–1E, 1H, 2B–2D | Compare combined buffers after earlier reuse, individually resident 8×8 zones and larger replaceable ranges. Include relocation, fragmentation, extension fallback, lighting borders, alpha and eviction. | Select by edit delay, uploads, draws, steady GPU time, memory and cleanup on hardware. Remove losing experiments and displaced allocation paths. |
| 2F · E F | 1F, 0E crowd control | Separate proven invariant topology, mapping, UVs, priorities, bias and rest lighting from changing positions, alpha, colours and bounds. Compare bounded active poses and overflow streaming at 60/91/92/100 designs. | Target zero avoidable unchanged rebuilds at 100 designs, lower transition p95 and uploads within budget. Remove duplicate pose data and eviction logic. Keep deferred alpha and shared NPC actions valid. |
| 2G · D E | 2F, 1E | Compare reusable projection, bucket and index scratch with current per-order allocation. Check 10/11 thresholds, face caps, 16-bit eligibility, rebased overflow and ghostly alpha. | Identical submitted order with less sorting or upload cost. Remove redundant index uploads and scratch allocation. Keep a safe large-range fallback. |
| 2H · D E G | 1F–1H | Trace temporary entity order across visible zones, local player, target, NPCs, effects and world views. Verify tile-centre suppression, equal-depth pixels and CPU time. | Establish stable submission boundaries. Replace only ordering rules that demonstrably diverge. Stop before batching. |
| 2I · C D E | 2G–2H | Compare contiguous compatible ranges by projection, capacity, mode, zone and pass. Test streamed versus shared storage with both draw backends. | Preserve colour then depth replay, alpha ownership and exact overlap. Require reduced submission cost without worse GPU tails. Retire obsolete draws for migrated ranges. |
| 2J · D E | 2F–2H | Test conservative animated bounds before pose preparation and bounded order reuse with every effective input. Compare fixed, orbit, translation, changed heading and deck motion. | No false culls or stale order and lower measured work. Remove redundant late work only where safe. Never quantise camera inputs to create hits. |

**2B dependency record.** Include shape, rotation, both wall halves, displacement, selectors, model identity, footprint, contour, triangle fit, shared normals, shadow reach, padded neighbours and corners. Include linked planes, roofs, map areas, alpha routing, minimap layers and icons, collision, surface heights, picking, animation clocks and new textures. Separate source padding, actual lighting reach and key inputs. Validate owner, target, generation, revision, selector reads and partial type through upload. On mismatch release prepared resources, preserve the last valid frame and recover through the existing full path.

## Stage 3

### Browser worker scheduling, cache lifetime and persistence

| ID · trace | Requires | Experiment and fixtures | Stop when verified and retire in this row |
|---|---|---|---|
| 3A · F G | 0D | Separate valid application bindings from session reset. Compare full local, sparse, missing, generation switch and worker replacement. Count subscribers, early chunks, group sources and login delay. Check first-use availability, range retries, fan-out and persisted sectors after interruption. | One live binding per worker and generation, no avoidable local HTTP, late chunks rejected and genuine retry intact. Remove redundant initialisation. Report residual delay. |
| 3B · A C F | 0D, fixed admission control | Compare hash and last-owner scheduling with one and three workers, colliding and spread squares, real teleport, player priority and NPC reservations. Inspect far, door, minimap, template, deck and override exclusions. | Lower blocking with serial same-square execution, no starvation or lost reuse. Remove superseded hashing only after abort and loss tests. |
| 3C · B C F | 3A, stable formats | Fill once, lose workers twice independently. After each restore replay unchanged, changed and reversed edits. Compare whole hits and separate seeding with malformed and incompatible records. | Correct meshes, metadata and first edits with measured net value. Retire unreachable compatibility or redundant lookup only when demonstrated. |
| 3D · C F | 3C | Compare awaited and bounded idle saves on cold travel. Measure queue, cloned bytes, pending reads, interrupted writes, newer variants and first return. Evaluate modified and distant persistence separately. | Faster critical path without stale writes or larger budgets. Retire replaced write scheduling. Keep a clean base safe from partial results. |
| 3E · A C F G | 3A–3D decisions | Abort queued and running jobs, fail startup, kill a worker twice, interrupt transfer, evict, deny storage and fail sparse delivery. Cover live item, model, pose, animation, minimap, world-map tile and material jobs plus offline exports. Measure outstanding promises, recovery latency and bytes. | All callers settle, correct generation restored, no leak or poisoning, next visit succeeds. Consolidate redundant recovery and cleanup here. |

For 3C derive compatibility from actual writers and readers. Check reference hashes, settings, definitions, textures, NPC refresh, selectors, ordered and moved placements, padded neighbours and region replacements. Check minimap floors, signed sprite slots, collision, animation, bounds, bias and buffer aliases independently of displayed mesh success. Version incompatible products in the checkpoint that changes them. No manual database reset or budget increase to make results pass.

## Stage 4

### Scene transitions, overlapping geometry, travel and login

| ID · trace | Requires | Experiment and fixtures | Stop when verified and retire in this row |
|---|---|---|---|
| 4A · C F G | 0D, stable scheduler | Track each grid shift and reversal, including pending reuse across generations, server build-base changes, far-to-near promotion and distance changes. Count retained, restored, rebuilt, discarded and evicted products by detail, selector and world change. | Quantify unnecessary work and travel latency. Remove proven duplicate admission across grids. Stop before finer reuse. |
| 4B · B C G | 4A, 2B–2E | Test eligible client model reuse separately from GPU overlap. Vary dirty edges, templates, neighbours, shadows and roof IDs on backtracking routes. | Preserve pixels, picks and lifetime. Adopt finer reuse only for a repeatable benefit. Retire displaced overlap logic. |
| 4C · A D G | 4A, 1H | Repeat house, private, diagnostic and boat routes through interruption, reallocation and ID reuse. Check refreshed destination state on source hits and separate indexed inputs. Measure root counts, held frames, departure, first click and releases. | No cross-owner leaks or lost narrow edits. Preserve single-root improvements. Retire only duplicate transition work. Protect previews and static ships. |
| 4D · A F G | 3A, 3C, 2A | Compare first, clean and edited return. Supersede a restore, reconnect and switch cache. Separate group lookup, HTTP queue, split, decode, replay and grid publication. | Faster affected return to interaction, clean and initial entry preserved. Retire repeated session setup only where equivalent. |
| 4E · C E G | 4C–4D | Identify the last unmet condition after installation for each visit. Measure materials, neighbours, welcome, hold, local and required NPC poses, interaction view and following draw. | Shorter measured reveal with correct actors and clicks. Remove proven duplicate waits. Preserve intentional fades, readiness and stale-input protection. |

Session cleanup includes sockets, listeners, callbacks, poses, pending uploads, placements, actors, minimap URLs, UI, audio, interactions and GL state. Replay delivered variables, position, templates, players, NPCs, items and scenery. Application-owned files, indices, palettes, config groups, textures and sparse subscriptions survive only while valid.

## Stage 5

### Cumulative verification, performance acceptance and legacy retirement

These are audits of the selected paths in A–G. Each starts from the preceding decision. No deferred implementation cleanup. Return any failure to its owning checkpoint.

| ID | Requires | Evidence and stopping point |
|---|---|---|
| 5A · Functional | Decisions for stages 1–4 | Repeat the full matrix and both clients. Stop with expected versus actual results, coverage and first divergence for each failure. |
| 5B · Performance | 5A | Repeat matched Windows pairs for edits, crowds, travel and login against accepted predecessors, Stage 0, the Instance Stage 3 implementation and relevant historical controls. Stop with per-condition decisions, including regressions. |
| 5C · Lifetime | 5B | Repeat long movement, rebuilds, actor churn, loss, eviction, logout and returns. Stop with bounded CPU, storage and GPU trends or a named leak owner. |
| 5D · Retirement | 5C | Search registrations, imports, alternate callers and resource releases against the chosen paths. Stop with removal evidence, justified fallbacks and unresolved differences. No parallel production experiments. |
| 5E · Acceptance | 5D | Record full SHAs, traces, limitations, owner decisions and remaining checks. Close only accepted outcomes. Stop without creating another roadmap. |

## Matched Windows measurements

The [benchmarking roadmap](benchmarks.md) owns shared tooling.
Apply the [measurement contract](../reference/benchmarks.md) to cross-commit
comparisons alongside the controls below. This plan retains all scene
decisions. Keep [historical captures](../evidence/benchmarks.md) separate
from the first timed Stage 0 baseline.

For owner captures, prefer one checked-in probe, ordered VS Code terminal
commands and one upload per checkpoint. Automate repeatable inputs and
collection. Review the output before requesting specific remaining manual
checks. Keep independent runs and acceptance decisions separate.

1. Set `OSRS_CACHE_2796` and `PYTHON_RS_TEST_CACHE` to the extracted cache directory. Run `py -V:3.15t browser_probe.py` from the repository root. Use copies of identical saves, the same origin and matched Edge profiles. Keep normal history intact. Separate fresh unsynced cold pairs, cold models, format repopulation, resident, restored, legacy, fragment-only, modified and observed post-eviction visits. Reload after settling for a distinct restore. Never infer cache state from travel alone.
2. Record actual Windows and Edge versions, RTX 3060 Ti and driver, CPython 3.15.2 free-threaded with GIL off, 12 logical CPUs, four automatic world workers, two asset workers and three browser workers where available. Match High, 240 FPS cap, DPR 1, effective distance 25, LOD, viewport and render dimensions, refresh, focus, camera, interface scale, world, actors, gear, animation phase and map grid. Record plugin settings, AA and extension use. Record raw settings, effective grid distance and LOD separately. Verify [detected cores and actual pool size](../evidence/webgl-controls.md#selected-versus-effective-settings). Separate historical distance 90 runs.
3. Repeat unchanged A/A controls, then at least five alternating matched pairs per primary condition. Use visits as independent samples. Report counts, raw pairs, absolute and percentage deltas, medians, range, interquartile spread and worst case. Expand noisy samples. Five visits cannot establish latency tails. Keep native, software and hardware results separate.
4. Carry logical action, attempt, session, world, square, placement, selector and revision identity from server mutation and packet through admission, queue, worker, transfer, upload, installation, eligible draw, actual presentation and successful click or menu. Record first correct frame with required actors and correct interaction state. Verify input separately. Exclude deliberate user delays. Count stale, failed, aborted, discarded, superseded and released products separately. Never add overlapping or nested spans.
5. Capture three early and ten settled seconds per view plus longer movement, rotation and repeated transitions. Report FPS, p50/p95/p99/max frame spacing, gaps beyond one and two refreshes, held frames, CPU submission, GPU time, draw calls, indices and presentation. Use valid asynchronous GPU queries or Edge GPU traces. Exclude disjoint samples. Check event loss, incomplete jobs and instrumentation overhead. Mark unsupported results unknown.
6. Count worker occupancy, group source, lookup versus decode, first hits by model and mirror, placement, projection, actual merges, conversions, selectors, signature time, matched/rebuilt/retained bytes, vertex copies, index rebasing, clone versus transfer, textures, allocation, upload and release. Track high-water and settled heap, workers, GPU buffers, VAOs, textures, URLs, eviction and storage. Separate forced-GC lifetime checks from pacing. Repeat suspicious results without instrumentation.
7. Run `py -V:3.15t gc_probe.py web --cache cache` separately and use `main.py` with RSProx for native comparison. Measure 600 ms tick spacing and work, GC, build-area waits and instance creation/reclamation independently. Require cumulative `scan=0 square=0 terrain=0 tiles=0 locs=0 place=0` after first tick. Preserve [cold and warm targets and outstanding server routes](../evidence/server-startup.md#outstanding-static-world-checks).

## Windows browser route

1. From `::tele 3222 3218`, before edits, run the teleport loop twice using `::tele` with each pair. Visit (3212,3428), (2965,3378), (2272,4049) and return to (3222,3218). Wait three seconds after visible play at every stop. Use separate longer windows for settled timing.
2. Visit rat 2854 near (3205,3209), tapestries, fireplace, furnace and rock pools below. Walk east across X=3264 near Y=3229 and run back. Walk and run north toward Varrock while rotating. Inspect bridge 12696 separately. Confirm actual loading at (50,50), dense (50,54), sparse (48,49) and where observed (44,54), (45,54), (46,50), (45,50), (44,50).
3. Return to Lumbridge. Open, traverse and close the same door twice, then leave it open. Repeat the loop twice. Check state, neighbours and selection each time. Include a rapid reversal during load and repeat after verified eviction.
4. Take stairs up and down twice. Check roofs, floor images, icons, movement, picks and animation. Rotate during `::inst 9033 0`, use `::instfree` and wait for ordinary terrain. Log out, return and dismiss Welcome. Record each pause, tile, input and incorrect frame.
5. Leave the tab open and press Ctrl+C once in the terminal. Keep `*-full.json.gz` locally and the `*-compact.json` with visual observations. Separate stills from timed runs. Keep the [original route and Windows backlog](https://github.com/MouldyToast/Python_RS/blob/4aef0648cddac7ee41ec20434e12e4ec4c0994e8/docs/Python_RS-WebGL-Investigation-and-Replacement-Plan.md#outstanding-windows-verification) for trace IDs.

## Regression matrix

### Ordinary edit controls

Use square (50,50), tile (3222,3218,0), all four planes, identical neighbours, smoothing off and no NPC models for loader comparisons. The packed square has no placement anchored there. The [packed control](../evidence/webgl-controls.md#fixture-identities) has zero static collision, no water and no plane-one bridge flag. Recheck live eligibility. Start at `WebGLOsrsRenderer.setMapManager` with the same update immediately before and after attachment. Run a clean whole build, cold loc-only, unchanged replay, synthetic add, duplicate, newer replacement, delete and restoration. Repeat with actual actors and a real fire through animation, interaction and natural expiry. Vary attachment and lifecycle as in 0B.

| Fixture | Cache and purpose | Historical wire control at this tile |
|---|---|---|
| 2732 `fai_varrock_flowerbed_falloff_blue` | Synthetic static flowerbed, model 24736, 100 faces, shape 10 rotation 0, contoured, no sequence. Check menu, walk and pick. | Add 4 `61 80 AC 0A 62 28`, delete 15 `28 9E` |
| 5249 `roving_fire` | Player-lit standard logs, model 2260, 121 faces (70 priority 0, 51 priority 1), shape 10 rotation 1. Sequence 475 loops five frames of six client cycles. No contour or separate LOC_ANIM required. | Add 4 `61 80 81 14 62 29`, delete 15 `29 9E` |

Payloads exclude headers and framing. Both are 1×1 nonblocking, without transform selector, texture, face alpha or bias. Check the real producer over paving and campfire conversion in `content/skills/firemaking/campfire.py` separately. After 200 server ticks (~120 s), only successful identity-matched removal produces ashes, which despawn after another 200 ticks. A newer edit must survive without obsolete ashes. Include paired doors and gates both ways, mixed batches, tree and rock depletion, respawn and travel during reversal. Check floor, animation, menus, minimap, collision, projectile and next-frame picks.

### Graphics and gameplay

For [world input](../reference/webgl-interfaces.md#world-input), compare the displayed
frame and installed pick index after each edit. Preserve these controls for 1A–1D,
1H and the existing scene publication checks.

- Check pier rail 814 and decoration 799 at (3231,3261) from plane 1 on the
  plane-0 bridge tile, loc ID 0, packed rotation and map plane overrides.
  At Draynor use varbit 1766, parent 11355 → 11354, sequence 3174 frames 0 and 5.
  Send Knife on [test-placed Flower 1187](../evidence/webgl-controls.md#static-regression-cross-checks) at (3208,3219) and Fireplace 24970 at (3205,3221)
  before and after rotation into an instance. Reject a superseded asynchronous pick.
- Follow zone packets 42/112, additions 4/43, deletion 15 and `LOC_ANIM` 26
  through [world updates](../../web/network/serverConnection/handlers/inboundWorld.js).
  Test repeated add, full-zone reset then persistent replay before first installation,
  same-shape template rotations, bypass of unmodified square records and linked planes.
  Match animation by receipt slot without a loc ID. Test ropes 23131/23132 sequence
  497, rest sentinel −1, loop replacement, finite expiry and forced 478 on the rotated
  fireplace. Separate ordinary installation time from deck receipt and removal timers.
- Historical cache-2777 worker controls used square (50,50), Door 1535 → 1536
  and Tree 1276 → stump 1342. Repeat on 2796 and in the rotated destination at
  (6431,3221) and (6417,3245). Keep the fireplace pose buffer and advancing time
  on eligible partial refreshes. Check mixed groups, stale results after exit and
  ownership of removed buffers. Worker-only evidence does not establish drawing.

Use the same walkable tile, north then east, mid and grazing angles, fixed poses then moving views. For origin sensitivity repeat 12 headings at 30° intervals, pitch 0.75 radians, distance 11 tiles (25 for the house). Compare nearby origins with (3200,3200) or (2944,3200) for the house. Check live overrides and raw anchors before bridge adjustment. Retain these controls even when an optimisation touches only one path.

| Area | Fixed cases and required result |
|---|---|
| Materials and shared normals | At level 0 check 355 at (3209,3243), model 2142 texture 22 sprite 468, and 359 at (3245,3245), model 2138 texture 16 sprite 462. Use translucent 604/1199 at (3233,3208) and 837/1160 with positive bias at (3230,3201). Rotate across zone edges around 36339/37638 at (3265,6070), 2×3, and 36341/37626 at (3267,6071), 1×2. Check neighbours, transparency, shared normals and bounds. |
| Accepted scenery depth and floors | Sweep script zoom 128–896 across detail changes. Protect house basement (6484,76,1), Prifddinas (3311,6068,2) and (3312,6064,2), Stronghold (1860,5242,0) and (1859,5243,0), water (1699,9983,0), gems (1700,9982,0) and trim (1759,3789–3791,0). Check seams, height, bleed and picks. Gem 28870 shape 9 rotation 1 model 31584 has 99 zero and ten +2 bias faces, priorities 3/4. Keep negative bias synthetic until a real case is identified. |
| Ordinary scenery | Wall 12696 with 12691 at (3116,3198,1), shape 9 rotation 1, above and below. Terrain only at (3267,3229) in both neighbour orders. Tapestries 5555/5556 at (3205,3220)/(3210,3211), fireplace 24970 (3205,3221) also rotated, furnace 24009 (3226,3256), swamp 684 (3188,3191), pools 5604–5606 (3246,3223)/(3243,3231)/(3245,3227). Check offsets, water, animation and thin faces. |
| Collision and visibility | Manhole 10321 with 14108 (3018,3232), diagonal 44603 (3221,3279) with separate projectile flags, table end 24279 (3042,3378) from four headings. Test Hide unrelated maps both ways on mainland, cellar, H.A.M. hideout and mixed strip with ground items, actions and relog. Zul-Andra near/far banks (2210,3056), (2205,3070), (2194,3077). Preserve authored surfaces and picking in (34,48), where 730 duplicate triangles were removed across 460 tiles with 8,412 others retained. |
| Animated scenery | Check millstones 1778 (3166,3306,1), model 5572, sequence 1731, for frame and UV transitions. Four pyramid entrances, parents 26622–26625. At (3288,2789,0) check 26624 → 20987. Open, override, remove and restore. Check weighted cactus 6424 → 1396 (3211,2953,0) and Bloodwood (2596,7779,0)/(2700,7824,0). Compare forced selectors separately from live pose, contour, bounds and picking in ordinary and rotated scenes. |
| Camera and roofs | [C1–C3 controls](../reference/minimap-camera.md#camera-regression-controls) include default pitch 128–383, expanded 0–520, hill (3022,3416), flat (3013,3449), yaw 512 zoom 512 at (3222,3218) where 309/310 switches roof limit 0/3, and (3208,3218) where both remain 0. Keep wheel, resize, script, compass, hull versus rider focus and landing restoration. |
| Players and combat | Idle 808, walk 819, run, turn, hand substitutions, equipping during skilling, both genders, kits, recolours, NPC transformations, temporary gear, Bandos, ghostly 6106–6111 and raw alpha 1–3. Check local, second live observer, targets, adjacent NPCs, retaliation, block, hitsplats, prayers, overlays, projectiles, equal depth and transparent gear. Verify first equipped frame separately from eventual idle. Keep animation responsive during contention. |
| Raft sleeve and helms | Open report at maximum zoom facing the player's front, lowest pitch, unequipped then Torva platebody. Record actual zoom, pitch mode, yaw, heading and frame. Isolate player-only self-occlusion from oar, helm and scene depth. Protect Bandos grab 13340 frames 12–13 and hold 13341 frames 6–7, faces 867–868, steering model 58197 sequences 13335/13336. Include all authored frames 13340–44, 13351–55 and 13362–66, independent clocks and non-cardinal headings. No inferred cause. |
| Sailing | Port Sarim raft, skiff and sloop, first click, grab, hold, turn, trim, coasting, exit and reboard. Check all 16 headings, preview, confirmation and expiry via world and minimap. Cross raft and sloop from both riders and shore. Keep priority, tint, water, hidden interaction exclusion, saved marker return, delayed meshes, ID reuse and shipyard cancellation. |
| Minimap | [Bridge cutouts](../reference/minimap-camera.md#bridge-cutouts-and-linked-scenery) at (2885,3556,0) retain shape-9 wall 1911 as `[5,36,9,17]` on the ground floor through edits and restore. Opaque decks hide it. [Landmark order](../reference/minimap-camera.md#landmark-order-across-map-squares) at (3186,2368,0) across (49,36)/(49,37) at 2 and 3 px/tile, both arrival orders, turn across Y=2368. Also (2171,3326,0), (1756,3071,0). Test missing sprites, warming, promoted planes, zoom, walls, dots, hints, markers and floor changes. |
| Instances | Use the [house and encounter fixtures](../evidence/houses-and-instances.md#regression-fixtures). Rotate previews, cancel, confirm once, remove, edit paired doors, cross floors, interrupt, log out and reuse slots. Check 13×13 zones, independent clipping, no holes, correct origin and owner isolation. Vorkath pitch 235, script zoom 128, yaws 2004/980, entry, combat, sustained FPS and exit. Repeat both KBD levers and paid entry, Fight Caves resume, both Zulrah routes and recovery, party ToA rooms with late follower, death, rewards and exit. Keep older zoom-48 captures separate. |
| Failure and lifetime | Missing groups, bad records, disabled storage, startup failure, queued and running aborts, stale actor messages, logout during upload, interrupted instance swap, eviction and repeated reconnect. Check retry, no wrong-session interaction, no retained invalid maps, orphaned buffers, URLs or duplicate listeners. |

### Required comparisons by checkpoint

**Actor scope.** The [raft evidence](../evidence/raft-helm.md) and
[crowd evidence](../evidence/webgl-measurements.md#crowded-player-controls)
replace the separate handovers. Historical player Stages 5–9
map to 2F–2J respectively. Player Stage 10 feeds 5A–5E. Preserve the
all-player sorted control throughout. Follow each row's dependencies
and stop point.

- **0E and 1F** use the [raft replay](../evidence/raft-helm.md). Reproduce the
  visible defect in **both** full-scene appearances in the unchanged logged-in
  client before any correction. For each appearance preserve the grab,
  moving helm and at least two rocking loops with independent hold timing.
  If either case is missing, stay read-only, record the exact missing
  capture and stop before implementing or pushing a fix. Compare
  all 240 phases, origin shifts, identity without idle, all 3,840 lists with
  browser-computed roots, and the first divergent transform or skeletal
  operation. Target 3,840 exact lists and explain each mismatch.
  In 1F use the [transform trace](../reference/webgl-actors.md#deck-transform-and-skeletal-precision)
  to isolate composition, coordinate precision and skeletal arithmetic.
  Establish an independent regression that fails on the affected build.
  [The raft idle test](../../tests/test_web_world_entities.mjs) currently
  assumes constant lift in view Y. If the reference disproves it, check
  physical and projected lift separately, retaining hull pivot, bow,
  waterline and distance coverage. Preserve the 8-unit helm lift and the
  authored clocks. Check drawing, picking, hidden decks, replacement,
  interruption and teardown across all views. Retire only proven obsolete
  pivot and sign compensation after migrating every consumer. Repeat
  matched full-scene captures and report each look separately. A perfect
  order checksum alone cannot close the visible report.
- **0E crowd baseline.** Use the [crowd fixtures](../evidence/webgl-measurements.md#crowded-player-controls)
  and [replay checks](../evidence/webgl-crowd-replay.md#checks-for-a-new-measurement).
  Validate the hooks on each build. Measure isolated submission and
  logged-in selection through drawing separately. Include single, shared,
  distinct, close, translucent and 200/201 idle controls, plus 60/91/92/100
  heavy designs. Separate repeated frames from synchronised and staggered
  transitions. Record actual counts, pose keys, rebuild causes and releases,
  sorting, uploads and retained and peak memory. Keep normal policy and
  forced stress cases separate.
- **2F** starts at [`dynamicUpdateBuffersFor`](../../web/render/player/PlayerRenderer.js).
  Trace [pose lifetime](../reference/webgl-actors.md#pose-data-and-lifetime)
  through default, previous and streamed bases, substitutions, transformations,
  overlays, alpha, NPC action fallback and disposal. Count shared data once.
  Exercise cold interleaving, deliberate overflow, recovery, cancellation and
  logout. Verify original face gaps, float positions, submitted attributes and
  colours against independently assembled parts. Keep per-actor order,
  detail policy and pass boundaries fixed. Raising the cache limit or moving
  the charge cannot establish a speedup.
- **2G–2J** use [temporary ordering](../reference/webgl-actors.md#temporary-entity-order-and-draw-ranges)
  and [overlap controls](../evidence/webgl-measurements.md#inter-player-overlap).
  In 2G verify opaque and alpha index lifetimes through deferred draws.
  In 2H compare stable ties and one-tile, 48- and 8-fine-unit separations
  before combining draws. In 2I compare range boundaries, ownership of
  overlapping pixels, upload cost and fallback. In 2J vary every effective
  pose, projection and placement input, including moving decks. Reject
  missing actors or stale lists even if draw count falls.
- **5A–5E** repeat the eligible actor controls against the accepted
  predecessor, fixed Stage 0 and historical all-player build. Include
  staggered crowds, long sessions, mobile settings, physical GPU and
  matched live RuneLite views. Record any gaps explicitly.
- **0E and 1G** include the [NPC lifecycle](../reference/webgl-actors.md#npcs-interaction-and-combat).
  Force a cow miss then a lethal hit with a second cow and observer. Verify
  defend, movement, splat placement, bar expiry, death, despawn and slot reuse.
  Establish any missing mask with a live producer and receiver before extending it.
- **0D, 0E and 1H** include the [hardware route](../reference/minimap-camera.md#regression-checks),
  the [wall timing control](../evidence/minimap-raster.md#wall-benchmark-on-software-webgl)
  and [camera controls](../reference/minimap-camera.md#camera-regression-controls). Compare
  live RuneLite on the same hardware. Include the mixed zoom tail, moving wall,
  swamp tree and regrowth, fractional landmark edges, changing NPC forms,
  crossing hints, nested deck dots, steering arrows, template outlines and
  high-refresh pacing. The [interface plan](webgl-interfaces.md#world-and-map-actions)
  owns mouse input. The [social plan](browser-social.md) owns friend data and
  its integration with player dots.

## Verification and acceptance

Use [project verification](../../AGENTS.md#verification-and-delivery). The following are starting points for future implementation, not evidence that a checkpoint has run. Add regression coverage for confirmed defects. Repeat affected tests, `python -m tools.verify --full` including the separate four-login sequence and relevant native and browser integrations. Run the visible draw workflow when needed. Report failures, skips, missing evidence and automated versus live coverage.

| Traces | Focused checks under `tests/` |
|---|---|
| A B | `test_loc_transitions.py`, `test_zone_loc_map.py`, `test_web_loc_updates.mjs`, `test_web_shared_scene.mjs`, `test_web_scene_normals.mjs`, `test_web_ordinary_locs.mjs`, `test_web_scene_streaming.mjs` |
| C F | `test_web_completed_square.mjs`, `scene-chunk-cache.test.mjs`, `test_web_terrain_cache.mjs`, `test_web_scene_streaming.mjs`, `test_web_asset_workers.py` and ordinary edit replay |
| F G | `test_web_cache_startup.py`, `test_web_sparse_dat2.mjs`, `test_web_asset_workers.py`, `test_web_scene_frame_hold.mjs`, `test_web_welcome_login.py`, `test_web_npc_animation_cache.mjs` and both edit and restore workloads |
| Shared | `test_web_helm_rendering.py`, `test_web_scene_depth.py`, `floor-cover.test.mjs`, `test_web_scenery_animation.mjs`, `test_web_pyramid_doors.py`, `test_web_instance_terrain.mjs`, `test_web_minimap_scenery.py`, `test_web_minimap_sailing.py` and `python -m tools.profile_terrain_draw` |
| D E | `test_web_player_actions.mjs`, `test_web_worn_player.mjs`, `test_web_actor_lighting.mjs`, `test_web_npc_priority_pass.mjs`, `test_web_player_layers.py`, `scene-buffer.test.mjs`, `test_web_camera_viewport.mjs`, `test_web_camera_follow.mjs`, `test_web_camera_follow.py`, `test_web_cache_mesh_location.mjs` |
| D G | `test_web_terrain_gaps.mjs`, `test_web_world_entities.mjs`, `test_web_minimap_icons.py`, `minimap-dot-alignment.test.mjs`, `minimap-scenery.test.mjs`, `minimap-walls.test.mjs`, `ground-markers.test.mjs`, `test_web_scene_raycaster.mjs` |

For actors run `python -m tools.profile_player_poses` locally and with `--observer`, plus `python -m tools.profile_npc_poses` for shared changes. Supply cache and Chromium paths. Recheck [profiler hooks and the separate NPC square-entry gap](../evidence/webgl-controls.md#static-profiler-checks). Historical player checks matched 1,920 ordinary and 24,192 sailing orders, 640 translucent views and 132 raft hold/oar views. These comparisons do not establish live hardware equality.

- **Pass** a correctness checkpoint with verified equivalent or corrected output and no reproducible adjacent regression. For an optimisation also require a repeatable user-visible improvement beyond control noise, stable warm and cold paths and bounded resources. Preserve detail, visibility, timers and readiness. Hardware acceptance belongs to the owner.
- **Inconclusive** when an important trace, fixture or matched comparison is missing or noisy. Repeat the affected condition. Document an already-correct case and skip speculative changes.
- **Fail** on reproducible regression, including worse tails hidden by a better median. Locate the first divergence, correct or revert within the checkpoint, then repeat it and adjacent controls. Bring unresolved correctness and performance trade-offs to the owner with paired evidence.

Record full SHAs, input order, cache lineage, settings, trace locations, screenshots, paired results, remaining uncertainties, retired callers and justified exceptions. Compare each candidate with its accepted predecessor and the fixed Stage 0 baseline. Keep the Instance Stage 3 implementation control separate from the Stage 0 baseline.
