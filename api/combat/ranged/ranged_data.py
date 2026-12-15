"""Weapon and ammunition registrations from the existing RangedData port."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path


RANGED_REGISTRATIONS_PATH = (
    Path(__file__).resolve().parents[3] / "data" / "definitions" / "ranged-registrations.json"
)


@dataclass(frozen=True)
class Ammunition:
    projectile_id: int
    launch_graphic: int | None = None
    double_launch_graphic: int | None = None


@dataclass(frozen=True)
class RangedWeapon:
    ammunition_ids: frozenset[int]
    projectile_type: str
    self_ammo_id: int | None
    spends_ammo: bool = True

    @property
    def uses_weapon_slot_ammo(self):
        return self.self_ammo_id is not None


@cache
def load_ranged_registrations():
    """Read the shared revision-243 ranged catalogue once for its owning resolvers."""
    with RANGED_REGISTRATIONS_PATH.open(encoding="utf-8") as source:
        data = json.load(source)
    if (data["revision"], data["cache"]) != (243, 2796):
        raise ValueError("Ranged registrations require revision 243/cache 2796")
    return data


def _load_registrations():
    data = load_ranged_registrations()
    ammunition = {kind: {} for kind in ("normal", "dart", "ascension", "crystal")}
    seen = set()
    for row in data["ammunition"]:
        item_id = row["id"]
        if item_id in seen:
            raise ValueError(f"Duplicate ammunition definition: {item_id}")
        seen.add(item_id)
        ammo = Ammunition(row["projectileId"], row.get("launchGraphic"), row.get("doubleLaunchGraphic"))
        for kind in row["registrations"]:
            ammunition[kind][item_id] = ammo

    weapons = {}
    families = {kind: {} for kind in (
        "crossbow", "darkBow", "ballista", "venator", "atlatl", "ralos", "chinchompa", "crystalBow",
    )}
    for row in data["weapons"]:
        ammo_ids = frozenset(row["ammunitionIds"])
        if not ammo_ids or not ammo_ids <= seen:
            raise ValueError(f"Unknown ammunition in ranged registration: {row}")
        # RangedWeapon.getSelfAmmo uses the whole group, including poisoned variants.
        self_ammo = None
        if len(ammo_ids) == 1 and ammo_ids.intersection(row["itemIds"]):
            self_ammo = next(iter(ammo_ids))
        weapon = RangedWeapon(ammo_ids, row["projectileType"], self_ammo, row.get("spendsAmmo", True))
        for item_id in row["itemIds"]:
            if item_id in weapons:
                raise ValueError(f"Duplicate ranged weapon registration: {item_id}")
            weapons[item_id] = weapon
            if "family" in row:
                families[row["family"]][item_id] = weapon

    aliases = {}
    for row in data["aliases"]:
        item_id, base = row["id"], row["baseId"]
        if item_id in aliases or base not in ammunition["normal"]:
            raise ValueError(f"Invalid ammunition alias: {row}")
        aliases[item_id] = base
    unregistered = {kind: set() for kind in ("bow", "dart", "emptyCrystalBow")}
    for row in data["unregistered"]:
        unregistered[row["kind"]].add(row["id"])
    return ammunition, weapons, families, aliases, unregistered


_ammo, RANGED_WEAPONS, _families, _AMMUNITION_ALIASES, _unregistered = _load_registrations()
AMMUNITION = _ammo["normal"]
DART_AMMUNITION = _ammo["dart"]
ASCENSION_BOLT_PROJECTILES = {item: ammo.projectile_id for item, ammo in _ammo["ascension"].items()}
BOW_OF_FAERDHINEN_ARROWS = {
    item: (ammo.projectile_id, ammo.launch_graphic) for item, ammo in _ammo["crystal"].items()
}

CHINCHOMPAS = frozenset(_families["chinchompa"])
CRYSTAL_BOWS = frozenset(_families["crystalBow"])
CROSSBOW_WEAPONS = _families["crossbow"]
DARK_BOW_WEAPONS = frozenset(_families["darkBow"])
BALLISTA_WEAPONS = frozenset(_families["ballista"])
VENATOR_BOWS = frozenset(_families["venator"])
ATLATL_DARTS = {
    item: next(iter(weapon.ammunition_ids)) for item, weapon in _families["atlatl"].items()
}


def ammunition_base_id(item_id):
    if item_id in AMMUNITION:
        return item_id
    weapon = RANGED_WEAPONS.get(item_id)
    if weapon is not None and weapon.uses_weapon_slot_ammo:
        return weapon.self_ammo_id
    return _AMMUNITION_ALIASES.get(item_id, item_id)


VENATOR_BOW = 27610
VENATOR_BOW_UNCHARGED = 27612
ECHO_VENATOR_BOW = 30434
ECHO_VENATOR_BOW_UNCHARGED = 30436
SCORCHING_BOW = 29591
# TSPS also lists 31584, a non-wearable placeholder.
ROSEWOOD_BLOWPIPE = 31583

UNREGISTERED_BOW_INTERFACES = frozenset(_unregistered["bow"])
UNREGISTERED_DART_INTERFACES = frozenset(_unregistered["dart"])
EMPTY_CRYSTAL_BOW_COPIES = frozenset(_unregistered["emptyCrystalBow"])
