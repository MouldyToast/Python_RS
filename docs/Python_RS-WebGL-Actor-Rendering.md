# WebGL player and NPC rendering

Revision 243, packed cache 2796. Start with `Actor`, `Player` and `Model`
in `named/src/` inside `r243.zip`. Follow the
[client reference guide](../AGENTS.md#client-and-rendering-references)
to verify the mapped calls in `direct/` and resolve discrepancies against
the injected JAR. For the active GPU path follow RuneLite
1.13.10. [The scene plan](Python_RS-WebGL-Scene-Performance-Plan.md)
owns architecture, performance measurements and future changes.
[Camera, decks and navigation](Python_RS-Minimap.md) covers the views
in which actors appear. Browser paths below are relative to `web/`.

## From the observer to a pose

[The browser relay](../net/browser_server.py) sends each observer the local
and nearby players' visible equipment, design, movement and action state.
[PlayerInfoState](../net/player_info.py) `render_animations` supplies seven base
sequences, with weapon and gender selection, transformation and temporary
overrides. Optional directional run and crawl slots in replays do not
establish that those slots travel in live snapshots.

1. [PlayerMovementSync](../web/game/movement/PlayerMovementSync.js)
   `receiveUpdate` captures action path length before appending new steps.
   WALK uses the confirmed endpoint. RUN reconstructs a path with
   `OsrsRouteFinder32` from installed collision. Pending edits retain the
   old flags until publication. [Missing tiles](../web/render/render/collision.js)
   block routing. Deck traversal has its own open-floor case. The native
   movement packet remains separate from the browser snapshot.
2. [OsrsClient](../web/game/OsrsClient.js) `runClientTicks` updates facing,
   prepares the action, advances [PlayerEcs](../web/game/ecs/PlayerEcs.js)
   and ticks [PlayerAnimController](../web/game/PlayerAnimController.js)
   at 20 ms intervals. Exact movement can wait on a classic action frame.
   Skeletal actions and the last cycle advance without that gate. Captured
   path steps can hold a delayed action at one. Distinguish cancellation on
   movement from ordinary frame progression. Drawing interpolates position
   between cycles without advancing the sequence for every draw.
3. [PlayerRenderer](../web/render/player/PlayerRenderer.js) selects players
   and resolves bases and samples in `preparePoses`. Under crowd pressure a
   stationary, non-target remote player in the root view with no action can
   use unanimated idle. The local player and deck riders are excluded from
   this shortcut. The face order remains specific to each placement.

**Corner control.** [The replay](../tests/test_web_player_corners.mjs)
starts east-facing at (3223,3218,0). Loc 10778 at (3223,3217) contributes
`0x20100`. Reach (3224,3218) on cycle 16, turn at speed 4 with 822 on
17, select 819 on 30 and 824 on 38, reach (3224,3217) on 40 and idle
808 on 41. Compare an update during the turn and a straight two-tile
run (32 cycles). Earlier paired Chromium checks covered mover and observer,
a copied corner (6455,50) → (6456,50) → (6456,49), door 1535 at
(3226,3223) and exact movement with 424 to (3227,3218). Keep these
historical browser observations separate from the executable replay.

## Appearance and animation

The [native mask](../net/player_masks.py) has twelve slots.
[Action substitutions](../web/rs/config/player/Equipment.js) affect hands
3 and 5 before the appearance lookup. NPC transformations use an NPC base
instead. The [worker](../web/game/worker/RenderDataWorker.js) resolves
startup and worn players through [PlayerModelLoader](../web/rs/config/player/PlayerModelLoader.js).

- Assemble multipart kits and wearables separately (`om.ac`, `or.ab`).
  Translate the complete wearable by the gender-specific Y offset, then
  apply its recolours and retextures. Skip negative kits and those hidden
  by `wearPos2` or `wearPos3`. Merge resolved slots 0–11 in order (`ld.au`)
  even when asynchronous loads complete in another order. Apply both body
  palettes before lighting.
- [ModelData](../web/rs/model/ModelData.js) keeps the first coincident XYZ
  vertex's skin and weights (`eb.ck`). Preserve original face order, gaps
  for hidden faces, priorities 0–11, alpha and bias. Female torso 18554
  precedes hair 403 at the neck. Bandos part 28826 precedes bare hands
  176 at the wrists. Include the female Bow-sword offset.
- GPU `GpuPlugin.setupGpuFlags` with the default remove-vertex-snapping
  setting enables bit 8. For classic transforms `fq.dc` selects
  `Model.applyTransformFloat` (`fq.on`)
  over the integer `fq.ud`. [ModelAnimation](../web/rs/model/ModelAnimation.js)
  keeps fractional player positions, including pivots, rotations and scale.
  [LocModelLoader](../web/rs/config/loctype/LocModelLoader.js) preserves
  classic fractional steering poses in float instance geometry. Picking
  distinguishes these from ordinary packed locs. Smoothing controls frame
  sampling separately.
- [SkeletalSeq](../web/rs/model/skeletal/SkeletalSeq.js) samples curves
  and defaults in `localAt`. `poseAt` handles masks, parent transforms
  and inverse bind data. `animateSkeletal` weights transformed vertices
  by the byte weight divided by 255 and applies face alpha changes. The
  hull samples the local root separately. Classic float checks alone cannot
  establish skeletal precision or the correct deck transform.

`resolveRenderableAppearance` can keep a last drawable base for the same
player ID and name. Test the first equipped frame and the eventual pose.
`drawGroup` keys poses by appearance, primary and overlay samples.
`dynamicUpdateBuffersFor` shares the upload and [sorting inputs](../web/scene_geometry.js).
The base cache target is 24, with retained appearances protected.
`endFrame` trims charged pose storage to 16 MiB. `releaseBase` releases
dependent poses, and `dispose` aborts loads and drops appearance tracking.
See [crowd controls](Python_RS-WebGL-Scene-Performance-Plan.md#crowded-player-controls)
for observed churn and the limits of software measurements.

## Placement, ordering and depth

[The scene](../web/scene.js) uses `actorGrounding` to select the ordinary
square, instance or deck and sample plane. Without the owning mesh there
is no draw. [Footprints](../web/game/scene/ActorFootprint.js) and
[standing height](../web/game/scene/BridgeHeightSampler.js) distinguish
a normal player's half-width 25, forced motion (zero) and NPC size or
glide. Use the owning square's height map and bridge plane. For standing
height sample the centre, then the corners and enclosed grid vertices
for a nonzero footprint. Apply actor elevation and clearance. Normal clearance is 10 model units. On a deck `playerActionLift`
uses the active helm action's opcode 16 offset of 8 instead, for both
drawing and picking. Release restores normal placement. The camera's
actor adjustment is independent.

In `direct/`, `er.getRenderMode → vj → cz.az → fh.at` selects mode 2
(`RENDERMODE_SORTED_NO_DEPTH`) for players. Follow `eu.hu/ug` into
`GpuPlugin.drawTemp`, `ModelUploader.uploadSortedModel`, `VAO.draw` and
`Zone.flush`. The browser sorts startup, fallback, transformed, ordinary
and steering players, local and observed, on land and aboard.

1. [PlayerFaceOrder](../web/render/player/PlayerFaceOrder.js) uses the
   posed cylinder (`fq.wv`), 8,192 source-face cap and diameter guard at
   6,000. Use `playerFacing`'s 2,048-step float pair for sorting and drawing.
   Work in fine units in the root view or current deck model-view.
   `ei.project → vp.dj → vp.aw` adds translation last on each axis in the
   injected bytecode. Round products and sums to float32.
2. Divide view X and downward Y by depth before viewport scaling. Reject
   nonpositive area unless a vertex is nearer than 50, leaving clipping
   to GL. For each vertex subtract truncated origin depth from truncated
   vertex depth. Truncate the three-value mean and add the posed radius.
   Within each priority visit far to near, retaining source order on ties.
   Insert priority 10 then 11 before groups 0, 3 and 5 while the next
   bucket strictly exceeds the integer mean of (1,2), (3,4) and (6,8)
   respectively. Empty means are zero. Drain remaining specials last.
3. `drawActor` passes ordered indices to [drawSortedActor](../web/render/DrawBackend.js).
   **Self-occlusion** comes from face order during opaque colour with depth
   writes off. **Scene occlusion** comes from testing against existing
   depth, then replaying the same opaque faces with colour off to write
   depth for subsequent objects. Test the oar, scenery and another player
   independently. WebGL uses strict LESS for players and restores LEQUAL.
   RuneLite uses reversed GREATER. Their depth formats and clipping differ.
4. Defer nonzero transparency, including bytes 1–3, in the same player
   order with depth writes off. [The shader](../web/render/render/init/shaders.js)
   checks cutouts at mip zero. It scales the reciprocal depth term for
   unsigned player bias using the GPU's clip Z of 100 plus bias/128.
   Priority, signed scenery bias and NPC floor adjustments are separate.
   Check equal depth, alpha index lifetime and restored colour and depth masks.

## NPCs, interaction and combat

**Identity and lifetime.** [NPC_INFO](../net/npc_codecs.py) writes tracked
slots, additions and extended blocks. [The V6 decoder](../web/game/sync/NpcUpdateDecoder.js)
rejects unknown bits. `OsrsClient.applyNpcInfo` keeps a decoder per view.
`applyNpcInfoFrame` handles removals, spawns, movement and then blocks.
`applyNpcBlocksBinary` applies visible operations, speech, hits, bars,
exact motion, facing and sequences on the receive clock. A negative
sequence clears it. Despawn clears attached graphics, hit slots and bars
before dropping the actor. `clearWorldViewNpcs` retires the decoder too.

The relay resolves the observer's form using varps and sends base and
visible type, action timing and view. [NpcModelLoader](../web/rs/config/npctype/NpcModelLoader.js)
merges config group 9's model parts, recolours and retextures them.
[Movement resolution](../web/render/render/anim/npc.js) uses the parent
when the visible form defines neither idle nor walk (historical control
7284 → parent 3500, idle 808 and walk 819). Sequence definitions use
group 12. [Worker poses](../web/game/worker/NpcPoseJob.js) and the
[resident pose cache](../web/render/npc/AsyncNpcPoseCache.js) serve movement.
Actions share player geometry preparation but retain their own tracks,
mask eligibility and spawn-specific history. A displayed pose can bridge
a transition for 150 ms. Replacement releases history and pending pose
ownership. Distinguish this fallback from a missing defend or death action.

**Visibility and mode.** [Tile selection](../web/render/render/overlays4.js)
ranks eligible centred candidates by local player, player target, NPC
priority group 0, other players, then NPC groups 1 and 2. This controls
admission, independently of sorting triangles. In `di.az`, `af != null && af.aq` or `!ac.ei` selects `fh.at`, otherwise the superclass returns
`fh.ao` (0). GPU `drawTemp` also tests transparency. Python_RS usually
draws NPC ranges directly. [The opaque painter path](../web/render/npc/NpcPriorityPass.js)
is restricted in `scene.js` to root-world type 6011. Deferred NPC mesh
callbacks request depth writes. Player mode 2 cannot be inferred for all
NPCs. Compare 6011, rat 2854, transformed players and real NPCs separately
in [1G](Python_RS-WebGL-Scene-Performance-Plan.md#stage-1).

**Picking and overlays.** [SceneRaycaster](../web/game/scene/SceneRaycaster.js)
collects player and NPC hits, including stacked candidates and deck rays.
[Menu construction](../web/render/render/interact/check.js) and
[dispatch](../web/ui/menu/MenuAction.js) distinguish a live observer
slot for OPNPC1–5 from the type for Examine. Check pinned spawn identity,
visible operations and hidden views. Hover feeds the minimenu scripts
4725–4728 and 161:37. Follow uses player option 3. [Server dispatch](../engine/interact/interaction_dispatcher.py)
reports trading (4) and reporting (8) unavailable by default.

[Item use](Python_RS-WebGL-Interfaces.md#world-input) sends the inventory slot
and item ID with the current NPC or player index, or the visible ground item
and tile. The relay checks the backpack and visible target before forwarding
`OPNPCT_V2`, `OPPLAYERT_V2` or `OPOBJT_V2`. Check target replacement through arrival.
Spell targeting still needs its own evidence.

Historical cache 2777 controls include Examine
3107, attack and retaliation 3108 and Sigmund 991's icon.

`appendNpcOverlays` uses the displayed pose top, falling back to the
base buffer and size. `drawNpcCombatOverlays` projects bars at full
height and hitsplats at half height in the actor's view, discarding
expired entries. NPC speech lasts 100 cycles (font 496). NPC definition
icons (opcode 102) and player appearance prayer icons have different
sources. [GfxManager](../web/render/gfx/GfxManager.js) handles the separate
`NPC_SPOTANIM_SPECIFIC_V2` path by spawn and slot, with delay and negative-ID
removal. An attached effect follows the actor. [Projectiles](../web/render/projectiles/ProjectileManager.js)
fly in root coordinates with moving targets resolved across views.

**Coverage limits.** The V6 writer and decoder have no general head-icon,
spot-slot, timed tint or fade, base-animation or model/type customisation
blocks. Visible forms, mask-based actions, separate graphics and view
selection cover different cases. For any real missing update establish
the rev243 producer, bytes, receipt order, observer visibility, start and
end cycles, replacement, clear, same-slot reuse and view teardown before
claiming support. Compare a forced cow miss live, then a lethal hit.
Check defend, return to movement, death and despawn without a stale
pose, floating bar or shifted splat, including another cow and an observer.
[Packet tests](../tests/test_web_npc_update_decoder.py) and
[pose transitions](../tests/test_web_npc_overlay.mjs) cover parts of this
sequence. The live placement check remains open.

## Steering and player regressions

[Helm](../content/skills/sailing/sailing_helm.py) and
[trim](../content/skills/sailing/sailing_trim.py) pair an actor sequence
with a separate deck loc animation. Each range below is grab, hold,
trim start, loop and end. Position is the measured rider tile relative
to the helm in X/Z after normal approach at Port Sarim.

| Boat | Player | Loc | Loc / model | Idle cadence | Position |
|---|---|---|---:|---|---|
| Raft | 13340–13344 | 13335–13339 | 59555 / 58197 | 13334, 6 × 200 ms | (0,0) |
| Skiff | 13351–13355 | 13346–13350 | 59577 / 58204 | 13345, 4 × 600 ms | (0,−1) |
| Sloop | 13362–13366 | 13357–13361 | 59599 / 58206 | 13356, 4 × 600 ms | (+1,−1) |

Keep those positions as test inputs. The idle sequences are
[excluded from smoothing](../web/game/plugins/animationsmoothing/exclusions.js).
Deck playback starts at packet time. Replaying a live override retains
its start. A changed sequence starts anew. In a previous Chromium trace
the first paired 13341/13336 draw at 625 ms showed frames 6/3. Of 173
pairs, 168 matched and five had the loc one cycle ahead at a boundary.
Do not force the two clocks into lockstep.

- **Shoulder.** Default male, 13341 frame 8, idle 13424 cycle 17, yaw
  225°, pitch 0.4, 974 × 640. Sleeve 26632 face 47 (merged 101, priority
  10) precedes torso 28515 face 2 (merged 2, priority 3). Relative bucket
  versus 3/4 mean changed from −24/−22 snapped to −20/−21 floating.
  The torso covers (414,205) with the oar removed.
- **Bandos.** Bare hands, 13341 frame 6, yaw π + 0.07, pitch 0.54,
  distance 3.7. Cull edge-on face 479 before viewport scaling. Chest
  faces 867–868 tie the 3/4 mean of 190 and follow the legs. Include
  grab 13340 frames 12–13 and hold frames 6–7, zero-based.
- **Live comparison still needed.** Match GPU settings, zoom, pitch,
  heading and animation phase across both clients on hardware. Rotate
  through hand and oar crossings on all boats, including turns, trim,
  release, disembark, a second account and land controls. Check gloves,
  boots, recolours, layered and transparent gear. Compare player-only
  order separately from contact with the steering model.

### Low-pitch raft report

The reported in-game difference remains unresolved. Before a correction,
capture the unchanged logged-in WebGL client at Port Sarim with maximum
sailing zoom, facing the chest at minimum pitch, first unequipped and
then with **only Torva platebody 26384** loaded (male model 49450, female 49454, hides slot 6). Keep normal materials,
water, deck, oar and scenery through multiple rocking and hold loops.
Record requested and rendered pitch, relaxer, yaw, hull heading, pose,
root cycle and viewport. Match RuneLite settings and distinguish the
along-raft view. An isolated image understated the reported difference.

`WorldEntityAnimator.compose` multiplies the idle root into the
camera-transformed placement and compensates about the projected hull
centre. See `READABLE-NAMES.md` in the archive for the helm mappings.
In the client, `WorldEntity.applyDrawState` (`sd.at`) supplies the root.
`Scene.drawInternal` (`eu.kg`)
via `vr.ls` and `vp.ve` applies centring and scale, root, heading and
parent placement, saves `ga`, then applies the camera for `li`.
The order differs. Its contribution to the live symptom and the residual
skeletal precision difference need independent measurements. Compare
local roots, matrices, model vertices, original face IDs and final pixels
in sequence. Preserve shared hull, rider, effect and pick transforms.

The external reconstruction used idle 13424 (skeletal 44040192, archive
22 group 672 file 0, base 2502), 240 cycles, hold 13341 frame
`floor(cycle / 5) % 12`, four yaws and two pitch limits for two looks.
It reported 10/3,840 matching orders initially, 3,819 with compact deck
coordinates and hull-space motion, and 3,840 with client roots substituted.
At yaw 180°, normal minimum, cycle 206 frame 5, compare Torva chest
203–205 against hand 889 and 891. For a numeric check, the browser's `localAt(206)` gives
Y −3.2270898819 before sign conversion, versus +3.227087 reported after
`sd.at` in the client reconstruction. Compare in the same units and sign.
These are diagnostic controls. The
browser still has the view-space path. No live fix or visual parity
has been established.

## Focused checks

From the root with [the test environment](../AGENTS.md#verification-and-delivery)
and cache 2796, run

```sh
python -m tools.verify tests.test_web_helm_rendering tests.test_web_scene_depth tests.test_web_npc_update_decoder tests.test_web_browser_ticks
node --test tests/test_web_player_*.mjs tests/test_web_forced_movement.mjs tests/test_web_worn_player.mjs tests/test_web_cache_mesh_location.mjs tests/test_web_npc_*.mjs tests/test_web_scene_raycaster.mjs tests/test_web_world_menu.mjs tests/test_web_projectiles.mjs
```

[Helm rendering](../tests/test_web_helm_rendering.py) compares injected
client digests for 252 player action frames per appearance and 147 steering
frames, ordinary 808/819, multiple camera orders and release. Check
[depth and cutouts](../tests/test_web_scene_depth.py) separately. These
fixtures constrain the sampled models and views. They do not cover
arbitrary world-entity roots or establish live hardware parity.
