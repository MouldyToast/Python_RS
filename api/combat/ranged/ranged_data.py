"""Weapon and ammunition registrations from TSPS ranged/RangedData.ts."""

from dataclasses import dataclass

from content.items.eclipse_atlatl import ATLATL_DARTS
from content.items.tonalztics_of_ralos import RALOS_IDS


@dataclass(frozen=True)
class Ammunition:
    projectile_id: int
    launch_graphic: int | None = None


@dataclass(frozen=True)
class RangedWeapon:
    ammunition_ids: frozenset[int]
    projectile_type: str
    spends_ammo: bool = True


DART_AMMUNITION = {
    806: Ammunition(226, 232),
    807: Ammunition(227, 233),
    808: Ammunition(228, 234),
    3093: Ammunition(34, 273),
    809: Ammunition(229, 235),
    810: Ammunition(230, 236),
    811: Ammunition(231, 237),
    25849: Ammunition(1936, 1937),
    11230: Ammunition(1122, 1123),
}


AMMUNITION = {
    78: Ammunition(16, 25),  # Ice arrow
    882: Ammunition(10, 19),
    884: Ammunition(9, 18),
    886: Ammunition(11, 20),
    888: Ammunition(12, 21),
    890: Ammunition(13, 22),
    892: Ammunition(15, 24),
    4160: Ammunition(326, 325),  # Broad arrows
    11212: Ammunition(1120, 1116),
    21326: Ammunition(1384, 1385),
    25849: DART_AMMUNITION[25849],
    28773: Ammunition(41, 48),      # Sage's axe
    28872: Ammunition(27),  # Sunlight antler bolts
    28878: Ammunition(27),  # Moonlight antler bolts
    33595: Ammunition(1120, 1116),  # Seeking dragon arrow
    33716: Ammunition(3987, 3989),  # Blisterwood stake
    **dict.fromkeys(ATLATL_DARTS.values(), Ammunition(2795)),
    **dict.fromkeys(RALOS_IDS, Ammunition(2729)),
}

_ARROW_VARIANTS = {
    882: (883, 5616, 5622, 942, 33553, 11700),
    884: (885, 5617, 5623, 2533, 33559, 11701),
    886: (887, 5618, 5624, 2535, 33565, 11702),
    888: (889, 5619, 5625, 2537, 33571, 11703),
    890: (891, 5620, 5626, 2539, 33577, 20388),
    892: (893, 5621, 5627, 2541, 33583, 20600),
    4160: (33601,),
    11212: (11227, 11228, 11229, 11222, 20389),
    21326: (21332, 21334, 21336, 21330, 33589, 35059),
}
_AMMUNITION_ALIASES = {
    alias: item for item, aliases in _ARROW_VARIANTS.items() for alias in aliases
}
_AMETHYST_DARTS = (25849, 25851, 25855, 25857)
_AMMUNITION_ALIASES.update(dict.fromkeys(_AMETHYST_DARTS[1:], 25849))


def ammunition_base_id(item_id):
    return _AMMUNITION_ALIASES.get(item_id, item_id)


_MAPLE_ARROWS = frozenset({882, 884, 886, 888, 890})
_YEW_ARROWS = _MAPLE_ARROWS | {892, 78}
_MAGIC_ARROWS = _YEW_ARROWS | {4160, 21326}
_DRAGON_ARROWS = _MAGIC_ARROWS | {11212, 33595}

# TSPS also lists 31584, which is a non-wearable placeholder in cache 2777.
ROSEWOOD_BLOWPIPE = 31583

# The LMS copies inherit ammo compatibility through Items.LastManStanding.
# Echo Venator's two forms alias the matching Venator forms in its plugin.
RANGED_WEAPONS = {
    20401: RangedWeapon(_YEW_ARROWS, "arrow"),
    20403: RangedWeapon(_MAPLE_ARROWS, "arrow"),
    20558: RangedWeapon(_MAGIC_ARROWS, "arrow"),
    28794: RangedWeapon(_MAGIC_ARROWS, "arrow"),  # Bone shortbow
    28869: RangedWeapon(frozenset({28872, 28878}), "bolt"),
    30434: RangedWeapon(_DRAGON_ARROWS, "arrow"),
    30436: RangedWeapon(_DRAGON_ARROWS, "arrow"),
    33245: RangedWeapon(_DRAGON_ARROWS, "arrow"),  # Nature's recurve
    **dict.fromkeys(_AMETHYST_DARTS, RangedWeapon(frozenset({25849}), "thrown")),
    28773: RangedWeapon(frozenset({28773}), "thrown", spends_ammo=False),
    33716: RangedWeapon(frozenset({33716}), "thrown"),
    ROSEWOOD_BLOWPIPE: RangedWeapon(frozenset(DART_AMMUNITION), "blowpipe"),
    **{weapon: RangedWeapon(frozenset({dart}), "arrow")
       for weapon, dart in ATLATL_DARTS.items()},
    **{weapon: RangedWeapon(frozenset({weapon}), "thrown", spends_ammo=False)
       for weapon in RALOS_IDS},
}

# Item definitions with a Dart tab and no RangedWeapon registration at the pin.
UNREGISTERED_DART_INTERFACES = frozenset({732, 818, 29305, 33790})

# CrystalBow.ts treats New crystal bow as empty. These two rev-243 copies
# expose Wield and have no attack bonuses, attack rate, or charge stage.
EMPTY_CRYSTAL_BOW_COPIES = frozenset({16888, 16889})
