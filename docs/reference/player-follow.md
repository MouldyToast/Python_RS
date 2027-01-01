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
separate owners. See the [plan](../plans/player-follow.md) for facing and
interaction lifetime.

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
