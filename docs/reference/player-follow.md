# Player Follow

## Click and tick order

Revision 243 installs Follow in slot 3. Client.playerMenuTypes (`client.cl`)
maps it to action 46, which sends ClientPacket.opPlayer3 (`jx.dy`, opcode 86).
The browser's [player_interact relay](../../net/browser_server.py) uses the
same [native encoder](../../net/native_client_r243.py) and
[decoder](../../net/interaction_codecs_r243.py). The client supplies a player
index and modifier. The server chooses each step.

1. [InteractionDispatcher._handle_player](../../engine/interact/interaction_dispatcher.py)
   checks the target and visibility before accepting a player option. Follow
   replaces the old action, clears the route and records the leader, its
   teleport serial and any run override. Follow queues no client route.
2. [PlayerInputProcess.process](../../engine/process/player_input_process.py)
   snapshots each player's position, last vacated tile and previous movement
   after processing their packets, including cycles without a click.
   [GameCycle](../../engine/game_cycle.py) finishes input for everyone before
   resolving client routes and running player main. This makes the snapshot
   stable when another follower in a chain reroutes or moves first.
3. [process_follow](../../engine/interact/interaction_processor.py) rechecks
   target identity, readiness, area, plane, life and teleport serial. An
   invalid target stops Follow. Delay holds the route. A stationary neighbour
   one tile away, including diagonally, needs no new route. Otherwise use the
   leader's last vacated tile if it borders the snapshot position. Without
   that trail, choose the nearest free side by Chebyshev distance, breaking
   ties south, north, west, east. Overlapping players can separate this way.
4. [Movement](../../engine/game/movement.py) resolves an exact tile through
   the regular pathfinder and validates steps. Each successful step records
   its origin. For a run from X 3240 through 3239 to 3238, the next goal is
   3239. Ordinary arrival preserves this tile. A replacement route or explicit
   clear drops the trail. A jump or [area change](../../api/instances/instance_manager.py)
   also invalidates the frozen position. None of this history enters saves.
5. [PlayerInfoState](../../net/player_info.py) still publishes the endpoint
   and traversal. PlayerUpdateManager.readPlayerMovementUpdate (`db.ac`)
   consumes native movement. The browser bridge sends the resulting local
   and visible player positions each tick.

