"""NPC projectile output and attack suppression."""

__all__ = [
    "PROJANIM_BY_ID",
    "PROJANIM_BY_NAME",
    "resolve_projanim",
    "send_npc_projectile",
    "suppress_attacks",
]

from api.combat.combat_position import edge_distance
from engine.game.projectile import centre_of, tile_distance
from api.player_output.output import _broadcast_proj_anim
from engine.game.proj_types import (
    ProjAnim,
    PROJANIM_BY_ID, PROJANIM_BY_NAME, proj_end_time, resolve_projanim,
)


def send_npc_projectile(session, npc, travel_spot, cfg, *, source_tile=None, from_centre=False):
    if getattr(session, "private_area", None) is not getattr(npc, "private_area", None):
        return 0
    if from_centre:
        src_index = npc.index + 1
        _, src_x, src_z = centre_of(npc, npc.level)
        dist = tile_distance(src_x, src_z, session.cur_x, session.cur_z)
    elif source_tile is None:
        src_index, src_x, src_z = npc.index + 1, npc.cur_x, npc.cur_z
        dist = edge_distance(session, npc)
    else:
        src_index = 0
        src_x, src_z = source_tile
        dist = max(abs(session.cur_x - src_x), abs(session.cur_z - src_z))
    end_time = proj_end_time(cfg, dist)
    projectile = ProjAnim.from_type(
        cfg,
        spotanim=travel_spot,
        end_time=end_time,
        source_index=src_index,
        target_index=-(session.player_index + 1),
        start_coord=(npc.level, src_x, src_z),
        end_coord=(npc.level, session.cur_x, session.cur_z),
    )
    _broadcast_proj_anim(session, projectile, target=session if from_centre else None)
    return end_time


def suppress_attacks(npc, tick, ticks):
    """Kotlin: BossDeps.suppressAttacks. Adaptation: our swing gate is
    npc.action_delay (the legacy tick check in npc_combat_tick), not
    encounter.lastAbilityTick — push that out instead."""
    npc.action_delay = max(npc.action_delay, tick + ticks)
