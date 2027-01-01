# Player Follow movement

## Click and tick order

Revision 243 installs Follow in slot 3. Client.playerMenuTypes (`client.cl`)
maps it to action 46, which sends ClientPacket.opPlayer3 (`jx.dy`, opcode 86).
The browser's [player_interact relay](../../net/browser_server.py) uses the
same [native encoder](../../net/native_client_r243.py) and
[decoder](../../net/interaction_codecs_r243.py). The client supplies a player
index and modifier. The server chooses each step.

1. [InteractionDispatcher._handle_player](../../engine/interact/interaction_dispatcher.py)
   checks visibility and the player option hook, replaces the previous action,
   clears the route and retains the target object. Follow queues no client route.
2. [PlayerInputProcess.process](../../engine/process/player_input_process.py)
   snapshots each player's position, last vacated tile and previous movement
   after processing their packets, including cycles without a click.
   [GameCycle](../../engine/game_cycle.py) finishes input for everyone before
   resolving client routes and running player main. This makes the snapshot
   stable when another follower in a chain reroutes or moves first.
3. [process_follow](../../engine/interact/interaction_processor.py) rechecks
   target identity, visibility, readiness, area, plane and life. An invalid
   target stops Follow. Delay suppresses rerouting. A stationary neighbour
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
separate owners. See the [plan](../plans/player-follow.md) for the remaining
interaction lifetime checks.

## Comparisons and controls

[TSPS MovementQueue](https://github.com/RSPSApp/tsps/blob/d31fb6caddb8518b9cc27f9db02ecddbb388ac49/server/src/main/typescript/elvarg/game/model/movement/MovementQueue.ts#L1157-L1265)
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

- [TSPS PlayerSession](https://github.com/RSPSApp/tsps/blob/d31fb6caddb8518b9cc27f9db02ecddbb388ac49/server/src/main/typescript/elvarg/net/PlayerSession.ts#L1230-L1237)
  distinguishes NPC slots from players by adding 65,536 to the player slot.
  [PlayerInfoState](../../net/player_info.py) retains that index across ticks.
  The shared [preparation pass](../../engine/process/player_post_tick_process.py)
  and [PlayerFrame](../../net/player_resolution.py) supply local changes,
  remote changes and persistent first-add state. An unchanged leader needs
  no repeat block. Explicit NPC re-facing remains available.
- [EntityMirror.applyPlayer](https://github.com/RSPSApp/tsps/blob/d31fb6caddb8518b9cc27f9db02ecddbb388ac49/runelite-gateway/src/main/kotlin/gateway/session/EntityMirror.kt#L177-L195)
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
