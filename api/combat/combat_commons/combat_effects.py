from api.stats.stats import current_level, set_current_level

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
    for stat_id in stat_ids:
        set_current_level(session, stat_id, current_level(session, stat_id) - amount)
