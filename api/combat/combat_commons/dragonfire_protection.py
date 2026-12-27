from api.combat.combat_formulas.prayer_bonuses import VARBIT_PROTECT_MAGIC
from api.config.refs import varbits
from engine.game.item import item_meta

CHROMATIC = "chromatic"
METAL = "metal"
WYVERN_ICE = "wyvern_ice"

OBJ_ANTIDRAGONBREATHSHIELD = 1540
OBJ_ELEMENTAL_SHIELD = 2890
OBJ_ELEMENTAL_MIND_SHIELD = 9731
OBJ_DRAGONFIRE_SHIELD = 11283
OBJ_DRAGONFIRE_SHIELD_UNCHARGED = 11284
OBJ_WYVERN_SHIELD = 21633
OBJ_WYVERN_SHIELD_UNCHARGED = 21634
OBJ_DRAGONFIRE_WARD = 22002
OBJ_DRAGONFIRE_WARD_UNCHARGED = 22003

DRAGONFIRE_EQUIPMENT = frozenset({
    OBJ_DRAGONFIRE_SHIELD, OBJ_DRAGONFIRE_SHIELD_UNCHARGED,
    OBJ_DRAGONFIRE_WARD, OBJ_DRAGONFIRE_WARD_UNCHARGED,
    OBJ_WYVERN_SHIELD, OBJ_WYVERN_SHIELD_UNCHARGED,
})
ANTIFIRE_SHIELDS = DRAGONFIRE_EQUIPMENT | {OBJ_ANTIDRAGONBREATHSHIELD}
WYVERN_ICE_SHIELDS = DRAGONFIRE_EQUIPMENT | {OBJ_ELEMENTAL_SHIELD, OBJ_ELEMENTAL_MIND_SHIELD}


ABSORBING_SHIELDS = {
    OBJ_DRAGONFIRE_SHIELD_UNCHARGED: OBJ_DRAGONFIRE_SHIELD,
    OBJ_DRAGONFIRE_WARD_UNCHARGED: OBJ_DRAGONFIRE_WARD,
}
CHARGES_KEY = "dragonfire-shield"
MAX_CHARGES = 50


def shield_charges(item):
    if item[0] not in (OBJ_DRAGONFIRE_SHIELD, OBJ_DRAGONFIRE_WARD, OBJ_WYVERN_SHIELD):
        return 0
    value = (item_meta(item) or {}).get(CHARGES_KEY)
    return max(0, min(value, MAX_CHARGES)) if type(value) is int else MAX_CHARGES


def wearing_any(session, obj_ids):
    return any(item is not None and item[0] in obj_ids for item in session.worn)


def antifire_level(session):
    if session.varps.get_varbit(varbits.super_antifire_potion):
        return 2
    if session.varps.get_varbit(varbits.antifire_potion):
        return 1
    return 0


def resolve_max_hit(session, df_type, base_max):
    if df_type == WYVERN_ICE:
        if wearing_any(session, WYVERN_ICE_SHIELDS):
            return 10
        if session.varps.get_varbit(VARBIT_PROTECT_MAGIC):
            return 20
        return base_max

    level = antifire_level(session)
    if level == 2:
        return 0
    if wearing_any(session, ANTIFIRE_SHIELDS):
        return 0 if level else 5
    if df_type == CHROMATIC and session.varps.get_varbit(VARBIT_PROTECT_MAGIC):
        return 0 if level else 10
    return max(0, base_max - 15) if level else base_max
