__all__ = [
    "player_regen",
]

from api.combat.combat_commons import PLAYER_HEALTH_REGEN_INTERVAL
from api.stats.stats import heal_hitpoints

RAPID_HEAL_VARBIT = 4111


def player_regen(session):
    clock = getattr(session, "regen_clock", None)
    if clock is None:
        return
    session.regen_clock = clock - 1
    if session.regen_clock > 0:
        return
    from content.items.skillcapes import is_wearing_cape

    interval = PLAYER_HEALTH_REGEN_INTERVAL
    if session.varps.get_varbit(RAPID_HEAL_VARBIT):
        interval //= 2
    if is_wearing_cape(session, "hitpoints"):
        interval //= 2
    session.regen_clock = interval
    heal_hitpoints(session, 1)
