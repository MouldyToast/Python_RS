# Stage 3 · House scenes and final checks

28 December 2026 · Revision 243 · Extracted cache 2796

**Decision.** The Linux results below cover implementation and regression checks. Stage 3 remains open for owner review and matched Windows measurements. Stage 2E acceptance applies to [0aad93e](https://github.com/MouldyToast/Python_RS/commit/0aad93e21efc0035114b23048f81a3512a59b213). The [acceptance note](https://github.com/MouldyToast/Python_RS/commit/a9c562c057c8acd9e5c59b696d2a6b60903860f2) adds no timing evidence.

## Inputs and references

- Started from a clean [rev243_pure_python at ce788c9b](https://github.com/MouldyToast/Python_RS/commit/ce788c9bc37750b530324391a093087939929ae5). Retained the newer minimap and weighted contour work. Included both the concurrent minimap-centre change and [its revert](https://github.com/MouldyToast/Python_RS/commit/f3f7f619135ed7fad313cc2d805768df76322d01). The reverted tree matches the starting tree byte for byte. The unchanged performance control stays at ce788c9b. The [original build](https://github.com/MouldyToast/Python_RS/commit/96c1f87e6e741b81c99a4242ece7b4fb9e5ab221), accepted 2E and the starting tree were measured separately using archives. No production launch, account format, asset or revision changes.
- Compared TSPS main with e316e45d, starting at c79feb9c43ba5798c8d83878ffd965eb219f4ab9. Rechecked through [974b0710b06d2f1afd76b15a9f2025fc6f7ddf55](https://github.com/RSPSApp/tsps/tree/974b0710b06d2f1afd76b15a9f2025fc6f7ddf55). The client sources in that tree are under `client/`. The Python_RS equivalents are under `web/`. The later quest, movement and minigame changes do not change the house path. The newer contour selection and decoration fitting remain separate.
- Used [OpenRune 8151c2e9](https://github.com/OpenRune/OpenRune-Server/tree/8151c2e9709c64511d3fbdf4f476b2b48786c338) for build-area movement, zone rotation and region lifetime. Kept Python gameplay, saved room coordinates, payment and roof rules. No additional house styles, visitor permissions or entities were imported.

## Caller and removal review

| Route | Current owner and result |
|---|---|
| Portal, teleport, options and room dialogue | [ConstructionPlugin](../content/skills/construction/construction.py) maps saved coordinates into a centred yard. The owner keeps the current allocation during temporary edits. A new allocation version forces one packet after a committed change even if the allocator reuses the slot. The friend portal still gives its explicit unsupported message. Two simultaneous owners have separate allocations. |
| Layout, doors and collision | [InstanceRegionManager](../api/instances/instance_region.py) allocates a 13 by 13 zone root. Basement and grass, blocked upper blanks, style bank, source level, room rotations and roofs are resolved before publication. Only masked terrain is shared during composition. Each destination gets independent storage. Merge preserves cross-zone wall flags. Rotated live locs regenerate directional clipping. Furniture and windows replace template hotspots, then normal mode strips the remaining hotspots and places doors. Door settings remove displaced leaves before placing the new pairs. Both settings and physical clicks use live zone edits. |
| Preview and cancellation | [TSPS previewObjects](https://github.com/RSPSApp/tsps/blob/974b0710b06d2f1afd76b15a9f2025fc6f7ddf55/server/plugins/skills/construction/Instance.Construction.js#L668) sends temporary hotspots and edge-facing preview walls. Python uses per-viewer loc additions and matching removals. A live screenshot exposed 64 solid dungeon filler models hiding the furniture. The owner now receives temporary shape-10 removals on plane zero. Cancellation resets the affected 8 × 8 zone and replays persistent scenery and items. Verified visible furniture on preview and restored filler after cancellation. Removed the plane-zero zone swap, temporary collision changes and forced build-centre invalidation. Dialogue cleanup also runs on interruption. The committed room and its clipping become visible in the same server turn. |
| Wire and replay | [PlayerBuildAreaProcessor](../engine/process/player_build_area_processor.py) pins both centre zones to `(allocationBase + 52) >> 3`. [Revision 243](../net/rebuild_r243.py) writes the native reload flag, centre, unique map count and plane/X/Z bits. The relay passes them to [ServerBinaryDecoder](../web/network/packet/ServerBinaryDecoder.js) and [OsrsClient](../web/game/OsrsClient.js). No TSPS key suffix is appended. Rebuild clears visibility before NPC and zone replay. The browser waits for the delivered allocation before closing its loading overlay. Exit invalidates the root, frees the zone and loc indexes and returns to ordinary delivery. |
| Full build | [TSPS instance.ts](https://github.com/RSPSApp/tsps/blob/974b0710b06d2f1afd76b15a9f2025fc6f7ddf55/client/render/render/instance.ts#L237) and [SdMapDataLoader](https://github.com/RSPSApp/tsps/blob/974b0710b06d2f1afd76b15a9f2025fc6f7ddf55/client/render/loader/SdMapDataLoader.ts) informed the single owner. [RenderDataWorker](../web/game/worker/RenderDataWorker.js) runs SceneBuilder, projects the full indexed terrain, locs, textures, animation tracks, collision, heights, picks and minimap. [instance.js](../web/render/render/instance.js) passes one product through the existing frame upload queue. Old buffers stay live until swap. New identities abort earlier ones. A same-template result can make progress until a later sequence has actually applied. |
| Frame, movement and interaction | The root origin is `(centreZone - 6) * 8` on each axis. The mesh covers 104 tiles per side with zero padding. Ordinary 64-tile maps still use their six-tile height border. The fixed 32-tile vertex offset is the existing model coordinate convention. Bounds, culling, roof masks, LOD, bridge samples, object surfaces, actors, collision and picking use the owning dimensions. NPCs are rehomed at replacement. The minimap retains its own origin and four layers. |
| Narrow edits and cancellation | One resident owner can replace just doors or scenery and interaction data. Mixed, missing or pending geometry schedules the 100 ms fallback. Replay already in the initial snapshot is consumed once. Stale replies and queued uploads cannot replace a newer owner. A failed initial load permits retry. Exit cancels timers, releases buffers and clears map references. |
| Retired and retained callers | Removed `instanceTerrainSquares`, the root serial `installSquare` loop, the per-destination reload helper and `queueTerrainLoad`. [Streaming](../web/render/render/streaming2.js) still handles ordinary cache maps, exported and non-cache terrain. [World entities](../web/render/render/worldEntity.js) still use local sources and prepared deck geometry for transforms, riders, changes and shipyard previews. Only that path needs deck subdivision. The three diagnostic commands keep their explicit copy, free and managed leave roles. |
| Prior stages | [Stage 2E restoration review](https://github.com/MouldyToast/Python_RS/blob/4aef0648cddac7ee41ec20434e12e4ec4c0994e8/docs/Python_RS-Stage-2E-Evidence.md#stage-2e-restoration-review) still applies. Damage tracking, optional reclamation, deferred initial spawning, timers and NPC replacement remain supported. No retired descriptions, loot multiplier, region metadata, zone constant or region ID helper was reintroduced. No general scenery or door 26624 changes. |

## Decoded palette

The controlled save uses level 75, Basic wood, the default garden at (4,4,1) rotated once, a parlour at (5,4,1) rotated twice, a bedroom at (5,4,2) rotated three times and another parlour at (4,4,0) rotated once. The test starts with 100,000 coins. Grid coordinates here are save coordinates.

Decoded the emitted packet with the browser decoder. Independently populated the four 13 by 13 planes using TSPS room and filler data and its [packTemplateChunk](https://github.com/RSPSApp/tsps/blob/974b0710b06d2f1afd76b15a9f2025fc6f7ddf55/server/plugins/skills/construction/Palette.Construction.js). **675 of 676 cells** match the bare TSPS room palette. Plane 3, column 7, row 6 keeps the Python roof above the bedroom instead of the blank. With that explicit roof all 676 match, including absent cells and rotations. The decoder rejected truncation. At base (6432,32) the centre changed from (808,8) to (810,10). All variants referenced region 7534. The packet grew from 625 to 1,268 bytes because the count of populated cells rose from 164 to 362.

## Linux verification

Used CPython 3.12.16, Node 24.24.0 and Chromium 149.0.7827.0 with SwiftShader. Both cache variables pointed to the same extracted cache. All integration accounts and price files were temporary. The connected route used the production server, the revision-243 test client and a browser over the normal localhost relay. Test instrumentation wrapped the served modules in memory. The workload used server actions, including direct teleports for floor and encounter transitions. It does not measure human menu time, network latency to a remote server or encounter completion.

### Automated checks

- Focused `python -m tools.verify` passed **709 Python and 124 Node tests** with zero skips. Included construction, magic teleports, zoned allocation and cleanup, encounter scenes, instance menus and scenery, swaps, doors, KBD, Jad, Zulrah, sailing, shipyard and browser actor, NPC, terrain, height, raycasting, held frames, gaps, animation, world entities, minimap and shared scene tests. The first selection used two nonexistent encounter filename patterns. The encounter scene suite and full discovery cover those routes. Fixed a test fixture that treated the collision zone count property as a function.
- Final `python -m tools.verify --full` with `OSRS_CACHE_2796` and `PYTHON_RS_TEST_CACHE` set to the extracted cache passed **545 Node tests** (4.8 s), **2,554 Python discovery tests** (173.2 s) and **one separate live login sequence** (150.9 s). Zero failures, errors or skips. The live run covered first entry, returning Play, Escape, mobile bypass, ordinary travel, scenery, logout and re-entry.

### Correctness and adjacent routes

- [Construction](../tests/test_construction.py) checks three levels and all four rotations. The tests snapshot all 64 collision values and the template lookup before placement, after placement and on cancellation. No dynamic rebuild on either preview step. Confirmation sends one packet, replaces the allocation, charges once and releases the old indexes. Additional tests cover roof bank selection, stairs, door pairs, interruptions, late selections, logout, visitor refusal and isolated collision storage across seams.
- [Worker and frame tests](../tests/test_web_instance_terrain.mjs) use the real frame queue with recorded texture releases. They exercise first-load failure, same-template progress, late older results, interrupted upload, immediate re-entry, repeated clear, animated replacements, missing owner and mixed fallback. [Scene tests](../tests/test_web_shared_scene.mjs) include the far edge of the zero-border root. The first full integration run timed out at a test lookup using the retired square key. Updated the live assertions and terrain diagnostic to find the displayed owner and derive local coordinates from its origin. Kept the original deadlines and checks for visible and clickable scenery.
- In the two-account run the native and WebGL owners received different house allocations. Native entry used opcode 99 with 1,268 payload bytes. The WebGL player’s door action followed by hidden, open and closed settings produced four individual door updates. Tracked scene bytes returned to 43,826,312. The sampled screen grid gave 63 tile hits in each of nine views. The subsequent separate dungeon visual check caught and corrected the filler issue described above.
- Re-entered a house and went directly into Vorkath. Returned to public terrain after each encounter. The two simultaneous sessions entered independent Vorkath, KBD, Fight Caves, Zulrah and Tombs of Amascut areas. Each used ordinary terrain, no identity copies, no native opcode 99 and no browser template jobs. Checked Nexus, Crondis, Zebak, Scabaras, Kephri, Het, Akkha, Apmeken, Ba-Ba, Wardens 1 and 2, and Tomb. Used the managed leave handler after each route. These observations cover scene ownership and delivery. Combat, rewards, recovery, shared party behaviour and failure branches rely on the regression suites.
- Repeated `::inst 9033 0` and `::instfree` twice. The explicit diagnostic copy still used a 300-byte dynamic payload. Both players boarded the same raft, entity 1024 anchored at (3053,3193,0). The first browser click at (485,370) picked (6435,35) and moved the player there from (6435,36). Both ride references cleared on departure and the owner returned to (3050,3193). Deck worker jobs remain separate from the root counts. Moving transforms, deck edits, shipyard previews and static ships have automated fixture coverage.

The cache-backed terrain profiler found two additional problems. At exit the public map could be ready before the next draw restored the lookup used by picking. Teardown now points the map manager at ordinary terrain immediately. A cold login at (6436,36) also failed when the cache supplied only a texture ID. Both worker paths now use the existing lazy pixel fetch and mip chain builder. The [worker regression](../tests/test_web_shared_scene.mjs) transfers both mip levels of an initially unloaded test texture.

Ran `python -m tools.profile_terrain_draw` against the extracted cache and Chromium. The final pass covered ordinary and rotated tile and loc suppression and restoration, equipment, two different fireplace poses with the same start time after replacement, roof visibility on entry, replacement and re-entry, NPC ownership 12593 → 12593 → unowned → 12593, exit during replacement, a cold template login and exit, 80 Stronghold views and two shoreline checks. The cold scene used the real login UI and a fixture socket.

### Server work

Five alternating pairs after one warm-up per process. Same cache fixture, saved layout, payment reset, entry, physical door, build mode, plane change, preview, rotation, cancellation, confirmation and departure. Each number sums process CPU milliseconds inside the nine actions and build-area processing. It excludes client rendering and the wait for the next tick. Differences are paired second minus first. The repeat uses two independent unmodified processes.

| Control | Control runs | Paired runs | Paired Δ | Medians |
|---|---|---|---|---|
| Tip repeat | 65.4, 68.2, 63.5, 71.5, 63.3 | 67.1, 62.0, 66.4, 63.4, 67.5 | 1.7, -6.1, 2.9, -8.1, 4.1 | 65.4 → 66.4 |
| Starting tip | 71.9, 77.3, 69.6, 69.6, 69.6 | 69.5, 56.8, 64.1, 64.6, 287.3 | -2.4, -20.6, -5.5, -5.0, 217.7 | 69.6 → 64.6 |
| Original | 109.0, 85.2, 86.1, 85.3, 77.4 | 84.2, 80.8, 86.7, 63.2, 68.8 | -24.8, -4.4, 0.6, -22.2, -8.6 | 85.3 → 80.8 |
| Stage 2E | 77.3, 70.6, 69.0, 79.9, 82.8 | 65.9, 54.5, 79.3, 62.7, 72.0 | -11.4, -16.1, 10.3, -17.2, -10.8 | 77.3 → 65.9 |

Against the starting tip, component medians in milliseconds were 23.4 → 19.5 for entry, 22.1 → 21.4 for build mode and 21.9 → 18.0 for confirmation. Viewer-only removals cost more during preview (0.7 → 2.4) and rotation (0.7 → 2.1). Cancellation measured 0.6 → under 0.1. One 287.3 ms run included 190.3 ms at confirmation and 48.5 ms at build mode. It remains in the table.

A second ten-pair tip comparison with generation-two GC callbacks gave 76.3, 66.6, 62.1, 66.2, 61.8, 79.8, 61.8, 65.4, 61.6, 64.2 versus 55.7, 52.7, 59.0, 52.1, 59.1, 55.3, 58.9, 53.4, 58.7, 53.6 ms. Medians were 64.8 and 55.5. No generation-two collection was logged within the ten timed iterations. The earlier spike did not repeat. Its cause is unknown.

### Connected house comparison

On the unchanged original, accepted 2E and starting tip, each dungeon preview step emitted a 625-byte dynamic rebuild. A normal successful path queued two root jobs and eight follow-up terrain jobs for four destinations. A door change or floor replay used another four partial destination jobs. These pre-edit controls and the unchanged repeat used a polling endpoint. Their wall times are excluded from the following frame comparison.

The instrumented browser was 1000 × 640, pitch 235 and yaw 2004. Reused the same account within each series. Restored the layout before entry. After entering normally and operating the door, entered build mode, moved to the basement, previewed a parlour at (4,5,0), rotated once, cancelled, then committed that rotated room and left. Each action waited for the previous one. The sums exclude the test harness waits. Each pair reverses order relative to the preceding pair.

Timing begins immediately before invoking the server action, including tick alignment. The endpoint is the first observed unmasked draw with the local model, ready square, interaction view and applicable upload, with no pending build or edit. The observer also checked the expected player coordinate and owner count after the action. This is a proxy for correct interaction. It cannot establish the exact display scanout, final pixels at every timestamp, hardware GPU time or the first interactable boss frame.

Frame columns show requestAnimationFrame intervals during actions, including loading and held views. FPS is the reciprocal of the mean gap. Both gap and tick columns give median / p95 / p99 / maximum in milliseconds. Counts over 17 and 33 ms use rounded intervals. These are combined transition windows. They do not separate early and settled play. Tick values measure server start spacing, including scheduling, rather than tick work. JS heap is sampled after a collection request on exit. It includes global assets and ordinary maps. Mesh accounting is separate from driver allocations.

#### Starting tip

Five pairs. The timed comparison began on ce788c9b. Four visits per side completed before an idle logout during the fifth candidate visit. The fixture used server actions with no browser input across the client's five-minute idle threshold. Repeated the whole fifth pair in fresh processes, including pointer motion, preserving the pairing order. The repeat includes a cold return. The earlier development trial also lost the starting tab, so its incomplete series was discarded. The first series predates the final public map reference and cold material fixes. The extra pair overlapped the short-lived concurrent minimap edit and its revert. The historical comparisons below use those fixes.

| Action | Control ms | Stage 3 ms | Paired Δ ms | Median ms |
|---|---|---|---|---|
| entry | 4518, 5012, 3926, 7089, 4495 | 3439, 2210, 3029, 2836, 3480 | -1078, -2802, -897, -4252, -1015 | 4518 → 3029 |
| door | 1298, 1015, 823, 1509, 806 | 752, 480, 857, 1165, 551 | -546, -535, 33, -344, -255 | 1015 → 752 |
| build | 4195, 4758, 4426, 6752, 4342 | 3875, 3461, 3914, 3708, 3563 | -321, -1298, -512, -3044, -780 | 4426 → 3708 |
| down | 4607, 3122, 2571, 3525, 2435 | 3839, 1950, 3279, 3013, 3610 | -769, -1172, 708, -512, 1175 | 3122 → 3279 |
| preview | 4816, 3374, 3649, 4654, 3184 | 3431, 3034, 2464, 2987, 2985 | -1385, -340, -1185, -1667, -199 | 3649 → 2987 |
| rotate | 3962, 4019, 3528, 4094, 3352 | 3467, 2808, 4525, 2603, 2321 | -495, -1211, 996, -1491, -1030 | 3962 → 2808 |
| cancel | 3471, 3364, 4190, 4039, 3439 | 3056, 3504, 4297, 3508, 2403 | -415, 140, 107, -531, -1036 | 3471 → 3504 |
| confirm | 4286, 3412, 3764, 3889, 3165 | 2520, 2288, 2556, 2522, 2073 | -1765, -1124, -1208, -1367, -1092 | 3764 → 2520 |
| leave | 5134, 711, 955, 650, 3516 | 5187, 1199, 1251, 1138, 4223 | 52, 488, 296, 488, 706 | 955 → 1251 |
| Sum per visit | 36287, 28786, 27832, 36202, 28733 | 29565, 20932, 26171, 23481, 25209 | -6722, -7854, -1662, -12720, -3524 | 28786 → 25209 |

| Run | Frame gaps | FPS | Frame ms | >17 / >33 ms | Tick intervals | Tick ms | JS heap MiB |
|---|---|---|---|---|---|---|---|
| Control | 4590 | 28.1 | 17/133/333/1283 | 843 / 618 | 285 | 600/605/621/652 | 94.9, 135.9, 137.0, 135.0, 131.7 |
| Stage 3 | 3584 | 27.7 | 17/117/283/800 | 1159 / 625 | 226 | 600/608/658/1135 | 104.3, 105.5, 145.4, 145.4, 106.4 |

All five entry and confirmation measurements improved, as did all five visit totals. The starting comparison also shows five slower departures, two slower floor changes and two slower cancellations. Tick alignment contributes to the variance. For example, in the extra pair the first post-action server tick after departure was 13 ms away on the control and 290 ms away on Stage 3. This accounts for only part of that difference. The isolated 1,135 ms candidate tick was followed by a 68 ms interval. The first series lacked a GC trace, so the cause is unproven.

| Count across five visits | Starting tip | Stage 3 |
|---|---:|---:|
| Dynamic packets | 30 | 15 |
| Full root requests | 60 | 30 |
| Secondary full terrain requests | 240 | 0 |
| Narrow root requests, door / scenery | 5 / 5 | 5 / 5 |
| Secondary narrow requests | 40 | 0 |
| Completed full publications | 55 | 30 |
| Upload completions, including narrow edits | 275 | 40 |
| Template mesh deletions | 235 | 30 |
| Template bytes on every entry | 43,597,732 | 43,826,312 |
| Peak observed installed bytes | 43,991,617 | 44,291,722 |
| Template bytes after every exit | 0 | 0 |

For the candidate, 15 mandatory full rebuilds (entry, mode change, confirmation) each had one worker build, one complete installation and zero destination jobs. The other 15 were mixed viewer edits. The live type trace classified 15452 as Door alongside Chair space, Bookcase space, Fireplace space, Curtain space and dungeon filler. Each preview, rotation or cancellation used one 100 ms fallback with no regional packet. Five physical door edits and five plane replays each refreshed a single resident group. No candidate full request went unpublished. The control had five fewer publications than requests. That difference includes supersession and does not prove five worker aborts. No explicit worker abort was observed in the paced pairs. Deliberate abandonment and release are exercised in the frame tests.

Median milliseconds from action to first job / final worker reply / interactive draw were 417 / 4,422 / 4,518 → 363 / 2,834 / 3,029 at entry and 391 / 3,762 / 3,764 → 510 / 2,321 / 2,520 at confirmation. Floor replay reached the final worker reply sooner (2,760 → 2,055 ms) but staged the scenery through multiple frames. On the extra pair it spent 1,468 ms between worker reply and the observed draw, against 270 ms on the control. The existing per-frame upload limit remains in effect.

#### Original control

On this and the accepted 2E comparison, pointer movement before each visit prevents the automated client timing out. Each browser is reused for five visits. Heap observations follow a 2.5 second settling period on exit. The first visit includes the cold return to the outside portal. The probes tagged the actual objects passed into geometry preparation so ongoing ordinary streaming can be distinguished from abandoned house uploads.

| Action | Control ms | Stage 3 ms | Paired Δ ms | Median ms |
|---|---|---|---|---|
| entry | 4673, 4508, 3591, 4395, 3387 | 3202, 2132, 3046, 2356, 3845 | -1471, -2376, -544, -2039, 457 | 4395 → 3046 |
| door | 710, 528, 947, 817, 1339 | 822, 639, 887, 392, 410 | 112, 110, -60, -425, -929 | 817 → 639 |
| build | 4565, 4805, 4303, 4309, 3982 | 3156, 3559, 3804, 3074, 3954 | -1409, -1246, -500, -1235, -28 | 4309 → 3559 |
| down | 3392, 2883, 2584, 2794, 2296 | 3713, 1867, 2968, 3411, 2672 | 321, -1016, 384, 616, 376 | 2794 → 2968 |
| preview | 2667, 3329, 3339, 3347, 2794 | 2933, 2909, 2948, 2163, 3287 | 266, -420, -392, -1184, 493 | 3329 → 2933 |
| rotate | 2953, 3213, 2727, 2938, 2848 | 2962, 2749, 2570, 2406, 2999 | 9, -464, -157, -532, 151 | 2938 → 2749 |
| cancel | 2742, 2987, 2789, 3055, 2754 | 2759, 2883, 3104, 2432, 3289 | 17, -104, 314, -623, 534 | 2789 → 2883 |
| confirm | 3449, 3724, 3386, 2745, 2890 | 2131, 1950, 2145, 1639, 2032 | -1318, -1775, -1242, -1107, -858 | 3386 → 2032 |
| leave | 3540, 515, 1096, 1047, 1205 | 4409, 1567, 1537, 620, 1850 | 869, 1051, 440, -427, 645 | 1096 → 1567 |
| Sum per visit | 28692, 26492, 24764, 25449, 23495 | 26087, 20253, 23008, 18493, 24337 | -2605, -6239, -1757, -6956, 842 | 25449 → 23008 |

| Run | Frame gaps | FPS | Frame ms | >17 / >33 ms | Tick intervals | Tick ms | JS heap MiB |
|---|---|---|---|---|---|---|---|
| Control | 4538 | 33.9 | 17/117/250/567 | 570 / 457 | 242 | 600/603/618/627 | 131.5, 105.6, 106.2, 106.7, 106.5 |
| Stage 3 | 3381 | 28.9 | 17/117/267/483 | 1120 / 577 | 217 | 600/611/626/651 | 139.7, 109.8, 114.2, 113.5, 115.6 |

#### Accepted Stage 2E control

| Action | Control ms | Stage 3 ms | Paired Δ ms | Median ms |
|---|---|---|---|---|
| entry | 4687, 4823, 4541, 6468, 3097 | 2968, 2618, 2965, 2323, 3924 | -1719, -2204, -1577, -4144, 827 | 4687 → 2965 |
| door | 979, 1601, 1629, 1711, 1538 | 849, 1303, 837, 489, 993 | -130, -298, -791, -1222, -545 | 1601 → 849 |
| build | 4131, 4917, 5351, 5254, 4520 | 3024, 5003, 3644, 3112, 4682 | -1107, 86, -1707, -2142, 162 | 4917 → 3644 |
| down | 2707, 2992, 3375, 3342, 3193 | 3803, 1930, 2073, 3627, 3001 | 1097, -1062, -1303, 285, -192 | 3193 → 3001 |
| preview | 3829, 3847, 3917, 3834, 2924 | 3309, 2959, 2843, 3185, 2845 | -521, -888, -1075, -650, -78 | 3834 → 2959 |
| rotate | 3578, 3751, 3844, 3598, 2913 | 2718, 2964, 3186, 2810, 3531 | -860, -788, -657, -789, 618 | 3598 → 2964 |
| cancel | 3503, 2944, 2692, 3031, 2727 | 3045, 2714, 2878, 2901, 3780 | -458, -231, 186, -130, 1053 | 2944 → 2901 |
| confirm | 3244, 3632, 3441, 2815, 3057 | 1775, 1797, 2208, 2218, 2755 | -1469, -1836, -1233, -597, -302 | 3244 → 2208 |
| leave | 4295, 1055, 1430, 1097, 1011 | 4414, 1454, 1547, 1026, 1271 | 119, 399, 118, -71, 261 | 1097 → 1454 |
| Sum per visit | 30954, 29562, 30221, 31151, 24979 | 25905, 22741, 22182, 21691, 26781 | -5049, -6821, -8039, -9460, 1802 | 30221 → 22741 |

| Run | Frame gaps | FPS | Frame ms | >17 / >33 ms | Tick intervals | Tick ms | JS heap MiB |
|---|---|---|---|---|---|---|---|
| Control | 4253 | 28.2 | 17/133/350/933 | 764 / 583 | 273 | 600/604/619/753 | 130.7, 104.7, 104.9, 106.7, 105.8 |
| Stage 3 | 3484 | 28.3 | 17/117/283/1067 | 1149 / 580 | 228 | 600/612/628/672 | 143.8, 113.0, 118.1, 118.2, 119.2 |

The original and accepted controls both issued 30 dynamic packets, 60 full root requests, 240 secondary full jobs and 40 secondary narrow jobs across five visits. They completed 57 and 56 full publications, 277 and 276 uploads, and 237 and 236 template mesh deletions respectively. Each Stage 3 set repeated the starting comparison counts exactly, including 30 publications, 40 uploads and 30 deletions. All 30 mandatory full rebuilds across these two sets met the one-build, one-install, zero-secondary requirement. All 20 exits across both sides showed zero installed house bytes. The additional tagged checks found no pending house upload at the first exit sample or 2.5 seconds later. There were ordinary map uploads in progress on some samples.

The original and accepted comparisons both favour Stage 3 on four of five complete routes. The fifth pair was slower in both. Against the accepted control, median time to the first worker request / final reply / interactive draw at entry was 325 / 4,685 / 4,687 → 330 / 2,422 / 2,965 ms. Confirmation was 275 / 3,162 / 3,244 → 366 / 2,006 / 2,208 ms. At the end of the fifth visit the candidate browser heap was 9.1 MiB above the original and 13.4 MiB above 2E in their respective series. Both series show a higher warm heap on the candidate. These short runs cannot distinguish browser cache retention from long-term growth or measure total process or GPU residency.

Immediate departure was slower in 13 of 15 pairs. Examining the four warm 2E exits, the intervals from the next server tick to the observed draw were approximately 855, 987, 835, 786 ms versus 919, 956, 539, 707 ms. Against the original the equivalent intervals were 455, 530, 511, 610 ms versus 1,038, 982, 482, 1,249 ms. Thus tick alignment explains part of the difference and leaves a signal against the original. The 2E and candidate cold exits took 4,295 and 4,414 ms. Neither historical candidate series recorded a generation-two collection within the timed visits. Frame and tick tails varied, including a 1,067 ms maximum frame gap against 933 ms in the accepted control.

#### Isolating frame and departure differences

The above series used the same browser defaults with automatic graphics selection. The resolved preset was not pinned. Treat these as route and job-count observations with exploratory timings. A follow-up five-pair test with actions aligned to the tick exposed a mismatch in ground floor draw counts (130,057 versus 388,593 opaque triangles). It also measured median basement transition 2,748 → 2,879 ms and departure 784 → 1,068 ms. Neither the difference in draw counts nor the timings isolate the implementation when automatic settings can differ.

Inspected the selected commands before drawing, including their level, bounds and position relative to the camera. With distance and LOD both 20, four old destinations and the new single root selected the same opaque scenery at each level, 9,152 / 362,744 / 5,904 / 2,776 triangles. That result ruled out a threefold increase in selected scenery at equal distance. No draw distance, geometry, lighting, material or culling reductions were applied to the game.

#### Fixed Medium comparison to Stage 2E

For the repeat the served test pages explicitly selected Medium in the browser policy. Both used the same camera, 20-tile distance and LOD caps, full scene resolution and a 60 FPS cap. Each measured two seconds of settled draws on the ground floor and again after committing the basement room. Timed the floor change and departure from about 380 ms after a server tick. Excluded the deliberate waits from the action durations. Recorded WebGL draw and multi-draw counts, including instance multiplicity. This series has additional instrumentation, so compare only within the series.

| Action | Control ms | Stage 3 ms | Paired Δ ms | Median ms |
|---|---|---|---|---|
| entry | 4556, 5030, 3635, 4809, 3808 | 2867, 2431, 2637, 2747, 3738 | -1688, -2600, -998, -2061, -70 | 4556 → 2747 |
| door | 776, 1290, 1319, 1322, 938 | 1055, 386, 1221, 925, 260 | 279, -904, -99, -398, -678 | 1290 → 925 |
| build | 5009, 4444, 4397, 4243, 4572 | 3673, 3652, 4291, 3293, 3983 | -1336, -792, -107, -949, -589 | 4444 → 3673 |
| down | 2900, 2612, 3306, 2753, 2884 | 2865, 2785, 2765, 2933, 2817 | -35, 173, -541, 180, -67 | 2884 → 2817 |
| preview | 3313, 3655, 3272, 3515, 3438 | 2538, 2942, 3393, 2345, 2798 | -775, -713, 121, -1170, -640 | 3438 → 2798 |
| rotate | 3153, 3069, 2496, 3158, 3420 | 2736, 2876, 3334, 2573, 3482 | -417, -193, 838, -584, 62 | 3153 → 2876 |
| cancel | 3063, 3358, 2698, 3044, 3585 | 2498, 2953, 2701, 3223, 3369 | -565, -404, 3, 179, -216 | 3063 → 2953 |
| confirm | 2773, 2912, 3446, 2790, 3637 | 2044, 2374, 2182, 1880, 2132 | -730, -538, -1264, -911, -1505 | 2912 → 2132 |
| leave | 3964, 1197, 1623, 1370, 1185 | 4113, 1176, 1174, 1156, 1149 | 149, -20, -450, -214, -36 | 1370 → 1174 |
| Sum per visit | 29507, 27567, 26192, 27004, 27467 | 24390, 21575, 23697, 21075, 23728 | -5117, -5992, -2495, -5929, -3740 | 27467 → 23697 |

| Run | Frame gaps | FPS | Frame ms | >17 / >33 ms | Tick intervals | Tick ms | JS heap MiB |
|---|---|---|---|---|---|---|---|
| Control | 4175 | 29.4 | 17/133/300/567 | 838 / 600 | 300 | 600/605/630/710 | 132.0, 107.8, 118.5, 108.2, 108.3 |
| Stage 3 | 3211 | 26.9 | 17/117/267/733 | 1180 / 602 | 259 | 600/612/634/734 | 141.6, 111.8, 116.9, 116.1, 116.6 |

| Settled view | Draws sampled | FPS | Gap ms | >17 / >33 ms | Median opaque / actor / effects / alpha calls | Median triangles in the same order |
|---|---:|---:|---|---|---|---|
| 2E ground floor | 137 | 14.0 | 19/240/298/303 | 84 / 63 | 28 / 1 / 0 / 7 | 388593 / 468 / 0 / 22591 |
| Stage 3 ground floor | 173 | 17.6 | 17/210/348/454 | 89 / 50 | 15 / 1 / 0 / 7 | 388593 / 468 / 0 / 22591 |
| 2E basement | 381 | 37.9 | 21/58/94/122 | 246 / 80 | 15 / 1 / 0 / 5 | 23300 / 468 / 0 / 11368 |
| Stage 3 basement | 454 | 45.2 | 17/48/74/160 | 250 / 48 | 7 / 1 / 0 / 5 | 23300 / 468 / 0 / 11368 |

These settled gaps use timestamps from completed draws, separate from the transition callbacks. The five two-second samples contained 30, 34, 22, 27, 24 versus 33, 36, 37, 36, 31 ground-floor draws and 93, 87, 69, 57, 75 versus 84, 96, 85, 100, 89 basement draws. Median CPU time inside the sampled draw section was 1.09 → 1.12 ms on the ground floor and 1.11 → 1.15 ms in the basement. This excludes asynchronous work. No hardware GPU timing was available.

- All five paired sums improved. So did all five entry, build mode and confirmation times. The departure difference changed direction on four warm returns, with a 149 ms slower cold return. Both sides requested 25 ordinary map jobs across the five departures. Floor replay used a single scenery update and reached the worker reply at 1,943 ms versus 2,601 ms. Spreading the upload over multiple frames consumed much of this saving.
- The same 15 mandatory rebuilds, 15 mixed edits, ten narrow edits, 40 upload completions, 30 complete installations and 30 mesh releases were observed. The control completed 57 publications and 277 uploads from 60 full requests. Candidate house bytes always returned to zero. No tagged template buffer remained queued. Both sides had one in-progress public upload after the first settling interval. The fifth heap sample was 8.3 MiB higher on Stage 3.
- During transitions the average callback rate dropped even though p95 and p99 gaps improved. The largest candidate gap (733 ms) occurred in the third build-mode change before the worker replied at 2,616 ms and before upload staging at 2,681 ms. The next largest (650 ms) was during the fifth entry. The gap series includes the previous frame at the action boundary. Neither peak can be assigned to a slow upload from these samples. The ground-floor p99 and both settled maxima were higher. Server p99 and maximum spacing rose by 4 and 24 ms. No full GC was logged during these visits. Neither the short samples nor SwiftShader settle the Windows tail or retention questions.

### Decision and coverage limits

The single-scene requirement is verified on these Linux house routes. The matched Medium comparison supports faster completion on this fixture. Keep final performance acceptance open. In particular, repeat the cold departure, long-frame and heap checks on the target hardware. The automatic comparisons do not establish equal hardware settings or a performance improvement across all routes. The original and accepted builds were both used for the house controls. The earlier encounter evidence remains a control for gameplay. This run did not recapture the complete encounter performance matrix, all party compositions, sustained combat, native client pixels, long-term memory, eviction totals, or every cold and warm variant. No live second-player house visit is available in the current gameplay.

## Windows and in-game checks still open

Run each build from its own clean checkout with **copies** of the same saves and cache 2796. Use [the measurement rules](https://github.com/MouldyToast/Python_RS/blob/4aef0648cddac7ee41ec20434e12e4ec4c0994e8/docs/Python_RS-Instance-Implementation-Plan.md#measure-and-decide) and record the SHA, Edge version, Windows build and CPU/GPU. Match the review PC where available, including CPython 3.15.2 free-threaded with the GIL disabled, 12 logical CPUs, RTX 3060 Ti, High, 240 FPS cap, effective distance 25, DPR 1, four automatic world workers, two asset workers and three browser workers. Use the same window, foreground focus, camera, settings and player equipment throughout.

1. From the repository root run `py -V:3.15t browser_probe.py`. Open the localhost address it prints in Edge. Stop with Ctrl+C after each capture and keep both the full trace and the compact report. For the native server run `py -V:3.15t main.py` with RSProx and use the same account state. Keep native, Edge and Linux results separate.
2. Use the save described above. Face north at pitch 235, yaw 2004 and zoom 48. Use `::poh enter`, click the closed double door twice, then cycle house options through no doors, open and closed. Verify both leaves, clipping, player presence, floors, portal, furniture and minimap. Select build mode or use `::poh build`. Walk the footprint, cross room boundaries and use stairs on a save with connected floors. From a vacant doorway preview a parlour, rotate clockwise four times, turn back once, cancel, then reopen and build. Repeat in the dungeon and upstairs. Confirm a single charge and that no preview objects or holes survive cancellation. Use `::poh leave`, return immediately and repeat while the replacement is loading. Log out inside and log back in.
3. At Port Sarim board the same raft with a second player. Click a neighbouring deck tile as soon as it appears, then turn, move, stop and disembark. Check both players' feet and the dock. Open the shipyard, change the preview twice, cancel and leave. Run `::inst 9033 0`, `::instfree`, then copy another known square at a populated level and free it. Use `::instleave` inside a managed encounter.
4. Repeat Vorkath climb, wake, combat, death or return at yaws 2004 and 980. Compare the original public source and copied entry with the current private view. Check both KBD levers and paid entry, Fight Caves entry, wave, logout, resume and reward, and both Zulrah boarding paths, phases, death, recovery and exit. Keep another session active to check isolation. Repeat party ToA with a late follower through Nexus, Crondis, Zebak, Scabaras, Kephri, Het, Akkha, Apmeken, Ba-Ba, both Wardens rooms and Tomb. Include retry, reward and departure. Record intentional fades separately.
5. Test public to private and back on the same tile, between floors, directly from a template to a private area and back to ordinary travel. Walk a map boundary and a bridge. Open, close and reverse scenery changes across the boundary. Include first and returning login, logout and reconnect during a pending load.
6. Start with five alternating A/B pairs for each condition against both historical controls and the starting tip, plus unchanged A/A repeats. Reset the save after payment. Separate cold, resident and returning-cache visits. Mark input, server transition, packet, worker start and completion, upload, first eligible frame, and first correct interactive frame with player and required NPCs. Count accepted, stale, cancelled and released products separately. Capture early and settled frame and tick distributions, missed refreshes, retained CPU and GPU buffers after repeated exits, eviction counts and any failures. Compare opaque, alpha, actor and effect submissions and GPU time if tails worsen. Exclude disjoint GPU samples. Keep the gate open for unexplained differences.

## File review

Staged changes against the publishing parent, from `git diff --cached --name-status -M` and `git diff --cached --numstat -M`. A indicates an addition and M a modification.

| Group | Files | Added | Removed | Net |
|---|---:|---:|---:|---:|
| Production | 26 | +537 | −469 | +68 |
| Tests | 9 | +320 | −116 | +204 |
| Diagnostics | 1 | +10 | −8 | +2 |
| Documentation | 2 | +299 | −7 | +292 |
| Data | 0 | +0 | −0 | +0 |

<details>
<summary>Changes by file</summary>

| Status | Path | Added | Removed |
|---|---|---:|---:|
| M | `api/instances/instance_region.py` | 14 | 18 |
| M | `content/skills/construction/construction.py` | 119 | 139 |
| M | `content/skills/construction/construction_defs.py` | 0 | 5 |
| M | `docs/Python_RS-Instance-Implementation-Plan.md` | 18 | 7 |
| A | `docs/Python_RS-Stage-3-Evidence.md` | 281 | 0 |
| M | `engine/process/player_build_area_processor.py` | 9 | 1 |
| M | `engine/process/player_zone_update_processor.py` | 6 | 2 |
| M | `engine/routefinder/collision_map.py` | 22 | 0 |
| A | `tests/fixtures/instance.mjs` | 23 | 0 |
| M | `tests/minimap-dot-alignment.test.mjs` | 7 | 13 |
| M | `tests/test_construction.py` | 126 | 1 |
| M | `tests/test_instance_region.py` | 19 | 0 |
| M | `tests/test_magic_content_discovery.py` | 2 | 2 |
| M | `tests/test_web_instance_terrain.mjs` | 100 | 94 |
| M | `tests/test_web_scene_raycaster.mjs` | 12 | 0 |
| M | `tests/test_web_shared_scene.mjs` | 26 | 1 |
| M | `tests/test_web_welcome_login.py` | 5 | 5 |
| M | `tools/profile_terrain_draw.py` | 10 | 8 |
| M | `web/game/MapManager.js` | 4 | 0 |
| M | `web/game/scene/BridgeHeightSampler.js` | 7 | 4 |
| M | `web/game/scene/SceneRaycaster.js` | 4 | 2 |
| M | `web/game/worker/RenderDataWorker.js` | 40 | 11 |
| M | `web/render/WebGLMapSquare.js` | 3 | 3 |
| M | `web/render/buffer/SceneBuffer.js` | 24 | 22 |
| M | `web/render/loader/FarScene.js` | 2 | 1 |
| M | `web/render/loader/HdTerrainGaps.js` | 11 | 9 |
| M | `web/render/loader/SdMapDataLoader.js` | 123 | 81 |
| M | `web/render/loader/SdMapLoaderInput.js` | 1 | 1 |
| M | `web/render/loc/SceneLocs.js` | 4 | 3 |
| M | `web/render/render/collision.js` | 1 | 1 |
| M | `web/render/render/draw2.js` | 4 | 3 |
| M | `web/render/render/draw3.js` | 5 | 1 |
| M | `web/render/render/instance.js` | 94 | 93 |
| M | `web/render/render/streaming2.js` | 3 | 9 |
| M | `web/render/render/terrain/pick.js` | 5 | 4 |
| M | `web/rs/scene/ObjSurfaceHeights.js` | 8 | 6 |
| M | `web/rs/scene/SceneBuilder.js` | 2 | 3 |
| M | `web/scene.js` | 22 | 47 |

</details>
