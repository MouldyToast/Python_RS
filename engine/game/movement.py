"""
Player movement processor — ported from rsmod PlayerMovementProcessor.kt.

Per-tick movement logic:
  1. Consume route waypoints from BFS pathfinder
  2. Walk toward each waypoint one tile at a time via validated_step()
  3. Track step count for walk/run opcode decision
  4. forceWalk when running but only 1 step was possible

This module owns the movement state machine. The tick loop calls
process_movement() once per tick per player; it updates the player's
position and sets the appropriate walk/run encoding on PlayerInfoState.
"""
import logging
from collections import deque
from engine.game.step_factory import validated_step
from engine.interact.interaction_state import cancel_interaction_action
from engine.routefinder.collision_flags import BLOCK_PLAYERS
# engine -> api.player_output is the one blessed upward import
# direction (batch 1, move #11).
from api.player_output.output import _flush_varps

logger = logging.getLogger("rsprox.movement")

# --- Varp 173: option_run (rsmod varp.sym line 87) ---
# Controls client-side run orb + animation state.
# Value 0 = walk, 1 = run.
# Encoding (rsprot osrs-239 VarpSmallEncoder.kt): p1Alt1(value) + p2Alt3(id)
VARP_RUN_ID = 173


class MoveSpeed:
    STATIONARY = 0
    WALK = 1
    RUN = 2


def process_movement(session, map_loader):
    """
    Process one tick of movement for a player session.

    Ported from rsmod PlayerMovementProcessor.process() +
    processMoveSpeed() + move().

    Updates session.cur_x/cur_z and sets the appropriate
    walk/run encoding on session.player_info_state.

    Args:
        session: PlayerSession with cur_x, cur_z, target_x, target_z,
                 running, _route (deque of waypoints), _path (BFS output),
                 _path_idx, cur_level, player_info_state
        map_loader: GameMapLoader for pathfinding and collision
    """
    # Dying players are input-locked (rsmod PlayerDeath.kt: the death
    # sequence runs in a protected-access queue whose delay() blocks
    # movement until the respawn teleport).
    st = getattr(session, "combat", None)
    if st is not None and getattr(st, "dying_ticks", -1) >= 0:
        clear_route(session)
        return

    # Nothing to do if no target
    if session.target_x < 0:
        return
    # Coordinate-equality arrival applies ONLY to plain walks
    # (shape -1). For strategy destinations the target coord is the
    # TARGET'S tile (an NPC's position, a loc's SW corner) — a tile
    # the player may be standing ON without being "arrived": the
    # exclusive-rectangle case (NPC on the player's tile) requires a
    # step OFF it, which only the strategy-terminated BFS below can
    # produce. This guard was declaring arrival and clearing the
    # route before find_route ever ran, re-creating "I can't reach
    # that!" on same-tile NPC clicks even after the src==dest early
    # return was removed from find_route. Non-exclusive strategy
    # dests reach the same cleared-route outcome through the BFS
    # (source pops first, reached() src==dest short-circuits, empty
    # route -> clear_route below) — behaviour-identical, so only
    # plain walks keep the cheap shortcut.
    if (getattr(session, 'route_loc_shape', -1) == -1
            and session.cur_x == session.target_x
            and session.cur_z == session.target_z):
        clear_route(session)
        return

    if getattr(session, '_route', None) is None:
        resolve_route(session, map_loader)

    route = session._route
    if not route:
        clear_route(session)
        return

    # Determine step count based on move speed
    # ctrl_run is a one-shot override from ctrl-click, cleared after use.
    # session.running is the persistent orb toggle state.
    ctrl = getattr(session, 'ctrl_run', None)
    if getattr(session, 'force_walk_only', False):
        # Agility forced walk (Zenyte setRunSilent): WALK pace without
        # touching the run toggle/varp.  Set by force_walk(), cleared
        # by clear_route() when the route ends.
        move_speed = MoveSpeed.WALK
    elif ctrl is not None:
        move_speed = MoveSpeed.RUN if ctrl else MoveSpeed.WALK
        session.ctrl_run = None  # consume the one-shot override
    else:
        move_speed = MoveSpeed.RUN if session.running else MoveSpeed.WALK
    steps = 2 if move_speed == MoveSpeed.RUN else 1

    # --- move() — ported from rsmod PlayerMovementProcessor.move() ---
    collision = map_loader.collision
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

        if step_count == 1 and (current[0] - start_x, current[1] - start_z) != (
                step[0] - current[0], step[1] - current[1]):
            # Keep the actual turn for the browser's visual route.
            session.player_info_state.pending_browser_run_corner = ((start_x, start_z), current, step, level)
        current = step
        step_count += 1

        # If we reached this waypoint, advance
        if current == target:
            route.popleft()
            target = route[0] if route else None

    # If last step landed on the current front waypoint, consume it
    if route and current == route[0]:
        route.popleft()

    # Update position
    session.cur_x = current[0]
    session.cur_z = current[1]

    # --- Encode movement: delta-based opcode selection (matching rsprot) ---
    # rsprot PlayerInfo.kt prepareHighResMovement():
    #   if (absX == 2 || absZ == 2) → pRun (opcode 2, 4-bit dual-cell)
    #   else                        → pWalk (opcode 1, 3-bit single-cell)
    # The opcode is determined by the DELTA MAGNITUDE, not by moveSpeed.
    # moveSpeed only controls how many steps we attempt (1 or 2).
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

    # --- forceWalk (rsmod PlayerMovementProcessor) ---
    # rsmod: forceWalk = moveSpeed == Run && pendingStepCount == 1
    # ONLY triggers when the second run step was collision-blocked
    # (validated_step returned None or route exhausted before step 2).
    # When 2 steps ARE taken but produce a walk-magnitude diagonal
    # (e.g. E+N = (1,1)), forceWalk does NOT trigger — the client
    # keeps run interpolation speed. The brief diagonal visual is a
    # protocol limitation (PlayerInfo can't encode per-step directions
    # like NpcInfo can) but at run speed it's fast enough to be
    # imperceptible, matching real OSRS behavior.
    # Forced course walks (agility force_walk) extend the same mask:
    # the client's run state (varp 173 untouched — Zenyte setRunSilent)
    # would render the 1-tile step at run rate with the RUN anim (BAS
    # slot 6, which the balance override doesn't cover).  TEMP_MOVE_
    # SPEED=1 per moved tick makes the client render walk anims at
    # walk rate — the balance BAS slots then apply.
    if step_count == 1 and (steps == 2
                            or getattr(session, 'force_walk_only',
                                       False)):
        session.player_info_state.set_temp_move_speed(1)

    # Sync varp 173 so the client knows walk vs run animation state.
    # Only sends a packet when the value actually changes.
    _sync_run_varp(session)

    logger.debug(
        f"[{session.username}] movement: ({start_x},{start_z})→"
        f"({session.cur_x},{session.cur_z}) steps={step_count} "
        f"wanted={'RUN' if session.running else 'WALK'} "
        f"sent={opcode_used} route_remaining={len(route) if route else 0}"
    )

    # Clear target if route is exhausted or we arrived
    if not route or (session.cur_x == session.target_x and
                     session.cur_z == session.target_z):
        clear_route(session)


