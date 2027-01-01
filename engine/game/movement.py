"""
Player movement processor — ported from rsmod PlayerMovementProcessor.kt.

Per-tick movement logic:
  1. Consume route waypoints from BFS pathfinder
  2. Walk toward each waypoint one tile at a time via validated_step()
  3. Track step count for walk/run opcode decision
  4. Mark a lone step as walking and charge energy for two actual steps

This module owns the movement state machine. The tick loop calls
process_movement() once per tick per player; it updates the player's
position and sets the appropriate walk/run encoding on PlayerInfoState.
"""
from engine.routefinder.collision_map import collision_for
import logging
from collections import deque
from collections.abc import Callable, Generator
from dataclasses import dataclass
from engine.game.player_queue import clear_weak_actions, is_delayed, queue_action
from engine.world import current_world
from engine.game.step_factory import validated_step
from engine.game.step_validator import can_travel
from engine.interact.interaction_state import clear_interaction
from engine.routefinder.collision_flags import BLOCK_NPCS, BLOCK_PLAYERS
from api.config.refs import varbits, varps
from api.stats.run_energy import drain_units
from api.stats.stats import set_run_energy_units
from api.player_output.output import _flush_varps

logger = logging.getLogger("rsprox.movement")


class MoveSpeed:
    STATIONARY = 0
    WALK = 1
    RUN = 2


@dataclass(slots=True)
class ForcedWalk:
    destination: tuple[int, int, int]
    position: tuple | None = None
    minimum_ticks: int = 0
    pause_ticks: int = 0
    on_end: Callable | None = None
    protected: bool = False

    def protect(self, minimum_ticks, on_end, protected):
        """Hold input until arrival and the minimum duration, or until cancelled."""
        self.minimum_ticks = minimum_ticks
        self.on_end = on_end
        self.protected = protected

    def after(self, session, ticks, callback):
        def run(player):
            if getattr(player, "_forced_walk", None) is self and self.position == action_position(player):
                callback(player)

        queue_action(session, ticks, run)


@dataclass(slots=True)
class _MovementScript:
    duration: int
    on_end: Callable | None
    protected: bool
    position_of: Callable
    release_animation: bool = False
    animation: tuple | None = None
    steps: Generator | None = None
    position: tuple | None = None
    running: bool = False

    def valid(self, player):
        return (self.position == self.position_of(player)
                and getattr(player, "logged_in", True)
                and getattr(getattr(player, "combat", None), "dying_ticks", -1) < 0)

    def resume(self, player):
        if player._movement_script is not self:
            return
        if not self.valid(player):
            self.end(player, False)
            return
        self.run(player)

    def run(self, player, start=None):
        self.running = True
        info = player.player_info_state if self.release_animation else None
        previous = info.last_sequence if info else None
        try:
            result = start(player) if start is not None else None
            if isinstance(result, Generator):
                self.steps = result
            if self.steps is not None:
                try:
                    ticks = next(self.steps)
                except StopIteration as done:
                    self.steps = None
                    result = done.value
                else:
                    if not isinstance(ticks, int) or ticks < 1:
                        raise ValueError("Movement must yield a positive tick count")
                    self.wait(player, ticks, info, previous)
                    return
            if player._movement_script is not self:
                return
            if isinstance(result, ForcedWalk):
                player._movement_script = None
                # A walk started from the queue steps in this same tick.
                self.suspend(info, previous)
                result.protect(self.duration + (1 if start is None else 0), self.finish, self.protected)
            elif self.duration > 0:
                self.wait(player, self.duration, info, previous)
            else:
                self.end(player, True)
        except Exception:
            self.suspend(info, previous)
            self.end(player, False)
            raise
        finally:
            self.running = False

    def suspend(self, info, previous):
        # Only animations followed by a wait are released. A sequence started
        # on the final step is the landing animation and must keep playing.
        if info and info.last_sequence is not previous:
            self.animation = info.last_sequence

    def wait(self, player, ticks, info, previous):
        self.suspend(info, previous)
        self.position = self.position_of(player)
        self.duration -= ticks
        queue_action(player, ticks, self.resume)

    def end(self, player, arrived):
        if player._movement_script is self:
            player._movement_script = None
            try:
                if self.steps is not None:
                    self.steps.close()
            finally:
                self.finish(player, arrived)

    def finish(self, player, arrived):
        if self.animation is not None:
            player.player_info_state.release_sequence(self.animation)
        if self.on_end is not None:
            self.on_end(player, arrived)


