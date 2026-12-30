# WebGL scene and player measurements

The historical controls below predate the [scene plan](../plans/webgl-scene.md#matched-windows-measurements).
Use [house comparisons](houses-and-instances.md), [server probes](server-startup.md)
and [minimap experiments](minimap-raster.md) for the independent workloads.

## Ordinary edit admission

**Stage 0B · 30 December 2026 · partial software evidence**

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

Use the [single Windows command](../../README.md#diagnostics) for the
instrumented browser portion of 0B. The [runner](../../tools/scene_probe.py)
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

### Evidence limits and decision

The separate capture archive `Python_RS-WebGL-0B-software-traces-5086c1ea.zip`
(SHA-256 `3cf6a6f105d16d7d17a13a20b14747b96ddb228ab60c22305e75d15572eb016c`)
contains the event key, 15 page traces, selected packet and interaction
observations, loader comparisons, stills and checksums. The repeat-after
page trace ends at its early snapshot. The walk was logged separately
before a driver error. Conversion ran again on its own server. Across
saved event arrays, 46 target sends reconcile to 44 replies and the two
intentional terminations. This does not bound losses outside the probes.
Stills, hooks, retained inputs and hashing affect timing. No overhead
control, hardware frame timing or reliable cost estimate is available.

Focused `python -m tools.verify` covered the A/B and C/F test files in
[verification](../plans/webgl-scene.md#verification-and-acceptance) plus
step-away, world delivery, private areas, scenery animation, instance
terrain, raycasting and player corners. All 83 Python and 187 Node tests
passed without skips. No full implementation suite or stock four-login
run is claimed. The temporary probes changed no project files.

**Inconclusive for 0B.** Retain all production paths. Repeat both
attachment orders under the [matched Windows protocol](../plans/webgl-scene.md#matched-windows-measurements),
including A/A, five or more alternating pairs per condition, native
RSProx and separate GC controls. Link install serials, actor readiness,
presented frames, active picks and successful actions. Check the missed
walk, upstairs ground items, worker loss and recovery through travel and
relogin. Finish paving, paired doors and gates both ways, mixed batches,
tree and rock depletion, respawn and travel during reversal. Include
floor, minimap, animation, collision, projectile and next-frame picks
throughout. Preserve the independent instance, deck, far-only, export
and minimap-only paths. No 0C attribution or hardware acceptance.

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
