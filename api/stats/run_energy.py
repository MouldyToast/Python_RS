"""TSPS MovementQueue rates and the carried load shared by movement and the UI."""
from math import floor, trunc

from api.config.refs import varbits
from api.player.worn.equipment_checks import MAX_CAPE, MAX_CAPE_WORN, WORN_FORMS
from api.stats.stats import STAT_AGILITY, set_run_energy_units
from engine.game.item import item_meta
from engine.game.player_queue import is_delayed, tick_action_deadline
from engine.world import current_world
from net.player_codecs import run_weight
from net.session_output import send

# Slot, name prefix (including recolours), worn grams and fractional recovery.
_GRACEFUL = (
    (0, "Graceful hood", -3000, .03),
    (4, "Graceful top", -5000, .04),
    (7, "Graceful legs", -6000, .04),
    (9, "Graceful gloves", -3000, .03),
    (10, "Graceful boots", -4000, .03),
    (1, "Graceful cape", -4000, .03),
)
_WORN_WEIGHT = {88: 89, 10553: 10554, 10069: 10073, 10071: 10074}
_AGILITY_CAPES = (9771, 9772, WORN_FORMS[9771], WORN_FORMS[9772], MAX_CAPE, MAX_CAPE_WORN)
ENDURANCE_RING = 24736
ENDURANCE_CHARGES = "ring-of-endurance"


def _grams(item, definitions, worn=False):
    if not item or item[1] <= 0:
        return 0
    obj = item[0]
    definition = definitions.get(_WORN_WEIGHT.get(obj, obj) if worn else obj)
    if not definition or definition.stackable or definition.certtemplate >= 0:
        return 0
    return definition.weight


def _carried_load(session):
    # Inventory sends clear Inv.modified before movement. Compare actual slots
    # to cover banks, equipment swaps and changes made without an inventory send.
    pack = tuple(session.debug_inv or ())
    worn = tuple(session.worn or ())
    previous = session._run_load
    if previous and previous[0] == pack and previous[1] == worn:
        return previous[2], previous[3]

    definitions = getattr(current_world(), "obj_types", {})
    grams = sum(_grams(item, definitions) for item in pack)
    weights = [_grams(item, definitions, True) for item in worn]
    pieces = 0
    bonus = 0.0
    for slot, prefix, weight, rate in _GRACEFUL:
        if slot >= len(worn) or not (item := worn[slot]) or item[1] <= 0:
            continue
        definition = definitions.get(item[0])
        if definition and definition.name.startswith(prefix):
            weights[slot] = weight
        elif slot != 1 or item[0] not in _AGILITY_CAPES:
            continue
        pieces += 1
        bonus += rate
    if pieces == len(_GRACEFUL):
        bonus += .10
    kg = trunc((grams + sum(weights)) / 1000)
    session._run_load = pack, worn, kg, bonus
    return kg, bonus


def sync_run_weight(session, *, write=None):
    kg, bonus = _carried_load(session)
    if write is not None or kg != session.run_weight:
        send(session, *run_weight(kg), f"UPDATE_RUNWEIGHT({kg})", write=write)
        session.run_weight = kg
    return bonus


def _agility(session):
    return session.stats[STAT_AGILITY][0] if session.stats else 1


def drain_units(session):
    kg, _ = _carried_load(session)
    weight = max(0, min(64, kg))
    # Preserve the two floors and JS floating point order, including at integer boundaries.
    cost = floor((60 + 67 * weight // 64) * (1 - _agility(session) / 300))
    if tick_action_deadline(session, varbits.stamina_active):
        cost = floor(cost * .30)
    elif session.worn and (ring := session.worn[12]) and ring[0] == ENDURANCE_RING:
        if (item_meta(ring) or {}).get(ENDURANCE_CHARGES, 0) >= 500:
            cost = floor(cost * .85)
    return max(0, cost)


def finish_run_tick(session):
    bonus = sync_run_weight(session)
    if session.ran_this_tick or session.run_energy_units >= 10000 or is_delayed(session):
        return
    restored = floor((_agility(session) // 10 + 15) * (1 + bonus))
    if restored > 0:
        set_run_energy_units(session, session.run_energy_units + restored)
