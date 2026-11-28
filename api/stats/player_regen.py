"""
player_regen.py — passive hp regeneration (rsmod api/stats-plugin:
StatRegenScript.kt, healthRegen soft timer).

Extracted from combat_nvp.py (combat decomposition, Extraction 4).
Zero combat dependencies — reads session.hp / session.max_hp /
session.regen_clock and the Rapid Heal varbit, which is why it lives
in api/stats and not api/combat.

Called from combat.py::process_tick while the player is NOT dying
(regen is suppressed during the death countdown; statRestoreAll at
the end of the sequence makes it moot anyway).

Future: when the timer system matures, this becomes a soft timer
plugin like rsmod's StatRegenScript — registered on login, fired by
the generic timer processor. For now a per-tick function call is the
whole mechanism.
"""

__all__ = [
    "player_regen",
]

from api.combat.combat_commons import PLAYER_HEALTH_REGEN_INTERVAL
from api.stats.stats import STAT_HITPOINTS


def player_regen(session):
    """rsmod StatRegenScript healthRegen: every 100 ticks, +1 hp if
    below base (regen bracelet's +2 needs an obj we can't wear yet).
    The parallel statRegen/statBoostRestore loops are deliberately
    absent — see PLAYER_HEALTH_REGEN_INTERVAL's note (no boost or
    drain state exists in this server's stat model yet)."""
    clock = getattr(session, "regen_clock", None)
    if clock is None:
        return
    session.regen_clock = clock - 1
    if session.regen_clock > 0:
        return
    # Rapid Heal (varbit 4111): hp regen at double rate — rsmod
    # enablePrayerStatRegen: softTimer(health_regen, interval / 2).
    # Checked at cycle reset, so a mid-cycle toggle affects the NEXT
    # cycle (rsmod restarts the timer on toggle — a one-cycle
    # divergence, documented and accepted).
    _interval = PLAYER_HEALTH_REGEN_INTERVAL
    if session.varps.get_varbit(4111):
        _interval //= 2
    # Hitpoints cape: 2× natural HP regen (stacks with Rapid Heal).
    # OpenRune: hitpoints cape check in StatRegenScript.
    from content.items.skillcapes import is_wearing_cape
    if is_wearing_cape(session, "hitpoints"):
        _interval //= 2
    session.regen_clock = _interval
    if session.hp < session.max_hp:
        from api.stats.stats import _send_stat
        session.hp += 1
        _, centi = session.stats[STAT_HITPOINTS]
        _send_stat(session, STAT_HITPOINTS, session.hp, centi // 100)
