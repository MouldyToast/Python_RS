"""engine/game/teleport.py — Standard teleport system.

Port of the teleport flow from rsmod/OpenRune:

    SpellTeleportScript.kt (content layer)
    ProtectedAccess.kt     (validation + telejump)
    PathingEntityCommon.kt (engine-level move)
    TeleportType.kt        (type enum)
    PlayerTeleportValidator (hook chain)
    WildernessTeleportHook  (wilderness restrictions)

Provides a single ``standard_teleport()`` entry point that handles
the full departure-anim → delay → telejump → landing-anim flow,
including pluggable validation for wilderness level caps, teleblock,
and future restrictions.

Usage (content code)::

    from engine.game.teleport import standard_teleport, TeleportType

    # Item/cape teleport (level-20 wilderness cap):
    standard_teleport(session, x, z, level=0)

    # Jewelry teleport (level-30 cap):
    standard_teleport(session, x, z, level=0,
                      tele_type=TeleportType.MEMBER_LEVEL30)

Validation hooks::

    from engine.game.teleport import register_teleport_validator

    def my_check(session, tele_type):
        # return denial string to block, or None to allow
        if blocked:
            return "You can't teleport here."
        return None

    register_teleport_validator(my_check)

Constants
~~~~~~~~~
All anim/spotanim IDs verified against rev-239 osrs-dumps seq.sym /
spotanim.sym.  Delay values from OpenRune SpellTeleportScript.kt
companion object.
"""

__all__ = [
    "TeleportType",
    "standard_teleport",
    "register_teleport_validator",
]

import enum
import logging

from api.player_output.output import (_play_player_anim,
                                      _send_player_spotanim)
from api.player_output.ui_api import mes
from engine.game.entity.util.pathing_entity_common import telejump
from engine.game.player_queue import queue_action

logger = logging.getLogger("rsprox.teleport")


# ──────────────────────────────────────────────────────────────
# Teleport type — OpenRune TeleportType.kt
# ──────────────────────────────────────────────────────────────

class TeleportType(enum.IntEnum):
    """Teleport restriction category.

    OpenRune uses these to determine the maximum wilderness level at
    which a teleport is allowed, and whether it is affected by
    teleblock.
    """
    STANDARD = 0        # spells, tablets, capes — up to wildy level 20
    MEMBER_LEVEL30 = 1  # jewelry (glory, combat bracelet) — up to 30
    MINIGAME = 2        # minigame teleports — no wilderness at all
    EXEMPT = 3          # admin / forced — bypasses all checks


# ──────────────────────────────────────────────────────────────
# Teleport constants — OpenRune SpellTeleportScript.kt
# ──────────────────────────────────────────────────────────────

TELE_START_ANIM = 714      # seq: departure animation
TELE_GFX        = 111      # spotanim: departure graphic
TELE_GFX_HEIGHT = 92       # spotanim height (OpenRune constant)
TELE_DELAY      = 3        # ticks before jump (OpenRune uses 4;
                           # 3 aligns with the visible anim length)


# ──────────────────────────────────────────────────────────────
# Validation — OpenRune PlayerTeleportValidator + hook chain
# ──────────────────────────────────────────────────────────────

_VALIDATORS = []


def register_teleport_validator(fn):
    """Register a teleport validation hook.

    ``fn(session, tele_type)`` must return a denial message (str) to
    block the teleport, or ``None`` to allow it.  Hooks are checked
    in registration order; the first denial wins.

    The wilderness hook (content/areas/wilderness.py) will register
    itself here at startup when wilderness PvP sittings land.
    """
    _VALIDATORS.append(fn)


def validate_teleport(session, tele_type):
    """Run all registered validators.

    Returns ``None`` if the teleport is allowed, or a denial message
    string if it should be blocked.  ``TeleportType.EXEMPT`` bypasses
    all validators.
    """
    if tele_type == TeleportType.EXEMPT:
        return None
    for fn in _VALIDATORS:
        denial = fn(session, tele_type)
        if denial is not None:
            return denial
    return None


# ──────────────────────────────────────────────────────────────
# Standard teleport — the main entry point
# ──────────────────────────────────────────────────────────────

def standard_teleport(session, x, z, level=0,
                      tele_type=TeleportType.STANDARD,
                      delay=TELE_DELAY,
                      start_anim=TELE_START_ANIM,
                      gfx=TELE_GFX,
                      gfx_height=TELE_GFX_HEIGHT):
    """Perform a standard teleport with departure anim → delay → jump.

    Matches the rsmod/OpenRune SpellTeleportScript flow:

    1. Validate (wilderness level, teleblock, hooks).
    2. Play departure anim + spotanim at the source tile.
    3. Queue the telejump ``delay`` ticks later via player_queue.
    4. On resolve: telejump + reset sequence to idle.

    Returns ``True`` if the teleport started (anim playing, jump
    queued), ``False`` if validation denied it (denial message
    already sent to the player).

    Parameters
    ----------
    session : PlayerSession
        The player to teleport.
    x, z : int
        Destination tile coordinates.
    level : int
        Destination floor plane (0 = ground).
    tele_type : TeleportType
        Restriction category for validation.
    delay : int
        Ticks before the jump fires (default 3).
    start_anim : int
        Departure animation ID.
    gfx : int
        Departure spotanim ID.
    gfx_height : int
        Spotanim height parameter.
    """
    # ── 1. Validate ──
    denial = validate_teleport(session, tele_type)
    if denial is not None:
        mes(session, denial)
        return False

    from engine.interact.interaction_state import cancel_interaction_action
    cancel_interaction_action(session)

    # ── 2. Departure visuals ──
    _play_player_anim(session, session.combat, start_anim, prio=0)
    _send_player_spotanim(session, gfx, height=gfx_height)

    # ── 3. Queue the jump ──
    def _resolve(s):
        telejump(s, x, z, level)
        # Reset sequence to -1 so the client drops the departure anim.
        # The GPI teleport repositions the player but doesn't trigger a
        # full appearance rebuild, so without this the client keeps
        # playing anim 714 at the destination.  seq_id=-1 tells the
        # client to return to idle stance.
        s.player_info_state.set_sequence(-1)

    queue_action(session, delay=delay, callback=_resolve)

    logger.debug(
        f"[{getattr(session, 'username', '?')}] "
        f"teleport queued → ({x}, {z}, {level}) in {delay} ticks")
    return True
