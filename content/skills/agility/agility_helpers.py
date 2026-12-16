"""
content/skills/agility/agility_helpers.py — Shared helper functions.

Extracted to break the circular import between agility_defs (which
imports course files) and agility.py (which imports from agility_defs).
Course files import helpers from here instead of from agility.py.

This module imports ONLY from engine/api — never from any agility module.
"""

import math

from api.player_output.output import _play_player_anim
from engine.game.entity.util.pathing_entity_common import telejump
from engine.game.player_queue import queue_action

# ── exact-move facing (0..2047) — duplicated from agility_defs to
#    avoid importing from any agility module.  Kept in sync by the
#    single-constant rule: both define the same four integers.
_DIR_S = 0


def _anim(session, seq_id):
    _play_player_anim(session, getattr(session, "combat", None),
                      seq_id, prio=0)


def _climb_to(session, x, z, level=None, anim=828):
    """Zenyte useStairs: anim now, reposition after 1 tick.
    Default anim 828 = ANIM_CLIMB (human_reachforladder)."""
    _anim(session, anim)
    queue_action(session, 1, lambda s: telejump(s, x, z, level))


def _face_dir(dx, dz):
    """8-way facing toward the movement delta (DirectionUtil port):
    0=S 512=W 1024=N 1536=E in the client's 2047-space."""
    if dx == 0 and dz == 0:
        return _DIR_S
    return (round(math.atan2(dx, dz) * 325.949) + 1024) & 0x7FF


def _face_square(session, x, z):
    session.player_info_state.set_face_square(x, z, 1, 1)
