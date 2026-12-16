# OpenRune-Server: api/player/src/main/kotlin/org/rsmod/api/player/vars/PlayerCommonVarExtensions.kt
from api.player_output.output import _flush_varps
from engine.game.movement.move_speed import MoveSpeed
from engine.game.varbits import PlayerVarps

VARP_RUN_ID = 173


def var_move_speed(player) -> MoveSpeed:
    if isinstance(player.varps, PlayerVarps) and player.varps.get_varp(VARP_RUN_ID) == 2:
        return MoveSpeed.Crawl
    return MoveSpeed.Run if player.running else MoveSpeed.Walk


def walk_only(player) -> bool:
    # Server-only varbit.walk_only, generic_temp_state_65516 bit 9.
    return isinstance(player.varps, PlayerVarps) and bool(player.varps.get_varp(65516) & (1 << 9))


def ctrl_move_speed(player) -> MoveSpeed:
    # Python_RS stores a percentage. OpenRune uses hundredths of a percent.
    if var_move_speed(player) is MoveSpeed.Run or getattr(player, "run_energy", 100) < 1:
        return MoveSpeed.Walk
    return MoveSpeed.Run


def sync_run_varp_login(session):
    session.running = False
    session.varps.dirty.add(VARP_RUN_ID)
    sync_run_varp(session)


def sync_run_varp(session):
    session.varps.set_varp(VARP_RUN_ID, int(session.running))
    session.cached_move_speed = var_move_speed(session)
    _flush_varps(session)