def action_position(session):
    """Local tile and ride identity. A moving deck can retain its local coordinates."""
    ride = getattr(session, "worldentity_ride", None)
    if ride is not None:
        from api.sailing.boat_manager import RideContext
        ride = RideContext.capture(session) or ride
    return (getattr(session, "cur_x", None), getattr(session, "cur_z", None),
            getattr(session, "cur_level", None), ride)


def _interrupt_movement(player):
    script = getattr(player, "_movement_script", None)
    if script and not script.running:
        script.end(player, False)


def run_movement(player, duration, start, on_end=None, *, protected=True,
                 position_of=action_position, release_animation=False):
    """Hold movement for at least duration ticks. A script can yield tick counts
    and return its final forced walk. Interruption closes the suspended script.
    """
    if previous := getattr(player, "_movement_script", None):
        previous.end(player, False)
        # Cancellation may itself start a newer movement or hand off to a walk.
        if player._movement_script is not None or getattr(player, "_forced_walk", None) is not None:
            return
    script = player._movement_script = _MovementScript(
        duration, on_end, protected, position_of, release_animation)
    try:
        script.run(player, start)
    except Exception:
        logger.exception("Movement script failed for %s", getattr(player, "username", None))


def _end_walk(session, arrived=False):
    walk = getattr(session, "_forced_walk", None)
    if walk is not None:
        session._forced_walk = None
        if walk.on_end:
            walk.on_end(session, arrived)


def occupy_player_tile(session):
    """Publish the admitted player on the walkable scene, including instance decks."""
    collision = getattr(session, "_collision_ref", None)
    if collision is None:
        return
    position = session.cur_x, session.cur_z, session.cur_level
    if getattr(session, "_occupied_tile", None) == (collision, position):
        return
    release_player_tile(session)
    collision.change_occupancy(*position, 1, BLOCK_NPCS, 1)
    session._occupied_tile = collision, position


def release_player_tile(session):
    """Release only this session's contribution, even if a slot has been reused."""
    tile = getattr(session, "_occupied_tile", None)
    if tile is not None:
        collision, position = tile
        collision.change_occupancy(*position, 1, BLOCK_NPCS, -1)
        session._occupied_tile = None


def _move_player(session, x, z, level):
    session.cur_x, session.cur_z, session.cur_level = x, z, level
    # Preparation and logout can also move a player without admitting them.
    if getattr(session, "_occupied_tile", None) is not None:
        occupy_player_tile(session)