NPC and scenery approaches keep their existing footprint checks. Spells on
players still use their own approach state. Combat and pet movement have
separate owners. See [interaction lifecycle](#interaction-lifecycle) for
the difference between ending Follow and clearing a walk.

## Comparisons and controls

[TSPS MovementQueue](https://github.com/RSPSApp/tsps/blob/7890489a72e8fb3a682887ee514308d00ba59389/server/src/main/typescript/elvarg/game/model/movement/MovementQueue.ts#L1157-L1265)
uses a before-step snapshot when the leader has already processed this cycle.
Python freezes the same inputs in the existing input pass. Both use the
last step and recalculate the ordinary player route when needed.
[OpenRune](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/game-process/src/main/kotlin/org/rsmod/api/game/process/player/PlayerRouteRequestProcess.kt)
also caches the trail, but defaults west and its interaction processor gates
rerouting on the remaining waypoints. Python follows TSPS for those choices.

Run `python -m unittest tests.test_player_follow` for packet-to-step checks.
For a cache 2796 control, line up three players at X 3240, 3241 and 3242,
Z 3133 on plane 0. Each trailing player follows the one immediately west.
Send the leader to X 3232. Reverse player order every tick. With equal pace,
each follower starts one tick after its leader. Once all are moving, the
straight-line gap is two tiles walking or three running. They settle at
3232, 3233 and 3234. A manual walk must replace Follow.

## Player facing

[Slot 3](../../engine/interact/interaction_dispatcher.py) locks onto the leader
when the click is accepted. Player main reasserts the same target after
validation, including while adjacent. [clear_follow](../../engine/interact/interaction_state.py)
releases the player lock on target loss and action replacement. A replacement
NPC lock survives that cleanup. Death, area changes and jumps use the same
interaction cleanup. Clearing a movement route alone leaves facing intact.

- [TSPS PlayerSession](https://github.com/RSPSApp/tsps/blob/7890489a72e8fb3a682887ee514308d00ba59389/server/src/main/typescript/elvarg/net/PlayerSession.ts#L1230-L1237)
  distinguishes NPC slots from players by adding 65,536 to the player slot.
  [PlayerInfoState](../../net/player_info.py) retains that index across ticks.
  The shared [preparation pass](../../engine/process/player_post_tick_process.py)
  and [PlayerFrame](../../net/player_resolution.py) supply local changes,
  remote changes and persistent first-add state. An unchanged leader needs
  no repeat block. Explicit NPC re-facing remains available.
- [EntityMirror.applyPlayer](https://github.com/RSPSApp/tsps/blob/7890489a72e8fb3a682887ee514308d00ba59389/runelite-gateway/src/main/kotlin/gateway/session/EntityMirror.kt#L177-L195)
  and [OpenRune's avatar extension](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/net/src/main/kotlin/org/rsmod/api/net/rsprot/ext/PlayerAvatarExt.kt)
  use normal movement mode, smooth turns and fallback angle zero. Revision
  243 [FACE](../../net/player_masks.py) has mask 0x80. For slot 291 the
  player payload is `00 02 01 23 00`, the NPC payload is `00 01 01 23 00`
  and release is `18`. The wire carries the raw slot. One FACE fits per tick.
  An entity wins over a stale turn. A new angle can replace a simultaneous
  reset immediately.
- In the injected 1.13.10 client, PlayerSlot.readFacing (`cf.ce`) calls
  ActorFacing.decode (`br.at(ILzd;I)V`). PlayerSlot.applyFacing (`cf.ad`)
  updates each Actor.setFacing (`da.ey`). Actor.updateActorOrientation
  (`yy.bd`) looks up the player or NPC in the correct world view, then
  Actor.getAngleToTarget (`dm.co`) uses fine coordinates and 2,048 angles.
- The [browser relay](../../net/browser_server.py) sends `interactionIndex`
  for both local and remote locks. Absence in a full snapshot releases it.
  [PlayerMovementSync](../../web/game/movement/PlayerMovementSync.js) samples
  paths before each 20 ms client step, using the [scene's](../../web/scene.js)
  local and remote player lookup or its NPC lookup. A missing player uses
  the native fallback angle. Overlap keeps the current direction. Exact
  movement owns its heading. Across views, use physical deck placement
  and subtract the follower's deck heading. [PlayerEcs](../../web/game/ecs/PlayerEcs.js)
  keeps movement animation independent of the target turn.

Run `python -m tools.verify tests.test_player_follow tests.test_protocol_players tests.test_web_browser_ticks tests/test_web_player_corners.mjs tests/test_web_worn_player.mjs`.
For a live check put a browser player between two native players on a clear
east-west row. Follow the western player from the browser and have the
eastern player follow the browser player. Both followers should settle at
512. Add an observer after the initial turn. Stop the eastern player and
switch the browser player to that target. The browser should reach 1536.
Walk manually and check that the lock disappears for all observers.

## Interaction lifecycle

The reference is [TSPS 7890489a](https://github.com/RSPSApp/tsps/tree/7890489a72e8fb3a682887ee514308d00ba59389).
[PlayerOptionPacketListener](https://github.com/RSPSApp/tsps/blob/7890489a72e8fb3a682887ee514308d00ba59389/server/src/main/typescript/elvarg/net/packet/impl/PlayerOptionPacketListener.ts)
checks the actor and target. [FollowPlayerPacketListener](https://github.com/RSPSApp/tsps/blob/7890489a72e8fb3a682887ee514308d00ba59389/server/src/main/typescript/elvarg/net/packet/impl/FollowPlayerPacketListener.ts)
starts a new interaction. [Mobile.setFollowing](https://github.com/RSPSApp/tsps/blob/7890489a72e8fb3a682887ee514308d00ba59389/server/src/main/typescript/elvarg/game/entity/impl/Mobile.ts)
captures the leader's teleport serial. [MovementQueue.processFollowing](https://github.com/RSPSApp/tsps/blob/7890489a72e8fb3a682887ee514308d00ba59389/server/src/main/typescript/elvarg/game/model/movement/MovementQueue.ts)
compares it on subsequent turns. Python keeps these values on the
[session](../../api/player/player.py) and excludes them from saves.

| Event | Effect on Follow |
|---|---|
| First click or change of leader | Require a visible, ready, live player in the same area and plane. Reject self, a stale target or a click during delay. |
| Leader outruns the view | Keep tracking the same registered object. Only established Follow relaxes [visibility](../../engine/interact/interaction_ops.py). Spells still require it. |
| Leader jumps, even to the same tile | [reset_trail](../../engine/game/movement.py) advances the serial on relocation. At the next check stop before stepping. A fresh click can follow the new location. |
| Logout, slot reuse, death, area or plane mismatch | Release the target, facing and route. Identity checks remain active under delay. [Area transfer](../../api/instances/instance_manager.py) also invalidates the trail. |
| Delayed follower | Hold queued steps as well as rerouting. Protected scripted walks still advance. Recheck before resuming. |
| Walk, another Follow, NPC, object, scenery or accepted spell | The new action owns movement and facing. A rejected Follow click leaves the old Follow intact. |
| Trade, Report or a registered player option | Stop the old Follow before handing off. The [gateway](https://github.com/RSPSApp/tsps/blob/7890489a72e8fb3a682887ee514308d00ba59389/runelite-gateway/src/main/kotlin/gateway/session/PlayerOps.kt) maps Trade from client slot 4 to TSPS slot 2. Python keeps the existing unavailable replies for slots 4 and 8. |
| Inventory action or equip | [Inventory dispatch](../../api/inv_plugin/combat_equipment_ops.py) releases the interaction but lets the current walk finish. Examine and invalid item clicks do not take it over. |

[OpenRune OpPlayerHandler](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/net/src/main/kotlin/org/rsmod/api/net/rsprot/handlers/OpPlayerHandler.kt)
uses a temporary speed and a pathing request. Its
[interaction processor](https://github.com/OpenRune/OpenRune-Server/blob/8151c2e9709c64511d3fbdf4f476b2b48786c338/api/game-process/src/main/kotlin/org/rsmod/api/game/process/player/PlayerInteractionProcessor.kt)
returns to the configured speed when following a trail. Python retains the TSPS
click choice across reroutes and idle turns. It also keeps the local readiness
and first-click visibility checks. These are stricter than the TSPS listener,
which its [tests](https://github.com/RSPSApp/tsps/blob/7890489a72e8fb3a682887ee514308d00ba59389/server/tests/player-follow.test.cjs) call directly at distance.

### Ctrl and traversal

Revision 243 D2 Client.menuAction (`hf.ea`) writes the player index via
Buffer.writeShortAddLE (`ze.eo`) and KeyboardState.isKeyDown (`fn.ag`) for
key 82 via Buffer.writeByteAdd (`ze.jd`). For slot 291 the three payload
bytes are `a3 01 80` or `a3 01 81`. [TSPS menu handling](https://github.com/RSPSApp/tsps/blob/7890489a72e8fb3a682887ee514308d00ba59389/client/ui/menu/MenuAction.ts)
uses its own packet layout. [WebGL](../../web/ui/menu/MenuAction.js) forwards
Ctrl through the native revision 243 encoder.

[NetworkBuilder.clickRunOverride](https://github.com/RSPSApp/tsps/blob/7890489a72e8fb3a682887ee514308d00ba59389/server/src/main/typescript/elvarg/net/NetworkBuilder.ts) reads
[setting 207](https://github.com/RSPSApp/tsps/blob/7890489a72e8fb3a682887ee514308d00ba59389/server/plugins/interface/data/settings.json). Cache 2796
stores varbit 13132 in varp 3075, bits 17–18. [Settings login](../../content/interfaces/settings_plugin.py)
starts at Always (3) before saved varps load. Bit 0 permits walking to run,
bit 1 permits running to walk. Zero disables both. A Ctrl request to run
at zero energy walks. [Exhaustion](run-energy.md) clears the override and
turns off the orb while the follower continues walking toward its target.

[click_run_override](../../engine/game/movement.py) also handles replacement
walks and interaction routes. A fresh plain click returns to the orb.
The [traversal update](../../net/player_info.py) keeps the number of steps
separate from the endpoint delta. A speed change goes to local and remote
observers. A temporary single step retains the prior persistent speed.
PlayerUpdateManager.readPlayerMaskUpdate (`db.ak`) reads persistent speed
under 0x4000 and temporary speed under 0x1000. PlayerSlot.applyMoveSpeed
(`cf.vn`) uses the pending value.

### Reproduction

Run `python -m tools.verify tests.test_player_follow tests.test_interaction_decisions tests.test_private_area tests.test_bank_worn tests.test_protocol_players`.
For a live cache 2796 check, place the leader at (3232, 3133) on plane 0.
Start the browser follower at X 3240 walking and a native follower at X 3241
running. With setting 207 at Always, Ctrl-Follow should move the browser player
two tiles and the native player one tile per tick. Check the westward turn and unchanged orbs.
Jump the leader one tile west while a follower still has steps queued.
Neither follower should move toward the landing tile. Follow again without
Ctrl and replace it with Trade and Report. Both followers should release
the lock and stop moving.
