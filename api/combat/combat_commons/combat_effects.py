from api.config import refs
from api.stats.player_regen import RAPID_HEAL_VARBIT, restart_health_regen
from api.stats.stats import current_level, set_current_level
from engine.game.player_queue import clear_timer, set_timer

__all__ = [
    "FREEZE_IMMUNITY_TICKS",
    "clear_freeze_immunity",
    "freeze",
    "is_freeze_immune",
    "is_frozen",
    "replace_active_prayers",
    "set_prayer_drain",
    "stat_drain",
    "unfreeze",
]

FREEZE_IMMUNITY_TICKS = 5  # OpenRune CombatEffects.FREEZE_IMMUNITY_TICKS


def is_frozen(st, tick):
    return getattr(st, "frozen_until", 0) > tick


def is_freeze_immune(st, tick):
    return getattr(st, "freeze_immune_until", 0) > tick


def freeze(session, ticks, tick, *, message="You have been frozen!"):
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
    mes(session, message)


def unfreeze(session, tick):
    """Release the freeze early and start the immunity window."""
    st = session.combat
    st.frozen_until = 0
    st.freeze_immune_until = tick + FREEZE_IMMUNITY_TICKS


def clear_freeze_immunity(session):
    session.combat.freeze_immune_until = 0


def stat_drain(session, stat_ids, amount):
    for stat_id in stat_ids:
        set_current_level(session, stat_id, current_level(session, stat_id) - amount)


def set_prayer_drain(session, callback):
    if callback is None:
        clear_timer(session, "prayer_drain")
        session.prayer_drain_counter = 0
    else:
        set_timer(session, "prayer_drain", 1, callback, repeat=True)


def replace_active_prayers(session, quick_prayers=0, *, drain=None):
    if bool(quick_prayers) != (drain is not None):
        raise ValueError("Quick prayers and their drain callback must be set together")
    varps = session.varps
    had_rapid_heal = varps.get_varbit(RAPID_HEAL_VARBIT)
    varps.set_varp(refs.varps.prayer0, quick_prayers)
    varps.set_varbit(refs.varbits.quickprayer_active, 1 if quick_prayers else 0)
    if had_rapid_heal or varps.get_varbit(RAPID_HEAL_VARBIT):
        restart_health_regen(session)
    set_prayer_drain(session, drain)
    info = session.player_info_state
    if info.overhead_icon is not None and 0 <= info.overhead_icon <= 5:
        info.overhead_icon = None
        info.needs_appearance = True
