"""Reach and hit-delay profiles from TSPS WeaponProfile.ts."""

from api.combat.combat_weapon.ascension_crossbows import ASCENSION_CROSSBOWS


# WeaponProfile.ts interface reach. The item overrides also include the
# loaded EclipseAtlatl and Weapons.Gauntlet profiles.
_RANGED_INTERFACE_DISTANCES = {
    "SHORTBOW": 7, "LONGBOW": 10, "CROSSBOW": 7, "KARILS_CROSSBOW": 8,
    "BLOWPIPE": 5, "KNIFE": 4, "DART": 3, "JAVELIN": 5, "OBBY_RINGS": 7,
    "THROWNAXE": 4, "BALLISTA": 9, "DARK_BOW": 10,
}
_RANGED_ITEM_DISTANCES = {
    ASCENSION_CROSSBOWS: 6,
    29000: 6, 29851: 6,  # Eclipse atlatl
    # CrystalBow.ts uses 10 for the static and degrading bows.
    **dict.fromkeys((*range(4214, 4224), *range(11748, 11759),
                     4212, 23983, 23985, 24123), 10),
    # Regular and corrupted Gauntlet bows.
    **dict.fromkeys((23855, 23856, 23857, 23901, 23902, 23903), 10),
}


def ranged_attack_distance(item_id, interface, cache_distance):
    item_distance = _RANGED_ITEM_DISTANCES.get(item_id)
    if item_distance is not None:
        return item_distance
    if cache_distance > 0:
        return cache_distance
    return _RANGED_INTERFACE_DISTANCES.get(interface, 6)


def standard_ranged_hit_delay(distance):
    """TSPS STANDARD_HIT distance table, before the target turn offset."""
    return 1 + (3 + distance) // 6