def process_movement(session, map_loader):
    script = getattr(session, "_movement_script", None)
    if script and not script.valid(session):
        script.end(session, False)
    st = getattr(session, "combat", None)
    walk = getattr(session, "_forced_walk", None)
    if getattr(st, "dying_ticks", -1) >= 0:
        clear_route(session)
        return

    if not walk and getattr(session, "follow_target", None) is not None and is_delayed(session):
        # A delay holds already queued Follow steps too. Protected walks own their steps.
        return

    if walk:
        if not getattr(session, "logged_in", True) or walk.position != action_position(session):
            clear_route(session)
            return
        walk.minimum_ticks -= 1
        if walk.pause_ticks:
            walk.pause_ticks -= 1
            return
        if session.target_x < 0:
            _arrive(session, walk)
            return
    if session.target_x < 0:
        return
    if (getattr(session, 'route_loc_shape', -1) == -1
            and session.cur_x == session.target_x
            and session.cur_z == session.target_z):
        _arrive(session, walk)
        return

    if getattr(session, '_route', None) is None:
        resolve_route(session, map_loader)

    route = session._route
    if not route:
        clear_route(session)
        return

    # Keep a click's choice until its walk ends, independently of the run orb.
    ctrl = getattr(session, 'ctrl_run', None)
    running = session.running if ctrl is None else ctrl
    # Course walks ignore the orb. Exhaustion never discards the remaining route.
    steps = 2 if (running and not getattr(session, "force_walk_only", False)
                  and getattr(session, "run_energy", 100) > 0) else 1

    # --- move() — ported from rsmod PlayerMovementProcessor.move() ---
    collision = collision_for(session, map_loader.collision)
    level = session.cur_level
    start_x = session.cur_x
    start_z = session.cur_z
    current = (start_x, start_z)
    target = route[0] if route else None
    step_count = 0

    for _i in range(steps):
        if target is None:
            break

        # If we're already at this waypoint, advance to next
        if current == target:
            route.popleft()
            if not route:
                break
            target = route[0]
            # If still at the new target (shouldn't happen, but rsmod handles it)
            if current == target:
                if len(route) > 1:
                    target = route[0]  # peek, don't pop
                else:
                    break

        # validated_step: collision-checked step toward target.
        # Server-authored course walks (agility force_walk) step the
        # naive line unvalidated — the waypoints ARE blockwalk tiles
        # (log balance, tightropes), Zenyte addWalkSteps(check=false).
        if getattr(session, 'force_walk_only', False):
            step = (current[0] + ((target[0] > current[0])
                                  - (target[0] < current[0])),
                    current[1] + ((target[1] > current[1])
                                  - (target[1] < current[1])))
        else:
            step = validated_step(
                collision, level,
                current[0], current[1],
                target[0], target[1],
                extra_flag=BLOCK_PLAYERS,
            )
        if step is None:
            break

        # A two-step run leaves its intermediate tile for the next follower.
        session.last_step_from = current
        current = step
        step_count += 1

        # If we reached this waypoint, advance
        if current == target:
            route.popleft()
            target = route[0] if route else None

    # If last step landed on the current front waypoint, consume it
    if route and current == route[0]:
        route.popleft()

    # MovementQueue.didMovePreviousCycle counts actual steps, never telejumps.
    if step_count:
        session.stepped = True
        session.last_move_cycle = getattr(current_world(), "tick", None)
    _move_player(session, *current, level)
    if walk:
        walk.position = action_position(session)

    # --- Encode movement: delta-based opcode selection (matching rsprot) ---
    # rsprot PlayerInfo.kt prepareHighResMovement():
    #   if (absX == 2 || absZ == 2) → pRun (opcode 2, 4-bit dual-cell)
    #   else                        → pWalk (opcode 1, 3-bit single-cell)
    # The opcode is determined by the DELTA MAGNITUDE, not by moveSpeed.
    # The run setting only controls how many steps we attempt.
    total_dx = session.cur_x - start_x
    total_dz = session.cur_z - start_z
    abs_dx = abs(total_dx)
    abs_dz = abs(total_dz)

    if step_count == 0:
        opcode_used = "NONE"
    elif abs_dx == 2 or abs_dz == 2:
        # Dual-cell (run) — at least one axis moved 2 tiles
        session.player_info_state.set_run(total_dx, total_dz)
        opcode_used = f"RUN({total_dx},{total_dz})"
    else:
        # Single-cell (walk) — both axes moved ≤1 tile
        session.player_info_state.set_walk(total_dx, total_dz)
        opcode_used = f"WALK({total_dx},{total_dz})"

    if step_count:
        # A blocked second step or a scripted walk can slow just this tick.
        if step_count == 1 and (steps == 2 or getattr(session, "force_walk_only", False)):
            session.player_info_state.set_temp_move_speed(MoveSpeed.WALK)
        session.player_info_state.set_traversal(step_count, session.running)

    if step_count == 2:
        # Exhaustion changes the next step. Keep this tick's traversal intact.
        session.ran_this_tick = True
        set_run_energy_units(session, session.run_energy_units - drain_units(session))

    logger.debug(
        f"[{session.username}] movement: ({start_x},{start_z})→"
        f"({session.cur_x},{session.cur_z}) steps={step_count} "
        f"wanted={'RUN' if session.running else 'WALK'} "
        f"sent={opcode_used} route_remaining={len(route) if route else 0}"
    )

    if not route or (session.cur_x, session.cur_z) == (session.target_x, session.target_z):
        _arrive(session, walk)


def _arrive(session, walk):
    if walk is None or (session.cur_x, session.cur_z, session.cur_level) != walk.destination:
        clear_route(session, preserve_trail=walk is None)
        return
    if session.target_x >= 0:
        _reset_route(session)
    if walk.minimum_ticks <= 0:
        _end_walk(session, arrived=True)


