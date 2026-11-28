# api/combat/combat_commons/dragonfire_protection.py — port of OpenRune
# api/combat/combat-commons/DragonfireProtection.kt (verified against
# 2026-07-14 shallow clone). Sits beside combat_effects, mirroring the
# Kotlin package file-for-file.
"""DragonfireProtection — the dragonfire/wyvern-ice max-hit cap ladder.

resolve_max_hit(session, df_type, base_max) is called by the boss
runtime's EffectInterpreter for Hit types DRAGONFIRE / DRAGONFIRE_METAL /
WYVERN_ICE, exactly where OpenRune's interpreter calls resolveMaxHit.

Kotlin -> rsprox adaptations:
- Shield obj names resolve to literal rev-239 ids (obj.sym-verified,
  commented) — the project's constant style; no sym lookup at swing
  time. The Kotlin checks `it in player.worn` (any worn slot), ported
  as a scan over session.worn.
- The potion/prayer state reads are the same varbits OpenRune names
  (varbit.sym-verified ids below). No antifire potion or protect-from-
  magic prayer exists in this server yet, so both read 0 and the ladder
  takes the base_max branch — the checks are real, the state sources
  simply have no writers until their systems land.
"""

__all__ = [
    "CHROMATIC",
    "METAL",
    "WYVERN_ICE",
    "resolve_max_hit",
]

# DragonfireType enum — module constants (Kotlin: enum class
# DragonfireType { Chromatic, Metal, WyvernIce }).
CHROMATIC = "chromatic"
METAL = "metal"
WYVERN_ICE = "wyvern_ice"

# obj.sym (rev 239):
OBJ_ANTIDRAGONBREATHSHIELD = 1540       # antidragonbreathshield
OBJ_ELEMENTAL_SHIELD = 2890             # elemental_shield
OBJ_ELEMENTAL_MIND_SHIELD = 9731        # elemental_mind_shield
OBJ_DRAGONFIRE_SHIELD = 11283           # dragonfire_shield
OBJ_DRAGONFIRE_SHIELD_UNCHARGED = 11284  # dragonfire_shield_uncharged
OBJ_WYVERN_SHIELD = 21633               # wyvern_shield
OBJ_WYVERN_SHIELD_UNCHARGED = 21634     # wyvern_shield_uncharged
OBJ_DRAGONFIRE_WARD = 22002             # dragonfire_ward
OBJ_DRAGONFIRE_WARD_UNCHARGED = 22003   # dragonfire_ward_uncharged

# Kotlin: antifireShields
ANTIFIRE_SHIELDS = frozenset((
    OBJ_ANTIDRAGONBREATHSHIELD,
    OBJ_DRAGONFIRE_SHIELD, OBJ_DRAGONFIRE_SHIELD_UNCHARGED,
    OBJ_DRAGONFIRE_WARD, OBJ_DRAGONFIRE_WARD_UNCHARGED,
    OBJ_WYVERN_SHIELD, OBJ_WYVERN_SHIELD_UNCHARGED,
))

# Kotlin: wyvernIceShields
WYVERN_ICE_SHIELDS = frozenset((
    OBJ_ELEMENTAL_SHIELD, OBJ_ELEMENTAL_MIND_SHIELD,
    OBJ_DRAGONFIRE_SHIELD, OBJ_DRAGONFIRE_SHIELD_UNCHARGED,
    OBJ_DRAGONFIRE_WARD, OBJ_DRAGONFIRE_WARD_UNCHARGED,
    OBJ_WYVERN_SHIELD, OBJ_WYVERN_SHIELD_UNCHARGED,
))

# varbit.sym (rev 239):
VARBIT_ANTIFIRE_POTION = 3981           # antifire_potion
VARBIT_PRAYER_PROTECTFROMMAGIC = 4116   # prayer_protectfrommagic
VARBIT_SUPER_ANTIFIRE_POTION = 6101     # super_antifire_potion


def _wearing_any(session, obj_ids):
    return any(item is not None and item[0] in obj_ids
               for item in session.worn)


def _varbit(session, varbit_id):
    return session.varps.get_varbit(varbit_id)


def resolve_max_hit(session, df_type, base_max):
    """Kotlin: resolveMaxHit(player, type, baseMax) — verbatim ladder."""
    if df_type == WYVERN_ICE:
        if _wearing_any(session, WYVERN_ICE_SHIELDS):
            return 10
        if _varbit(session, VARBIT_PRAYER_PROTECTFROMMAGIC) > 0:
            return 20
        return base_max

    if _varbit(session, VARBIT_SUPER_ANTIFIRE_POTION) > 0:
        return 0

    shield = _wearing_any(session, ANTIFIRE_SHIELDS)
    protect = (df_type == CHROMATIC
               and _varbit(session, VARBIT_PRAYER_PROTECTFROMMAGIC) > 0)
    antifire = _varbit(session, VARBIT_ANTIFIRE_POTION) > 0

    if antifire and (shield or protect):
        return 0

    if shield:
        cap = 5
    elif protect:
        cap = 10
    else:
        cap = base_max
    if antifire:
        cap = max(0, cap - 15)
    return cap
