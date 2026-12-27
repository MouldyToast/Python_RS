from engine.world import current_world
import enum
import random

from api.player_output.output import _play_player_anim, _send_player_spotanim, clear_map_flag
from api.player_output.ui_api import mes
from engine.game import player_queue
from engine.game.movement import telejump
from engine.routefinder.collision_flags import BLOCK_PLAYERS, BLOCK_TILE
from engine.routefinder.line_validator import has_line_of_walk


class TeleportType(enum.IntEnum):
    STANDARD = 0
    MEMBER_LEVEL30 = 1
    MINIGAME = 2
    EXEMPT = 3


TELE_START_ANIM = 714
TELE_GFX = 111
TELE_GFX_HEIGHT = 92
TELE_DELAY = 3


def register_teleport_validator(fn):
    current_world().teleport_validators.append(fn)


def can_teleport(session, tele_type=TeleportType.STANDARD, *, still_valid=None):
    if not session.logged_in or session.hp <= 0 or session.combat.dying_ticks >= 0:
        return False
    if tele_type != TeleportType.EXEMPT:
        for validate in current_world().teleport_validators:
            denial = validate(session, tele_type)
            if denial is not None:
                clear_map_flag(session)
                mes(session, denial)
                return False
    return still_valid is None or still_valid()


def _landing_square(map_loader, x, z, level, radius, area=None):
    collision = (area.loc_world.collision if area is not None and area.spec.boundary(x, z, level)
                 else map_loader.collision)
    offsets = range(-radius, radius + 1)
    squares = [(x + dx, z + dz) for dx in offsets for dz in offsets]
    random.shuffle(squares)
    for dest_x, dest_z in squares:
        if collision.get(dest_x, dest_z, level) & (BLOCK_PLAYERS | BLOCK_TILE):
            continue
        if has_line_of_walk(collision, level, x, z, dest_x, dest_z, extra_flag=BLOCK_PLAYERS):
            return dest_x, dest_z
    return x, z


def land_teleport(session, x, z, level, tele_type=TeleportType.STANDARD, *,
                  still_valid=None, map_loader=None, radius=0):
    if not can_teleport(session, tele_type, still_valid=still_valid):
        return False
    if radius:
        x, z = _landing_square(map_loader, x, z, level, radius, getattr(session, "private_area", None))
    area = getattr(session, "private_area", None)
    telejump(session, x, z, level)
    if area is not None and area.spec.leave_on_teleport and session.private_area is area:
        manager = current_world().instance_manager
        manager.leave(session, area, manager._tick())
    return True


def standard_teleport(session, x, z, level=0, *, tele_type=TeleportType.STANDARD,
                      delay=TELE_DELAY, start_anim=TELE_START_ANIM, gfx=TELE_GFX,
                      gfx_height=TELE_GFX_HEIGHT, still_valid=None, anim_delay=0,
                      end_anim=-1, on_land=None):
    if player_queue.is_delayed(session) or not can_teleport(session, tele_type, still_valid=still_valid):
        return False

    player_queue.clear_weak_actions(session)
    _play_player_anim(session, session.combat, start_anim, prio=0, delay=anim_delay)
    cast = session.player_info_state.last_sequence
    _send_player_spotanim(session, gfx, height=gfx_height)
    player_queue.delay(session, delay)

    def arrive(player):
        landed = land_teleport(player, x, z, level, tele_type, still_valid=still_valid)
        if player.logged_in and player.combat.dying_ticks < 0:
            if landed and end_anim != -1:
                player.player_info_state.set_sequence(end_anim)
            else:
                player.player_info_state.release_sequence(cast)
            if landed and on_land is not None:
                on_land(player)
            if not landed:
                _send_player_spotanim(player, -1)

    player_queue.queue_action(session, delay, arrive)
    return True
