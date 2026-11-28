"""
combat_effects.py — freeze / poison / stat drain effects
(Phase 4f of magic port).

Mirrors OpenRune api/combat/combat-commons/CombatEffects.kt. The
freeze_timer plugin (Phase 5) only calls these — the actual logic
lives here.

Adaptation notes vs the Kotlin source:
  - No player timer system exists in rsprox-py, so freeze state is
    tick-based fields on the session's CombatState (frozen_until /
    freeze_immune_until, created on demand). The movement gate and
    the swing loop consult is_frozen(); freeze expiry is implicit
    (tick passes frozen_until) rather than timer-driven — unfreeze()
    exists for explicit early release and starts the immunity window
    exactly like OpenRune (5 ticks).
  - poison() routes to api/mechanics/toxins/player_poison (the
    OpenRune PlayerPoison port — severity lives in varp 102, the
    30-tick cycle on CombatState.poison_next_tick).
  - Targets are player sessions. NPC freeze support lands with the
    NPC-side effect port.
"""

__all__ = [
    "FREEZE_IMMUNITY_TICKS",
    "clear_freeze_immunity",
    "freeze",
    "is_freeze_immune",
    "is_frozen",
    "poison",
    "stat_drain",
    "unfreeze",
]

import logging

logger = logging.getLogger("rsprox.combat")

FREEZE_IMMUNITY_TICKS = 5  # OpenRune CombatEffects.FREEZE_IMMUNITY_TICKS


def is_frozen(st, tick):
    return getattr(st, "frozen_until", 0) > tick


def is_freeze_immune(st, tick):
    return getattr(st, "freeze_immune_until", 0) > tick


def freeze(session, ticks, tick):
    """Freeze the target for `ticks`: no-op if already frozen or
    immune; clears any active route; sends the freeze message."""
    st = session.combat
    if is_frozen(st, tick):
        return
    if is_freeze_immune(st, tick):
        return
    st.frozen_until = tick + ticks
    # routeDestination.clear() equivalent — through the route-clear
    # API (audit v4 move #24; this clear sat outside the §59 census,
    # same class). Also resets strategy fields and clears the minimap
    # flag, matching movement's canonical clear.
    from engine.game.movement import clear_route
    clear_route(session)
    from api.player_output.ui_api import mes
    mes(session, "You have been frozen!")


def unfreeze(session, tick):
    """Release the freeze early and start the immunity window."""
    st = session.combat
    st.frozen_until = 0
    st.freeze_immune_until = tick + FREEZE_IMMUNITY_TICKS


def clear_freeze_immunity(session):
    session.combat.freeze_immune_until = 0


def poison(session, damage, tick=0):
    """OpenRune CombatEffects.poison -> PlayerPoison.tryPoison
    (initialDamage path)."""
    from api.mechanics.toxins.player_poison import try_poison
    return try_poison(session, initial_damage=damage, tick=tick)


def stat_drain(session, stat_ids, amount):
    """Subtract a flat `amount` from each stat's current level,
    flooring at 0 (OpenRune statSub constant-only). Does not touch
    base levels or xp."""
    from api.stats.stats import _send_stat
    for stat_id in stat_ids:
        level, centi_xp = session.stats[stat_id]
        new_level = max(0, level - amount)
        session.stats[stat_id] = [new_level, centi_xp]
        # centi -> real xp for the wire (the second element of
        # session.stats is CENTI-xp; passing it raw made the client
        # xp display 100x too big after boss stat drains)
        _send_stat(session, stat_id, new_level, centi_xp // 100)
