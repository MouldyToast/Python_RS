# OpenRune-Server: engine/game/src/main/kotlin/org/rsmod/game/entity/util/PathingEntityCommon.kt
import logging

from api.player_output.output import clear_map_flag
from engine.game.movement.move_speed import MoveSpeed
from engine.map.coord_grid import CoordGrid

logger = logging.getLogger("rsprox.movement")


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
    start = session.coords
    session.coords = CoordGrid.from_coords(x, z, start.level if level is None else level)
    dx, dz = x - start.x, z - start.z
    dlevel = session.cur_level - start.level
    session.last_processed_coord = CoordGrid.NULL
    session.abort_route()
    session.interaction = None
    session.move_speed = MoveSpeed.Stationary
    if getattr(session, "packet_writer", None) is not None:
        clear_map_flag(session)
    # A queued face would turn the player back toward the old target next tick.
    session.player_info_state.pending_face_square = None
    # Cancel combat target (rsmod telejump clears face + chase).
    st = getattr(session, "combat", None)
    if st is not None:
        if st.target_index is not None:
            session.player_info_state.pending_face_entity = -1
        st.target_index = None
    # GPI teleport block — the client sees the player jump.
    session.player_info_state.set_teleport(dx, dz, dlevel)
    # RspAvatarSync sends Stationary even if cached speed is already Stationary.
    session.player_info_state.set_temp_move_speed(MoveSpeed.Stationary.steps)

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