def resolve_route(session, map_loader):
    """Build waypoints for the current route destination."""
    path = map_loader.find_path(
        session.cur_level, session.cur_x, session.cur_z,
        session.target_x, session.target_z,
        dest_width=getattr(session, 'route_dest_width', 1),
        dest_length=getattr(session, 'route_dest_length', 1),
        loc_shape=getattr(session, 'route_loc_shape', -1),
        loc_angle=getattr(session, 'route_loc_angle', 0),
        block_access_flags=getattr(session, 'route_block_access', 0),
    )
    session._route = deque(path)


def set_route(session, x, z, w=1, l=1, shape=-1, angle=0, access=0,
              *, client_request=False):
    """THE route-write API (audit v4 move #24). Every producer of a
    movement destination calls this; nothing outside movement.py may
    write target_x/z or the route_* strategy fields directly. Setting
    all fields atomically makes the stale-field bug class (§59)
    unrepresentable — a producer physically cannot set a target
    without setting the strategy.

    shape: -1 plain walk, -2 pathing entity (exclusive rectangle),
    >= 0 loc shape. w/l/angle/access mirror find_path's dest params.
    Nulls _path/_route (forces BFS recompute) and consumes any
    pending ctrl_run one-shot; callers that want a ctrl override
    (walk click) set session.ctrl_run AFTER calling this.
    """
    cancel_interaction_action(session)
    session.client_route_requested = client_request
    session.target_x = x
    session.target_z = z
    session.route_dest_width = w
    session.route_dest_length = l
    session.route_loc_shape = shape
    session.route_loc_angle = angle
    session.route_block_access = access
    session.ctrl_run = None
    session._path = None
    session._route = None


