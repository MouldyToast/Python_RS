__all__ = [
    "HITMARK_POISON",
    "POISON_VARP",
    "TICK_INTERVAL",
    "cure_poison",
    "damage_for_severity",
    "is_poisoned",
    "is_venomed",
    "process_poison",
    "severity_for_initial_damage",
    "try_poison",
    "try_poison_from_npc",
    "try_venom",
    "weaken_venom",
]

import logging

from api.combat.hit.player_hit_processor import apply_typeless_hit

logger = logging.getLogger("rsprox.combat")

POISON_VARP = 102        # varp.sym: 102 = poison (severity; >0 = orb)
TICK_INTERVAL = 30       # OpenRune PlayerPoison.TICK_INTERVAL (18s)
VENOM_VARP_BASE = 1_000_000
VENOM_MAX_HIT = 20
HITMARK_VENOM = 5
VENOM_HELMS = frozenset((12931, 13197, 13199))
HITMARK_POISON = 65      # RuneLite HitsplatID.POISON; in dump.hitmark


def damage_for_severity(severity):
    """OpenRune damageForSeverity: (severity + 4) / 5."""
    return (severity + 4) // 5


def severity_for_initial_damage(initial_damage):
    """OpenRune severityForInitialDamage: 5d - 4 (0 for d <= 0)."""
    return 0 if initial_damage <= 0 else 5 * initial_damage - 4


def _severity(session):
    return session.varps.get_varp(POISON_VARP)


def _set_severity(session, value):
    session.varps.set_varp(POISON_VARP, value)
    # dirty-flagged; the per-tick flush (player_main_process) sends
    # the VARP_SMALL/LARGE and the client tints the HP orb itself


def is_poisoned(session):
    return _severity(session) > 0


def is_venomed(session):
    return _severity(session) >= VENOM_VARP_BASE


def try_venom(session, tick=0):
    """Apply venom with a delayed first hit and escalating damage."""
    if (session.hp <= 0 or getattr(session, "god_mode", False)
            or getattr(session, "venom_immune_until", 0) > tick
            or any(item and item[0] in VENOM_HELMS for item in session.worn)
            or is_venomed(session)):
        return False
    _set_severity(session, VENOM_VARP_BASE)
    session.combat.poison_next_tick = tick + TICK_INTERVAL
    from api.player_output.ui_api import mes
    mes(session, "You have been envenomed!")
    return True


def weaken_venom(session, tick):
    """Downgrade active venom to normal poison."""
    if not is_venomed(session):
        return False
    _set_severity(session, severity_for_initial_damage(6))
    session.combat.poison_next_tick = tick + TICK_INTERVAL
    return True


def _worn_poison_immunity(session):
    """OpenRune hasWornPoisonEnvenomImmunity - inert stub: the
    worn_poison_envenom_immunity param is an OpenRune enricher param
    with no counterpart in our cache path."""
    return False


def try_poison(session, initial_damage=0, severity=0, tick=0):
    if _worn_poison_immunity(session) or is_venomed(session):
        return False
    if getattr(session, "god_mode", False):
        return False
    if getattr(session, "poison_immune_until", 0) > tick:
        return False
    stored = severity if severity > 0 \
        else severity_for_initial_damage(initial_damage)
    if stored <= 0:
        return False
    stored = min(stored, VENOM_VARP_BASE - 1)

    current = _severity(session)
    if current > 0:
        incoming_damage = damage_for_severity(stored)
        current_damage = damage_for_severity(current)
        if incoming_damage < current_damage:
            return False
        if incoming_damage == current_damage and stored <= current:
            return False

    st = session.combat
    _set_severity(session, stored)
    first_hit = initial_damage if initial_damage > 0 \
        else damage_for_severity(stored)
    apply_typeless_hit(session, first_hit, HITMARK_POISON)

    remaining = stored - 1
    if remaining <= 0:
        cure_poison(session)
    else:
        _set_severity(session, remaining)
        st.poison_next_tick = tick + TICK_INTERVAL
    from api.player_output.ui_api import mes
    mes(session, "You have been poisoned!")
    logger.info(f"[{session.username}] poisoned: severity {stored} "
                f"(first hit {first_hit})")
    return True


def try_poison_from_npc(server, session, npc, tick):
    npc_combat = server.combat_system.npc_combat
    cards = getattr(npc_combat, "file_cards", None)
    if not cards:
        return False
    card = cards.get(npc.type_id)
    if card is None:
        return False
    pdata = card.get("poisonous")
    if not isinstance(pdata, dict):
        return False
    pdmg = pdata.get("damage")
    if not isinstance(pdmg, int) or pdmg <= 0:
        return False
    return try_poison(session, initial_damage=pdmg, tick=tick)


def cure_poison(session):
    _set_severity(session, 0)
    st = getattr(session, "combat", None)
    if st is not None:
        st.poison_next_tick = 0


def process_poison(session, st, tick):
    severity = _severity(session)
    if severity <= 0:
        if getattr(st, "poison_next_tick", 0):
            st.poison_next_tick = 0
        return
    if st.dying_ticks >= 0:
        cure_poison(session)         # death cures poison (OSRS)
        return
    next_tick = getattr(st, "poison_next_tick", 0)
    if next_tick == 0:
        st.poison_next_tick = tick + TICK_INTERVAL   # login rearm
        return
    if tick < next_tick:
        return
    if severity >= VENOM_VARP_BASE:
        damage = min(VENOM_MAX_HIT, 6 + 2 * (severity - VENOM_VARP_BASE))
        apply_typeless_hit(session, damage, HITMARK_VENOM)
        if damage < VENOM_MAX_HIT:
            _set_severity(session, severity + 1)
        st.poison_next_tick = tick + TICK_INTERVAL
        return
    apply_typeless_hit(session, damage_for_severity(severity), HITMARK_POISON)
    severity -= 1
    if severity <= 0:
        cure_poison(session)
    else:
        _set_severity(session, severity)
        st.poison_next_tick = tick + TICK_INTERVAL


try:
    from api.cheat.commands import CommandError, command, _msg

    @command("poison", usage="<damage>",
             help="Poison yourself (initial damage); 0 cures")
    def cmd_poison(session, server, args):
        if not args or not args[0].lstrip("-").isdigit():
            raise CommandError("Need a damage value (0 cures)")
        dmg = int(args[0])
        if dmg <= 0:
            cure_poison(session)
            _msg(session, "Poison cured.")
            return
        tick = getattr(server, "tick", 0)
        ok = try_poison(session, initial_damage=dmg, tick=tick)
        if is_venomed(session):
            _msg(session, "Venom prevents poison from being applied.")
            return
        sev = _severity(session)
        _msg(session, f"poison: applied={ok} severity={sev} "
                      f"(next hit {damage_for_severity(sev)})")
except ImportError:                      # offline tooling / unit harness
    pass
