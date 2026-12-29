# Python_RS · Rev243 sailing and minimap handover

**29 December 2026 · C1–C3 implemented · Section 3 next**

## What to fix next

**Next action · Section 3 and 3a.** Start with the overlap decision in
[minimapWorlds.js](../web/widgets/gl/minimapWorlds.js) and the draw mode
from the server. Compare the direct rev243 placement and drawing paths in
section 3 before changing rendering. Keep the C1–C3 camera checks as
regressions. Overlap and ground marker suppression remain open.

| Order | Work | Verification goal |
|---|---|---|
| C1 · Implemented | Follow the correct surface | Preserve the three-boat and land regressions below. |
| C2 · Implemented | Apply script zoom, follow height and viewport projection | Preserve the viewport, wheel and three-boat checks below. |
| C3 · Implemented | Correct pitch conversion, limits and terrain response | Compare the rendered angle, script values and roof visibility. |
| 3 · Next | Show the flattened, tinted outline of an overlapping boat in the 3D scene | A full-height second hull can obscure the occupied boat. The minimap already decides which deck to hide. Keep both boats tracked. |
| 3a · With overlap | Suppress ground marker outlines for a hidden deck | A marked tile can remain visible after its deck disappears from the minimap. Cover it in the same overlap tests. |
| 4 · Medium | Restore eligible scenery below bridge cutouts | Real map data is lost. There is a reproducible wall to test in cache 2796. |
| 5 · Lower | Draw landmark icons in scene-wide tile order | Affects which overlapping symbol is on top, mainly when zoomed out near a map-square boundary. |

**Already implemented.** Sections 1 and 2 record the player rendering and navigation work. Use them for regression checks. Keep the older numbering for overlap, bridges and landmarks.

## References and baseline

The following are already in the Python Rs project files.

| File | Use |
|---|---|
| `handoff_rev243_deob.md` | Reference guide and method index. |
| `rev243-deob-bundle.zip` | Extract outside the repository. Start with `rev243-deob-bundle/direct/`. The cleaned tree can omit callback bodies. Use the original JAR to resolve ambiguities. |
| `b243-2026-12-09-12-15-05-openrs2#2796.zip` | Extract outside the repository. Point `PYTHON_RS_TEST_CACHE` at the contained `cache` directory with `main_file_cache.dat2`. |
| `runelite-gpu-1.13.10.zip` | Use `GpuPlugin.java` and `Mat4.java` for the matching GPU projection. |
| `deobfuscator-rev243-all.jar` | Optional rebuild tool. The prepared source trees are sufficient for this work. |

All Java anchors below refer to the supplied **direct** tree. Obfuscated names can repeat across overloads and revisions. Use the live call paths. Read the repository's `AGENTS.md`, `Python_RS-Skills-Refactor.md` and `docs/Python_RS-Minimap.md` before editing. Follow the latest branch's conventions and check the corresponding TSPS implementation where applicable.

