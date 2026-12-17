from api.config import refs
from api.stats.player_regen import RAPID_HEAL_VARBIT, restart_health_regen
from api.stats.stats import current_level, set_current_level

__all__ = [
    "FREEZE_IMMUNITY_TICKS",
    "clear_freeze_immunity",
    "freeze",
    "is_freeze_immune",
    "is_frozen",
    "poison",
    "replace_active_prayers",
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


def replace_active_prayers(session, quick_prayers=0):
    varps = session.varps
    had_rapid_heal = varps.get_varbit(RAPID_HEAL_VARBIT)
    varps.set_varp(refs.varps.prayer0, quick_prayers)
    varps.set_varbit(refs.varbits.quickprayer_active, 1 if quick_prayers else 0)
    if had_rapid_heal or varps.get_varbit(RAPID_HEAL_VARBIT):
        restart_health_regen(session)
    if not quick_prayers:
        session.prayer_drain_counter = 0
    info = session.player_info_state
    if info.overhead_icon is not None and 0 <= info.overhead_icon <= 5:
        info.overhead_icon = None
        info.needs_appearance = True
