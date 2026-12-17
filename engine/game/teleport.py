import enum

from api.player_output.output import _play_player_anim, _send_player_spotanim, clear_map_flag
from api.player_output.ui_api import mes
from engine.game import player_queue
from engine.game.movement import telejump
from engine.interact.interaction_state import cancel_interaction_action


class TeleportType(enum.IntEnum):
    STANDARD = 0
    MEMBER_LEVEL30 = 1
    MINIGAME = 2
    EXEMPT = 3


TELE_START_ANIM = 714
TELE_GFX = 111
TELE_GFX_HEIGHT = 92
TELE_DELAY = 3

_VALIDATORS = []


def register_teleport_validator(fn):
    _VALIDATORS.append(fn)


def can_teleport(session, tele_type=TeleportType.STANDARD, *, still_valid=None):
    if not session.logged_in or session.hp <= 0 or session.combat.dying_ticks >= 0:
        return False
    if tele_type != TeleportType.EXEMPT:
        for validate in _VALIDATORS:
            denial = validate(session, tele_type)
            if denial is not None:
                clear_map_flag(session)
                mes(session, denial)
                return False
    return still_valid is None or still_valid()


def land_teleport(session, x, z, level, tele_type=TeleportType.STANDARD, *, still_valid=None):
    if not can_teleport(session, tele_type, still_valid=still_valid):
        return False
    telejump(session, x, z, level)
    return True


def standard_teleport(session, x, z, level=0, *, tele_type=TeleportType.STANDARD,
                      delay=TELE_DELAY, start_anim=TELE_START_ANIM, gfx=TELE_GFX,
                      gfx_height=TELE_GFX_HEIGHT, still_valid=None):
    if player_queue.is_delayed(session) or not can_teleport(session, tele_type, still_valid=still_valid):
        return False

    cancel_interaction_action(session)
    _play_player_anim(session, session.combat, start_anim, prio=0)
    _send_player_spotanim(session, gfx, height=gfx_height)
    player_queue.delay(session, delay)

    def arrive(player):
        landed = land_teleport(player, x, z, level, tele_type, still_valid=still_valid)
        if player.logged_in and player.combat.dying_ticks < 0:
            player.player_info_state.set_sequence(-1)
            if not landed:
                _send_player_spotanim(player, -1)

    player_queue.queue_action(session, delay, arrive)
    return True