Protect these behaviours from [034316f6](https://github.com/MouldyToast/Python_RS/commit/034316f627b7446bd521464990ee822a42e5306f), [d13eedf5](https://github.com/MouldyToast/Python_RS/commit/d13eedf56176a607f6f892bb605dd8faa8175bd6), [89fb4ac3](https://github.com/MouldyToast/Python_RS/commit/89fb4ac373c3c26f0d457524a9a2be3cd1623cc1) and [dc29f7d5](https://github.com/MouldyToast/Python_RS/commit/dc29f7d5ef5f57b2ec3f806f9b1ffe97ffd20618).

- Helm camera follows the vessel. The rider retains a separate position.
- A boat can coast after disembarking, stop and be reboarded at the same position.
- Nearby boats survive return to view and delayed mesh loading. A genuine replacement still retires the previous entity.
- WebGL keeps its separate view and projection matrices, including after distant teleports.

## Camera

### C1 · Follow the correct surface

[C1](https://github.com/MouldyToast/Python_RS/commit/6ad84fa38e691bede7233bac947cc0ef1a015dc1)
corrected the plane and actor adjustment. See [vertical focus in rev243](Python_RS-Minimap.md#vertical-focus-in-rev243)
for the frame path, sampling and ownership. The old helm camera sampled plane
1 in the root world (240). At Port Sarim the hull uses root plane 0 (0)
and the rider's footprint uses deck plane 1 (32). The rider alone adds 8.
Keep player clearance, sequence lift and horizontal minimap focus separate.

### C2 · Use the active zoom and viewport

See [zoom and viewport projection](Python_RS-Minimap.md#zoom-and-viewport-projection)
for the script chain, renderer and reference sources. The wheel reaches
script 39, resize reaches 909 and both use 42. The scene uses the same
session state as CS2. The fixed 96-unit addition, fixed lens and wheel
distance multiplier have been retired.

**Measured in Python_RS.** Board at Port Sarim and walk to each helm.
Leave the camera at pitch 0.75 radians, yaw −3π/4 and script zoom 512.
The native-server run used cache 2796 and Chromium 149 with SwiftShader,
a 1000 × 640 window and 974 × 640 scene. Focus is in model units above
water. Triplets are rider → steering → rider.

| Boat | Before C1 | C1 | C2 | C2 rider anchor at helm (px) |
|---|---:|---:|---:|---:|
| Raft | 138 → 336 → 138 | 136 → 96 → 136 | 115 → 75 → 115 | 436, 299 |
| Skiff | 138 → 336 → 138 | 136 → 96 → 136 | 115 → 75 → 115 | 415, 251 |
| Sloop | 138 → 336 → 138 | 136 → 96 → 136 | 115 → 75 → 115 | 418, 222 |

C2 eye height was 1249.9285 → 1209.9285 → 1249.9285. Vertical switches
were immediate. Screen coordinates above project the ground anchor before
animation and bobbing. On land one wheel notch changed the script setting
from 512 to 487, scale from 981 to 915 and follow height from 75 to 72.
The distance stayed at 1665 model units. At zoom 512 the walk from
(3222, 3218) to (3220, 3218) measured 323 → 373.0625.

| Scene in logical pixels | Scale at 128 | Scale at 512 | Scale at 896 | Distance in model units |
|---|---:|---:|---:|---:|
| 774 × 334 | 181 | 512 | 1448 | 1332 |
| 974 × 640 | 346 | 981 | 2774 | 1665 |
| 1174 × 720 | 390 | 1103 | 3121 | 1665 |

At sea each boat reached scale 185 and follow height 16 at −100,
and 2774 and 112 at 896 in the 974 × 640 scene. Restoring 512 gave
981 and 75. All three showed the rider at the helm. The sorted draw
pass received the grab and trim poses. Minimap focus matched the hull.
Hover over water and confirm **Set heading** before clicking. A pixel
that previously hit water can now hit a deck facility. Scene and minimap
clicks sent headings 11 and 0. Preview and confirmation both drew.
At zoom 512 the focus held 75 during trim, returned to 115 while coasting
and reached 323 on shore at (3050, 3193). Raft reboarding also passed.

**Reference calculation.** For height 640 and zoom 512, script 42 gives
25 + trunc(25 × 512 / 256) = 75. The deck gives 0 + 32 + 8 + 75 = 115.
The hull gives 0 + 75 = 75. The projection factor is 512 and the pixel
scale is trunc(640 × 512 / 334) = 981. At 0.75 radians `client.et` gives
244. The range 256–320 yields trunc((600 + 3 × 244) × 320 / 256) = 1665.
Distance rounds the rendered angle independently of the script readback.

**Evidence limits.** The native probe used server boarding and helm
handlers, pointer input for wheel and steering, and script 2234 for
controlled zoom settings. The probe reproduced the same focus, scale and
stationary rider anchors before and after the scenery depth
change at [cef435c](https://github.com/MouldyToast/Python_RS/commit/cef435cff0d84cf911ea7f9b059b1ec0d973aa21).
At this zoom the sloop mast extends above the viewport. Check the whole boarding
UI, hand and helm occlusion during animation and matched live RuneLite
views on hardware. Static Chromium captures alone cannot establish those.

### C3 · Match pitch and terrain response

See [pitch and terrain response](Python_RS-Minimap.md#pitch-and-terrain-response)
for the direct and injected paths, TSPS pin and regression cases. The
orbit holds the requested pitch. Only the rendered angle receives the
terrain minimum. Use that angle for the eye, sightline roof test, view
matrix and rays. The old 128-offset conversion and arbitrary drag clamps
are gone. Keep the browser's starting pitch of 0.75 radians.

**Measured in Chromium 149, cache 2796.** The starting angle reads 244
(previously 249). Middle drag reached 128 and 383 with default settings.
With Expand pitch limit on, dragging inside the scene reached 0 and 520.
Turning it off brought 520 back to 383. Script 143 set 225. The compass changed yaw to 1536 while retaining 225.
With roofs visible and Immersive Roofs off, the bridge at (3240, 3224)
allowed plane 3. Inside the castle at (3208, 3218) the player's own tile
kept the plane limit at 0 for both 309 and 310. Outside at (3222, 3218),
yaw 512 and zoom 512, the limit switched from 0 at 309 to 3 at 310.
The sightline crosses a roof and the player stands on an unflagged tile.

| Location | Expand pitch limit | Requested | Rendered | Distance in model units |
|---|---|---:|---:|---:|
| Hill (3022, 3416) | Off | 128 | 382 | 2186 |
| Return to flat (3013, 3449) | Off | 128 | 128 | 1230 |
| Hill (3022, 3416) | On | 0 | 259 | 1725 |

On the hill, compass rotation preserved the low request and the higher
rendered angle. At Port Sarim all three boats retained the C2 heights,
eye distances and stationary rider anchors above. The same checks covered
trim, release while moving, disembarking, raft reboarding, steering from
both views and the two arrow models. Keep the active root scene base
while aboard. The player's ordinary build base is then unavailable.

**Reference calculation.** The default request gives
round(0.75 × 2607.5945) >> 3 = 244. Camera limits are 1024–3064
in a 16384-unit turn, or 1–4160 with the pitch relaxer. At (3022, 3416)
cache 2796 gives 568 − 48 = 520 units of rise. The ordinary target caps
at 784384. The optional relaxer targets 532480. Integer division can stop
within 23 units below target or 79 above. Derive the actual angle from
the accumulated value, then apply the user minimum.

Keep the [packed camera checks](../tests/test_web_camera_follow.py),
[terrain and roof checks](../tests/test_web_camera_follow.mjs) and
[orbit checks](../tests/test_web_camera_viewport.mjs). A matched live
RuneLite comparison on hardware is still needed for appearance, including
steep terrain, roof edges and hand or helm occlusion while moving.

## 1 · Accurate player rendering priority and occlusion

**Implemented in [579d0f3f](https://github.com/MouldyToast/Python_RS/commit/579d0f3f67d0b8443987712c177ff2b5540d9045).** Whole-player depth testing and face ordering replaced the limb masks and raft-only adjustments. See [verification and limits](https://github.com/MouldyToast/Python_RS/blob/579d0f3f67d0b8443987712c177ff2b5540d9045/docs/TSPS-NPC-upgrade-plan.md#sailing-player-priority-and-occlusion).

<details>
<summary>Original review at dc29f7d5, before the player rendering fix</summary>

**Original goal** — Match how RuneLite rev243 draws a player holding the helm from either side. A hand in front of the helm should cover it. When the hand passes behind the helm, the helm should cover the hand. Preserve the correct layering of clothing, equipment and transparent faces as the camera moves. Replace the hand-tuned exceptions with verified rendering behaviour.

### Separate pose, position and draw order

| Question | Evidence and next check |
|---|---|
| Are the player and helm at the right animation frames? | Preserve the existing shared timing. The earlier raft test in `docs/TSPS-NPC-upgrade-plan.md` matched 13,158 player vertices over 51 frames against RuneLite 1.13.9. That establishes a pose baseline. It leaves pixel visibility and the other boats to verify against 1.13.10. |
| Is the player at the correct height? | Cache 2796, index 2 group 12, gives an offset of 8 model units for all 15 helm actions. Python_RS uses 8 for the raft and defaults to 10 on the skiff and sloop. Trace the active sequence, ground sampling, elevation and picking before changing the lift. Measure the actual world-space result and avoid applying the offset twice. |
| Which surface wins at a contact point? | Check player face order separately from the depth test against the helm. Keep camera, boat transform, player appearance and both animation frames fixed while testing each change. |

### Exceptions present at the original review

| Vessel | Player sequences | Current depth exception |
|---|---|---|
| Raft | 13340–13344 | Left hand and sleeve, plus right foot |
| Skiff | 13351–13355 | Left hand and sleeve |
| Sloop | 13362–13366 | Left hand and sleeve |

- `web/render/player/PlayerRenderer.js` selects `playerHelmDepthMask`, raft-only integer poses and `playerRaftHelmLift`. Preserve the verified integer pose and timing unless a replacement matches their results.
- `web/render/player/LabelPose.js` uses animation labels and skin classification to tag whole triangles. `web/scene.js` treats masked players separately from ordinary batches and also applies the lift to picking.
- `web/render/render/init/shaders.js` removes depth bias and bypasses floor projection for those tagged faces. Audit equipment ranks, priority bias and scene depth together. Earlier A/B tests showed that simply switching off the exceptions exposed the far hand through the oar and drew the boot over its base.

### Reference path to follow

1. In the supplied direct client, trace sequence opcode 16 through `od.java:1202`, `da.java:176–205` and `eu.java:3272–3273`. Check which sequence wins during grab, hold, trim and release. Follow the player render mode through `cz.java:314`, `fh.java` and `er.java:461`. The player selects mode 2, `RENDERMODE_SORTED_NO_DEPTH`.
2. Compare the matching RuneLite **1.13.10 GPU plugin** separately from the injected client. [GpuPlugin.java](https://github.com/runelite/runelite/blob/runelite-parent-1.13.10/runelite-client/src/main/java/net/runelite/client/plugins/gpu/GpuPlugin.java#L1287-L1344) dispatches players to the sorted path. [ModelUploader.java](https://github.com/runelite/runelite/blob/runelite-parent-1.13.10/runelite-client/src/main/java/net/runelite/client/plugins/gpu/ModelUploader.java#L275-L470) orders faces using camera distance and 12 priority groups, with special handling for groups 10 and 11. Preserve the distinction between face priority, face bias and transparency.
3. Check [VAO.java](https://github.com/runelite/runelite/blob/runelite-parent-1.13.10/runelite-client/src/main/java/net/runelite/client/plugins/gpu/VAO.java#L160-L169). For the opaque sorted player range, RuneLite keeps depth testing enabled against existing scene geometry. It draws colour with depth writes disabled, then redraws depth with colour writes disabled. Trace the helm's own draw order and translucent faces separately. Compare projection and depth conventions before porting any bias constants. Record the plugin and settings used for reference captures.

### Verification and removal criteria

1. Reproduce the Port Sarim raft test with player/helm frame pairs (0, 0), (6, 3) and (11, 5). Capture matched RuneLite rev243 and Python_RS views from front and rear quarters, then sweep the camera across the point where the hand changes sides. Include the far hand, sleeve, boot and oar base in the comparison.
2. Repeat grab, hold, trim and release on raft, skiff and sloop. Include both character body types, default and recoloured sleeves, gloves, boots and layered equipment. Check a nearby observer's view, turning, deck motion, picking, disembarking and ordinary on-land poses.
3. Compare the current build, the proposed rendering path with each workaround disabled individually, and the final combined result against the same reference frames. Add regression coverage for contact pixels, pose alignment, height and equipment layering. Check frame cost in a multi-player scene.
4. **Remove each guessed workaround once the comparison verifies it is redundant.** Delete its obsolete tags, masks, shader branches, uniforms, batch exceptions and special cases wherever they are no longer used. Replace tests that merely assert mask values with tests for the verified behaviour. Preserve shared animation labels and legitimate sequence data. Avoid new per-limb or per-boat tuning.
5. Record evidence for every removal. If an exception still prevents a visible regression or matched RuneLite evidence is missing, retain it temporarily and document the exact unresolved case. Keep step 1 open until the outstanding cases are verified. Update the rendering documentation and stop before step 2.

</details>

## 2 · 3D navigation while steering

**Implemented in [4aef0648](https://github.com/MouldyToast/Python_RS/commit/4aef0648cddac7ee41ec20434e12e4ec4c0994e8).** The browser uses menu action 60 and renders both cache models. The three-boat checks covered hover, world and minimap clicks, equal and differing directions, expiry and release. See [the implementation and tests](https://github.com/MouldyToast/Python_RS/blob/4aef0648cddac7ee41ec20434e12e4ec4c0994e8/docs/Python_RS-Minimap.md#3d-navigation-arrows-at-the-helm).

### What the client does

Rev243 has **two distinct 3D models**. The aiming preview comes from the active world action. The short-lived confirmation comes from the last heading sent. The arrow is not a permanent compass showing the boat's current orientation.

| Event | Cache 2796 model | Reference |
|---|---|---|
| The top world-menu action is `Set heading` | 57378, preview | `kt.java:183`, `dp.java:143`, `ex.java:1460`, `mp.java:396–446` |
| A heading was just sent | 57379, confirmation for 30 client cycles, about 600 ms | `hu.java:655–656`, `gm.java:513–528`, `uu.java:1130–1144` |
| Preview equals the active confirmation | Draw the confirmation alone | `mp.java:415–425` |
| Preview changes while confirmation is active | The two directions can be visible together | `gm.java:513–528`, `mp.java:396–446` |

Verified the model order through graphics defaults opcode 5 in `abo.java:93–95` and model loading in `an.java:690–735`. Decoded cache index 17 group 3 and both index 7 model groups. Each model has 42 vertices and 61 faces, with different colours. Load through `GraphicsDefaults.headingIndicatorModels` and the existing `IndexModelLoader`. Keep these IDs as cache-specific test evidence.

### Regression path

1. Trace helm ownership and interaction modes through `content/skills/sailing/sailing_helm.py`, `web/game/sailing/HelmSteering.js`, `web/render/render/interact/check.js`, `web/ui/menu/MenuAction.js` and `web/game/widgets/WidgetInputController.js`. Keep “Set heading” on its own action 60, separate from walking. Check the effective top action after menu priorities, selected items and spells. Avoid matching a translated label.
2. Reuse the heading calculation and target used by the actual click. Check precise world picking, deck-to-root conversion, all 16 sectors and rounding at sector boundaries against `dp.java`. Derive the preview without sending an input. For confirmation reuse `clientState.helmHeading`, including the entity identity and expiry. Both minimap and world clicks feed this state.
3. Follow `gm.java` into `uu.cp` and `mp.ck`. Draw in the root 3D scene at the client focus and reference height. One heading step is 128 of 2048 angle units. The radial distance in fine units is `max(512, trunc(1400 - 4 * decodedFy / (decodedFx / 334)))`. Resolve the decoded projection values against the current camera before porting. The offsets are the negative, truncated sine and cosine products. Preserve reference orientation, depth, alpha and camera scaling. Check `web/scene.js`, `web/render/render/worldEntityMotion.js` and the existing model draw paths.
4. Keep the minimap sprites in `web/widgets/gl/widgetsGl/renderWidgetTree.js` independent. Preserve the single outgoing command and drop stale state on release, control transfer, removal, replacement, camera reset and disconnect. Preserve the existing packet path.

**Acceptance** — Show preview, confirmation, equal-direction suppression, differing directions and expiry. Test all 16 headings, world and minimap clicks, changing yaw and pitch, deck and water targets, motion, passengers and reboarding. Check that hovering never steers, each click sends once and a reused entity ID cannot inherit an arrow. Capture player-view screenshots before clicking, immediately after and after expiry, with the minimap visible.

## 3 · Overlapping boats and the shadow-like appearance

### What is already working

The server sends priority 2 for the rider's own boat and 1 for observed boats in the normal boarding and tracking paths. Trace `net/worldentity_codecs.py`, `net/worldentity_info.py`, `web/network/packet/ServerBinaryDecoder.js` and `web/game/OsrsClient.js` through to `entity.drawMode`.

The browser already computes temporary overlap for the minimap in `web/widgets/gl/minimapWorlds.js`. It accounts for the occupied deck, previously placed vessels and eligible root actors. `renderWidgetTree.js` skips the hidden hull and nested dots. The 3D renderer lacks the corresponding flattened and tinted presentation.

### Rev243 behaviour and implementation

- `gm.java:560–609`, `ky.java` and `ih.java:58–203` establish placement order and overlap eligibility. `cc.cv` handles actor tests. Keep the occupied vessel visible. Do not hide every nearby boat or equate an overlap with a despawn.
- `gf.java:60–136` passes the overlap result to the child scene and gates normal interaction and child drawing. `sd.java:178–196` sets vertical scale to 0.01, applies an offset of −1200 in the client transform, and sets a scene tint. The normal path restores scale 1, zero offset and clears tint. See `eu.java:2877–2888` for matrix order. Translate model units, axis signs and transform order to WebGL before applying these numbers.
- `oc.java:285,359–360` and `web/rs/config/worldentitytype/WorldEntityType.js` supply the packed HSL tint from opcode 27, default 39188. Use the decoded `sceneTintHsl`. The shadow-like appearance comes from the transformed scene. Its exact appearance still needs a side-by-side visual check.
- `sd.java:673,860–863` and `client.java:4174` connect the same overlap state to minimap suppression. Move the shared decision to a per-frame world calculation accessible to both views, even with the minimap closed. Keep visual flattening out of movement, collision, camera targeting and saved boat coordinates.
- Review `web/render/WorldEntityAnimator.js` (`compose`), `web/scene.js` (`bindWorldEntity`, deck meshes, actors and overlays), `web/render/WebGLOsrsRenderer.js` and picking. Cover hull, deck scenery, occupants, overheads, effects and menu hits together. Ensure the effect clears immediately when the boats separate, without reloading the deck.
- **3a · Ground markers** — `web/game/plugins/groundmarkers/GroundMarkerOverlay.js` projects every deck. A prior test using the existing marker fixture emitted one outline both before and after setting `deck.hidden`. Skip projection while hidden and keep the saved marker so it returns on separation. This is a consistency recommendation for the plugin. The gamepack alone does not establish RuneLite plugin policy.

**Acceptance** — Use two clients with a raft and a sloop. Test both boarding orders and both viewpoints. Begin four tiles apart, approach, overlap, rotate, cross fully and separate. Each rider must retain a normal view of their own vessel. Only eligible competing boats take the overlap appearance and disappear from the minimap. Repeat with a shore observer, a nearby actor, delayed meshes, border re-entry, genuine replacement, coast and reboard. Check for lingering outlines, full-height passengers, stale hit targets and false disappearances. Capture the same scene from each client before, during and after crossing.

## 4 · Bridge cutouts and linked scenery

**Reproduction from cache 2796** — At `(2885, 3556, 0)`, object 1911 is a shape-9 diagonal wall, rotation 1. The scene contains it. The plane-1 bridge flag is 2 and the upper shaped overlay has no underlay. The terrain retains the linked ground but the minimap wall list drops the wall. This is a data-level reproduction. Confirm the final visible pixels in-game.

- In `eu.java:493–546,3311` the client preserves the previous ground tile and its scenery. `client.ob:9092` checks plane 0, the bridge flag and zero packed base RGB. `client.hg:24942` and `client.si:32160` visit the linked, current and promoted layers in order during both passes. `client.ud:2999` draws eligible scenery.
- In `web/render/loader/SdMapDataLoader.js`, `minimapScene` stores lower terrain in `below` but drops lower locations when subtracting the bridge flag produces level −1. `web/rs/map/MinimapImageRenderer.js` handles the terrain and only current/promoted scenery. Follow through to `web/widgets/gl/MinimapScenery.js` for slot ordering and border deduplication.
- Preserve eligible lower scenery separately and apply the same visibility conditions as the reference. Avoid exposing everything underneath an opaque bridge. Check compact and shared scenes, instances, partial location updates, floor changes and cached data compatibility.

**Acceptance** — Add a failing regression for the real tile plus synthetic lower walls, mapscene sprites and floor decorations. Include opaque bridges, cutouts, no bridge, promoted floors and removal. Check multiple zooms and rotations. Preserve 3D collision and location levels.

## 5 · Landmark overlap across map squares

`kc.java:141–175` scans the full 104×104 scene with X outermost and Y innermost. `client.lo:14456` draws in that order. `extractMinimapIcons` sorts within each square, but `getMinimapMaps` and `renderWidgetTree.js` draw one square at a time. Merge visible landmark lists by global tile X then Y. Preserve sprite trim, projection, clipping and ordering relative to dots, flags and hints. Avoid sorting the entire loaded world every frame.

The earlier cache-backed Chromium comparison changed only the landmark ordering. Numbers are differing pixels between those two browser draw orders at yaw zero. They are useful test targets, not a live RuneLite screenshot comparison.

| View centre, plane 0 | 2 px/tile | 3 px/tile | 4 px/tile |
|---|---:|---:|---:|
| 3186, 2368 | 75 | 55 | 11 |
| 2171, 3326 | 53 | 21 | 0 |
| 1756, 3071 | 20 | 0 | 0 |

**Acceptance** — Test overlapping symbols in adjacent squares and a same-square control. Reverse loading order, cross the seam and verify rotation, zoom, interface scaling and icon updates. Preserve existing sprite warming and redraw behaviour.

## Deferred items

- Middle-click walking or steering with mouse camera disabled is a smaller input-parity issue. Trace `hu.java:603–662`, script opcode 3110, `WidgetInputController.js` and camera input together.
- Keep the existing dynamic renderer at zoom 4 when zoom is disabled unless a specific visible defect warrants implementing the separate legacy path.
- Update `docs/Python_RS-Minimap.md` with the rev243 evidence as each step lands. Keep useful historical rev239 test provenance.

## Verification and handoff

Run `python -m tools.verify --full` including the separate four-login flow.
The focused commands below supplement the full run.

Run from the repository root with a compatible Node release, Python, Playwright, cache 2796 and Chromium. Set `PYTHON_RS_CHROMIUM` to the local executable when using a custom Chromium installation.

```sh
node --test tests/test_web_camera_follow.mjs tests/test_web_camera_viewport.mjs tests/minimap-*.test.mjs tests/ground-markers.test.mjs \
  tests/teleport-boarding.test.mjs tests/test_web_shared_scene.mjs \
  tests/test_web_loc_updates.mjs tests/test_web_world_entities.mjs \
  tests/test_web_world_menu.mjs

python -B -m unittest tests.test_web_camera_follow tests.test_web_browser_ticks tests.test_protocol_movement \
  tests.test_web_minimap_scenery tests.test_web_minimap_icons \
  tests.test_web_minimap_sailing tests.test_web_minimap_markers
```

Check the browser tests actually ran. They skip without a recognised cache. If server behaviour changes, add relevant sailing, tracking and packet tests. Report automated results, player-view evidence and remaining uncertainty separately.

### Suggested next-session prompt

> Implement sections 3 and 3a only on the latest `rev243_pure_python`. Read AGENTS.md and the sailing handover. Trace vessel placement, overlap, rendering, interaction, minimap suppression and ground markers against the supplied RuneLite rev243 direct source, GPU 1.13.10, cache 2796 and TSPS. Preserve C1–C3 and both navigation arrows. Remove superseded logic, test both boarding orders and viewpoints and run full verification with cache 2796 and Chromium. Separate measurements, reference calculations and outstanding visual checks. Update the docs, push and verify the remote commit. Stop before section 4.
