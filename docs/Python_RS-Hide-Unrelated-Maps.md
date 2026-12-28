# Hide unrelated maps

The WebGL client now hides unrelated terrain, scenery and ground items from both rendering and picking. The default is **on**, even when the GPU plugin is disabled. To see the other rooms, enable **GPU** under Configuration and clear **Hide unrelated maps**. Disabling GPU restores the implicit default. The saved preference applies again on re-enable.

**Decision** — Keep the direct TSPS square scan. The table reduced the cost of a listed lookup by about 0.0002 ms, with no consistent improvement across paired frame measurements. Windows performance acceptance remains open.

## Scope and sources

| Source | Version reviewed |
| --- | --- |
| Python_RS before editing | [bc77ce6f157c7c2e1251727ecaab9bbc2267d11b](https://github.com/MouldyToast/Python_RS/commit/bc77ce6f157c7c2e1251727ecaab9bbc2267d11b) · revision 243 · cache 2796 |
| [TSPS #10923](https://github.com/RSPSApp/tsps/pull/10923) | [fb14633dd3003fa7c480bc31435ad6fe82121b5d](https://github.com/RSPSApp/tsps/tree/fb14633dd3003fa7c480bc31435ad6fe82121b5d) |
| [Client plugins #12](https://github.com/RSPSApp/tsps-client-plugins/pull/12) | [25e14a59857ea53436870a70e154480c60f09c2d](https://github.com/RSPSApp/tsps-client-plugins/tree/25e14a59857ea53436870a70e154480c60f09c2d) |

The final check against TSPS `aadb525939508914ce98543f7285ee4e3fcc8ada` and plugins `790d87c5eba27d7592ea4d51b101f855f204e7d6` found only unrelated quest and input changes. TSPS defines the behaviour. RuneLite supplies the ordered data. OpenRune's pinned server has no equivalent browser renderer. Python_RS has one WebGL renderer. Its existing Performance settings retain ownership of distance, antialiasing and frame rate. Only the relevant GPU option was needed here.

1. The registered GPU plugin publishes the live preference through `ClientPluginManager`. Changes schedule an interaction frame. Streaming already writes the player centre to `playerPosUni`. Draw and pick read it again on each pass, including fractional tile crossings. No map-change event is necessary.
2. [MapAreas.js](../web/render/MapAreas.js) uses the first listed rectangle to claim each 8×8 chunk. Area zero covers unclaimed chunks, including unlisted mainland squares. A missing filter means show all. Copied instances use the live renderer's `instanceHost.instance`. Private encounters on ordinary coordinates use the root map. Editor distance and 117 HD hooks also bypass filtering when present. Neither mode requires a new renderer here. Deck squares have their own world-view ID, including zero.
3. [scene.js](../web/scene.js) classifies eligible squares once per draw. Only mixed squares need per-range checks. Existing chunk offsets take priority over the centre of local bounds. Unknown ranges stay visible. The same decision covers terrain, opaque and translucent scenery, native batches, ungrouped ranges and both animation paths. Roof, frustum, contiguous draw, LOD and sorting rules remain in effect. Ground item models retain their ordinary residency and eviction order even for skipped draws. Actors, animation clocks, collision and minimap stay independent.
4. The renderer attaches the area provider with its raycaster and releases it on teardown. Both terrain pickers reject hidden tiles before choosing the nearest result. Locs use their anchor, including neighbours reached from a different chunk. Ground stacks use their own tile. Roof hover follows these rules. NPCs and players remain eligible. Hover reuse, asynchronous picks and menu callbacks check the current area.
5. No previous Python_RS area filter needed retiring. Visibility never enters scene generation, the fragment cache key, persistent recovery, worker routing or mesh installation. Static world preparation, packed scenery and collision merging are unchanged. No runtime fetch from upstream or new package is required.

## Updating the list

When updating the revision in [game-cache.json](../web/game-cache.json), compare the latest RuneLite [regions.txt](https://github.com/runelite/runelite/blob/master/runelite-client/src/main/resources/net/runelite/client/plugins/gpu/regions/regions.txt) with the importer's pin `d19e76bc74cc296e33730395661c8d5125a6a971`. Review changes against TSPS. Update the pin and [BSD notice](../web/render/LICENSE-mapAreas.txt) together if adopting a newer source. Keep [TSPS attribution](../web/runelite/LICENSE-TSPS). From the repository root run the following manually.

```sh
node web/scripts/runelite/import-map-areas.mjs
node web/scripts/runelite/import-map-areas.mjs --check
python -m tools.verify tests/map-areas.test.mjs tests/test_web_scene_raycaster.mjs
```

Both importer modes fetch the pinned source. Only the first writes the data. Review the generated diff and revise fixture counts deliberately. The tests parse local examples offline. The current data, licence and importer match TSPS byte for byte. The pinned check passed for 99 areas and 112 rectangles.

## Lookup experiment

Node 24.24.0 ran the stripped TSPS TypeScript functions with TSPS JSON. The candidate kept the existing chunk arrays and added one 100-entry signed byte row per listed square. Initialise to −1, mark each encountered area 0, then set the sole area to 1 for a uniform square. Keep the unlisted shortcut. All **14,800** square/area pairs (148 × 100, including area zero) and **606,208** listed tile lookups agreed. Nine squares are mixed. The committed tests independently derive expected memberships from rectangle order.

Four warm-up rounds preceded ten alternating timed rounds per workload. Each round iterated integer triples at least 500,000 times in total and accumulated the result. Figures are nanoseconds per call, shown as median [min–max], IQR. The last column gives the median of paired table minus direct measurements.

| Input | Direct | Table | Δ ns |
| --- | --- | --- | ---: |
| All listed pairs | 207.96 [193.19–228.25], 16.51 | 9.35 [8.94–18.80], 0.72 | −196.62 |
| Pairs returning partial | 195.81 [189.30–209.31], 10.75 | 9.01 [8.44–9.33], 0.65 | −187.03 |
| Both dungeon areas across four neighbouring squares | 226.53 [200.15–246.66], 26.93 | 9.31 [8.77–17.38], 1.04 | −214.87 |
| Mainland around Lumbridge, nine squares | 7.56 [7.08–9.30], 0.57 | 7.37 [7.04–8.35], 0.56 | −0.18 |

In ten fresh processes per variant, median construction after parsing and compilation took 0.474 ms [0.413–0.689] direct and 1.126 ms [0.882–2.211] with the table. Warm medians across ten batches of 100 builds were 0.050 and 0.166 ms. With 200 builds kept alive and explicit GC before and after, Node reported about 48,813 versus 85,835 additional heap bytes per build and 14,800 additional array-buffer bytes per table (14.45 KiB of row payload). These are separate process counters. They do not measure browser or GPU residency. A 22.2× listed lookup improvement saves roughly 0.0006 ms for three listed square calls, before any picking. The direct path avoids the second index and startup cost.

## Local frame measurements

The [individual windows](Python_RS-Map-Area-Frames.csv) record 7,876 gaps from the live server and cache. Linux CPython 3.12.16 had the GIL on and automatically selected sequential world preparation. Chromium 149.0.7827.0 ran headless SwiftShader, focused, DPR 1, viewport 1000×640, canvas 974×640, High, cap 240, effective distance 25, LOD 23, two asset and three browser workers. Pitch was 235 and zoom 22. Server jumps on plane zero used Lumbridge (3222,3218) yaw 0, cellar (3204,9620) yaw 512 and H.A.M. (3197,9620) yaw 1536.

- **Baseline** ran twice per view on the unchanged checkout before implementation. The first Lumbridge window includes startup. Each session used a fresh browser profile at login and retained the scene within the visit.
- **Original**, **direct** and **table** shared a session per comparison. Original replayed the old square loop with the new helpers in pass-through mode. This isolates drawing on the same resident meshes. It does not reproduce old startup or heap use. The sequences were O/D/T, T/D/O, O/D/T, T/D/O, O/D/T. The direct implementation stayed in the middle. Each window began three seconds after arrival or immediately after the preceding window. The first dungeon attempt hit idle logout. Its six cellar windows were excluded together. The complete mainland set was retained. A fresh dungeon visit used pointer movement between views.
- The early window covers [0,3) seconds and settled covers [3,13) from the first draw in each sample. Count only gaps whose endpoints are in the window. Use linear quantiles and FPS from mean spacing. These are completed client draw intervals. Display presentation, GPU time, refresh, full browser CPU, independent actor visibility and total memory are unknown. Threshold counts at 16.67 and 33.33 ms are 60 Hz references only.
- GL calls count drawElements, drawArrays and drawElementsInstanced including UI. They are a proxy for draw groups. Loads count worker load messages. Queue and pending columns are maxima. Mesh bytes sum visible loc and terrain estimates. Heap is the browser's coarse end-of-sample reading. Heap, server process CPU, tick count and tick spacing cover the entire repeat and are repeated on both rows. Baseline CPU was unavailable. NPC counts varied from 20–25 on settled mainland, 4 in the cellar and 4–5 in H.A.M.

Settled results below give total gaps, median FPS, median of per-window p50 [range], interquartile spread of p50, median p95 and p99, and worst gap in milliseconds. The last column uses paired p50 differences from the previous variant in each comparison (direct minus original, table minus direct).

| Scene | Build | Gaps | FPS | p50 [min–max] | IQR | p95 | p99 | Worst | Median Δ |
| --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| Mainland | baseline | 130 | 6.67 | 134.29 [127.3–141.27] | 6.99 | 313.28 | 757.5 | 1162.52 | — |
| Mainland | original | 357 | 7.02 | 132.55 [120.71–144.42] | 8.18 | 261.03 | 302.39 | 1110.48 | — |
| Mainland | direct | 371 | 7.56 | 125.6 [122.99–133.32] | 0.51 | 243.77 | 276.21 | 330.48 | -3.83 |
| Mainland | table | 375 | 7.97 | 124.12 [112.74–142.5] | 16.33 | 239.47 | 284.48 | 518.09 | -1.48 |
| Cellar | baseline | 304 | 15.42 | 61.47 [59.37–63.57] | 2.1 | 137.44 | 173.92 | 245.32 | — |
| Cellar | original | 485 | 7.68 | 134.38 [62.08–177.53] | 69.88 | 291.74 | 349.69 | 619.68 | — |
| Cellar | direct | 521 | 11.21 | 83.51 [59.19–140.44] | 71.38 | 194.69 | 271.71 | 602.82 | -2.89 |
| Cellar | table | 540 | 12.73 | 62.71 [56.46–150.37] | 76.3 | 179.53 | 329.74 | 1028.79 | 3.52 |
| H.A.M. | baseline | 386 | 19.43 | 48.22 [48.1–48.33] | 0.12 | 100.91 | 126.13 | 147.59 | — |
| H.A.M. | original | 638 | 13.26 | 63.16 [57.53–73.86] | 4.46 | 192.18 | 269.95 | 801.08 | — |
| H.A.M. | direct | 919 | 18.56 | 43.09 [35.67–50.46] | 4.98 | 127.26 | 243.41 | 655.09 | -16.12 |
| H.A.M. | table | 931 | 22.04 | 39.42 [36.54–72.27] | 22.56 | 93.42 | 143.44 | 360.56 | 3.75 |

The first mainland and cellar control each still posted three worker loads during the settled window. H.A.M. control four posted one. Keeping only the four load-free matched sets per view gives p50 medians of 130.92/125.60/121.68 ms on mainland, 102.58/108.49/99.82 ms in the cellar and 61.19/42.87/50.56 ms in H.A.M. (original/direct/table). The cellar comparison changes direction. Variability and the early stalls, including a 1,428 ms table gap, preclude performance acceptance. No loads occurred in the direct or table settled windows.

End-of-window visible mesh estimates agreed across all builds at 19,436,474 / 19,525,937 / 20,543,593 bytes respectively. Median GL calls changed from 266 to 265 on mainland, 49 to 48 in the cellar and 33 to 26 in H.A.M. with the direct path. The table's paired p50 differences from direct ranged from −10.25 to +9.98 ms, −72.84 to +53.41 ms and −8.49 to +21.82 ms. Even the sign varied within each view. The lookup optimisation was rejected.

### Independent builds and travel

Fresh Chromium processes used the actual original JS files, then the table build, then direct. A shared test server used isolated new saves. The same settings and route applied, followed by a return to Lumbridge. Browser and GC probes ran together. This run started the sample after the destination coordinate and square appeared, with ten additional seconds on first login. Direct also ran ray checks **between** windows. A preliminary launch stopped before login because the test observer expected game fields on the probe socket. The measured run used the login form without that observer.

| Build | Launch to first visible square and session (s) | Cellar / H.A.M. / return wait (s) | Settled mainland / cellar / H.A.M. p50 (ms) | JS heap at return (MB) |
| --- | ---: | --- | --- | ---: |
| Original | 8.29 | 5.99 / 0.22 / 2.36 | 345.27 / 129.53 / 82.58 | 200.1 |
| Table | 7.34 | 3.80 / 0.08 / 1.21 | 115.43 / 48.49 / 30.11 | 121.8 |
| Direct | 7.37 | 4.41 / 0.30 / 1.11 | 118.71 / 54.16 / 35.44 | 143.9 |

These single visits are diagnostic. The coordinate and square wait is a proxy for availability. It cannot establish the first correct interactive frame. Launch order, a 1,488 ms GC pause in the original session, moving actors, background work and browser GC make the differences unsuitable for attributing gains or measuring the table's memory cost. The separate browser processes confirm the same visible mesh totals and return to the mainland pair.

The three probe reports recorded 4/4, 4/4 and 7/7 required views drawn respectively. All had zero collector errors, dropped batches, missing request terminals or open jobs at capture. They ended on browser close without the probe's final marker. The extended direct session aged 989 frames out of its 1,200-frame history. The independent timing log retained the sampled windows. One stale minimap result for (100,0) was discarded after the lobby grid (52,142) replaced the instance. Peak resident mesh estimates were 53,302,414 bytes across all three. Over 484 combined ticks the server recorded interval p50/p95/p99/max of 600.0/603.5/619.9/1,739.85 ms and work of 4.1/24.6/71.1/185.30 ms. Three intervals reached 625 ms. All six static-map counters remained zero after the first tick.

## Functional verification

- With a fresh profile the GPU checkbox was checked. Enabling GPU and clearing the box in the browser changed the lobby area from 99 to unrestricted. Checking it restored 99 without travel.
- On each view the harness scheduled the same 476 screen rays off and on within one frame. Lumbridge, cellar, hideout and mainland return retained 183, 41, 8 and 184 scenery/item hits respectively, with zero visible-target mismatches. Six screen rays and 111 additional vertical rays into unrelated terrain from H.A.M. fell to zero. The cellar screen rays hit no foreign terrain even before filtering. In both directions the neighbouring square stopped drawing. The visible scene retained the same meshes and the toggle posted zero worker loads. The boundary positions use test jumps and can put the avatar behind a wall or over blank terrain. They exercise the filter independently of walking.
- Crossing from (2512,4807) to (2512,4808) in the Body Altar square switched area 0 to 17. The square, terrain buffer, native scenery and raycaster identities stayed constant. All 140 unrelated screen picks disappeared and the 19 visible loc/item hits matched.
- Server-driven Vorkath entry and exit retained root area 0. The copied ToA Nexus published and drew with filtering suspended. Exit restored lobby area 99. Server jumps exercise scene transitions separately from playing through encounter scripts.
- The two PRs' option, exclusions, area, drawing and interaction cases use the available WebGL paths. Fixtures cover item stacks, both pickers, moving deck transforms and interaction planes, mixed ranges, actor preservation, roof hover, pending clicks and pending hover. Ground items were covered by fixtures because the live screen samples lacked loose items.

### Combined branch check

The frame comparison used bc77ce6 throughout. Before publication the branch advanced to [5294b974c2da8eea683c012a0f66de9390256f9b](https://github.com/MouldyToast/Python_RS/commit/5294b974c2da8eea683c012a0f66de9390256f9b), which changed forced-ground bank coverage and the terrain cache format. The filter uses the existing chunk before shared bounds. At Zul-Andra (2205,3091) the banks remained visible. All 476 on/off rays agreed, with 26 retained scenery hits, unchanged meshes and zero worker loads during the toggle.

On this combined base, `python -m tools.verify --full` passed 511 Node tests, 2,524 regular Python tests and the live four-login test (first, Play, Escape and mobile). There were no failures, errors or skips. This includes cache 2796, bridge and bank, native protocol, streaming, batching, fragment recovery, worker, actor, sailing and instance tests.

The live Port Sarim check boarded world view 1024, picked four deck tiles and opened the helm menu by right-click. The first scripted exit timed out after 24 seconds because the harness called the handler outside the server's world. The focused check confirmed the standalone registry lacked the boat and the server registry held it. Calling the same handler in the normal server world returned the player to (3050,3193), cleared the ride and deck view and restored shore input context. Both checks recorded zero static-map calls after startup. No gameplay change was needed.

## Windows acceptance remains open

**Next action** — Compare the pushed build with its immediate parent on Windows under the [scene performance protocol](Python_RS-WebGL-Scene-Performance-Plan.md#matched-windows-measurements) and [shared route](Python_RS-WebGL-Investigation-and-Replacement-Plan.md#outstanding-windows-verification). Local diagnostics do not advance any performance-plan stage.

1. Use the same archive, account state, scene history and Edge build on Windows 11 with the RTX 3060 Ti, 12 logical CPUs and CPython 3.15.2t with GIL off. Confirm four automatic world workers, two asset workers, three browser workers, High, 240 cap, actual distance 25, DPR 1, viewport, refresh, focus, LOD, actors and camera. Separate historical 90-distance runs.
2. Run `py -V:3.15t browser_probe.py` and separately `py -V:3.15t gc_probe.py web --cache cache`. Capture an unchanged repeat, then five alternating matched pairs per condition. Retain three early and ten settled seconds, action through first correct visible frame and input, failed attempts, CPU, GPU trace or non-disjoint queries, memory, worker queues and [static counters](../README.md#outstanding-static-world-checks). Repeat ambiguous cases and confirm effects without instrumentation.
3. Walk and turn on the mainland. Visit the cellar and hideout through their entrances. Compare both settings with nearby items, doors, bridges, minimap, actors, roofs and right-click targets. Check the mixed strip, camera extremes, relog and profile persistence. Check deck boarding, first click and movement, Vorkath entry, combat and exit at pitch 235, zoom 48 and yaws 2004/980, a ToA room swap and rotated house edit.
4. Keep the plan's cache, edit, worker-loss, cold, restored, replay, travel, return and resource controls. Require full fidelity and repeatable results. The local paired samples, isolated launches and fixture tests do not establish these gates.
