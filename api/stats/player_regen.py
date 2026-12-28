from api.script.script_dsl import on_player_login
from api.stats.stats import (
    NUM_STATS, STAT_HITPOINTS, STAT_PRAYER, base_level, current_level,
    heal_hitpoints, set_current_level,
)
from engine.events.event_bus import PluginScript

REGEN_INTERVAL = 100
SPEC_REGEN_INTERVAL = 50
RAPID_HEAL_VARBIT = 4111


def reset_stat_timers(session, **_):
    session.boost_restore_clock = REGEN_INTERVAL
    session.regen_clock = REGEN_INTERVAL


class StatRegenScript(PluginScript):
    def startup(self, bus, server):
        on_player_login(bus, reset_stat_timers)
        bus.subscribe_unbound("player_tick", self._restore_levels)

    def _restore_levels(self, session, **_):
        session.boost_restore_clock -= 1
        if session.boost_restore_clock > 0:
            return
        session.boost_restore_clock = REGEN_INTERVAL
        for stat in range(NUM_STATS):
            if stat in (STAT_PRAYER, STAT_HITPOINTS):
                continue
            current = current_level(session, stat)
            base = base_level(session.stats, stat)
            if current < base:
                set_current_level(session, stat, current + 1)
            elif current > base:
                set_current_level(session, stat, current - 1)
        if session.hp > session.max_hp:
            set_current_level(session, STAT_HITPOINTS, session.hp - 1)


def restart_health_regen(session):
    rapid_heal = session.varps.get_varbit(RAPID_HEAL_VARBIT)
    session.regen_clock = REGEN_INTERVAL // 2 if rapid_heal else REGEN_INTERVAL


def regenerate_hitpoints(session):
    if session.regen_clock is None:
        return
    session.regen_clock -= 1
    if session.regen_clock > 0:
        return
    from content.items.skillcapes import is_wearing_cape

    restart_health_regen(session)
    if is_wearing_cape(session, "hitpoints"):
        session.regen_clock //= 2
    heal_hitpoints(session, 1)
