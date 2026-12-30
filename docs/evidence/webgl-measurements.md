# WebGL scene and player measurements

These controls predate the [scene plan](../plans/webgl-scene.md#matched-windows-measurements).
Use [house comparisons](houses-and-instances.md), [server probes](server-startup.md)
and [minimap experiments](minimap-raster.md) for the independent workloads.

## Historical evidence

Use the [original investigation and trace inventory](https://github.com/MouldyToast/Python_RS/blob/4aef0648cddac7ee41ec20434e12e4ec4c0994e8/docs/Python_RS-WebGL-Investigation-and-Replacement-Plan.md), [instance decisions](https://github.com/MouldyToast/Python_RS/blob/4aef0648cddac7ee41ec20434e12e4ec4c0994e8/docs/Python_RS-Instance-Implementation-Plan.md), [earlier renderer and depth work](https://github.com/MouldyToast/Python_RS/blob/6ff0c3e1898c6b261bfc06517fd6c2b6d8c66211/docs/Python_RS-WebGL-Scene-Performance-Plan.md#scene-depth-precision) and [map-area investigation](https://github.com/MouldyToast/Python_RS/blob/4aef0648cddac7ee41ec20434e12e4ec4c0994e8/docs/Python_RS-Hide-Unrelated-Maps.md) as historical evidence only. Original plan pins were Python_RS `6ff0c3e1898c6b261bfc06517fd6c2b6d8c66211` and TSPS `a8bc382223092ff86594b4915491de254daaeb75`. The GPU handover used Python_RS `0f44b73206ebe6e8aa8260dc4afe3f7861823244` and TSPS `fb0ff0e5fcc1aa3b6a0f2c6892927eebd7a90fd9`. Keep earlier measurements on their own pins.

**Earlier measurements, in milliseconds unless stated.** They do not establish current performance.

| Population | Observations and limits |
|---|---|
| Historical WebGL stages 6–13 | Stage 6 qualified. The Stage 7 Windows decision carries into 0D and 5B. Preserve `browser-scene-20261226-132905-a25e98a6-compact.json` and `browser-scene-20261226-135824-60244809-compact.json`. Future WebGL comparisons cover cold construction, post-eviction models, edits, recovery, instance pacing and login. Stage 7 used 1311×1266 and Stage 12 used 1161×1266. |
| Windows warm (50,50), 64 matches + 1 rebuild, zero first misses | Stages 10–13 request medians 191.485 / 247.343 / 275.360 / 211.340. Job 2089 had 31.010 geometry and 105.260 normals inside 158.125 source, 202.100 request. Edited return 2325 reused 10,352,388 bytes across 65 hits but had 385 first misses and 586.125 request. Keep original A/B payloads, warm 2047 and post-eviction 2700/2408. Timer definitions and inputs differ. |
| Admission | Held Node replies gave two requests before manager attachment versus one after, with **2732** retained both ways. Historical Stage 11 job 4080 rebuilt 65 then aborted. 4112 and 4120 each matched 65 and installed. Distinguish genuine newer revisions. Three colliding coordinates also left two workers idle in a focused check. Reproduce in browser before attributing delay. |
| Restore | Stage 13 counted 275 accepted meshes, 274 installed restores, 261 incompatible fragment events and zero recorded restored chunks. A Stage 12 record under the old shared format 54 missed all 65 twice on independent Stage 13 worker resets. A fresh Stage 13 record restored and matched 65 twice using a structured-clone test double. Neither disk timing nor current record reachability follows. |
| Returning login | Stage 13 page recorded 601 HTTP group completions versus none in a different Stage 12 run. Revision 42 was discarded before 49 installed. Job 2510 queue 47.200, worker 2,567.940, lookup 1,573.280 versus decode 15.620. Neighbour (49,49) queued at 32.335 and began preparation at 2,837.895. Initial restored / returning last install 453.225 / 2,856.545, eligible draw 2,513.645 / 3,837.000. The 2,060.420 / 980.455 gaps have no established single cause or working-input marker. |
| [House results](houses-and-instances.md#decision-and-coverage-limits) | Linux SwiftShader, one root per required rebuild. Exploratory 2E → house entry 4,687 → 2,965 and confirmation 3,244 → 2,208 with automatic preset unresolved. Immediate departure slower in 13/15 pairs, warm heap +9.1 MiB versus original and +13.4 versus 2E, maximum frame gap 1,067 versus 933. Separate fixed Medium five pairs, distance/LOD 20 and 60 cap, entry 4,556 → 2,747, confirm 2,912 → 2,132, leave 1,370 → 1,174. The owner closed Instance Stage 3 after sustained use. |
| Depth precision | Separate transforms reduced synthetic basement leakage from 2,213 to 0 across 36 angles. Chromium 149 SwiftShader, 640×400, 12 headings, near versus distant origin, RGB difference ≥25 in any channel gave 58,882 → 1,201 house pixels. Counts include edge rounding. No claim of exact GPU parity. |
| Server | Static world through 7E and automatic four-worker cap accepted. Historical Windows sequential / four-worker preparation 22.154 / 7.197 s. Preserve archive-order publication, terrain before scenery, packed collision, water, local zone copies and no static reads during play. Keep server preparation, asset service, client work and login separate. |

### Crowded player controls

Historical player comparison `5378d0b3` → `4ce64228`, TSPS benchmark `2b38d394fb1153e7136b1dbf1ed165578e591e13` and handover `36630db3e652a740f19b5ae34bc75e47b5d93b24`. Chromium 149 ANGLE SwiftShader, cache models and synthetic populations. Isolated player pass through WebGL submission in ms, readback separate. The earlier path is a cost reference only. Preserve the sorted output.

| Players and appearance | Median before → after | After p95 | Draws before → after |
|---|---:|---:|---:|
| 1 idle | 0.03 → 0.04 | 0.18 | 1 → 2 |
| 25 idle, four looks | 0.17 → 1.21 | 2.59 | 5 → 50 |
| 100 idle, four looks | 0.42 → 4.98 | 16.49 | 5 → 200 |
| 100 walking, four looks | 0.40 → 4.69 | 14.21 | 5 → 200 |
| 200 / 201 idle | 0.56 → 7.96 / 0.57 → 8.61 | 17.49 / 18.70 | 5 → 400 / 402 |
| 60 / 100 distinct Bandos walking | 0.49 → 4.42 / 0.69 → 15.20 | 59.91 / 95.66 | 60 → 120 / 100 → 200 |
| 100 distinct close | 0.67 → 13.51 | 103.49 | 100 → 134 |
| 100 ghostly | 0.52 → 3.76 | 7.42 | 102 → 300 |

| Logged-in Lumbridge scene | Selected | Player segment median, Stage 3 → 4 | Scene median, Stage 3 → 4 | Stage 4 scene p95 |
|---|---:|---:|---:|---:|
| Four repeated looks, nominal 100 | 99 | 0.54 → 6.08 | 2.41 → 8.42 | 20.71 |
| Four repeated looks, nominal 200 | 199 | 1.09 → 8.98 | 2.89 → 10.80 | 17.92 |
| Varied gear and colours, nominal 100 | 99–100 | 1.01 → 22.52 | 2.75 → 24.51 | 80.76 |

Mixed selection and preparation rose from 0.58 to 16.19 ms at the median.
Cadence changes animation advancement. In the close control 100 poses were prepared for 67 visible players. At 201 idle, 200 movement animations were suppressed but 201 orders remained.

The [historical browser replay](webgl-crowd-replay.md) preserves the
fixtures, sample definitions, scripts and limitations. Player Stage 3
([5378d0b3](https://github.com/MouldyToast/Python_RS/commit/5378d0b385d460a9a6eabe4acd28b270f3ca525d))
is a cost comparison only. Player Stage 4
([4ce64228](https://github.com/MouldyToast/Python_RS/commit/4ce64228eaaa077c42f2f2c819a38d5f1ea03788))
is the historical all-player sorted control. Compare the current build
separately. The 100 players sharing four looks still needed 100 individual orders
despite sharing poses. Distinct designs also stress construction and eviction.

One 771-vertex, 1,408-face Bandos pose cost 152,064 geometry + 4,224 bias + 27,556 sorting = 183,844 charged bytes. At most 91 fit in 16 MiB before other entries. This excludes some JS and driver costs. In 96 frames with 100 designs, 72 rebuilt nine poses, eight rebuilt ten and 16 rebuilt all 100. At 60, 80 rebuilt none and 16 rebuilt all 60. Separate unchanged churn from synchronised spikes. Fixed-view unchanged inputs were 4,000/4,200 idle and 3,500/4,200 walking in place, zero for orbit, translation or heading changes. Staggered, mobile and live views require separate samples. No hardware FPS inference.

The historical Stage 4 run reported 630 Node and 2,577 Python tests
including the four-login sequence, plus eight scenarios per player
profiler (local and observer). The equipment scenario waited for idle
after skilling, leaving the first visible weapon frame unknown. The
[scene checks](../plans/webgl-scene.md#verification-and-acceptance)
separate order and raster evidence from live hardware acceptance.

### Inter-player overlap

A separate reconstruction at `4ce64228` reported 613 matching individual
face-order comparisons. Pixel ownership between actors differed in 0/48
one-tile views, 12/48 views at 48 fine units and 48/48 at 8 fine units.
Batching local-first changed 12/48 one-tile views. These synthetic results
are controls for 2H and 2I. They do not settle live submission order.

In the 100-player flat reconstruction, 100 distinct lists contained
45,620 visible opaque triangles. At 24 bytes per packed RuneLite vertex,
45,620 × 3 × 24 = 3,284,640 bytes fit in an empty 4 MiB VAO buffer.
Two draws would suffice **if** this were one uninterrupted compatible
mode-2 range. This is a capacity estimate. Verify actual range breaks,
uploads, colour and depth, deferred alpha and GPU cost independently.
The Stage 4 ghostly case uploaded the combined indices twice per player.
No live RuneLite draw count or desktop RuneLite / TSPS FPS comparison
was measured. See [submission order](../reference/webgl-actors.md#temporary-entity-order-and-draw-ranges).
