__all__ = [
    "HITMARK_POISON",
    "POISON_VARP",
    "TICK_INTERVAL",
    "apply_antidote",
    "cure_poison",
    "damage_for_severity",
    "is_poisoned",
    "is_venomed",
    "process_poison",
    "reduce_poison",
    "severity_for_initial_damage",
    "try_poison",
    "try_poison_from_npc",
    "try_venom",
]

import logging

from api.cheat.commands import CommandError, command
from api.combat.hit.player_hit_processor import apply_typeless_hit
from api.player_output.ui_api import mes

logger = logging.getLogger("rsprox.combat")

POISON_VARP = 102
TICK_INTERVAL = 30
VENOM_VARP_BASE = 1_000_000
VENOM_INITIAL_HIT = 6
VENOM_MAX_HIT = 20
HITMARK_VENOM = 5
VENOM_HELMS = frozenset((12931, 13197, 13199))
HITMARK_POISON = 65


def damage_for_severity(severity):
    return (severity + 4) // 5


def severity_for_initial_damage(initial_damage):
    return max(0, 5 * initial_damage - 4)


def is_poisoned(session):
    return session.varps.get_varp(POISON_VARP) > 0


def is_venomed(session):
    return session.varps.get_varp(POISON_VARP) >= VENOM_VARP_BASE


def cure_poison(session):
    session.varps.set_varp(POISON_VARP, 0)
    if session.combat is not None:
        session.combat.poison_next_tick = 0


def _weaken_venom(session, tick):
    session.varps.set_varp(POISON_VARP, severity_for_initial_damage(VENOM_INITIAL_HIT))
    session.combat.poison_next_tick = tick + TICK_INTERVAL


def reduce_poison(session, tick):
    severity = session.varps.get_varp(POISON_VARP)
    if severity >= VENOM_VARP_BASE:
        _weaken_venom(session, tick)
    elif severity == 1:
        cure_poison(session)
    elif severity > 1:
        session.varps.set_varp(POISON_VARP, severity - 1)


def apply_antidote(session, tick, *, poison_ticks, venom_ticks=0, reduce_venom=False):
    if reduce_venom and is_venomed(session):
        _weaken_venom(session, tick)
    else:
        cure_poison(session)

    state = session.combat
    state.poison_immune_until = max(state.poison_immune_until, tick + poison_ticks)
    if venom_ticks:
        state.venom_immune_until = max(state.venom_immune_until, tick + venom_ticks)


def try_venom(session, tick):
    state = session.combat
    if (session.hp <= 0 or getattr(session, "god_mode", False)
            or state.venom_immune_until > tick or is_venomed(session)
            or any(item and item[0] in VENOM_HELMS for item in session.worn)):
        return False
    session.varps.set_varp(POISON_VARP, VENOM_VARP_BASE)
    state.poison_next_tick = tick + TICK_INTERVAL
    mes(session, "You have been envenomed!")
    return True


def try_poison(session, *, tick, initial_damage=0, severity=0):
    if (session.hp <= 0 or getattr(session, "god_mode", False)
            or session.combat.poison_immune_until > tick):
        return False
    stored = severity if severity > 0 else severity_for_initial_damage(initial_damage)
    stored = min(stored, VENOM_VARP_BASE - 1)
    if stored <= 0 or stored <= session.varps.get_varp(POISON_VARP):
        return False

    first_hit = initial_damage if initial_damage > 0 else damage_for_severity(stored)
    _toxin_hit(session, tick, first_hit, HITMARK_POISON, stored - 1)
    mes(session, "You have been poisoned!")
    logger.info("[%s] poisoned: severity %s (first hit %s)", session.username, stored, first_hit)
    return True


def _toxin_hit(session, tick, damage, hitmark, next_severity):
    apply_typeless_hit(session, damage, hitmark)
    if next_severity <= 0 or session.hp <= 0:
        cure_poison(session)
        return
    session.varps.set_varp(POISON_VARP, next_severity)
    session.combat.poison_next_tick = tick + TICK_INTERVAL


def try_poison_from_npc(server, session, npc, tick):
    cards = server.combat_system.npc_combat.file_cards
    poison = cards.get(npc.type_id, {}).get("poisonous")
    if not isinstance(poison, dict):
        return False
    damage = poison.get("damage")
    if not isinstance(damage, int) or damage <= 0:
        return False
    return try_poison(session, initial_damage=damage, tick=tick)


def process_poison(session, st, tick):
    if st.dying_ticks >= 0:
        st.poison_immune_until = st.venom_immune_until = 0
        cure_poison(session)
        return
    severity = session.varps.get_varp(POISON_VARP)
    if severity <= 0:
        return
    if not st.poison_next_tick:
        st.poison_next_tick = tick + TICK_INTERVAL
        return
    if tick < st.poison_next_tick:
        return
    if severity < VENOM_VARP_BASE:
        damage = damage_for_severity(severity)
        _toxin_hit(session, tick, damage, HITMARK_POISON, severity - 1)
    else:
        strikes = severity - VENOM_VARP_BASE
        damage = min(VENOM_MAX_HIT, VENOM_INITIAL_HIT + 2 * strikes)
        next_severity = severity + 1 if damage < VENOM_MAX_HIT else severity
        _toxin_hit(session, tick, damage, HITMARK_VENOM, next_severity)


@command("poison", usage="<damage>", help="Poison yourself (initial damage); 0 cures")
def cmd_poison(session, server, args):
    if not args or not args[0].lstrip("-").isdigit():
        raise CommandError("Need a damage value (0 cures)")
    damage = int(args[0])
    if damage <= 0:
        cure_poison(session)
        mes(session, "Poison cured.")
        return
    applied = try_poison(session, initial_damage=damage, tick=server.tick)
    if is_venomed(session):
        mes(session, "Venom prevents poison from being applied.")
        return
    severity = session.varps.get_varp(POISON_VARP)
    mes(session, f"poison: applied={applied} severity={severity} (next hit {damage_for_severity(severity)})")