def clear_route(session):
    """THE route clear (audit v4 move #24) — arrival, aborts, death,
    freeze, in-range stops. Resets target + strategy fields to
    plain-walk defaults and clears the client's minimap flag."""
    session.client_route_requested = False
    session.target_x = -1
    session.target_z = -1
    session._route = None
    session._path = None
    # Reset reach params to defaults (plain coordinate destination)
    session.route_dest_width = 1
    session.route_dest_length = 1
    session.route_loc_shape = -1
    session.route_loc_angle = 0
    session.route_block_access = 0
    session.force_walk_only = False
    # Clear the client's minimap destination flag (OpenRune
    # clearMapFlag).  Guard: clear_route can be called before
    # the session has a packet writer (e.g. during init/login).
    if getattr(session, 'packet_writer', None) is not None:
        from api.player_output.output import clear_map_flag
        clear_map_flag(session)


def telejump(session, x, z, level=None):
    """Move the player instantly to (x, z, level).

    Mirrors rsmod PathingEntityCommon.telejump(): updates coords,
    cancels pathing + combat target, and sets the GPI teleport block.
    The tick loop's existing edge check fires REBUILD_NORMAL_V2 when
    the destination leaves the build area — no rebuild logic here.

    Args:
        session: PlayerSession
        x, z: destination tile coords
        level: destination level (floor plane). None = keep current.
    """
    old_x, old_z = session.cur_x, session.cur_z
    old_level = session.cur_level
    session.cur_x = x
    session.cur_z = z
    if level is not None:
        session.cur_level = level
    dx = x - old_x
    dz = z - old_z
    dlevel = session.cur_level - old_level
    # Cancel any in-progress pathing (clear_route semantics).
    clear_route(session)
    session.interaction = None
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

    # World-entity exit guard (debug/dev teleports off a ridden boat —
    # the real game has no such path): content registers
    # session.we_exit_cleanup at entry; invoked on every jump while
    # riding, and the CALLBACK decides in-instance vs exit (checks its
    # own region) — the engine stays free of sailing knowledge.
    # Ordinary disembark clears the ride flag before its telejump, so
    # this never fires on the normal path.
    _cleanup = getattr(session, "we_exit_cleanup", None)
    if _cleanup is not None and \
            getattr(session, "worldentity_ride", None) is not None:
        _cleanup(session, x, z)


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


def force_walk(session, x, z):
    """Server-driven walk to (x, z) at WALK speed regardless of the
    run toggle — Zenyte addWalkSteps(..., run=false) + setRunSilent.

    Agility course legs walk ON blockwalk tiles (log balance,
    tightropes), so neither BFS nor per-step collision validation may
    run: Zenyte's addWalkSteps(..., check=false) is a collision-
    ignoring interpolated line.  The route is authored here as that
    naive line (diagonal toward the target, then straight — one
    waypoint per tile) and process_movement steps it unvalidated
    while force_walk_only is set.  set_route still runs first for
    the target/strategy bookkeeping; the pre-filled _route skips the
    BFS block (guarded on `_route is None`).

    Does NOT touch session.running or varp 173 (no orb flicker): the
    override is a per-route flag consumed by process_movement's speed
    selection and cleared by clear_route when the route ends.
    """
    set_route(session, x, z)
    route = deque()
    cx, cz = session.cur_x, session.cur_z
    guard = 0
    while (cx != x or cz != z) and guard < 64:
        cx += (x > cx) - (x < cx)
        cz += (z > cz) - (z < cz)
        route.append((cx, cz))
        guard += 1
    session._route = route
    session.force_walk_only = True


def sync_run_varp_login(session):
    """
    Send varp 173 = 0 (walk mode) at login.
    Called from the login sequence after IF_OPENTOP.

    Force-dirties the varp: the store starts zeroed, so a plain
    set_varp(173, 0) is a no-change no-op and nothing would go on the
    wire — but "not sent" != "sent with value 0"; the client needs the
    explicit transmit to leave its boot state (VARP learnings).
    """
    session.running = False
    session.varps.set_varp(VARP_RUN_ID, 0)
    session.varps.dirty.add(VARP_RUN_ID)   # force-send even if unchanged
    _flush_varps(session)


def _sync_run_varp(session):
    """
    Sync varp 173 (option_run) through the session varp store.

    Batch 1 (move #11) retired the hand-built VARP_SMALL and the
    session._last_run_varp shadow — a parallel mechanism that bypassed
    session.varps' dirty-tracking, so get_varp(173) read a stale 0
    while running. The store only wires changed varps, which is the
    same only-on-transition send the shadow implemented.
    """
    session.varps.set_varp(VARP_RUN_ID, 1 if session.running else 0)
    _flush_varps(session)
