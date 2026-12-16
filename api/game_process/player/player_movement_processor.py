# OpenRune-Server: api/game-process/src/main/kotlin/org/rsmod/api/game/process/player/PlayerMovementProcessor.kt
from api.player.player_extensions import clear_route
from api.player.protect.forced_walk import finish_forced_walk
from api.player.vars.player_common_var_extensions import var_move_speed, walk_only
from api.player_output.output import clear_map_flag
from api.route.route_factory import RouteFactory
from api.route.step_factory import StepFactory
from engine.game.movement.move_speed import MoveSpeed
from engine.game.movement.route_request import RouteRequest
from engine.map.coord_grid import CoordGrid
from engine.module.injector import inject
from engine.routefinder.flag.collision_flag import BLOCK_PLAYERS


@inject
class PlayerMovementProcessor:
    def __init__(self, route_factory: RouteFactory, step_factory: StepFactory):
        self.route_factory = route_factory
        self.step_factory = step_factory

    def consume_request(self, player, request: RouteRequest) -> None:
        route = self.route_factory.create(player.avatar, request)
        player.cached_move_speed = player.temp_move_speed or var_move_speed(player)
        player.move_speed = player.cached_move_speed
        player.route_destination.clear()
        player.route_destination.add_all(CoordGrid(coord.packed) for coord in route)
        info = getattr(player, "player_info_state", None)
        if info is not None:
            info.set_move_speed(player.cached_move_speed.steps)
        if not route and getattr(player, "packet_writer", None) is not None:
            clear_map_flag(player)

    def process(self, player) -> None:
        if getattr(player.combat, "dying_ticks", -1) >= 0:
            clear_route(player)
            return
        if player.route_request is not None:
            self.consume_request(player, player.route_request)
            player.route_request = None
        if player.route_destination.is_not_empty():
            self._process_move_speed(player)
        if player.route_destination.is_empty():
            player.temp_move_speed = None
            if player.forced_route:
                finish_forced_walk(player)

    def _process_move_speed(self, player) -> None:
        if not player.can_process_movement:
            return
        if getattr(player.combat, "frozen_until", 0) > max(0, player.current_map_clock):
            return
        if player.move_speed is MoveSpeed.Run and walk_only(player):
            player.move_speed = MoveSpeed.Walk
        speed = player.move_speed
        steps = speed.steps
        if speed is MoveSpeed.Crawl and not player.has_moved_previous_cycle:
            steps = 1
        start = player.coords
        self._move(player, steps)
        if speed is MoveSpeed.Run and player.pending_step_count == 1:
            player.move_speed = MoveSpeed.Walk
        if player.pending_step_count and getattr(player, "player_info_state", None) is not None:
            self._sync_movement(player, start)

    def _move(self, player, steps: int) -> None:
        destination = player.route_destination
        current = player.coords
        target = destination.peek_first()
        count = 0
        for _ in range(steps):
            if current == target:
                destination.poll_first()
                target = destination.peek_first()
                if target is None:
                    break
            if player.forced_route:
                step = self.step_factory.unvalidated(current, target)
            else:
                step = self.step_factory.validated(current, target, player.avatar.size, BLOCK_PLAYERS)
            if step == CoordGrid.NULL:
                break
            player.last_processed_coord = current
            current = step
            count += 1
        if current == target:
            destination.poll_first()
        if destination.is_empty() and getattr(player, "packet_writer", None) is not None:
            clear_map_flag(player)
        if current != player.coords:
            player.last_movement = player.current_map_clock
        player.pending_step_count = count
        player.coords = current

    @staticmethod
    def _sync_movement(player, start: CoordGrid) -> None:
        # The compact native opcode uses the delta. Traversal uses the step count,
        # including a two-step run around a corner with a single-cell endpoint.
        info = player.player_info_state
        dx, dz = player.cur_x - start.x, player.cur_z - start.z
        if abs(dx) == 2 or abs(dz) == 2:
            info.set_run(dx, dz)
        else:
            info.set_walk(dx, dz)
        info.pending_browser_traversal = player.pending_step_count
        if player.pending_step_count != player.cached_move_speed.steps or player.forced_route:
            info.set_temp_move_speed(player.pending_step_count)
