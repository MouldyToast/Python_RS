from api.parsers.equipment_group_definitions import TUMEKENS_SHADOW, load_equipment_groups
from engine.game.item import item_meta, item_stack

__all__ = [
    "MAX_CAPE", "MAX_CAPE_WORN", "PRAYER_CAPES", "WORN_FORMS", "held_item", "worn_item",
    "is_ahrim_set",
    "is_crystal_body",
    "is_crystal_bow",
    "is_crystal_helm",
    "is_crystal_legs",
    "is_dragon_hunter_crossbow",
    "is_elite_void_robe",
    "is_elite_void_top",
    "is_regular_void_robe",
    "is_regular_void_top",
    "is_smoke_staff",
    "is_tumekens_shadow",
    "is_twisted_bow",
    "is_virtus_mask",
    "is_virtus_robe_bottom",
    "is_virtus_robe_top",
    "is_void_gloves",
    "is_void_mage_helm",
    "is_void_ranger_helm",
    "is_void_robe",
    "is_void_top",
]

_GROUPS = load_equipment_groups()
_SMOKE_STAVES = _GROUPS["smoke_staves"]
_DRAGON_HUNTER_CROSSBOWS = _GROUPS["dragon_hunter_crossbows"]
_TWISTED_BOWS = _GROUPS["twisted_bows"]
_CRYSTAL_BOWS = _GROUPS["crystal_bows"]
_CRYSTAL_HELMS = _GROUPS["crystal_helms"]
_CRYSTAL_BODIES = _GROUPS["crystal_bodies"]
_CRYSTAL_LEGS = _GROUPS["crystal_legs"]
_VOID_RANGER_HELMS = _GROUPS["void_ranger_helms"]
_VOID_MAGE_HELMS = _GROUPS["void_mage_helms"]
_REGULAR_VOID_TOPS = _GROUPS["regular_void_tops"]
_ELITE_VOID_TOPS = _GROUPS["elite_void_tops"]
_REGULAR_VOID_ROBES = _GROUPS["regular_void_robes"]
_ELITE_VOID_ROBES = _GROUPS["elite_void_robes"]
_VOID_GLOVES = _GROUPS["void_gloves"]
_AHRIM_HELMS = _GROUPS["ahrim_helms"]
_AHRIM_TOPS = _GROUPS["ahrim_tops"]
_AHRIM_LEGS = _GROUPS["ahrim_legs"]
_AHRIM_STAFFS = _GROUPS["ahrim_staffs"]
_VIRTUS_MASKS = _GROUPS["virtus_masks"]
_VIRTUS_TOPS = _GROUPS["virtus_tops"]
_VIRTUS_LEGS = _GROUPS["virtus_legs"]


PRAYER_CAPES = (9759, 9760)
MAX_CAPE = 13280
MAX_CAPE_WORN = 13342

WORN_FORMS = {9771: 13340, 9772: 13341, MAX_CAPE: MAX_CAPE_WORN}
_HELD_FORMS = {worn: held for held, worn in WORN_FORMS.items()}


def worn_item(item):
    if item[0] in WORN_FORMS:
        return item_stack(WORN_FORMS[item[0]], item[1], item_meta(item))
    return item


def held_item(item):
    if item[0] in _HELD_FORMS:
        return item_stack(_HELD_FORMS[item[0]], item[1], item_meta(item))
    return item


def _obj_id(item):
    return item[0] if item is not None else None


def is_smoke_staff(item):
    return _obj_id(item) in _SMOKE_STAVES


def is_tumekens_shadow(item):
    return _obj_id(item) == TUMEKENS_SHADOW


def is_virtus_mask(item):
    return _obj_id(item) in _VIRTUS_MASKS


def is_virtus_robe_top(item):
    return _obj_id(item) in _VIRTUS_TOPS


def is_virtus_robe_bottom(item):
    return _obj_id(item) in _VIRTUS_LEGS


def is_dragon_hunter_crossbow(item):
    return _obj_id(item) in _DRAGON_HUNTER_CROSSBOWS


def is_twisted_bow(item):
    return _obj_id(item) in _TWISTED_BOWS


def is_crystal_bow(item):
    return _obj_id(item) in _CRYSTAL_BOWS


def is_crystal_helm(item):
    return _obj_id(item) in _CRYSTAL_HELMS


def is_crystal_body(item):
    return _obj_id(item) in _CRYSTAL_BODIES


def is_crystal_legs(item):
    return _obj_id(item) in _CRYSTAL_LEGS


def is_void_ranger_helm(item):
    return _obj_id(item) in _VOID_RANGER_HELMS


def is_void_mage_helm(item):
    return _obj_id(item) in _VOID_MAGE_HELMS


def is_regular_void_top(item):
    return _obj_id(item) in _REGULAR_VOID_TOPS


def is_elite_void_top(item):
    return _obj_id(item) in _ELITE_VOID_TOPS


def is_void_top(item):
    return is_regular_void_top(item) or is_elite_void_top(item)


def is_regular_void_robe(item):
    return _obj_id(item) in _REGULAR_VOID_ROBES


def is_elite_void_robe(item):
    return _obj_id(item) in _ELITE_VOID_ROBES


def is_void_robe(item):
    return is_regular_void_robe(item) or is_elite_void_robe(item)


def is_void_gloves(item):
    return _obj_id(item) in _VOID_GLOVES


def is_ahrim_set(helm, top, legs, weapon):
    """Full Ahrim's (any degrade states) — the improved-passive check
    also requires the Amulet of the damned, done by the caller."""
    return (_obj_id(helm) in _AHRIM_HELMS
            and _obj_id(top) in _AHRIM_TOPS
            and _obj_id(legs) in _AHRIM_LEGS
            and _obj_id(weapon) in _AHRIM_STAFFS)