def resolve_route(session, map_loader):
    """Build waypoints for the current route destination."""
    area = getattr(session, "private_area", None)
    path = map_loader.find_path(
        session.cur_level, session.cur_x, session.cur_z,
        session.target_x, session.target_z,
        dest_width=getattr(session, 'route_dest_width', 1),
        dest_length=getattr(session, 'route_dest_length', 1),
        loc_shape=getattr(session, 'route_loc_shape', -1),
        loc_angle=getattr(session, 'route_loc_angle', 0),
        block_access_flags=getattr(session, 'route_block_access', 0),
        **({'collision': area.loc_world.collision} if area else {}),
    )
    session._route = deque(path)


def step_away(session, collision, *, directions=((-1, 0), (1, 0), (0, -1), (0, 1))):
    """Request a normal walk to the first open neighbour in preference order."""
    x, z = session.cur_x, session.cur_z
    for dx, dz in directions:
        if collision is None or can_travel(
                collision, session.cur_level, x, z, dx, dz, extra_flag=BLOCK_PLAYERS):
            set_route(session, x + dx, z + dz)
            return


def reset_trail(session, *, relocated=False):
    # A reroute during player main must not change what followers read this tick.
    if relocated:
        session.teleport_serial = getattr(session, "teleport_serial", 0) + 1
        session.follow_snapshot = None
    session.last_step_from = None
    session.stepped = False


def click_run_override(session, ctrl):
    """Row 207 permits walking to run (bit 0) and running to walk (bit 1)."""
    if not ctrl:
        return None
    settings = getattr(session, "varps", None)
    mode = settings.get_varbit(varbits.runinvert_mode) if settings is not None else 3
    if not mode & (2 if session.running else 1):
        return None
    return not session.running and getattr(session, "run_energy", 100) > 0


def set_route(session, x, z, w=1, l=1, shape=-1, angle=0, access=0,
              *, client_request=False, run_override=None):
    _interrupt_movement(session)
    _end_walk(session)
    clear_weak_actions(session)
    session.force_walk_only = False
    # A replacement can have the same destination and reach strategy.
    session.route_generation = getattr(session, "route_generation", 0) + 1
    reset_trail(session)
    session.client_route_requested = client_request
    session.target_x = x
    session.target_z = z
    session.route_dest_width = w
    session.route_dest_length = l
    session.route_loc_shape = shape
    session.route_loc_angle = angle
    session.route_block_access = access
    session.ctrl_run = run_override
    session._path = None
    session._route = None


def clear_route(session, *, preserve_trail=False):
    try:
        _interrupt_movement(session)
    finally:
        try:
            _end_walk(session)
        finally:
            if not preserve_trail:
                reset_trail(session)
            _reset_route(session)


def _reset_route(session):
    if getattr(session, "follow_target", None) is None:
        session.ctrl_run = None
    session.client_route_requested = False
    session.target_x = -1
    session.target_z = -1
    session._route = None
    session._path = None
    session.route_dest_width = 1
    session.route_dest_length = 1
    session.route_loc_shape = -1
    session.route_loc_angle = 0
    session.route_block_access = 0
    session.force_walk_only = False
    if getattr(session, "logged_in", True) and getattr(session, "packet_writer", None) is not None:
        from api.player_output.output import clear_map_flag
        clear_map_flag(session)


