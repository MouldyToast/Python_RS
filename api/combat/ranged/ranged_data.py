"""Weapon and ammunition registrations from TSPS ranged/RangedData.ts."""

from dataclasses import dataclass

from api.combat.ranged.crystal_bow import BOW_OF_FAERDHINEN_ARROWS
from content.items.eclipse_atlatl import ATLATL_DARTS
from content.items.kings_barrage import KINGS_BARRAGE
from content.items.tonalztics_of_ralos import RALOS_IDS


@dataclass(frozen=True)
class Ammunition:
    projectile_id: int
    launch_graphic: int | None = None
    double_launch_graphic: int | None = None


@dataclass(frozen=True)
class RangedWeapon:
    ammunition_ids: frozenset[int]
    projectile_type: str
    spends_ammo: bool = True

    def uses_weapon_slot_ammo(self, weapon_id):
        return self.ammunition_ids == {weapon_id}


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

# RangedData's crossbow and dragon crossbow ammo lists.
_BRONZE_BOLTS = frozenset({877})
_DRAGON_CROSSBOW_BOLTS = frozenset({
    877, 879, 880, 881,                     # bronze, opal, pearl and barbed
    *range(9139, 9146),                     # blurite through silver
    *range(9236, 9246),                     # enchanted standard gemstone bolts
    *range(9335, 9343),                     # tipped standard gemstone bolts
    11875, 21905,                           # broad and dragon
    *range(21932, 21951, 2),                # enchanted dragon bolts
    *range(21955, 21974, 2),                # tipped dragon bolts
})
CROSSBOW_WEAPONS = {
    **dict.fromkeys((837, 767, 11165, 11167), RangedWeapon(_BRONZE_BOLTS, "bolt")),
    # LMS armadyl, dragon and zaryte copies inherit the original ammo list.
    **dict.fromkeys((11785, 23611, 21902, 28053, 33460, 26374, 27186, KINGS_BARRAGE),
                    RangedWeapon(_DRAGON_CROSSBOW_BOLTS, "bolt")),
}

_JAVELINS = {
    **{825 + i: Ammunition(200 + i) for i in range(6)},
    21318: Ammunition(1386),
    19484: Ammunition(1301),
}


AMMUNITION = {
    **_JAVELINS,
    33801: Ammunition(3806),  # Silvthrill javelin
    78: Ammunition(16, 25, 1110),  # Ice arrow
    882: Ammunition(10, 19, 1104),
    884: Ammunition(9, 18, 1105),
    886: Ammunition(11, 20, 1106),
    888: Ammunition(12, 21, 1107),
    890: Ammunition(13, 22, 1108),
    892: Ammunition(15, 24, 1109),
    4160: Ammunition(326, 325, 1112),  # Broad arrows
    11212: Ammunition(1120, 1116, 1111),
    21326: Ammunition(1384, 1385),
    25849: DART_AMMUNITION[25849],
    28773: Ammunition(41, 48),      # Sage's axe
    28872: Ammunition(27),  # Sunlight antler bolts
    28878: Ammunition(27),  # Moonlight antler bolts
    33595: Ammunition(1120, 1116, 1111),  # Seeking dragon arrow
    33716: Ammunition(3987, 3989),  # Blisterwood stake
    **{bow: Ammunition(*graphics) for bow, graphics in BOW_OF_FAERDHINEN_ARROWS.items()},
    **dict.fromkeys(ATLATL_DARTS.values(), Ammunition(2795)),
    **dict.fromkeys(RALOS_IDS, Ammunition(2729)),
    **dict.fromkeys(_DRAGON_CROSSBOW_BOLTS, Ammunition(27)),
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
_AMMUNITION_ALIASES.update({
    **{variant + i: 825 + i for variant in (831, 5642, 5648) for i in range(6)},
    **dict.fromkeys((21320, 21322, 21324), 21318),
    **dict.fromkeys((19486, 19488, 19490), 19484),
    **dict.fromkeys((878, 6061, 6062), 877),
    **dict.fromkeys((9286, 9293, 9300), 9139),
    **dict.fromkeys((9287, 9294, 9301), 9140),
    **dict.fromkeys((9288, 9295, 9302), 9141),
    **dict.fromkeys((9289, 9296, 9303), 9142),
    **dict.fromkeys((9290, 9297, 9304), 9143),
    **dict.fromkeys((9291, 9298, 9305), 9144),
    **dict.fromkeys((9292, 9299, 9306), 9145),
    **dict.fromkeys((21924, 21926, 21928), 21905),
    21316: 11875,  # Amethyst broad bolts
    23649: 9243,   # LMS diamond bolts (e)
    27192: 21932,  # LMS opal dragon bolts (e)
    30696: 21905,  # Castle Wars bolts
})


def ammunition_base_id(item_id):
    return _AMMUNITION_ALIASES.get(item_id, item_id)


_MAPLE_ARROWS = frozenset({882, 884, 886, 888, 890})
_YEW_ARROWS = _MAPLE_ARROWS | {892, 78}
_MAGIC_ARROWS = _YEW_ARROWS | {4160, 21326}
_DRAGON_ARROWS = _MAGIC_ARROWS | {11212, 33595}

DARK_BOW_WEAPONS = frozenset({11235, 12765, 12766, 12767, 12768, 20408, 27853, 29599, 29611})
BALLISTA_WEAPONS = frozenset({19478, 19481, 23630, 26712, 27188, 33800})

VENATOR_BOW = 27610
VENATOR_BOW_UNCHARGED = 27612
ECHO_VENATOR_BOW = 30434
ECHO_VENATOR_BOW_UNCHARGED = 30436
VENATOR_BOWS = frozenset({
    VENATOR_BOW, VENATOR_BOW_UNCHARGED, ECHO_VENATOR_BOW, ECHO_VENATOR_BOW_UNCHARGED,
})

SCORCHING_BOW = 29591

# TSPS also lists 31584, which is a non-wearable placeholder in cache 2777.
ROSEWOOD_BLOWPIPE = 31583

# The LMS copies inherit ammo compatibility through Items.LastManStanding.
# Echo Venator's two forms alias the matching Venator forms in its plugin.
RANGED_WEAPONS = {
    **CROSSBOW_WEAPONS,
    **dict.fromkeys(DARK_BOW_WEAPONS, RangedWeapon(_DRAGON_ARROWS - {4160}, "arrow")),
    # Ballista flights override the bolt preset through the Ballista interface profile.
    **dict.fromkeys(BALLISTA_WEAPONS - {33800}, RangedWeapon(frozenset(_JAVELINS), "bolt")),
    33800: RangedWeapon(frozenset({33801}), "bolt"),
    20401: RangedWeapon(_YEW_ARROWS, "arrow"),
    20403: RangedWeapon(_MAPLE_ARROWS, "arrow"),
    20558: RangedWeapon(_MAGIC_ARROWS, "arrow"),
    28794: RangedWeapon(_MAGIC_ARROWS, "arrow"),  # Bone shortbow
    28869: RangedWeapon(frozenset({28872, 28878}), "bolt"),
    SCORCHING_BOW: RangedWeapon(_DRAGON_ARROWS, "arrow"),
    **dict.fromkeys(VENATOR_BOWS, RangedWeapon(_DRAGON_ARROWS, "arrow")),
    33245: RangedWeapon(_DRAGON_ARROWS, "arrow"),  # Nature's recurve
    **{bow: RangedWeapon(frozenset({bow}), "arrow", spends_ammo=False)
       for bow in BOW_OF_FAERDHINEN_ARROWS},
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
