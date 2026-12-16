# OpenRune-Server: api/player/src/main/kotlin/org/rsmod/api/player/protect/ForcedWalk.kt
from collections.abc import Sequence

from engine.game.entity.util.pathing_entity_common import telejump
from engine.game.movement.move_speed import MoveSpeed
from engine.interact.interaction_state import cancel_interaction_action
from engine.map.coord_grid import CoordGrid

ARRIVAL_GRACE_TICKS = 2


def _reset_face_square(player) -> None:
    info = getattr(player, "player_info_state", None)
    if info is not None:
        info.pending_face_square = None


def _begin(player, waypoints: Sequence[CoordGrid]) -> CoordGrid:
    if not waypoints or any(point.level != player.cur_level for point in waypoints):
        raise ValueError("A crossing requires waypoints on the player's floor")
    player.forced_route = True
    _reset_face_square(player)
    player.route_request = None
    player.route_destination.clear()
    player.route_destination.add_all(waypoints)
    return waypoints[-1]


def finish_forced_walk(player) -> None:
    player.forced_route = False
    player.route_destination.clear()
    player.temp_move_speed = None
    _reset_face_square(player)


def forced_walk(access, waypoints: CoordGrid | Sequence[CoordGrid], cross_tiles: int):
    if cross_tiles < 0:
        raise ValueError("Crossing duration must not be negative")
    player = access.player
    dest = _begin(player, [waypoints] if isinstance(waypoints, CoordGrid) else waypoints)
    try:
        for _ in range(cross_tiles + ARRIVAL_GRACE_TICKS):
            if player.coords == dest:
                break
            player.move_speed = player.temp_move_speed = MoveSpeed.Walk
            yield from access.delay(1)
    finally:
        finish_forced_walk(player)
    if player.coords != dest:
        telejump(player, dest.x, dest.z, dest.level)


def force_walk(player, x: int, z: int) -> None:
    start_forced_walk(player, [CoordGrid.from_coords(x, z, player.cur_level)])


def start_forced_walk(player, waypoints: Sequence[CoordGrid]) -> None:
    """Existing queue actions own their crossing duration until protected access takes over."""
    dest = _begin(player, waypoints)
    cancel_interaction_action(player)
    if player.coords == dest:
        finish_forced_walk(player)
    else:
        player.move_speed = player.temp_move_speed = MoveSpeed.Walk