def telejump(session, x, z, level=None):
    """Move the player instantly to (x, z, level).

    Mirrors rsmod PathingEntityCommon.telejump(): updates coords,
    cancels pathing + combat target, and sets the GPI teleport block.
    The tick loop's existing edge check fires REBUILD_NORMAL_V3 when
    the destination leaves the build area — no rebuild logic here.

    Args:
        session: PlayerSession
        x, z: destination tile coords
        level: destination level (floor plane). None = keep current.
    """
    old_x, old_z = session.cur_x, session.cur_z
    old_level = session.cur_level
    reset_trail(session, relocated=True)
    _move_player(session, x, z, old_level if level is None else level)
    dx = x - old_x
    dz = z - old_z
    dlevel = session.cur_level - old_level
    # Cancel any in-progress pathing (clear_route semantics).
    clear_route(session)
    clear_interaction(session)
    # A face-toward-loc queued at click time (set_face_square) is
    # stale after a jump — it would resolve next tick pointing back
    # at the loc the player just left. Relocated from the legacy
    # FIRE phase's handler-moved-the-player cleanup: telejump is the
    # only same-tick mover a handler can invoke (the walk/run dir
    # flags are written only by process_movement's step recording).
    session.player_info_state.pending_face_square = None
    # Cancel combat target (rsmod telejump clears face + chase).
    st = getattr(session, "combat", None)
    if st is not None:
        if st.target_index is not None:
            session.player_info_state.pending_face_entity = -1
        st.target_index = None
    # GPI teleport block — the client sees the player jump.
    session.player_info_state.set_teleport(dx, dz, dlevel)
    # TEMP_MOVE_SPEED = 127 (MoveSpeed.Stationary) — tells the client
    # to snap the render position to the new server position with zero
    # interpolation this tick. Without this, the client animates the
    # teleport delta as a walk/run using the last-known move speed.
    # Source: rsmod RspCycle.kt resolvePendingMoveSpeed() → Stationary,
    # rsprot PlayerTemporaryMoveSpeedEncoder.kt (p1 encoding).
    session.player_info_state.set_temp_move_speed(127)

    # A visit can own a temporary area even when its deck failed to load.
    if cleanup := getattr(session, "we_exit_cleanup", None):
        cleanup(session, x, z)


def exact_move(session, start_x, start_z, end_x, end_z,
               delay1, delay2, direction, level=None):
    """Forced-movement visual arc (rsmod PathingEntityCommon.exactMove).

    Telejumps the player to (end_x, end_z) NOW — server coords, GPI
    teleport block, Stationary temp speed — then queues the EXACT_MOVE
    extended-info block with deltas relative to the synced (end)
    coordinate: the client renders the avatar at `start`, holds until
    `delay1`, and arrives at `end` at `delay2`.  Delays are client
    cycles (20ms; 1 game tick = 30cc).  direction 0-2047 (0=S 512=W
    1024=N 1536=E).

    Zenyte's setForceMovement + later setLocation two-step collapses
    into ONE call here: the telejump replaces the setLocation and the
    mask covers the visual — validated wire behaviour, since rsmod's
    exactMove telejumps first and its telejump also sets Stationary
    move speed.

    Deltas must fit a signed byte; obstacles never exceed ~10 tiles,
    so a violation is a defs bug — log + keep the plain telejump
    rather than corrupt the block.
    """
    dx1 = start_x - end_x
    dz1 = start_z - end_z
    telejump(session, end_x, end_z, level)
    if not (-128 <= dx1 <= 127 and -128 <= dz1 <= 127):
        logger.warning(
            f"[{getattr(session, 'username', '?')}] exact_move delta "
            f"({dx1},{dz1}) exceeds s8 — sent as plain telejump")
        return
    session.player_info_state.set_exact_move(
        dx1, dz1, 0, 0, delay1, delay2, direction)


def force_walk(session, x, z, *, via=()):
    """Walk a scripted path at one tile per tick, bypassing collision."""
    set_route(session, x, z)
    route = deque()
    cx, cz = session.cur_x, session.cur_z
    for tx, tz in (*via, (x, z)):
        while (cx, cz) != (tx, tz) and len(route) < 64:
            cx += (tx > cx) - (tx < cx)
            cz += (tz > cz) - (tz < cz)
            route.append((cx, cz))
    session._route = route
    session.force_walk_only = True
    walk = session._forced_walk = ForcedWalk((x, z, session.cur_level), action_position(session))
    return walk


def sync_run_varp_login(session):
    session.running = bool(session.running and session.run_energy > 0)
    session.varps.set_varp(varps.option_run, int(session.running), force=True)
    _flush_varps(session)


def toggle_run(session):
    if not session.running and getattr(session, "run_energy", 100) <= 0:
        # The orb clientscript already flipped this locally.
        session.varps.resync_varp(varps.option_run)
        _sync_run_varp(session)
        return
    session.running = not session.running
    _sync_run_varp(session)
    session.player_info_state.set_move_speed(MoveSpeed.RUN if session.running else MoveSpeed.WALK)


def _sync_run_varp(session):
    session.varps.set_varp(varps.option_run, 1 if session.running else 0)
    _flush_varps(session)
