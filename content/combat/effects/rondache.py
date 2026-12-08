"""Rondache equipment effects from TSPS Rondache.EquipmentEffects.js."""

from api.combat.combat_weapon.combat_equipment import WEARPOS_LEFTHAND
from api.player_output.output import _flush_varps

RONDACHE_IDS = frozenset((34719, 34720, 34721))
RONDACHE_CHARGES = 16438
MAX_CHARGES = 20
FLAT_ARMOUR = 2


def wears_rondache(session):
    shield = session.worn[WEARPOS_LEFTHAND]
    return shield is not None and shield[0] in RONDACHE_IDS


def charges(session):
    return max(0, min(MAX_CHARGES, session.varps.get_varbit(RONDACHE_CHARGES)))


def set_charges(session, count):
    # Python_RS persists the native varp map with the character.
    session.varps.set_varbit(RONDACHE_CHARGES, max(0, min(MAX_CHARGES, count)))


def apply_rondache(session, damage):
    if damage <= 0 or not wears_rondache(session):
        return damage
    mitigated = min(damage, FLAT_ARMOUR)
    count = charges(session)
    if count < MAX_CHARGES:
        set_charges(session, count + mitigated)
        _flush_varps(session)
    return damage - mitigated
