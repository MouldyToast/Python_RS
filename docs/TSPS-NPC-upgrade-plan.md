# Revision 243 WebGL actor upgrade plan

Use revision **243** and cache **2796**. Follow the caller, callee and execution
order on the latest TSPS `main` and record the commit used. Its `client/` paths
correspond to Python_RS `web/`. The cache 2777 results below record earlier
verification runs. [TSPS main](https://github.com/RSPSApp/tsps/tree/main)

## Renderer backend

TSPS `b144452e` prefers WebGPU after an adapter probe and falls back to WebGL.
Python_RS uses WebGL2. The WebGL path batches compatible opaque scenery ranges
through `DrawBackend`, which the renderer initialises from its core module.
Safari and browsers without the extension submit the same ranges as single
draws. Python_RS uses non-indexed scenery vertices for this pass.
[TSPS initialisation](https://github.com/RSPSApp/tsps/blob/b144452e160ff2b5dd4c47161abbd3be2f096a87/client/render/render/init/core.ts#L234-L246) ·
[TSPS draw backend](https://github.com/RSPSApp/tsps/blob/b144452e160ff2b5dd4c47161abbd3be2f096a87/client/render/DrawBackend.ts)

Startup now follows `OsrsClientApp → GameRenderers.pickRendererType → OsrsClient →
GameRenderers.createRenderer`. The live app and terrain profiler load scenes
through the selected renderer. Source-square worker requests are owned by
`render/render/streaming2`. WebGL2 is the available backend.
[TSPS renderer selection](https://github.com/RSPSApp/tsps/blob/b144452e160ff2b5dd4c47161abbd3be2f096a87/client/game/GameRenderers.ts) ·
[TSPS WebGL map loading](https://github.com/RSPSApp/tsps/blob/b144452e160ff2b5dd4c47161abbd3be2f096a87/client/render/render/streaming2.ts#L193)

Map streaming follows TSPS `MapManager` in separating the drawn near group
from offscreen warmup. Each window publishes its required squares before warming
one offscreen square at a time. Offscreen work stays outside the active draw
list and is cancelled when the window changes.
[TSPS map scheduling and publication](https://github.com/RSPSApp/tsps/blob/b144452e160ff2b5dd4c47161abbd3be2f096a87/client/game/MapManager.ts#L949-L991)

The WebGL frame pass now renders to a scene texture and presents it through
`SceneFrameHold`. A teleport holds the last ready scene for up to ten seconds
while the destination loads. Walking keeps drawing when the player's square is
ready, and resizing or logging out invalidates the held image. The default
canvas skips hardware antialiasing because the scene framebuffer resolves its
own multisample color target. Chromium with cache 2796 retained a pixel-identical
Lumbridge frame during a delayed teleport to (2976, 3360), then drew the
destination after its map group loaded.
[TSPS hold state](https://github.com/RSPSApp/tsps/blob/b144452e160ff2b5dd4c47161abbd3be2f096a87/client/render/SceneFrameHold.ts) ·
[TSPS WebGL frame](https://github.com/RSPSApp/tsps/blob/b144452e160ff2b5dd4c47161abbd3be2f096a87/client/render/render/frame/render.ts#L555-L572)

- [ ] Port the WebGPU world backend across the shared map worker and frame submission paths. Register it in `GameRenderers`, prefer it after a successful adapter probe, and verify the WebGL fallback.
- [ ] Port WebGPU NPC label posing and worker fallback through the corresponding actor modules. Measure matched Lumbridge frames with cache 2796.

## Player movement

Revision 243 browser snapshots enter `PlayerMovementSync.receiveUpdate` for
both the local player and observers. That module reconciles the confirmed
endpoint with the active path.
`OsrsClient.runClientTicks` updates interaction orientation, advances
`PlayerEcs`, then steps `PlayerAnimController` each 20 ms client cycle.
`GameRenderer` sets the render fraction for the frame, and the model, camera
and overheads read the interpolated fine coordinates through the same actor
accessor. The player renderer consumes the cycle-selected pose.
[TSPS sync](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/game/sync/PlayerSyncManager.ts#L425) ·
[TSPS movement](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/game/movement/PlayerMovementSync.ts#L398) ·
[TSPS cycle](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/game/OsrsClient.ts#L7111) ·
[TSPS rendering](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/game/GameRenderer.ts#L892)

The paired replay against TSPS `88c79235` matched fine coordinates, yaw,
sequence, frame and frame cycle for isolated two-tile runs, repeated 12- and
20-tile runs with updates every 600 ms, and the Lumbridge corner with and
without an update mid-turn. Straight runs reached their first two-tile
endpoint in 32 cycles. Cache 2796 revision hashes matched, and loc 10778 at
(3223,3217,0) supplied flag `0x20100` for the corner replay. The corner
reached (3224,3218,0) on cycle 16, selected sequence 822 at speed 4 on
cycle 17, and reached (3224,3217,0) on cycle 40. The native compact movement
test verifies the revision-243 wire bytes. In a live server test with two
Chromium sessions on cache 2796, the server followed the specified corner
waypoints after both clients faced east. The moving client and observer
both reached the turn and destination on the same cycles as the replay.
The browser derives run waypoints through `OsrsRouteFinder32.findRouteSize1`
when the collision generation is ready. Ordinary map squares build collision
from bordered cache terrain and loc records and apply the current loc
overrides. Instances use the rotated destination placements, then publish
collision with the map data. The logical plane is clamped before lookup, and
the scene shifts bridge clipping onto the logical plane. World-entity deck
movement uses the TSPS open-floor branch. The browser snapshot carries
traversal after the server's temporary speed decision, and the native
revision-243 movement bytes retain their existing format. Both Chromium
clients reproduced the 16-cycle waypoint and 40-cycle arrival with the
waypoint removed from their incoming snapshots. The paired replay also
matched TSPS for 2-, 12- and 20-tile runs and an update mid-turn. A live
open-and-close cycle for door 1535 at (3226,3223,0) cleared and restored
the east wall flag through the ordinary zone packet and map reload path.
[TSPS scene collision](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/rs/scene/SceneBuilder.ts#L507) ·
[TSPS collision lookup](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/render/render/collision.ts#L191) ·
[TSPS route finder](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/game/movement/OsrsRouteFinder32.ts)

Both Chromium clients entered a copy of Lumbridge map square (50,50),
reconstructed the same run at (6455,50,0) through (6456,50,0) to
(6456,49,0) in 40 cycles with the bridge waypoint removed, and returned to
the root scene. Keep the confirmed waypoint fallback for unpublished map
squares, pending loc generations and old scene exports.

Exact movement advances in `PlayerEcs` with the action sequence state
from before the client cycle. Frame-based actions gate displacement between
the exact move's start and end. Skeletal actions and the final cycle advance
without that gate. `PlayerAnimController` holds a delayed action at one
while its captured path steps remain. The capture precedes deferred movement
in the same snapshot. Five 40-cycle fixtures matched TSPS for positioning,
yaw, action frame and frame cycle. The fixtures cover frame-based, delayed
and skeletal exact moves and delayed actions on a queued path. Both live
Chromium clients reached (3227,3218,0) during an exact move with cache
sequence 424 and showed frames where the position held.
[TSPS exact movement](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/game/ecs/PlayerEcs.ts#L2067) ·
[TSPS action timing](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/game/PlayerAnimController.ts#L123) ·
[TSPS deferred movement](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/game/sync/PlayerSyncManager.ts#L425)

The WebGL renderer builds the compact revision-243 deck through the instance
worker and keeps the resident mesh while a loc change rebuilds it.
`WorldEntityAnimator` samples the cache 2796 idle root bone. The frame tick
then interpolates the entity and updates deck placement. The rider camera
follows the projected root-world point, and both player and NPC draws use the
deck height map and transform.
In a live Port Sarim test, the rider and an observer each installed a deck
mesh, sampled sequence 13424, and submitted player draws while the rider
walked to (6432,33,1) and the raft translated and turned.
[TSPS deck loading](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/render/render/worldEntity.ts#L193) ·
[TSPS deck motion](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/render/render/worldEntityMotion.ts#L31) ·
[TSPS camera follow](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/render/render/camera2.ts#L198)

TSPS's view-space idle transform rotates around the camera origin, making the
hull rise and sink with camera depth. Python_RS applies the same cache idle
rotation around the placed hull centre at the existing waterline. Sequence
13424 moves that centre by up to 5.12 model units in either direction and
pitches the ends of the raft around it. Hull rendering, actors, effects, and
picking continue to use the same deck transform.
[TSPS idle composition](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/render/WorldEntityAnimator.ts#L147)

Both clients queued each `WORLDENTITY_INFO` movement in `WorldEntity`, but
played the newest target over 34 client cycles even though the server sent a
new target every 30. The renderer periodically traversed two steps in one
segment. At 144 Hz the first surge reproduced 7.21 seconds into a replay of
steady movement. Python_RS now buffers three client cycles at the start and
plays each queued update in order over one server tick. The packet decoder
still bases deltas on the latest server target.
[TSPS packet caller](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/game/OsrsClient.ts#L9232) ·
[TSPS movement queue](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/game/worldview/WorldEntity.ts#L89)

### Sailing player priority and occlusion

On the raft, skiff and sloop, the animated player and steering gear are
separate models. The helm can hide the far hand while the near hand covers
the helm. Resolve those contacts by testing the whole player against scene
depth. Within the player, draw faces in the order defined by the model
priorities and camera. The former left-hand, sleeve and raft right-foot masks,
skin-colour test and raft-only pose and lift rules have been removed.

| Cache 2796 | Player grab / hold / trim start, loop, end | Helm equivalents | Base steering model |
| --- | --- | --- | --- |
| Raft | 13340–13344 | 13335–13339 | 58197 |
| Skiff | 13351–13355 | 13346–13350 | 58204 |
| Sloop | 13362–13366 | 13357–13361 | 58206 |

**Player assembly.** The [native mask](../net/player_masks.py) emits
twelve slots. The [browser snapshot](../net/browser_server.py) sends visible
item IDs and the design. [Hand overrides](../web/rs/config/player/Equipment.js)
replace slots 3 and 5 before the worker resolves the appearance key.
[PlayerModelLoader](../web/rs/config/player/PlayerModelLoader.js) handles
both startup and worn models. Leave negative kits empty and suppress kits
covered by wear positions 2 and 3. Follow rev243 `om.ac` and `or.ab` for
each multipart kit and wearable. Apply the wearable's gender-specific Y
offset and material substitutions before combining slots 0–11 in `ld.au`
order. Apply body colours to the assembled model before lighting.

`eb.ck` retains the first matching XYZ vertex's skin and weights. Keep face
order, alpha, bias and fixed or per-face priorities through both merges.
[TSPS](https://github.com/RSPSApp/tsps/blob/e07978c2a2978e801484435b52df8fd120bea111/client/rs/config/player/PlayerModelLoader.ts)
uses slot order for vertices and a separate layer order for faces. The
browser follows RuneLite slot order for both. Keep original priorities
0–11, including equipment, out of the packed NPC and effect bands.

1. [Helm](../content/skills/sailing/sailing_helm.py) and
   [trim](../content/skills/sailing/sailing_trim.py) send the player sequence
   and the matching deck location animation. The player update and browser
   snapshot feed [PlayerAnimController](../web/game/PlayerAnimController.js).
   Keep the two clocks separate. The deck track uses the tick timestamp.
2. [PlayerRenderer](../web/render/player/PlayerRenderer.js) shares a
   [geometry buffer and sorting inputs](../web/scene_geometry.js) per
   appearance and pose. Both consume the same final vertices from
   [ModelAnimation](../web/rs/model/ModelAnimation.js). Use float32 pivots,
   rotations and scaling for players. Sort the startup avatar, last loaded
   appearance, unanimated crowd idle and NPC-transformed players too.
   Actual NPCs keep their own render paths. The helm sequence list only
   controls placement. Sequence opcode 16 supplies 8 cache units for all
   15 actions. Drawing and picking revert to normal clearance on release.
3. [PlayerFaceOrder](../web/render/player/PlayerFaceOrder.js) takes the
   current deck model-view or root view matrix, standing height and heading
   per player. Apply orientation and translation in fine units. Divide
   view X and downward Y by view Z before viewport scaling. Retain faces
   with any vertex nearer than 50 for GPU clipping. For the others, reject
   nonpositive projected area. Sort far to near within each priority and
   preserve model order on ties. Insert 10 then 11 before groups 0, 3 and 5
   only when the next bucket exceeds the integer mean for (1,2), (3,4)
   or (6,8) respectively. An empty pair has threshold zero. Finish the
   remaining special faces last.
4. [The scene](../web/scene.js) passes the ordered indices to
   [drawSortedActor](../web/render/DrawBackend.js). Test against the scene
   with depth writes off, then replay with colour off. Match RuneLite's
   reversed `GREATER` with forward `LESS` and restore the scene's `LEQUAL`.
   Defer faces with nonzero transparency in the same order, with depth
   writes disabled. Read the actual animated byte, including 1–3.
   [The shader](../web/render/render/init/shaders.js) checks texture
   cutouts at mip zero. RuneLite adds unsigned face bias divided by 128
   to clip Z of 100. Apply the same fraction to WebGL's reciprocal depth
   term. This is independent of face priority. Leave the signed scenery
   stream, NPC floor projection and effect bias separate.
5. [LocModelLoader](../web/rs/config/loctype/LocModelLoader.js) preserves
   fractional positions for classic animation in float instance buffers,
   including the steering models. Keep this independent of frame smoothing.
   [Picking](../web/game/scene/SceneRaycaster.js) uses the same precision
   for the authored frame and separates cached meshes from ordinary packed
   scenery. Skeletal locs keep their own rounding.

**Reference.** Use the injected 1.13.10 client for revision 243. In the
direct decompilation follow `od.java` (sequence offset), `da.java` and
`eu.java` (placement) and `cz.java` (sorted render mode).
[Remove vertex snapping](https://github.com/runelite/runelite/blob/runelite-parent-1.13.10/runelite-client/src/main/java/net/runelite/client/plugins/gpu/GpuPluginConfig.java#L224-L233)
defaults to enabled. `GpuPlugin.setupGpuFlags` sets flag `0x8`, so `fq.dc`
calls `fq.on` for float transforms. Disabling that setting selects the
integer path `fq.ud`. The RuneLite GPU plugin supplies the
[face ordering](https://github.com/runelite/runelite/blob/runelite-parent-1.13.10/runelite-client/src/main/java/net/runelite/client/plugins/gpu/ModelUploader.java)
and [draw passes](https://github.com/runelite/runelite/blob/runelite-parent-1.13.10/runelite-client/src/main/java/net/runelite/client/plugins/gpu/VAO.java#L141-L174).
The injected `er.getRenderMode` calls `vj`, which dispatches to
`cz.az`. Its unconditional `fh.at` is 2, `RENDERMODE_SORTED_NO_DEPTH`.
`GpuPlugin.drawTemp` uses that mode in root and sailing views.
`Zone.flush` draws temporary alpha without depth writes.
[TSPS main](https://github.com/RSPSApp/tsps/tree/e07978c2a2978e801484435b52df8fd120bea111)
at `e07978c2a2978e801484435b52df8fd120bea111` uses
[instanced placement and label matrices](https://github.com/RSPSApp/tsps/blob/e07978c2a2978e801484435b52df8fd120bea111/client/render/shaders/player.vert.glsl).
Those draws share one triangle order and apply synthetic equipment
bias. Python_RS shares uploads but orders each placement independently.

**Projection reference.** Follow `GpuPlugin.drawTemp` and
`ModelUploader.uploadSortedModel` through `ei.project`, `vp.dj` and `vp.aw`.
Use [Perspective](https://github.com/runelite/runelite/blob/runelite-parent-1.13.10/runelite-api/src/main/java/net/runelite/api/Perspective.java#L56-L86)
for the 2048-step float facing. The injected bytecode adds translation
last on all three axes, despite the grouping in the direct decompilation.
Round each product and sum to float32. Truncate the origin and vertex
depths separately. Add the posed cylinder radius from `fq.wv` after
integer division of the three relative depths by three. Keep the combined
clip matrix for screen projection and scene operations.

**Bandos regression.** With bare hands, 13341 frame 6, yaw π + 0.07,
pitch 0.54 and distance 3.7, face 479 is nearly edge-on. View-space
projection culls it. The mean bucket for priorities 3 and 4 becomes 190.
Priority 10 faces 867 and 868 tie that mean, so they draw after the legs.
Moving viewport scale into the winding test can flip the sign and move
both chestplate faces ahead of the legs. Compare original face IDs after
accounting for hidden faces skipped by the browser buffer.

**Port Sarim placement.** Start at the boarding tile. Follow
[the helm route](../content/skills/sailing/sailing_gangplank.py) and normal
location approach. The player’s tile relative to the helm was (0, 0) for
the raft, (0, −1) for the skiff and (+1, −1) for the sloop in X/Z. Use
these measured positions in the comparison. Forcing all players onto
the helm tile puts the sloop rider outside the boat. These are test inputs,
never offsets to add in the renderer.

**Precision regression.** With the default male kits, raft hold 13341
frame 8, idle 13424 cycle 17, yaw 225° and pitch 0.4, sleeve face 101
(model 26632 face 47, priority 10) must draw before torso face 2
(model 28515 face 2, priority 3). With snapped
vertices the sleeve bucket was −24 against the 3/4 mean of −22. With
float transforms it is −20 against −21. The strict comparison now inserts
the sleeve first. The torso covers it at (414, 205) in the 974 × 640
reference view even with the oar removed.

**Scope.** Compare independently assembled Java cache models. Female
torso 18554 owns the neck seam before hair 403. The second Bandos
chestplate model 28826 owns the wrists before bare hands 176. Keep
pose, face order and player-versus-scene depth checks separate.
Live hardware, transparent equipment and a second live account still need
visual verification.

**Regression checks.** Run
`python -m tools.verify tests.test_web_helm_rendering tests.test_web_scene_depth tests/test_web_player_actions.mjs tests/test_web_worn_player.mjs tests/test_web_cache_mesh_location.mjs`.
The cache test checks all 252 action frames for default male, female and
Bandos players and 147 steering frames against injected-client digests.
It checks the female Bow-sword offset, animated raft shoulder case,
local and observed hold frame 6, Java triangle orders for eight views per
boat, all Bandos raft grab and hold frames in sixteen views, release and
the land control. Idle 808 and walk 819 use all authored frames for the
three appearances in sixteen views. Verify Java position and face-ID
digests including hidden-face gaps. The shader test covers both
priority extremes, signed scenery and unsigned player bias, helm
contact, a second player behind or tied with replayed depth, low
transparency, texture cutouts and restored depth state. Keep raw
cache assets and the reference client outside the repo.

Before the precision change, a Node 24.24.0 microbenchmark rotated through the eight cameras using
cached hold frame 6 for 1,000 iterations after 100 warmups. The median
and p95 for ordering one default raft rider were 0.024 and 0.099 ms.
For four simultaneous sorts (default raft, recoloured skiff, equipped
sloop and equipped raft) they were 0.201 and 0.271 ms. This excludes
animation, buffer upload and GPU time.

### Deck animation timing

The raft helm now starts its animation from the tick message timestamp. In
a Port Sarim Chromium trace with cache 2796, player hold sequence 13341 and
deck helm sequence 13336 arrived together. Before the fix the deck worker
returned 418 ms after receipt, the mesh installed at 487 ms, and the first
paired draw showed player frame 5 and helm frame 0. After the fix the first
paired draw was at 625 ms and showed player frame 6 and helm frame 3. Two
hold replays kept the original start time. Across 173 paired hold draws,
168 showed the corresponding keyframes and five showed the helm advancing
one client cycle ahead at a shared frame boundary. TSPS starts classic loc
stepping one cycle back, and the player steps after its frame-length counter
is exceeded. A different loc sequence starts from its own packet timestamp.
[TSPS helm pair and replay](https://github.com/RSPSApp/tsps/blob/572c224c462a594bd9a6221f6f68f40c52992a68/server/plugins/skills/sailing/Helm.Sailing.js#L151) ·
[TSPS deck override replay](https://github.com/RSPSApp/tsps/blob/572c224c462a594bd9a6221f6f68f40c52992a68/client/render/render/locs2.ts#L278) ·
[TSPS classic loc stepping](https://github.com/RSPSApp/tsps/blob/572c224c462a594bd9a6221f6f68f40c52992a68/client/render/loc/LocAnimated.ts#L157)

Idle helms use the authored keyframe cadence. Cache 2796 sequence 13334
for the raft has six 200 ms frames. Skiff and sloop idle sequences 13345
and 13356 each have four 600 ms frames. The prior raft renderer still
completed a loop in 1.2 seconds, but it baked 24 poses and could move a
helm vertex about 6.5 units in a 40 ms interval. Excluding these three
idle sequences from scenery smoothing restores the six or four authored
poses at their original intervals. Grab, hold and trim sequences use
their existing playback paths.
[TSPS scenery smoothing default](https://github.com/RSPSApp/tsps/blob/49caf79dbab6364a68dd43a9692d326074983aed/client/game/plugins/animationsmoothing/AnimationSmoothingPlugin.ts#L14) ·
[TSPS cache frame stepping](https://github.com/RSPSApp/tsps/blob/49caf79dbab6364a68dd43a9692d326074983aed/client/render/loc/LocAnimated.ts#L157)

Port gangplanks and mooring points now board a guest onto the owner's
existing world entity. The revision 243 name prompt uses script 109 and
`RESUME_P_NAMEDIALOG` (opcode 9, null-terminated name). The gangplank's
`Board-friend` operation and the boat list's component 934:8 share the
same continuation. It checks the owner's online visibility, that the owner
is aboard their own boat at this dock, and the cache's player capacity of
2, 5 or 10. A guest follows the captain's deck and returns ashore when the
captain leaves. Boarding updates the guest panel and passenger count
without writing any personal boat slot to the guest.

Disembarking saves the boat's dock and fine pose per owned slot. The
gangplank's revision 243 `Board-previous` action selects the last personally
boarded slot and shares the dock checks of ordinary boarding. It can reuse
the tracked moored deck or rebuild it at the saved pose after a despawn.
The Python implementation retains its existing starter-boat path and can
assign a dock on the first boarding of an older ownership record without
saved docking data. `Board-previous` uses the revision 243 cache operation
and TSPS's owned-slot boarding rules.
A two-client Chromium run with cache 2796 checked the gangplank and boat
list prompts, guest membership, return to shore when the owner
disembarked, and reboarding with both a tracked moored deck and a newly
allocated deck at the saved pose.
[TSPS gangplank guest and selection handlers](https://github.com/RSPSApp/tsps/blob/851c9dcb107e517397ed38f532b0fe24e5d6a38e/server/plugins/skills/sailing/Gangplank.Sailing.js#L67) ·
[TSPS guest membership and owned boarding rules](https://github.com/RSPSApp/tsps/blob/851c9dcb107e517397ed38f532b0fe24e5d6a38e/server/src/main/typescript/elvarg/game/content/sailing/Sailing.ts#L185) ·
[TSPS guest panel](https://github.com/RSPSApp/tsps/blob/851c9dcb107e517397ed38f532b0fe24e5d6a38e/server/plugins/skills/sailing/Panel.Sailing.js#L130)

SceneRaycaster and terrain picking undo the deck's rendered model-view
transform. The picked loc keeps its native deck tile, plane and world
entity ID. Menus use the deck's own loc option mask. The native
`SET_INTERACTION_MODE` and `RESET_INTERACTION_MODE` packets control
walking and the pinned `Set heading` row. The browser sends the
16-way heading through revision 243's `SET_HEADING` byte transform.
[TSPS raycaster setup](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/render/WebGLOsrsRenderer.ts#L856) ·
[TSPS terrain ray](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/render/render/worldEntity2.ts#L213) ·
[TSPS helm steering](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/game/sailing/HelmSteering.ts#L43)

TSPS's `SdMapDataLoader.buildTerrainPickData` includes the hidden faces
of authored terrain tiles. Cache 2796 overlay 161 is transparent magenta
and forms the raft's plane-1 strip, 32 model units above the water.
Python_RS now builds the deck picker from those authored faces. The
nearest-hit test selects the deck above the water. In the live Port Sarim
test a Chromium canvas click on (6435,35,1) sent `MOVE_GAMECLICK` for
(6435,35). The server moved the rider there from (6435,36,1).
[TSPS terrain model pick data](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/render/loader/SdMapDataLoader.ts#L272) ·
[TSPS nearest terrain hit](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/render/render/terrain/pick.ts#L290)

Static ship menus now follow TSPS's `checkInteractions` world-entity
option path. The cache 2796 config 9 supplies The Zenith's Board slot,
which becomes Disembark on that deck. The browser gateway sends the
native revision-243 `OPWORLDENTITY1` packet for both. The index and
control-byte order come from rsprox's v243 decoders. The server checks
the observer's allocated entity, ship visibility and the TSPS boarding
range before transferring the player. Disembark restores the saved shore
tile or the player's own boat without despawning it.
The live Chromium fixture placed The Zenith beside the Port Sarim raft,
then boarded it and returned to the same raft tile through real menu clicks.
Static ships are spawned by their owning content, as in TSPS.
[TSPS browser menu](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/render/render/interact/check.ts#L962) ·
[TSPS static ship hook](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/server/plugins/skills/sailing/StaticShipHooks.Sailing.js#L6) ·
[rsprox revision 243 decoder](https://github.com/blurite/rsprox/blob/ff7f31d0ab2bb50f6d17955cbf714ef71923eafa/protocol/osrs-243/src/main/kotlin/net/rsprox/protocol/v243/game/incoming/decoder/codec/worldentities/OpWorldEntity1Decoder.kt)

Ground items now follow TSPS's world-view grouping in `draw3`. Deck
piles render on the overlay's interaction plane and use the same inverse
model-view ray as deck scenery. The gateway includes piles on tracked decks
and accepts native item actions on the player's current world. The live
revision-243/cache-2796 Chromium fixture drew a stack of 17 coins
(item 995) on the Port Sarim raft at (6435,35,1). Choosing Take sent option
3 through `OPOBJ3_V2`; the server removed the stack while the rider
remained aboard.
[TSPS ground item grouping](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/render/render/draw3.ts#L194) ·
[TSPS deck item height](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/render/ground/GroundItemMeshBuilder.ts#L126)

World spot animations follow TSPS's spot subscription through
`registerWorldSpotAnimation`, `GfxManager.spawnAtTile`, and the overlay
placement in `draw`. The browser keeps the active world and zone on native
revision-243 `MAP_ANIM`, and uses the observer's build base for
`MAP_ANIM_SPECIFIC`. A sail graphic takes its height from its deck and
draws with the ship's transform. Attached graphics follow their actor,
and specific NPC graphics resolve slots within the packet's world view.
[TSPS spot subscription](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/game/OsrsClient.ts#L3600) ·
[TSPS world graphic draw](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/render/render/draw.ts#L516)

`PROJANIM_SPECIFIC_V5` follows the projectile manager's endpoint lookup
and deck-to-world projection. Flight uses root coordinates. A moving
actor target is resolved again during flight, including when the target's
deck turns. Live Chromium with cache 2796 drew the Port Sarim raft's sail
graphic, a tile graphic and an attached player graphic for both the rider
and a shore observer. Both clients also drew deck-to-deck and shore-to-deck
projectiles over Port Sarim. The replay checks a rotating target deck and
isolates NPCs that reuse the same slot in different worlds.
[TSPS projectile launch](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/game/OsrsClient.ts#L5723) ·
[TSPS endpoint projection](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/render/projectiles/ProjectileManager.ts#L42)

Deck scenes follow TSPS's `SdMapDataLoader` and skip the HD terrain-gap
pass when they have a world-entity placement. Visible floors still draw
and the raycaster retains authored hidden faces. In Chromium with cache
2796, the Port Sarim raft had zero deck terrain triangles in the draw
buffer and ten authored faces in the picking buffer. The sea remained
visible around the hull while the facility models drew above it.
[TSPS terrain gate](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/render/loader/SdMapDataLoader.ts#L2060)

The revision-243 browser mounts the sailing groups in their native
gameframe slots. It tracks the server's `IF_OPENSUB`, `IF_CLOSESUB`, and
`IF_SETEVENTS_V2` before forwarding a sailing action. Sidepanel actions
follow `Panel.Sailing` and `Sidepanel.Sailing`: `937:33` through `937:35`
select tabs, `937:1` switches to combat, and cache widget `593:48` mounts
sailing again. The boat selector can resume its dynamic child through
CS2's `cc_resume_pausebutton` and the native `RESUME_PAUSEBUTTON`.
[TSPS panel routing](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/server/plugins/skills/sailing/Panel.Sailing.js#L332) ·
[TSPS sidepanel mounts and flags](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/server/plugins/skills/sailing/Sidepanel.Sailing.js#L163) ·
[TSPS CS2 pause handler](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/client/rs/cs2/handlers/WidgetOps.ts#L3444)

The Captain's Log keeps the clicked dropdown slot through script 8676's
redraw. The cargo grid reads inventory 963 through `INVOTHER_GETOBJ` and
`INVOTHER_TOTAL`, so withdrawals and deposits update container 963 in
the other-inventory namespace and notify listeners on 963. Quantity
operations use the clicked menu op. Examining an item leaves it in its
slot. [TSPS Captain's Log](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/server/plugins/skills/sailing/porttasks/Log.PortTasks.js) ·
[TSPS cargo operations](https://github.com/RSPSApp/tsps/blob/88c79235cd948192dfbebf65e34b370077ffb717/server/plugins/skills/sailing/CargoHold.Sailing.js#L386)

Live revision-243 Chromium clicks on cache 2796 changed the raft's Stats
tab, switched between Sailing and Combat in both directions, opened Port
Tasks from the Captain's Log menu, and closed the log. Withdraw-5 updated
the cargo stack from 17 to 12 in both the server inventory and the browser.
Selecting Board sent `RESUME_PAUSEBUTTON` for `934:5` slot 1.

- [ ] Verify shipyard customisation, crew assignment, and Barracuda Trial
  interfaces against their TSPS owners and revision-243 cache scripts.

The paired replay also matched all four run and crawl directions when
the fixture supplied the optional slots. The live appearance snapshot
currently carries the seven standard movement sequences.

## NPC updates and combat overlays

NPC clicks follow the frame interaction pass through `SceneRaycaster.collectNpcHitsForMap`,
`addNpcMenuEntries`, and `MenuAction`. Cache 2777 supplies names, action slots,
combat levels, and conditional options. Ordinary actions use the NPC's observer
slot in revision-243 `OPNPC1_V2` through `OPNPC5_V2`. Examine resolves the
observer's current NPC type and sends `EXAMINE_NPC`. The browser consumes the
`NPC_INFO` visibility mask, and a pinned menu checks the actor's spawn before
dispatching. In Chromium with cache 2777, right-click Examine on Lumbridge Man
3107 returned its examine text. Left-click Attack on Man 3108 entered combat
through `OPNPC2_V2`, and the NPC retaliated. [TSPS raycaster](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/game/scene/SceneRaycaster.ts) ·
[TSPS menu caller](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/render/render/interact/check.ts) ·
[TSPS action dispatch](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/ui/menu/MenuAction.ts)

World hover runs through the same menu builder as clicks. The rendered frame
refreshes the active menu using the live pointer and resident scene models.
`MINIMENU_ENTRY`, `MINIMENU_TYPE` and `MINIMENU_NUMOPS` expose that menu to
cache scripts 4725–4728. Root 161 draws its stock mouseover component (161:37)
with the cache fonts and option counts. Cache 2777 checks cover the corner label,
cursor box, mouseover setting and Choose Option suppression.
[TSPS frame interaction](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/render/render/frame/render.ts) ·
[TSPS minimenu snapshot](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/rs/cs2/minimenu.ts) ·
[TSPS mouse-following timers](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/game/widgets/WidgetTransmitProcessor.ts)

World player and ground-item hover share the same raycast, menu builder and
action dispatcher. The ground store resolves the top of each pile before
`draw3` rebuilds changed map meshes with cache models, quantity variants and
location support heights. Item menu entries follow the reverse pile order and
honour server action masks. Player entries use TSPS ordering with the
revision-243 `SET_PLAYER_OP` slots advertised by the server. Follow is slot 3,
Trade with is slot 4, and Report is slot 8. Chromium with cache 2777 drew a
Coins pile, verified the stock tooltip, sent Examine and Take, and checked
the player tooltip, menu and Follow against a second live client. Trade and
Report reach the native dispatcher and require their server services.
[TSPS ground store](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/game/data/ground/GroundItemStore.ts) ·
[TSPS ground draw](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/render/render/draw3.ts) ·
[TSPS player menu](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/render/render/interact/playerMenu.ts)

NPC speech follows the revision-243 `NPC_INFO` say block through
`OsrsClient.applyNpcBlocksBinary`, `NpcEcs`, and the frame pass to
`OverheadTextOverlay`. It uses cache font 496 and lasts 100 client cycles.
The native-packet test covers expiry and slot reuse. `OverheadPrayerOverlay`
uses cache opcode 102 for NPCs and the native appearance prayer icon for
players. Chromium on cache 2777 drew NPC speech and received the head icons
for Sigmund 991 and the local player through the live browser session.
[TSPS frame pass](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/render/render/frame/render.ts) ·
[TSPS overhead text](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/ui/devoverlay/OverheadTextOverlay.ts) ·
[TSPS prayer overlays](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/ui/devoverlay/OverheadPrayerOverlay.ts)

- [ ] Trace NPC head-icon overrides, spot-animation slots, timed tint/fade, base-animation overrides, model/type customisation and world-view fields from revision-243 producers through `OsrsClient.applyNpcBlocksBinary`. Check receipt order, start and end cycles, clearing and observer visibility.
- [ ] Review live hitsplat and headbar placement against the NPC’s ground anchor and model height. Verify the cow defend/death fallback during a live forced miss.

## Instance scenery and scene updates

Ordinary animated scenery carries SD triangle UVs from
`LocModelLoader.getModelAnimated` through `ModelData.light` and
`TextureMapper.computeTextureCoords` to the indexed frame draw. The pinned
TSPS mapper agreed with cache-2777 location IDs 198, 199, 1778, 2842, 3240,
3434 and 3567 over 36 combinations of models and orientations. Chromium drew
two distinct frames of millstones 1778 at (3166, 3306, plane 1) using only
cache groups for the animation. [TSPS TextureMapper](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/rs/model/TextureMapper.ts)

- [ ] Verify ordinary textured rest-to-animation transitions and trace any complex texture projections used by revision 243.
- [ ] Extend static submission beyond opaque, untextured shape 10. Cover textured and translucent batches, other shapes, wall offsets and bridge visibility.
- [ ] Finish textured animated scenery groups, including UVs. Verify texture coordinates and playback across instance replacement.
- [ ] Complete destination overrides, dynamic location updates, floor collision and bridge linking. Check upper-plane surfaces, cutouts, picking, culling and footprints.

## Actor models and movement

The cache-backed client selects NPC movement sequences from resident config
group 9 and sequence group 12. It follows the visible form and uses the
parent's set when the visible form defines neither idle nor walk. Cache 2777
matches the prior server results for 17,004 NPC definitions and 3,501
parent/form pairs, including Gertrude 7284 inheriting idle 808 and walk 819
from 3500. Browser ticks carry action IDs and timing. The client resolves the
definitions and movement sets directly from the cache. [TSPS movement sequence resolver](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/render/render/anim/npc.ts)

Player and NPC animation reads follow the cache loader factory through
`SeqTypeLoader`, `SeqFrameLoader` and `SkeletalSeqLoader` in live and exported
scene mode with cache 2777 attached. The Python sequence JSON endpoints and
the three Python animation modules have been retired. [TSPS render worker](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/game/worker/RenderDataWorker.ts)

- [ ] Compare player corner traversal and animation timing with pinned TSPS. Use the two-leg run from (3223,3218) via (3224,3218) to (3224,3217) to check speed and continuous run-pose selection for local and observed players.

## Shared cache and map streaming

Browser cache requests now serve the original DAT2 record, including its
container header, from the `.dat2` endpoint. `CacheIndex` decodes it through
`Container` before handing archive data to `Archive.decode`. Stored payloads
use a typed-array view, Bzip2 uses the same Foxglove/libbzip2 WASM build as
TSPS, and gzip uses the browser's decompression stream. Cache 2777 checks
matched all 2,372 browser-accessible Bzip2 groups against Python and compared
85 raw-route fixtures across all three compression types in Chromium.
[TSPS Container](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/rs/cache/Container.ts)

The live server serves cache groups instead of generating map, scenery
animation, or actor model JSON. This removes the browser server's dependency
on `web/export_scene.py` and retires `web/asset_cache.py`. Offline exports
keep `python -m web.export_scene` and run the same map, texture, and player
loaders as the live render worker. The viewer can serve the resulting hashed
files with `--scene-dir`. The Python location, mesh, and player model export
helpers have been retired. [TSPS render worker](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/game/worker/RenderDataWorker.ts)

Login art, graphics defaults, title sprites and bitmap fonts load through
cache indices 10, 17, 8 and 13. Combat overlay sprites and digits use the
same resident sprite and font indices. Chromium verified desktop and mobile
login resizing and drew the damage sprite, health bar and digit from the
cache with an exported map attached. The Python title and combat overlay
asset routes are retired. [TSPS login asset loader](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/game/login/renderer/assets.ts) · [TSPS hitsplat sprites](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/ui/devoverlay/HitsplatOverlay.ts)

Ordinary cache-2777 squares check the worker's `MapSquareCache` in IndexedDB
before requesting and decoding DAT2 groups. A miss saves the complete decoded
square, including all loc variants. For ordinary maps, the geometry cache uses
the source square identities, resolved loc variants, plane, smooth terrain mode,
and texture layers. `SdMapDataLoader` builds the indexed buffers and height-map
texture. The worker stores both for ordinary maps so a warm hit can reuse the
surface-kind and height data. Instance and exported squares retain geometry
keys derived from their inputs and build their height-map textures on request.
[TSPS map-square cache](https://github.com/RSPSApp/tsps/blob/50f1ef12fb128611b8d75fec26337095021cef22/client/game/worker/MapSquareCache.ts)

The maps phase gets the revision-243 terrain index from `MapFileLoader`, loads
world-map areas, static icons and map-element definitions, then binds the archive
renderer. The interface mount uses the state already supplied to CS2.

- [ ] Compare sparse DAT2/JS5 retries, chunk distribution and persistence. Check asset availability on cold first use.
- [ ] Trace worker job ownership, invalidation and cancellation for custom definitions, items, models, custom and sampled animations, minimap, world-map tiles and sprite/texture export.
- [ ] Check pending-square reuse across grid generations, instance refresh on cache hits, server scene-base grids, far-only detail, instance grids and separate indexed geometry sources. Coordinate view-distance changes with the terrain plan.
