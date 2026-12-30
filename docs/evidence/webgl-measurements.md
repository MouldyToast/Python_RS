# WebGL scene and player measurements

The historical controls below predate the [scene plan](../plans/webgl-scene.md#matched-windows-measurements).
Use [house comparisons](houses-and-instances.md), [server probes](server-startup.md)
and [minimap experiments](minimap-raster.md) for the independent workloads.

## Ordinary edit admission

**Stage 0B · 30 December 2026 · partial Windows and software evidence**

A single edit delivered immediately before manager attachment produced
two installations of the same placement revision. Delivering it just
after attachment produced one. Both orders reached the expected tile
state in these visits. The first install can be replaced before the
first eligible draw. Counting installs as presented frames would give
the wrong answer.

### Controls and source comparison

- [Python_RS](https://github.com/MouldyToast/Python_RS/tree/5086c1ea5c096c1a22aaa4fac718792845589f50)
  `5086c1ea5c096c1a22aaa4fac718792845589f50` is three commits and nine
  documentation paths beyond [0A](webgl-controls.md#fixed-inputs).
  The local runtime at `65fdf06e7f6d7609dd8452edb99ac9525745f6e3`
  has the same production and test files. The web tree remains
  `75f9cc150197320cc7c51dc8eed04fa4c38ae27e`. Rechecked the supplied
  r243, injected JAR, GPU 1.13.10 and cache 2796 identities against 0A,
  the bundle verifier, GPU checksums and packed controls.
- [TSPS main](https://github.com/RSPSApp/tsps/tree/b27c2a98e54bced27630afde365859e2ee26f30b/client)
  `b27c2a98e54bced27630afde365859e2ee26f30b` is 164 commits beyond
  the 0A pin. The comparison caps at 300 files. Checked the relevant
  `OsrsClient.ts` and `inboundWorld.ts` handlers directly and compared
  the placement, loading, upload, scene, manager and worker sources in
  [A–C](../reference/webgl-scene.md#source-traces). TSPS checks residency
  with a manager, restarts discarded prepared work and groups by map ID.
  Its pinned edit scheduling does not settle Python_RS pre-attachment order.
- Checked named mappings, direct callers, null-only exclusions and
  injected bytecode. In `Client.processServerPackets` (`client.jz(Ldo;B)Z`),
  add 4 and delete 15 reach `Client.processZoneOperation` (`ff.dy(Ljc;B)V`)
  at bytecode offsets 16648 and 5429 respectively. The pending spawn
  uses plane, tile and layer 2 for shape 10. After model readiness,
  `WorldView.addPendingSpawnToScene` (`no.ej`) selects
  `ObjectComposition.getModel` (`oa.aq`, call at 1956) or constructs
  `DynamicObject` (`dc`, 2003) before `Scene.addGameObject` (`eu.bf`, 2036).
  This live path need not repeat clean scene lighting before bridge linking.
  Browser suppression before lighting and another lighting pass on additions
  make a whole browser rebuild only one of the two required comparisons.
- `Scene.addGameObjectInternal` (`eu.bg`) and `Scene.removeGameObject`
  (`eu.bu(Lfp;)V`) invalidate zones at 987 and 199. The enabled GPU plugin
  coalesces dirty 8×8 zones and frees, maps, uploads and unmaps on rebuild
  after the client tick. Active `DynamicObject.getModelZbuf` (`dc.ls()Lfq;`)
  can return null at 10. Include dynamic drawing alongside static upload
  for fire. This is a source expectation. No live RuneLite GPU capture ran.

### Reproduction and observations

Use isolated saves, a local cache-backed server, the welcome login harness
and fresh Chromium contexts. Use the root world and target
(3222,3218,0), square 12850, local (22,18), full zone origin (3216,3216).
Set a layer-2 edit before login. Decode the real replay as usual, including
op flags 31. For the controlled orders wait up to 300 × 10 ms at scene
startup for the replay and defer only the first matching
renderer add callback in `OsrsClient.onLocAddChange` until immediately
before or after [setMapManager](../../web/render/WebGLOsrsRenderer.js)
in [scene.js](../../web/scene.js). The target packets decoded before
attachment in the controlled runs. Do not infer the natural frequency of either order.

The scratch HTTP response probes recorded page time, slot contents,
placement revision, reload version, group, batch, worker ordinal and message,
reply, validity, discard, preparation, tagging, installation after
`MapManager.addMap` and changes at the following scene draw marker.
Require a ready, unmasked, visible target outside the hold path. A marker
deduplicated by revision, version and fire frame cannot distinguish two
identical publications. Check the displayed scene and pick independently.

Linux, CPython 3.12.16, Node 24.24.0, headless Chromium 149.0.7827.0,
ANGLE Vulkan SwiftShader WebGL2, 1000×640, smoothing off, multi-draw
available. In the first run Auto gave effective distance/LOD 20/20,
two workers and requested MSAA 0. Visit order was flowerbed before,
flowerbed after, fire before, fire after. First login and returning visits
differ, including actors and Welcome. These are functional observations.

| Auto visit | First stream, tagged batch, stream retry on worker 1 | Install times → first eligible draw, page ms | Later messages in revision order |
|---|---|---|---|
| 2732 before | 16, 52, 53 | 6507, 7245 → 7752 | 238, 242, 244, 247 |
| 2732 after | 15 only | 6154 → 7408 | 216, 230, 231, 234 |
| 5249 before | 15, 50, 53 | 7268, 7994 → 9226 | Left before expiry |
| 5249 after | 15 only | 5166 → 6840 | 404 at expiry |

Each before visit scheduled one 25 ms flush. In
[scheduleLocReload](../../web/render/render/locs2.js) the closure captured
an absent manager. At flush the batch callback was attached but the
closure still cleared the group. The first stream had captured that
group. Its worker reply arrived, failed the group check in
[buildMap](../../web/render/render/streaming2.js) and was discarded
without a worker abort. Grid refresh retried. The sorted, tagged batch
bypassed ordinary preparation and installed first. The stream retry
then installed after six preparation visits. Both had revision/version
1/1 and 24 selector reads. After attachment an absent, unprepared
square instead relied on its initial stream. No flush ran for that add.

**Flowerbed.** Each Auto flowerbed visit began with `61 80 ac 0a 62 28`. Repeating
that add caused no new revision or load. Replacement 1187
(`61 80 a3 04 62 2a`), delete (`2a 9e`), re-add 2732 and delete
(`28 9e`) produced revisions 2–5. Each installed once through the
resident loc path with a following eligible draw. IDs and packed type/rotation
were 2732/10 → 1187/138 → empty → 2732/10 → empty. Collision at the
sampled tile remained zero. The visible flowerbed had no loc hit.
Packed 2/6 file 2732 starts with opcode 19 set to zero and supplies
no name or actions. This agrees with the interaction filter. Replacement
1187 returned a ray hit and the displayed menu offered Examine Flower.

**Fire.** A separate local native protocol session used logs 1511 on
tinderbox 590 through inventory interface 149, slots 0 and 1. At tick 93
the previous flowerbed was already deleted and the occupied tile had 0x80000
(NPC blocking only). At 102 the log was consumed, the tool remained and
5249 had 200 ticks left. The igniter disconnected. Both observer logins
replayed `61 80 81 14 62 29`, type/rotation 74, without a separate loc
animation packet. All five frame indices occurred in each visit. Both
ray hits identified 5249 and both menus showed Examine Fire. Tick 302
delivered `29 9e`. Revision 2 installed empty at 101488 ms and drew at
101558. One ground item 592 was due to despawn at tick 502 and absent
when checked at 503. This exercises the server producer and browser
observer, separately from a native graphics comparison.

For each of these four initial edits, the probe moved the observer to (3220,3218),
checked the scene, scanned `tileAt` and left-clicked (545,300). All four
sent the intended walk and reached (3222,3218) on the server. These were
settled interactions. They do not identify the first interactive frame.

### High and interruption controls

On a second server the browser requested High, distance 25 and a
240 FPS cap. Observed settings included DPR 1,
974×640 initial drawing buffer, MSAA 4, effective distance/LOD 25/23
and three workers. The target used worker 2 (one-based). Every controlled
before visit again discarded the initial stream, then installed the batch
and the retry. The old square reached the replacement release callback.
This time the first eligible draw preceded the second install.

| Visit in order | Messages | Install frames | First eligible draw frame | NPC type counts per dispatch |
|---|---|---|---|---|
| Fire before | 10, 48, 51 | 265, 290 | 281 | 14, 0, 14 |
| Fire after | 10 | 172 | 206 | 14 |
| Flowerbed before | 10, 49, 50 | 251, 275 | 266 | 13, 0, 14 |
| Flowerbed after | 9 | 228 | 243 | 13 |

SHA-256 matched across all three installed products for each ID on the
four `nativeScenery` arrays below. Prefixes identify the comparisons.
These are CPU inputs to publication. The before jobs had pending-change
flags true, true, false and 0, 0, 17 loaded texture IDs. Identical
scenery does not imply identical complete jobs, actor readiness, fire
phase or GPU output. The second server lit the fire at tick 12. After
replacement by the flowerbed at 78, the server still had 2732 and no
ashes at 213, past the original deadline of 212.

| ID | Vertices | Indices | Face bias | Model texture data |
|---|---|---|---|---|
| 5249 | `c97c567afeacba6a` | `577cd3ba3acb9742` | `c56350eb19bd3408` | `f7e6342d58c5d553` |
| 2732 | `945a046f733d22dd` | `d1fc92bd945f5447` | `72a2b1d26f6807dd` | `f0f3a90842eeb3ae` |

The next visits varied when a **synthetic** 1187 replacement entered
`OsrsClient.onLocAddChange`. Keep these separate from server packets.

| Arrival | Observed ownership and result |
|---|---|
| 25 ms timer after initial 2732 send | Message 10 returned obsolete. Only 49 installed 1187 at 2/2, frame 210, eligible draw 225. |
| Microtask during first preparation | Message 10 had five pending buffers at discard. Only 48 installed 1187 at 2/2, frame 219, eligible draw 240. The disposal call path is known. Actual GPU reclamation is unmeasured. |
| Ungated login, then two changes in one turn | The real replay arrived **after** attachment and the revision-0 send. Discarding 8 and installing 48 at revision 1 was necessary. Resident 1187 then 2732 coalesced to message 140, revision 3 only. |
| Same resident reversal 80 ms apart | Revision 4 sent 143. The successor aborted it and the cancelled reply was acknowledged. Message 144 installed revision 5, frame 413, eligible draw 414. |
| Controlled failure 75 ms after requesting 1187 | Dispatched an error event to the target worker during message 146. Revision 6 failed, its identical replay made no request and the revision-7 delete failed before send. Both active and batch maps drained to zero. Installed revision 5 still contained 2732. NPC pose warnings also occurred. |

[The pool](../../web/game/worker/RenderDataWorkerPool.js) terminates the
worker and rejects outstanding requests. Its descriptor keeps the failure.
The next pinned request rejects immediately. Clearing the current group
and ending the batch in `queueLoadMap` cannot bring the resident index
up to date. This fault was injected. Its occurrence rate in play is unknown.

### Interaction and server replay under High

Both controlled High flowerbed walks and the after-attachment fire walk succeeded.
The before-attachment fire gave a ray hit and Examine Fire, but the
subsequent ground click sent no walk and the observer stayed at (3220,3218).
The hover choice at that click is unknown. In a fresh repeat both fire
walks succeeded with Walk here verified over the requested tile. Sampling
the actual overlay separated the Examine target from the ground tile
behind the fire. Adding an install serial to the draw marker showed first
and second installs at frames 362 and 389, with eligible draws at 11498
and 12928 page ms respectively. The missed walk remains unexplained.

On a fresh server after attachment, a native log-on-fire action
from (3221,3218) used `oploct` with inventory slot 0. At tick 50, delete
`29 9e` and add `61 80 07 c3 62 29` arrived together. Campfire 49927
had 102 ticks left. Revisions 2 and 3 coalesced into message 166.
Frame 478 installed 3/3 and 479 drew it. Raycast and menu identified
Forester's Campfire with Tend-to, Check, Rest and Examine. Message 177
then installed a server replacement of 2732 at revision 4.

The probe repeated the controlled worker error on **server-sent** edits.
After the 1187 add dispatched message 181, the probe terminated its worker through
the error callback. Replaying the packet did not reschedule. At tick 70
the server and desired placement agreed on 1187 but the resident index
still held 2732 at 4/4. The screenshot showed the blue flowerbed and a
loading message. The 1187 ray test returned no point. Following deletion,
the server had removed 1187. At tick 75 the renderer wanted revision 6
and the installed square still held revision 4. No active or pending reload batch remained. This
establishes stale residency during the observation window. It does not
establish that the stale view was interactive or how long it persisted.

### Clean reconstruction

Using the packed cache endpoint and `renderDataWorker.load("map", …)`,
the loader probe used all four planes, level 0, fixed neighbours,
smoothing off, no NPC models,
128×128 textures and one-based texture layers as in
[initTextures](../../web/render/render/textures/setup.js). It ran with
empty selectors and again with the repeat fire visit's scenery variables.
Each sequence started with a cold loc-only load. Each partial result
was compared with a whole build after resetting worker state.
Node had no IndexedDB. The inputs were empty, unchanged, 2732,
duplicate, 1187, 5249, a 5249 removal override and restored empty input.
These are isolated loader inputs, independent of server history.

All 16 comparisons matched the four scenery arrays, ranges, animation
tracks, tile loc offsets, IDs, rotations, collision data and minimap icons.
The two fixture hashes also matched High in both orders. Fire track 475
had five 120 ms frames and loop start 0. The deletion reported an
unmatched removal against the empty base. Restored whole output matched
blank across the compared fields. Loc-only returned four minimap scenery
layers versus one for the whole build, as selected by `loadMinimapData`.
The shared floor 0 layer matched with the live selectors.

**Item support differs away from the edit.** In all eight live-selector
comparisons, plane 1 at local (9,17), (9,18), (13,16) had whole heights
128, 128, 144 versus loc-only 0, 0, 0. A separate browser visit verified
that these installed values fell to zero after replacing the ground-floor
flowerbed with 1187 and stayed zero after deletion. IDs 6910, 375 and
5618 remained indexed. Their packed types support items, have Open and
no sequence. [isDoorLocType](../../web/render/loc/SceneLocs.js) includes
them. [extractSceneModels](../../web/render/loader/SdMapDataLoader.js)
starts new height arrays and skips that group on loc-only work.
[refreshLocSceneMetadata](../../web/render/WebGLMapSquare.js) replaces
the height arrays even while door geometry stays resident. Ground-item
drawing in `scene.js` adds the sampled height divided by 128. The control
tile itself remained zero. See the [automated edit capture](#automated-edit-capture) for the
separate return with ground items.

### Automated edit capture

For the original 33 visits use the [Windows command](../../README.md#diagnostics)
without an option. The [runner](../../tools/scene_probe.py)
validates the local cache, shares the verification browser lock and starts
one temporary loopback world with isolated characters, prices and key.
Each visit starts a fresh profile. The [browser driver](../../tools/scene_browser.py)
connects through that profile's transient loopback DevTools endpoint.
The [response hooks](../../tools/scene_hooks.py) build on the welcome test
and the stock browser collector. They change only diagnostic responses.
The normal launchers and `browser_probe.py --scenario edits` stay manual.

| Part | Independent observations in order |
|---|---|
| Pilot | Flowerbed then real fire, each immediately before and after manager attachment. Stop on a flagged pilot and preserve the partial archive. |
| Series | For each ID, two unchanged before visits then five alternating before/after pairs, reversing the order on even pairs. Keep the pilot separate. |
| Extra | Newer client edit during build and prepared upload, controlled worker error during replacement, upper-floor logs over three furniture tiles, natural fire and ash expiry. The error event exercises the handler. It does not measure spontaneous loss. |

For targeted repeats append `--only pilot`, `--only series` or `--only extra`.
Keep runs separate. Check the manifest for order, platform, commit, completion
and flags. In each visit use `visit.json` for location packets, walks, server
actions, selected menus, time origin, focus and installation serials.
Packet timestamps use DevTools monotonic milliseconds. Hook events use
milliseconds from the page origin. Server actions use wall milliseconds and
game ticks. Do not subtract times across these clocks without alignment.
Correlate using packet order, tile, revision, serial and eligible draw.
Use the compact collector report for gaps and job ownership, the frame
window for early and settled samples and PNGs for visible state. The
diagnostic extends the frame ring to 120,000. Full reports stay local.

The probe uses the production tree of
[6a53ff3f](https://github.com/MouldyToast/Python_RS/tree/6a53ff3fb9cb81a4448c68d1fcf19e91b1369054).
The [TSPS refresh](https://github.com/RSPSApp/tsps/compare/b27c2a98e54bced27630afde365859e2ee26f30b...19e73a3b5553e5ab32c9f5c70ba0a3d3dceccc06)
through `19e73a3b5553e5ab32c9f5c70ba0a3d3dceccc06` changed no `client/` files.

In the software driver check on the same web tree, all four pilot
visits had a final report, zero collector errors or dropped events and
a matching walk request and server position. Both before visits installed
revision 1 twice, both after visits once. Separately, firing the worker
error in a microtask just after dispatch left installed revision 1 at
desired revision 3 after deletion. The controlled error followed a send
on worker 2 with no successful reply. A completed capture can contain a
reproduced defect. These checks establish collection on Linux Chromium
149 with SwiftShader only.

For the furniture visit, [visible zones](../../engine/process/player_zone_update_processor.py)
are limited to the observer's current plane. Waiting upstairs for a
ground-floor replacement timed out. The corrected visit places three
ordinary logs on plane 1, returns to plane 0, waits for subscription to
zone (402,402,0), applies the edits and revisits the same furniture.
The initial upstairs screenshot shows logs above the chest near the
bottom centre. They are no longer visible there on return. The three
heights were 128, 128, 144 at revision 1, already zero after downstairs
replay at revision 3 with 2732 still installed, and zero after replacement
and removal at 4 and 5. Do not attribute this change solely to 1187 or
infer item deletion from pixels. Check item delivery, occlusion and
matched native output separately.

This run automates the two primary edit controls and selected interruptions.
Review actual GPU, flags, interaction, actors, timing and installation results
before treating any pair as matched. Keep uninstrumented, native GPU,
separate server timing, remaining fixtures and presentation checks open.
A missing walk or incomplete run is evidence. Retain it for diagnosis.

### Windows edit capture

**The duplicate install reproduced on the owner's RTX 3060 Ti.** In the
28 primary visits (four pilots, four same-order controls, twenty paired
visits), all 16 before-attachment deliveries installed revision 1 twice.
All 12 after-attachment deliveries installed it once. The comparison
forces both orders on one build. It cannot establish their frequency
during normal play or the savings of a future change.

- Owner archive `scene-0B-20261230-141022.zip`, SHA-256
  `a5e722e1f6164dfadd3db8cee15dc1b1f4b3c2ed359f1b0c9cda11d410f67bd1`,
  [capture commit](https://github.com/MouldyToast/Python_RS/tree/7820ddea1521769e4604139990a343cc9f0994f4)
  `7820ddea1521769e4604139990a343cc9f0994f4`. TSPS through
  [5657cab7](https://github.com/RSPSApp/tsps/compare/19e73a3b5553e5ab32c9f5c70ba0a3d3dceccc06...5657cab769ac3251ede84d4e3b4941892d85f55c)
  changed no further `client/` files. Revision 243, all five cache 2796
  reference hashes matched, Windows 11 build 26300, CPython 3.15.2
  free-threaded, GIL off, 12 logical CPUs. Four automatic world workers,
  two asset workers and three browser workers.
- Edge 159.0.4402.78, ANGLE D3D11, NVIDIA driver 32.0.16.2147. High,
  limit 240, DPR and resolution scale 1, viewport 1000×640, initial buffer
  974×640, 4 samples, multi-draw available, smoothing off. Requested and
  effective distance 25, LOD 23. Initial camera [256,244,981], plane 0,
  four required squares (49–50 in both axes). One running world with
  fresh saves and profiles. First eligible draws had different NPC counts
  and fire phases. Actor parity and physical presentation are unverified.
- All 201 entries passed the ZIP integrity check, including 101 readable
  PNGs. All 33 distinct page reports were final. Across 160,119 frame
  records there were no reported drops, lost frames, missing terminals,
  sequence gaps, open jobs, collector errors or page exceptions. Across
  target-square events, 100 sends reconcile to 99 replies and the single
  injected worker failure. Of 18 discards, 16 were before-attachment
  visits and two were interruptions. No target worker abort was logged.
- During visits 05–06 the owner reported zero-byte HTTP handshake errors.
  A local websockets 16 control reproduced the same exception by opening
  and closing a second empty connection while the collector completed
  both batches. This does not identify the Windows peer. No evidence of
  lost collector data in either report. Terminal logging overhead is unknown.

#### Paired initial draw timings

Use `visit.json` → `observed.events` in each numbered directory. From the
controlled renderer callback (`deliver`) to the first ready, unmasked
visible-square `draw` with the target, subtract rounded page timestamps
in milliseconds. Each side is one visit. Positive deltas mean longer
before attachment. Percentages divide by the after time.

| Fixture and pair | Before visit / ms | After visit / ms | Difference ms | Difference % |
|---|---:|---:|---:|---:|
| Flowerbed 1 | 07 / 3750 | 08 / 3372 | +378 | +11.21 |
| Flowerbed 2 | 10 / 3680 | 09 / 2995 | +685 | +22.87 |
| Flowerbed 3 | 11 / 3562 | 12 / 3025 | +537 | +17.75 |
| Flowerbed 4 | 14 / 3640 | 13 / 2965 | +675 | +22.77 |
| Flowerbed 5 | 15 / 3651 | 16 / 3069 | +582 | +18.96 |
| Fire 1 | 19 / 3563 | 20 / 3100 | +463 | +14.94 |
| Fire 2 | 22 / 3699 | 21 / 2921 | +778 | +26.63 |
| Fire 3 | 23 / 3672 | 24 / 2892 | +780 | +26.97 |
| Fire 4 | 26 / 3556 | 25 / 3362 | +194 | +5.77 |
| Fire 5 | 27 / 3746 | 28 / 3022 | +724 | +23.96 |

Exclude both members of flowerbed pairs 1 and 2 for whole-visit
comparisons. Visit 07 lost focus before delivery through the settled
window. Visit 09 lost focus twice during settling, after its initial draw.
Keeping 09 strictly for that earlier endpoint gives four pairs and a
median +628.5 ms. Visit 06 blurred only after both frame windows, during
interaction. Before-order repeats 05/06 took 3448/3728 ms (+280 ms,
+8.12%) and 17/18 took 3520/3631 ms (+111 ms, +3.15%). Do not promote
a pilot or a repeat into a missing pair.

| Fully focused pairs | Before median (min–max) ms | After median (min–max) ms | Median paired delta (min–max) ms | Median paired % | IQR before / after / delta ms |
|---|---|---|---|---:|---|
| Flowerbed, 3 | 3640 (3562–3651) | 3025 (2965–3069) | +582 (537–675) | +18.96 | 44.5 / 52 / 69 |
| Fire, 5 | 3672 (3556–3746) | 3022 (2892–3362) | +724 (194–780) | +23.96 | 136 / 179 / 315 |

Use inclusive quartiles. Compute differences within pairs before taking
medians. These results are directional. Five pairs cannot establish a tail.
Only visit 03 drew serial 1 before serial 2 among the 16 duplicate installs.
Each before case sent three initial target jobs, discarded the original,
installed the tagged batch, then installed the retry. All four hashed
scenery arrays matched across both publications and orders within each ID.
That does not establish equality of the entire build or isolate GPU cost.

For each focused pair, count draws in the first 3 s from the
`checks.first.t` sample and 10 s from `checks.early.t`. Use
`frame-window.json` and skip the first interval in each window. The start
is sampled after the first eligible draw. Report medians of per-visit
rates, spacing percentiles (nearest rank) and median CPU submission.
The maximum is the worst spacing across visits. Group by order across
the same eight pairs for pacing only.

| Order / window | Draws/s | Spacing p50 / p95 / p99 / max ms | CPU ms |
|---|---:|---|---:|
| Before, early | 138.5 | 6.945 / 7.022 / 13.860 / 90.34 | 1.038 |
| After, early | 138.2 | 6.945 / 7.020 / 13.855 / 104.16 | 1.070 |
| Before, settled | 144.0 | 6.945 / 7.035 / 7.070 / 7.28 | 0.662 |
| After, settled | 144.0 | 6.945 / 7.035 / 7.070 / 13.86 | 0.658 |

No held frames in those windows. All 72 held samples in the archive
occurred in visit 32, in three holds up to 511.99 ms. Display refresh,
missed refresh counts, GPU execution and first presented interactive
frame remain unknown. Keep instrumented submission rates separate from
display FPS.

#### Interaction and interruptions

- Every pre-click hover offered Walk here at (3222,3218), every outbound
  walk used that target and every server sample reached (3222,3218,0).
  These are settled interactions. The earlier software miss did not recur.
  For 31 the walk precedes failure. It says nothing about recovery.
- In the 14 primary flowerbed visits a second 2732 packet produced no
  new revision. Rotation-2 replacement 1187 and deletion drew revisions
  2 and 3. In pilot 01 the helper found no exposed replacement point, so
  it never right-clicked. The other 13 sampled menus offered Examine
  Flower. No 2732 point means no direct right-click check of that
  non-interactive model.
- Across 15 fire visits including expiry, all five animation indices
  occurred and all initial test rays hit 5249. Thirteen menus included
  Examine Fire. Visits 03 and 19 showed only Walk here and Cancel in
  both the menu data and `target.png`. Both used (586,241). Visits 17
  and 28 succeeded there. All four had focus. The test waits 450 ms
  after moving to a point before issuing the click. The chosen hit is
  not necessarily the hit used for the menu.
- In 29 a newer client edit arrived 30 ms after dispatch. In 30 it
  interrupted preparation with five buffers pending. Both discarded the
  old product and installed only 1187 at revision 2. These injections
  left server location 2732 in place.
- In 31 the injected failure on worker 2 message 154 rejected revision 2.
  Replaying 1187 did not resend. Revision 3 failed before a worker send.
  The server deleted the object at tick 1900. The unmasked browser still
  showed the blue flowers in `deleted.png` with serial 1, desired revision 3
  and no active loads or pending batches. This demonstrates stale residency
  under controlled failure, not spontaneous failure frequency.
- In 32, `upstairs-before.png` shows logs over the chest. In
  `upstairs-after.png` they are absent from that position. The three
  surface heights fell from 128/128/144 to 0/0/0 on the downstairs
  replay at revision 3, before the replacement at 4. They stayed zero
  through deletion at 5 and the return. The capture does not distinguish
  item loss from a change in elevation or occlusion.
- In 33 the real fire replayed with 199 ticks left at tick 1999.
  The `29 9e` delete reached an eligible empty draw 535 ms after decode.
  One ash stack was present at 2198, due at 2398 and gone at 2404,
  consistent with `expiry.png` and `after-ash.png`.

#### Separate fire ray control

On the unchanged web tree in Linux Chromium 149 with SwiftShader and
cache 2796, repeat both controlled fire visits with the same viewport,
camera and observer at (3220,3218,0). After settling, sample
[testLocsAt and testLocAnimation](../../tests/test_web_welcome_login.py)
on animation callbacks for 6.2 s per order. Keep samples where the
animation index agrees before and after the ray checks. The first-hit
test requires 5249 at (3222,3218). Counts in index order 0–4 were
20/22/21/22/19 before and 20/20/20/18/18 after.

- At (586,241) only indices 3 and 4 hit the fire in either order
  (77 of 200 samples). At (584,263) all 200 hit.
- Alternate those two coordinates six times per visit. Move, wait 450 ms,
  right-click, read the overlay after 600 ms, dismiss and wait 180 ms.
  Examine Fire appeared 2/6 before and 3/6 after at the first coordinate,
  6/6 in each order at the second. These two diagnostic visits replaced
  the walk with ray sampling. Exclude them from Windows and walk totals.
- [SceneRaycaster](../../web/game/scene/SceneRaycaster.js) resolves
  animated mesh keys by frame. [checkInteractions](../../web/render/render/interact/check.js)
  consumes the pending input, casts again and builds the menu from those
  hits. One pointer-down sample with no 5249 produced a later menu with
  Examine Fire. The event listener alone cannot identify the consumed
  pose. Animation makes a stale test coordinate plausible. The two
  original Windows misses lack consumption traces. The [new sample](#windows-follow-up-results)
  covers both points independently.

### Focused Windows follow-up

The original [PowerShell procedure](../../README.md#diagnostics) used
`--only followup` at `a66af522`. Keep the original 33 visits intact. Use a fresh
profile each time, including the second login to the one recovery
account. Check the commit, actual GPU, dimensions, focus, scene and
actor settings, event loss and every flag before using a measurement.
Compare controls across sessions before pooling any timings.

| Visits | Question and evidence |
|---|---|
| 01–06 | Two unchanged flowerbed visits then before/after and after/before. Replace only the comparisons affected by focus in 06, 07 and 09 of the original archive. The diagnostic JS responses for these controls are unchanged. |
| 07–08 | Real fire before and after attachment. Keep the initial menu and walk. Between them sample (586,241) then (584,263) from (3220,3218,0) through five poses. Include every attempt, not just a successful menu. |
| 09–10 | Fail the replacement worker, replay, delete, travel to (3212,3428,0) and back. Allow eight seconds at each stop. Close the browser and sign back in to the saved character with a fresh profile, dismiss Welcome and walk to the deleted tile. No new placement on return. |
| 11 | Compare upstairs server UIDs, WebSocket snapshot, store and submitted mesh heights before and after the downstairs edits. |

`manifest.json` counts empty connection closes during HTTP request-line
parsing. The scoped log filter was checked with a working WebSocket
alongside a connection closed without sending a byte. Partial requests
and unrelated exceptions still log. `Recorded` means a visit ended
without a built-in flag. It is not a correctness verdict.

#### Fire selection and submission

On the production web tree at
[fab3f6b2](https://github.com/MouldyToast/Python_RS/tree/fab3f6b236e284417afa8cf52e361c3a1070e520),
[scene.js](../../web/scene.js) calls `updateAnimatedLocs` immediately
before `checkFrameInteractions`. The [click](../../web/render/render/interact/check.js)
consumes the pending input and casts a new ray. The
[raycaster](../../web/game/scene/SceneRaycaster.js) selects candidates
and animation keys synchronously, can wait for model promises and
rejects deleted squares. A stale click can also fail currency checks
before the menu opens. A hover uses resident meshes. At the same
[TSPS pin](https://github.com/RSPSApp/tsps/tree/5657cab769ac3251ede84d4e3b4941892d85f55c/client),
`render/render/interact/check.ts` casts from the anchor using the raw
plane. `game/scene/SceneRaycaster.ts` resolves the current ordinary
sequence frame in `getLocModelMesh`. Neither hover nor the browser's
clean reconstruction establishes live native click parity.

Rechecked the named, mapped and direct client callbacks, null-only
exclusions and injected 1.13.10 bytecode against the [0A pins](webgl-controls.md#fixed-inputs).
For a live dynamic object, distinguish these GPU paths.

- Without render threads, `Scene.drawDynamicTileObject`
  (`eu.cy(Lfx;Ldc;Lnet/runelite/api/TileObject;IIIIJ)V`) invokes
  `drawDynamic` at offset 122 then `Client.checkClickbox`
  (`client.ot(Lfx;Lfx;Lfq;IIIIJ)V`) at 147 with the same model.
- With render threads, the queue call at 51 leads to
  `RuneLiteDynamicObjectRenderThread.renderTask` (`rl23.az(ILrl21;Lrl22;)V`)
  and dynamic submission at 107. Separately,
  `Scene.checkRenderableClickbox` (`eu.gj(Lfx;Lfx;Ler;IIIIJ)V`) obtains
  `DynamicObject.getModelWithContext` (`dc.qa(Lrl21;)Lfq;`) at 80 and
  calls the click check at 146. Do not assume a shared model instance.
- The click check uses model bounds and either box or face testing
  before `Client.addViewportEntityTag` (`client.yf(JI)V`, offsets 351
  and 1026). RuneLite GPU 1.13.10 `GpuPlugin.java:1215` handles
  submission separately, including callback filtering and buffer
  availability. A tag alone cannot prove a visible draw. Keep the
  [live mutation and clean build](#reproduction-and-observations)
  comparison and native display check separate.

For each entry in `visit.json` → `fireClicks`, compare `aim`, `pointer`,
`consume` (point, ray, plane, serial, revision and previous eligible
draw), `pose` (sequence, index, shape, rotation), `fireDraw` (serial,
index, first byte, opaque index count), `localPose`, `draw`, `hits`,
`entries` and the open `menu`. The probe adjusts the next aim by the
last observed pose advance and stops at five distinct traced phases
or 15 attempts per point. Animation never pauses. The PNG shows the
later overlay, not necessarily the clicked pose. The optional asynchronous
WebGL2 elapsed query starts after the interaction check and ends after
`finishSceneFrame`. It excludes earlier setup and the following minimap.
Use only available, non-disjoint results in ns. All other statuses
are unknown. Neither this interval nor the draw marker proves physical
presentation. Exclude these visits from paired timing.

#### Software follow-up results

These targeted checks used Linux Chromium 149 SwiftShader, High, cache
2796 and the production web tree shared by the owner capture and
`fab3f6b236e284417afa8cf52e361c3a1070e520`.
The local runner evolved across three targeted captures. Their JSON
and the projected recovery trace are preserved separately in
`Python_RS-0B-Linux-evidence-fab3f6b2.zip` (SHA-256
`52aafc1ea9dee3e021a4a8fac3329ae2acdcfefc2573d218096d0b6014283b61`).
Use the six-digit suffix of each capture as its directory. All three
archives passed integrity checks. The original owner ZIP remains the
hardware control.

| Software trace | Scope | Edge hits | Centre hits | Pointer pose differed from selection |
|---|---|---:|---:|---:|
| `145415.zip` visit 1 | Before | 3/7 | 6/6 | 7/13 |
| `145415.zip` visit 2 | After, edge missed indices 1 and 3 | 6/15 | 14/14 | 21/29 |
| `145559.zip` visit 1 | After, adjusted aim | 2/5 | 5/5 | 5/10 |

Across these **52 attempts** the raycast pose matched the same frame's
opaque fire submission (210 indices), the local player reached the draw
path and the menu agreed with the hit. The edge hit only on indices 3
and 4. The centre hit on every index. This reproduces a way to lose
Examine Fire between point selection and a later click. The two old
Windows clicks lack that trace and remain unattributed. All 52 software
queries timed out. No GPU duration inferred. Earlier `145015.zip` visits
1 and 5 predated the submission hook and are excluded from these totals.

**Recovery.** In `145015.zip` visits 2–3, after the forced error on
worker 2, message 170, revision 2 failed. Delete, departure and return
failed at revisions 3, 4 and 5 without another target send. The server
confirmed both destinations. The browser retained serial 1, revision 1,
ID 2732. The away screenshot still showed the old scene with a loading
message. The fresh profile received Welcome on the same account,
installed an empty tile and completed the walk. This does not establish
recovery within the failed pool or a same-profile reconnect.

[Worker affinity](../../web/game/worker/RenderDataWorkerPool.js) maps
(50,50), (50,53) and (49,54) to slot 1 of three. A stopped worker
immediately rejects later requests. In the full local trace 27 map
requests reached terminals. The collector labelled 20 sends, 19 replies
and one worker loss as map work. [Later checks](#worker-loss-and-job-attribution)
found a correlation error in this diagnostic. The seven remaining queue
entries were six for (50,53) and one for (49,54). All seven parents ended deferred. The
[collector](../../tools/browser_probe.mjs) records a queue before
`request`, while [openJobs](../../tools/browser_report.py) needs a
closing event. These seven have no send or queue end. Do not count
them as seven running workers or clear the flag. The follow-up retains
the relevant IDs and terminals as `recoveryJobs`.

**Upstairs.** In `145015.zip` visit 4, [browser ticks](../../net/browser_server.py)
carried the same three log IDs on both visits upstairs. The
[store](../../web/game/data/ground/GroundItemStore.js) held each UID
at count one. At frames 712 and 967, serials 1 and 4 respectively, all
three reached the opaque mesh path with unchanged counts. Heights
128/128/144 became 0/0/0. The submitted vertical offsets fell from
5/5/5.125 to 4/4/4, consistent with the [loader comparison](#reproduction-and-observations).
The logs disappeared from the top of the chest without being removed.
Exact pixel occlusion and native output remain unverified. Compare
`actions[].logs`, `logSnapshots`, `checks.*.items.stacks` and `draws`
by UID. Require the stored draw frame and serial to match the check.

#### Windows follow-up results

**All 11 visits completed.** Keep `scene-0B-20261230-165146.zip`
(SHA-256 `673ca1de1da4b29f88d3280dc3f2214da6473222a1714f7b9f794f7312295d3f`)
beside the [33-visit baseline](#windows-edit-capture). Its manifest and
all 11 compact reports identify
[a66af522deae61b652e340b8d681b4f4364d9ee6](https://github.com/MouldyToast/Python_RS/tree/a66af522deae61b652e340b8d681b4f4364d9ee6).
The eight commits since the 0A input at `6b8bca7e` leave production
unchanged, including the web tree.
The injected client digest, bundle verification, GPU checksums, dat2 and
five reference tables agree with [0A](webgl-controls.md#fixed-inputs).
[TSPS main](https://github.com/RSPSApp/tsps/tree/2a14c28c153ee491496282c03abf97ea5702e3f2/client)
at `2a14c28c153ee491496282c03abf97ea5702e3f2` is 304 commits beyond
0A, 12 changed client paths. Since `5657cab7` only widget input and its
test changed in the client. The A–C placement and loader comparison
still applies. TSPS `RenderDataWorkerPool.runSquare` still serialises
by square and favours prior owners. Keep the [different worker affinity
rules](../reference/webgl-scene.md#f--workers-records-and-session-lifetime)
separate when interpreting failures.

- Verified 94 ZIP members including 60 decodable 1000×640 PNGs. Replayed
  `schedule("followup")` and `quality` on the matching directories.
  Same Windows build, Edge version, driver, graphics settings, camera,
  grid, Python, GIL, core and worker counts as the original capture.
  High, 240 cap, 974×640, DPR 1, four samples, multi-draw, distance 25,
  LOD 23. Each profile reported zero initial storage usage.
- 11 distinct final reports, 52,218 frame records, five empty handshake
  closes. No lost focus, reported drops, trace or frame loss, sequence
  gaps, open requests, open holds or page exceptions. Visit 09 alone
  flagged seven open jobs. See [job attribution](#worker-loss-and-job-attribution).
  The independent square hooks recorded 38 sends, 37 replies and one
  injected failure, six discards, five replacement releases, 31 installs
  and no target abort. All 11 settled walks sent (3222,3218) and reached
  that tile on plane 0. Visit 09 walked **before** the fault.
- Visits 01–08 again show two revision-1 installs in all five before
  cases and one in all three after cases. Each before case discarded
  the first stream, installed the tagged batch, then the retry. Only
  serial 2 reached the first eligible draw in those five. The four CPU
  hashes agree across orders and with the [software controls](#high-and-interruption-controls).
  Visit 10's separate discard followed a genuine revision change.

**Flowerbed timing.** Rechecked the eight instrumented JS responses
per order against `7820ddea`. They were identical for these six controls.
Use the [original endpoint and window rules](#paired-initial-draw-timings).
Times below are page ms. NPC counts are the draw marker's collection
sizes. They do not count visible poses.

| Series | Before visit / ms / NPCs | Comparison visit / ms / NPCs | Difference ms | Difference % |
|---|---|---|---:|---:|
| A/A, second minus first | 01 / 3860 / 22 | 02 before / 3440 / 23 | −420 | −10.88 |
| Pair 1 | 03 / 3554 / 24 | 04 after / 3035 / 24 | +519 | +17.10 |
| Pair 2, after first | 06 / 3698 / 26 | 05 after / 2944 / 23 | +754 | +25.61 |

The two new paired differences have median +636.5 ms (+21.36%),
range +519 to +754 ms and inclusive IQR 117.5 ms. Before median 3626 ms
(IQR 72), after 2989.5 ms (IQR 45.5). Both after times fall close
to the initial focused range of 2965–3069 ms. The unchanged repeat
moved farther than the original +280 ms and in the opposite direction.
Keep the two series distinct. As a sensitivity check only, substituting
these two pairs for the two focus-affected pairs gives the following
five focused comparisons across sessions.

| Endpoint | Median | Min–max | Inclusive IQR |
|---|---:|---:|---:|
| Before | 3640 ms | 3554–3698 | 89 ms |
| After | 3025 ms | 2944–3069 | 70 ms |
| Within-pair difference | +582 ms | +519–754 | 138 ms |
| Within-pair percentage | +18.96% | +17.10–25.61% | 5.01 points |

The median difference is unchanged from the original three focused pairs.
This supports the direction only. The actor populations differ, the
sample is small and the comparison forces callback order on one build.
It cannot establish a speedup, tail or duplicate-install cost.

| New pairs only | Draws/s | Spacing p50 / p95 / p99 / max ms | CPU median ms |
|---|---:|---|---:|
| Before, early | 139.33 | 6.945 / 7.038 / 13.405 / 83.230 | 1.023 |
| After, early | 139.00 | 6.945 / 7.020 / 10.488 / 76.435 | 1.043 |
| Before, settled | 144.00 | 6.945 / 7.033 / 7.068 / 7.125 | 0.688 |
| After, settled | 143.90 | 6.945 / 7.030 / 7.065 / 13.915 | 0.675 |

No holds in these windows. The original mixed-fixture settled rates were
144.0 in both orders. Actual display cadence, missed refreshes and GPU
time in these windows remain unknown. The six repeated adds had no new
revision or request. All six replacements offered Examine Flower. For
01–06 respectively, 1187 decode to revision-2 draw took
490/514/499/528/484/495 ms and deletion to revision-3 draw took
292/298/299/303/302/302 ms. Collision at the edit remained zero.
No direct 2732 point was found.

**Fire clicks.** Visits 07 and 08 each received `61 80 81 14 62 29`
with 199 ticks remaining. Initial eligible poses were 1 and 3. Both
initial menus offered Examine Fire. In each order, the additional five
attempts at each point consumed poses 0,2,4,3,1. All 20
[selection and submission joins](#fire-selection-and-submission) passed.
Each used sequence 475, shape 10, rotation 1, plane 0, revision 1,
serial 2 before or 1 after. The local player reached the draw path
at (3220,3218,0). The fire submitted 210 opaque indices starting at
byte 1452 × pose, consistent with 70 priority-zero faces and the
121-face stride in model 2260. Each input was consumed one frame after
pointer-down. All retained the pointer pose, unlike 33 of 52 software
attempts where the pose changed.

| Point | Before hits on 5249 | After hits on 5249 | Menu for 5249 |
|---|---:|---:|---|
| Edge (586,241) | 2/5 | 2/5 | Examine only on 3 and 4 |
| Centre (584,263) | 5/5 | 5/5 | Examine on all poses |

All hit decisions agreed with the built entries and active menu.
Visit 08 also hit an NPC behind the edge, so count the target ID and
tile explicitly. This reproduces the Linux pose dependence. The original
03 and 19 did not capture the consumed pose. Their individual causes
remain unknown. Neither the live browser click nor the native
`Scene.drawDynamicTileObject` (`eu.cy`) and `Scene.checkRenderableClickbox`
(`eu.gj`) bytecode checks establish RuneLite pixel or click parity.

All 20 asynchronous queries returned durations without a reported
disjoint. Median (range, IQR) in ms across ten clicks per visit was
0.710 (0.692–1.483, 0.098) before and 0.728 (0.671–0.915, 0.046)
after. Median consume-to-menu-open intervals were 1.595 and 1.585 ms.
These overlapping measurements describe a partial world pass and
a menu callback. Keep them separate from presentation and paired timing.
All 52 Linux queries timed out.

#### Worker loss and job attribution

In 09, worker 2 message 175 (collector slot 1, job 582) failed after
dispatch. Replacement, deletion, departure and return wanted revisions
2–5. The duplicate replacement caused no retry. The last three builds
failed before posting. Server ticks 606 and 620 confirm (3212,3428,0)
and (3220,3218,0). Both travel stills show Lumbridge, blue flowers
and a loading message. One hold lasted 10,000.705 ms across 1,439
held samples. At both checks serial 1 still had revision 1 and 2732,
with no active loads or pending batches. This extends the original 31
and agrees with Linux. Neither check tested input on stale scenery.

Visit 10 reopened the saved account with a fresh profile. After Welcome
login the initial send 8 preceded the replayed delete `2a 9e`. It was
discarded, then message 44 installed an empty revision 1 at frame 360.
Eligible draw 375 followed, and the walk succeeded. There were 374
masked frames. This was a new pool.

**Correction to the earlier job interpretation.** In `09…/visit.json`
group `recoveryJobs` by queue ID and join `parent` to the request terminal.
All 27 requests ended. The seven open jobs were 628, 634, 641, 650,
659, 680 and 709. Six were (50,53), one (49,54), all deferred. Eight
more IDs (608, 636, 643, 652, 661, 682, 711, 715) show a send on slot 0
**after** their parent terminated. These three squares pin to slot 1.
The target hook recorded no further send there. Reject the apparent
20 map sends and 19 replies as workload counts, including the analogous
Linux totals. The old projection cannot identify each unrelated message.

[The pool](../../web/game/worker/RenderDataWorkerPool.js) calls
`dispatch` immediately before `request`. A stopped worker rejects
before the send hook. The old [diagnostic](../../tools/browser_probe.mjs)
left its next job and owner available for an unrelated direct send.
A controlled pool test reproduced `setVars` reported as a map.
The collector now ends an unconsumed dispatch at the next microtask
or before another dispatch or direct send. `queueEnd` with reason
`dispatch without send` describes the missing send only. Read the
parent terminal to classify the outcome. Keep open-job checks enabled.
This changes diagnostic overhead and leaves worker recovery untouched.

**Log elevation.** In 11, the 15 nonempty snapshots, server actions
upstairs, stored stacks and mesh records identify UIDs 2/3/4, count one
each, at (3209,3217), (3209,3218) and (3213,3216) on plane 1.
Frames 3871 and 5820 show serials 1 and 4 with 5076 opaque indices
per item. The submitted vertical positions fell from 5/5/5.125 to 4/4/4.
The height array changed from 128/128/144 to zeros on returning
downstairs at revision 3 with 2732 still present. It stayed zero
through replacement and deletion at 4 and 5. This resolves the item-loss
question from original 32 and matches the [loader trace](#clean-reconstruction).
The logs remained present. Exact occlusion and native elevation remain
unmeasured. Three holds included 67 samples, longest 476.735 ms.

### Reconnect and linked paving

The four-visit Windows run used [the probe](../../README.md#diagnostics)
with `--only checks`.
Check the manifest and each visit's `visit.json`, compact report,
frame window and PNGs. `manifest.results.*.installs` lists revision 1
only. Use `observed.events` for all revisions. The loss flag is an
observed outcome. Check the cause even if the command finishes.
The original reconnect group ran in order to preserve the failed profile.
The healthy visit and paving can each run independently.

**Software control.** `Python_RS-0B-Linux-checks-a66af522.zip`
(SHA-256 `5af3bdbdd35cdead91561298b9b9c6eb2ffc8389e52a23b92cc25d5ba6d2fc31`)
contains 32 members from `scene-0B-20261230-171233`. The manifest SHA
identifies the production base. The diagnostic changes were local.
Linux Chromium 149 SwiftShader, nine logical cores, Python 3.12.16
with GIL, three workers, distance 25, LOD 23. Four final reports,
no reported trace or frame loss, open requests or open jobs. Keep
these observations separate from hardware timing.

| Visit | Login and scene | Input and map jobs |
|---|---|---|
| 01 healthy | Normal logout succeeded. Second login requested Welcome. The same pool advanced from world map epoch 4 to 5. Empty revision 6 installed at serial 5. | Both clicks chose Walk here and sent (3222,3218). The server reached the tile each time. All 37 requests ended, 37 sends and replies. |
| 02 loss | Worker 2 message 161 failed. Revision 1 remained after travel with 5 desired. Logout succeeded and login returned the Welcome flag. Reinitialising the same pool at page ms 55761 failed at 55809. The session closed at 55813 before play. | Initial walk succeeded. No second walk. All 27 requests ended, 12 sends, 11 replies and one worker loss. |
| 03 restart | New process, same temporary profile and saved account as 02. Initial storage usage 140,544,768 bytes. Eight mesh records accepted. Welcome dismissed, empty target. | Walk sent and reached the server destination. Recovery required a new pool in this sequence. |
| 04 paving | New profile and observer. Travel to the linked surface and wait for the zone subscription. | A separate native protocol client lights and converts the fire. The observer checks menus and expiry. No walk trial. |

In 02, all 15 unsent map dispatches have parent terminals. Three
(50,50) failures and six deferrals each for (50,53) and (49,54)
account for the difference. The [app](../../web/game/OsrsClientApp.js)
creates the pool once. `closeSession` tears down the scene.
[loadScene](../../web/scene.js) uses that same pool on re-entry.
[initCache](../../web/game/worker/RenderDataWorkerPool.js) requests
policy and cache setup from every worker. A stopped descriptor still
rejects. `showPosition` reports scene failure and closes the session.
The successful login response alone cannot establish recovery.
No automatic worker replacement or recovery after a real GPU reset
was tested.

An earlier software trial missed a walk **before** injection. The
hover list included NPC 3108 actions above Walk here. The default
choice was unrecorded, so leave the cause open. Visits 01–02 add
`consume` and `default` markers. In this archive the consumed second
coordinate is null. The default, outbound message and server position
are recorded independently. The hook now reads `tile.y` from
`computeTileAt`. A [focused test](../../tests/test_scene_probe.py)
compares both coordinates with the actual outgoing walk. The
[Windows run](#windows-reconnect-and-linked-paving-results) recorded
both fields.

**What the paving fixture measures.** Scan cache 2796 using
[GameMapLoader](../../engine/map/map_loader.py) and `decode_locs`.
For every 16010 anchor check bit 2 of the plane-one tile in
`decode_map`. All 392 static placements in (49,54) and (60,77)
are on raw plane zero under linked surfaces, including all 104 at
rotation 1. At (3169,3487,0), local (33,31), flags were 4/6/4/0.
The server skips the underlying placement. The [browser loader](../../web/render/loader/SdMapDataLoader.js)
reads the promoted level. In revision 243, `RuneLiteMapLoader.buildScene`
(`rl4.hn()V`) checks the flag after lighting at bytecode offset 1685
and calls `Scene.setLinkBelowAlias` (`eu.ov(II)V`) at 1730. The alias
calls `Scene.setLinkBelow` (`eu.ar(II)V`) at offset 3. It retains
the old tile below the promoted one.
The [synthetic slot test](../../tests/test_web_loc_updates.mjs)
supplies exposed paving explicitly. Live expiry here should restore
an empty playable slot. It cannot verify displacement of exposed 16010.

The probe positions the players and supplies logs and tinderbox.
The igniter uses `if_buttont` on the target, then a second log via
`oploct` from (3168,3487). The observer stays at (3167,3487).
Match the tile and shape to exclude the unrelated Lumbridge deletion.

| Tick sampled | Target payloads in order | Server state | First eligible draw in page ms / serial |
|---:|---|---|---|
| 270 | — | Empty | 12622 / 2 |
| 289 | `61 80 81 14 17 29` | 5249, 200 ticks left | 19156 / 3 |
| 297 | `29 e9`, `61 80 07 c3 17 29` | 49927, 102 ticks left | 23605 / 4 |
| 399 | `29 e9` | Natural expiry, one 592 due to despawn at 599 | 85285 / 5 |

Decode to eligible draw took 931, 568 and 1061 ms respectively.
Both adds decoded shape 10, angle 1, flags 31. The observer saw
Examine for each ID and Tend-to, Check and Rest for 49927. The last
hover offered Take ashes. Server collision stayed at 0x80000000,
browser collision at zero. The four CPU mesh hashes matched between
serials 2 and 5. They also matched between 3 and 4 despite different
IDs and menus. Verify the IDs separately. No native pixels, hardware
presentation, projectile test or subsequent ash despawn in this visit.

#### Windows reconnect and linked paving results

`scene-0B-20261230-200514.zip` (SHA-256
`db56b4bef912bc5024387d9c2baad77f6e503bd1469eeebc33dbe2729a260be4`)
ran on [97809f7cfabb0c7ae32ef6f7c406418254db6b06](https://github.com/MouldyToast/Python_RS/tree/97809f7cfabb0c7ae32ef6f7c406418254db6b06).
The web tree and [reference inputs](webgl-controls.md#fixed-inputs)
still match 0A. [TSPS main](https://github.com/RSPSApp/tsps/tree/04f5e85dd33eb67b57b567c9d179e7f00adf5535/client)
at `04f5e85dd33eb67b57b567c9d179e7f00adf5535` has the same client
tree as the 11-visit comparison. All 32 ZIP entries passed integrity
checks, including 19 decoded PNGs. Four final reports, 28,687 frame
records and one empty handshake close. No reported event loss,
sequence gaps, open requests, open jobs, focus loss or page errors.
The [previous Windows environment](#windows-follow-up-results) still
applies, including Edge 159.0.4402.78 on the RTX 3060 Ti. Compare
these single visits by outcome only.

**01 healthy.** Both rays at screen point (545,300) intersected the
intended terrain tile (3222,3218). In `visit.json` compare
`checks.preClick` and `checks.retry-preClick` with `observed.events`.
On frames 2738 and 7212, `consume` has the correct coordinates.
Both `default` events chose Attack on NPC 3108 at (3221,3218).
Walk here was fourth below Attack, Talk-to and Pickpocket. No walk
was sent. Server samples at ticks 56 and 110 remained at (3220,3218,0).
`replacement.png` shows combat. The old driver retained no outgoing
NPC options, so the trace establishes the two choices only. Exclude
both walks and any comparison requiring an idle character. The earlier
software misses lack these markers and remain unattributed.

Logout succeeded, the same pool rebound from epoch 4 to 5, and the
empty revision 6 drew at serial 5, frame 7019 after Welcome. All 38
requests ended with 38 sends and replies. The `review reconnect`
flag reflects the missing second walk. See the [separate retry](#windows-healthy-walk-result).

**02 loss.** The initial click at the same point chose Walk here and
reached the target at tick 159. Failure of worker 2 message 164 left
revision 1 installed through travel with desired revisions 4 and 5.
The server confirmed both destinations. The trace includes 1,440 held
frames. All 27 requests ended. Twelve sends, eleven replies, one
worker loss and fifteen unsent dispatches match Linux. The latter
join to three failures on (50,50) and six deferrals each on (50,53)
and (49,54). No sends followed their parent terminal. On login the
same pool attempted reinitialisation at page ms 52202, failed at
52247 and closed at 52249. See `retry-closed.png`. The login response
requested Welcome but the scene could not start.

**03 restart.** The same account and retained profile opened in a
new browser. Storage usage was 140,009,984 bytes and eight meshes
were accepted. The empty tile drew at frame 285. The walk reached
(3222,3218,0) at tick 246. This verifies recovery after process restart
for the controlled fault. In-place recovery remains a production gap.

**04 paving.** The flags, target packets, shape, angle, menus,
collision and paired hashes followed the [Linux sequence](#reconnect-and-linked-paving).
Fire at tick 276, conversion at 281 and expiry at 383 took 531, 314
and 371 ms respectively from browser decode to eligible draw. The
observer saw Examine for each ID and Take for ashes 592. Serial 5
restored serial 2's four mesh hashes and empty playable slot. The
underlying paving stayed linked. These times exclude presentation.

#### Healthy walk retry

The [old driver](https://github.com/MouldyToast/Python_RS/blob/97809f7cfabb0c7ae32ef6f7c406418254db6b06/tools/scene_probe.py) chose a ground point
with `tileAt` and left-clicked it. [checkInteractions](../../web/render/render/interact/check.js)
casts a fresh ray. [chooseDefaultMenuEntry](../../web/ui/menu/MenuEngine.js)
can prefer an NPC action even when the expected Walk here entry is
present. [menuAction](../../web/ui/menu/MenuAction.js) sends different
messages for these options. The [bridge](../../net/browser_server.py)
routes `npc_interact` to `opnpc` and ordinary `walk` to `move_gameclick`.

TSPS `render/render/interact/check.ts` also considers attack priority.
In revision 243, `WidgetEventHandler.addSceneMenuOptions` (`dp.al(IIIIB)V`)
adds Walk here and can call `Client.addNpcToMenu` (`dn.fu(Ldi;IIIII)V`).
That path calls `Client.addNpcActionMenuEntries`
(`os.gr(ILpv;IZLdi;Ljava/lang/String;IIIIB)V`) for ordinary and attack
actions separately. In the injected JAR, `dp.al` calls
`Client.addMenuEntry` (`zq.fy`) with opcode 23 at offset 516 and
`dn.fu` at 2912, 3121 and 3455. The two `os.gr` calls are at 364
and 1257 in `dn.fu`. Native default-action parity remains unmeasured.

A local replay used archive 2, group 9, file 3108 from cache 2796
(Man, level 2, Talk-to, Attack, Pickpocket). With the hit at (3221,3218),
the captured terrain tile, combat level 3 and default priority,
`InputManager` → `checkInteractions` reproduced both recorded six-row
menus. The default click emitted NPC option 2. Selecting the fourth
row through the menu emitted a walk to (3222,3218). The replay used
a test NPC index and a recording socket. It does not recover the
original outgoing NPC packets.

The [single-visit command](../../README.md#diagnostics) uses `--only healthy`. The shared
walk step now opens the context menu and matches Walk here, opcode 23,
root tile (3222,3218,0). It validates the visible row with the client's
[widgetMenuEntryAt](../../web/widgets/gl/choose-option.js) before sending
a mouse click. A missing or offscreen row leaves the walk unconfirmed.
Never fall back to the default action. The old left-click results remain
a separate control. Explicit menu selection does not test the default.

For each attempt match `checks.walkMenu` or `checks.retry-walkMenu` to
the zero-based `walkChoice.row` on the visit or its `retry`. Require
one new outbound walk to the exact tile and the corresponding server
position each time. Reject unexpected `npcOptions`. Confirm the
second login still rebinds and shows the empty tile. An NPC need
not be present. The [test](../../tests/test_scene_probe.py) uses the
observed Attack-first order, scrolling, clipped rows, wrong plane,
wrong coordinates and missing menu. In the Linux Chromium 149
SwiftShader retry `scene-0B-20261230-201434`, Walk here was first
both times. Both messages and both positions matched, with no NPC
options. The overlap case was tested separately from that live run.

#### Windows healthy walk result

Both explicit selections worked in `scene-0B-20261230-202600.zip`, SHA-256
`b844f6ee3c62b2c70b1ce0775b7c823e82dfbd4a3e3e5e3907169d5788f2a233`.
The manifest and compact report agree on
[75aa1b2d177d6094c2900ac70033f5705bd0633f](https://github.com/MouldyToast/Python_RS/tree/75aa1b2d177d6094c2900ac70033f5705bd0633f).
The [Windows environment](#windows-follow-up-results) still applies.
All 11 entries passed ZIP integrity checks, including seven decoded
1000×640 PNGs. The single final page recorded 622 batches, 8,001 frames
(7,138 draw, 504 held, 359 masked), zero empty handshake closes and no
reported loss, gaps, missing terminals, open jobs, holds, exceptions or
focus loss. Replaying `schedule("healthy")` and `quality` matched the manifest.

| Attempt | Consumed frame / serial | Menu row / click point | Outbound walk, DevTools ms | Server position / tick |
|---|---|---|---:|---|
| First login | 2737 / 1 | 0 / (545.5,325) | 3434565 | (3222,3218,0) / 49 |
| Same tab after Welcome | 7395 / 5 | 0 / (545.5,325) | 3468419 | (3222,3218,0) / 105 |

For the first login, use the original 3 s and 10 s windows from
`checks.first.t` and `checks.early.t`. Skip the first spacing in each
window, take nearest ranks and include every draw for median CPU.
Neither window had holds or masks.

| Single visit | Draws | Draws/s | Spacing p50 / p95 / p99 / max ms | CPU median ms |
|---|---:|---:|---|---:|
| Early | 418 | 139.33 | 6.945 / 7.005 / 7.065 / 76.435 | 1.2925 |
| Settled | 1440 | 144.00 | 6.945 / 7.025 / 7.070 / 7.145 | 0.845 |

These are instrumented submissions. Display refresh, missed refreshes,
GPU time and physical presentation remain unknown. There is no matched
second-login pacing window or performance comparison here.

In `visit.json` both attempts started at (3220,3218,0). The two
`consume` events at (545,300) resolve to (3222,3218). Both hover lists
and open menus show Walk here then Cancel. The stored choices pass the
[opcode and visible-row guard](#healthy-walk-retry). Exactly one outgoing
`walk` to those coordinates follows each `login_ok` (3412935 and 3462803
DevTools ms), the first before the second login. No `default` event
or outbound `npc_interact` was recorded. These are browser WebSocket
messages and server samples. The ZIP has no raw native movement frames.
This visit did not encounter the Attack-first ordering.

The duplicate 2732 add left serial 1 unchanged. Replacement 1187 offered
Examine Flower. Delete, the return from (3212,3428) and login replay
each carried `2a 9e`. Each empty result had collision zero on the tile
and identical four scenery digests. The three plane-one object surface heights went
from 128/128/144 to zeros on replacement, remained zero after delete
and recovered on travel back. Matching scenery hashes alone miss this.

Successful logout closed the first scene. The same page recorded
`retry`, `reinit(true,4)` at page ms 52884 and `rebound(5)` at 53279.
[loadScene](../../web/scene.js) awaits the [pool](../../web/game/worker/RenderDataWorkerPool.js)
policy and cache requests on all three workers before that marker.
This checks reinitialisation, without proving local sparse binding
retention. Welcome was dismissed. Revision 5 was scheduled at teardown
without an install. Revision 6 installed at frame 7186 and first drew
unmasked at 7201. The empty slot remained through the second walk.

Joining each `recoveryJobs` request to its queue by parent, then by job
ID, worker and message, gives 38 ordered sends and replies, 36 ready
and two updated terminals. Square (50,50) used worker 2 (slot 1).
Use the rounded page clock in `observed.events`, independent of DevTools.

| Edit / revision | Message | Decode / install / eligible draw ms | Decode to draw ms | Frame |
|---|---:|---|---:|---:|
| 2732 held until after attachment / 1 | 10 | 3479 / 5875 / 6788 | 3309 | 322 |
| 1187 replacement / 2 | 169 | 30422 / 30919 / 30948 | 526 | 3729 |
| Delete / 3 | 173 | 33433 / 33715 / 33743 | 310 | 4129 |
| Return replay / 4 | 219 | 44236 / 44729 / 44834 | 598 | 5718 |
| Same-tab replay / 6 | 235 | 53298 / 55729 / 56514 | 3216 | 7201 |

The longest recorded spacing, 3750.025 ms, spans 359 masked callbacks
before frame 7201. Keep it with the reconnect journey. No fault was
injected. This closes the two healthy walk checks only. Preserve the
failed-pool result.

### Ordinary reversals

#### Controls and trace

The [healthy Windows visit](#windows-healthy-walk-result) and the following
software controls have the same production tree as [0A](webgl-controls.md#fixed-inputs).
Rechecked the three archives, injected JAR, bundle verifier, GPU checksums,
map areas, dat2 and all five cache reference tables. Refreshed
[TSPS main](https://github.com/RSPSApp/tsps/tree/81d440840158bbe2003cbf70a3c2b1927939a533/client)
to `81d440840158bbe2003cbf70a3c2b1927939a533`. Its client tree
`e336d782ecd25540b2e60623eb17af623e75e8db` matches the four-visit
pin, with 12 paths different from 0A. Compare `scheduleLocReload` in
`client/render/render/locs2.ts` and `beginLocReloadBatch` and
`refreshDoorGeometry` in `map.ts` for residency, restart and replacement.
Keep `OsrsClient.ts` startup subscription separate from Python_RS
[scene re-entry](../../web/scene.js) and its cache reinitialisation.

In the supplied r243 client, follow `WorldView.addPendingSpawnToScene`
through the named map and `direct/no.java`. In the injection,
`no.ej(Ldf;IIIIIIIII)V` calls `eu.bq(III)V` and
`eu.am(IIIILer;Ler;IIJI)V` at byte offsets 510 and 2483 for boundary
removal and addition. Each shifts both tile coordinates right by three
before `DrawCallbacks.invalidateZone` (offsets 199 and 482).
[GpuPlugin](https://github.com/runelite/runelite/blob/06b65dc29131b8e3eb831b4443fb9ab1bb90ee8f/runelite-client/src/main/java/net/runelite/client/plugins/gpu/GpuPlugin.java#L1348-L1420)
coalesces dirty zones for post-client-tick rebuild, freeing and replacing
the affected zone. Include child views. The doors cross the zone
edge at Z = 3216. Python_RS groups work by 64-tile square and geometry group.

- [DoorPairScript](../../content/generic/locs/doors.py) delegates to
  [DoorMechanics](../../content/generic/locs/door_mechanics.py).
  [DoorState](../../api/locs/door_state.py) removes both outgoing leaves
  before placing their replacements. Close cancels the scheduled revert,
  forgets the pair and checks the live leaves before restoring either.
  [GatheringLocPlugin](../../api/skills/gathering_loc.py) samples respawn
  on depletion. [LocWorld](../../engine/game/loc_world.py) owns the live
  check, timed swap and guarded restoration. Compare OpenRune
  `8151c2e9709c64511d3fbdf4f476b2b48786c338` DoubleDoorScript's linked
  roles and offsets and the Woodcutting and Mining `locRepo.change` calls
  through EntityLifecycleProcess and LocRepository.processDurations.
  Python_RS uses its own remembered pair and timed world edits.
- [Zone delivery](../../engine/process/player_zone_update_processor.py)
  distinguishes live changes from replay after travel. Match
  [wire bodies](../../net/zone_codecs.py) to the
  [decoder](../../web/network/packet/ServerBinaryDecoder.js) and
  [world handler](../../web/network/serverConnection/handlers/inboundWorld.js).
  Check little-endian add ID, flags 31, packed shape and rotation, negated
  delete coordinate and absolute plane-zero anchors. Compare both directions
  separately, excluding initial and return replay.
- [Scheduling](../../web/render/render/locs2.js) batches edits for 25 ms.
  [Dispatch](../../web/render/render/streaming2.js) selects door, loc or full
  for mixed groups. [Geometry](../../web/render/loader/SdMapDataLoader.js)
  rebuilds the tile index even for partial updates.
  [Publication](../../web/render/render/map.js) registers minimap data
  and [replaces](../../web/render/WebGLMapSquare.js) the selected geometry.
  A missing mesh in the upload means that group was omitted. Hash only
  supplied arrays, retaining nulls for missing groups and optional face bias.

#### Linux software observations

`Python_RS-0B-Linux-transitions-75aa1b2d.zip`, SHA-256
`a6573e768caaaecdc0ace9145145dd88e3d9a72574e3536348ee7c86cb00f9ae`,
preserves the JSON from `scene-0B-20261230-203725` with checksums.
Run `python -m tools.scene_probe --only transitions --cache <directory>`
with Chromium 149 SwiftShader. Python 3.12.16, three browser workers,
distance 25, LOD 23. The manifest names the base commit, with the new
diagnostic in the working tree. Preflight 203624 required an explicit
cache path. Discarded pilot 203627 stopped while
hashing an absent array. Replayed final quality checks on all five
complete visits after tightening packet, pick and overlap checks.

Fresh accounts and browser sessions share the running world. Initial
replay varies. Compare only within a visit. All 82 map requests joined
to queue, worker, message, reply and terminal (58 ready, 18 updated,
6 aborted). An abort can terminate before its worker reply. No reported
loss, extra walk or NPC option. Revision numbers apply to the whole square. Frames are first eligible draws of the changed
and restored installations. The first four visits used exact opcode 3
menu rows and one outbound option 1 per click.

| Visit and selected IDs | Base / changed / restored server ticks | Revisions | Worker / messages for edits | Frames |
|---|---|---|---|---|
| Open 1524, Close 1522 | 23 / 28 / 33 | 0 / 4 / 8 | 1 / 219, 225 | 429 / 468 |
| Open 12986, Close 12989 | 62 / 68 / 73 | 8 / 12 / 16 | 1 / 159, 189 | 503 / 562 |
| Chop down 1276 with 1351 | 102 / 114 / 182 | 8 / 10 / 12 | 2 / 153, 218 | 564 / 1142 |
| Mine 10943 with 1265 | 205 / 217 / 221 | 0 / 11 / 13 | 1 / 165, 169 | 612 / 683 |
| Controlled door and tree | 246 / 248 / 270 on return | 8 / 12 / 41 | 2 / 142, 147, 149, 166 | 433 / 751 |

The [fixture table and driver](../../tools/scene_transitions.py) give
packed and changed IDs, coordinates, shape and rotation. Both leaves
moved and returned in each pair. Minimap walls moved with them. Tree
1276 → 1342 and copper 10943 → 11391 restored naturally after 68 and 4
ticks. Minimap sprite indices went 0 → 6 → 0 and 144 → 12 → 144.
Object surface heights went 290 → 20 → 290 and 84 → 89 → 84. These
feed pile drawing and picking separately from terrain. Sampled floor
flags, minimap terrain pairs and height texture hashes stayed stable.
Movement and projectile clipping agreed across each 3×3 neighbourhood
union (16, 18, 9, 9 and 21 tiles respectively, three samples each).
Compare masks 0x1ff and 0x3fe00 separately. No live projectile was fired.

The first eligible draw repeated the previous cursor ray in the four
menu visits. All eight picks resolved within that frame. No removed
target was hit. Both door rays missed. The gate hit 12988 then missed.
The tree missed then returned 1276. The rock ray hit 11161 behind it
and then both 10943 and 11161. A miss at the previous cursor position
does not test the whole new silhouette.

For the controlled mixed case, two server swaps in one turn changed
1535 → 1536 and 1276 → 1342 in one full build. Reverse at tick 252,
travel to (3212,3428) at 253. Worker 2 sent revision 16 at page ms
16594. The departure marker followed at 16626. Abort at 17194 preceded
the cancelled reply at 17196. Revision 32 installed as serial 4 without
an eligible target draw before release. Return replay restored both
anchors at serial 5. This tests travel requested during reversal.
There was no gameplay click or cursor ray in this case.

The refreshed vertex bytes differed from the starting bytes even on
restoration in every visit. Compare `observed.hashes` by serial minus one
(ordinary mesh, door mesh, height texture). Within a mesh the order is
vertices, indices, face bias and model texture. Check model grouping in
`addSceneModels` and command and instance order in
[SceneBuffer](../../web/render/buffer/SceneBuffer.js) before assigning
a cause. The hash difference does not establish a visible defect.
Track counts returned to 112 on (50,50) and 12 on (50,49). Fireplace
snapshots do not establish continuous advancement or buffer identity.

### Evidence limits and decision

The separate capture archive `Python_RS-WebGL-0B-software-traces-5086c1ea.zip`
(SHA-256 `3cf6a6f105d16d7d17a13a20b14747b96ddb228ab60c22305e75d15572eb016c`)
contains the event key, 15 page traces, selected packet and interaction
observations, loader comparisons, stills and checksums. The repeat-after
page trace ends at its early snapshot. The walk was logged separately
before a driver error. Conversion ran again on its own server. Across
saved event arrays, 46 target sends reconcile to 44 replies and the two
intentional terminations. This does not bound losses outside the probes.
Stills, hooks, retained inputs and hashing affect timing. Keep this
software archive separate from the Windows observations.

The initial software investigation used focused `python -m tools.verify` for the A/B and C/F test files in
[verification](../plans/webgl-scene.md#verification-and-acceptance) plus
step-away, world delivery, private areas, scenery animation, instance
terrain, raycasting and player corners. All 83 Python and 187 Node tests
passed without skips. That initial run used temporary probes only.

For the reconnect and paving diagnostics, `python -m tools.verify --full`
passed all 2,595 Python and 632 Node tests plus the separate live
first, Play, Escape and mobile login sequence, with no skips. Both LF
and CRLF versions of the new hooks passed JavaScript parsing. These
Linux checks do not verify Edge or live RuneLite graphics.

For the reversals diagnostic, `python -m tools.verify --full` passed
2,601 Python and 632 Node tests and the separate live first, Play,
Escape and mobile journey with zero skips. Checked all seven hooked
modules as both LF and CRLF and exercised missing arrays and partial
uploads separately. Tests cover exact menu rows, packet filtering,
replay exclusion and the travel overlap guard. Replaying the Windows
retry and five Linux reports preserved the recorded outcomes. The
[concurrent documentation change](https://github.com/MouldyToast/Python_RS/commit/1e1fe789c3eda6d193ec735c2ca031d2529c258e)
left every runtime, diagnostic and test input unchanged.

**0B remains partial.** Preserve all four Windows archives and production
paths. Keep the worker loss, restart and linked paving observations.
Keep the [successful healthy walks](#windows-healthy-walk-result) separate from the earlier default clicks.
Keep the earlier software misses unattributed. For the remaining
[matched controls](../plans/webgl-scene.md#matched-windows-measurements),
align actor populations and phases, measure instrumentation overhead
and GC separately and compare live RuneLite GPU through RSProx. Join
each publication to actor readiness, GPU work, actual presentation,
pick state and successful input. Review the [five Windows visits](../../README.md#diagnostics)
against both leaves, movement and projectile masks, floor, minimap,
menu rows, first eligible rays, respawn timers and mixed dispatch.
Require an outstanding reverse request at departure. Separate later
replay, late replies, release and first draw back. Check the restored
geometry differences, animation phase and buffer continuity, live
projectile behaviour, mixed picks and the rotated destination controls.
Preserve the independent instance,
deck, far-only, export and minimap-only paths. No 0C attribution or
hardware acceptance.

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
