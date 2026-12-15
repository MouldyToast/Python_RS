"""Revision-243 legacy item gameplay definitions shared by combat and appearance.

TSPS item gameplay imports remain separate and retain their existing priority.
This catalogue preserves the old Python_RS fallback data, including raw -1
sentinels. The owning resolvers decide how to interpret missing values.
"""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import MappingProxyType
from typing import Mapping, NamedTuple


LEGACY_ITEM_GAMEPLAY_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "definitions" / "item-gameplay-legacy.json"
)


class LegacyWeaponFx(NamedTuple):
    anims: tuple[int, ...]
    sounds: tuple[int, ...]
    block_anim: int
    speed: int
    category: str
    projectile_type: str | None
    attack_range: int


@dataclass(frozen=True)
class LegacyItemGameplayDefinition:
    id: int
    symbol: str
    weapon_fx: LegacyWeaponFx | None
    ammo_fx: tuple[int, int] | None
    ammo_double_launch_graphic: int | None
    base_animations: tuple[int, ...] | None
    block_anim: int | None


@dataclass(frozen=True)
class LegacyItemGameplayDefinitions:
    by_id: Mapping[int, LegacyItemGameplayDefinition]
    by_symbol: Mapping[str, LegacyItemGameplayDefinition]

    def weapon_fx(self, symbol: str) -> LegacyWeaponFx | None:
        item = self.by_symbol.get(symbol)
        return item.weapon_fx if item is not None else None

    def ammo_fx(self, symbol: str) -> tuple[int, int] | None:
        item = self.by_symbol.get(symbol)
        return item.ammo_fx if item is not None else None

    def base_animations(self, item_id: int) -> tuple[int, ...] | None:
        item = self.by_id.get(item_id)
        return item.base_animations if item is not None else None

    def block_anim(self, item_id: int) -> int | None:
        item = self.by_id.get(item_id)
        return item.block_anim if item is not None else None


def _sequences(values, count):
    if len(values) != count or any(type(value) is not int for value in values):
        raise ValueError(f"Expected {count} integer animation/sound IDs, got {values!r}")
    return tuple(values)


@cache
def load_legacy_item_gameplay() -> LegacyItemGameplayDefinitions:
    """Load shared definitions once, indexed by both cache ID and dump symbol."""
    with LEGACY_ITEM_GAMEPLAY_PATH.open(encoding="utf-8") as source:
        data = json.load(source)
    if (data["revision"], data["cache"]) != (243, 2796):
        raise ValueError("Legacy item gameplay definitions require revision 243/cache 2796")

    by_id = {}
    by_symbol = {}
    for row in data["items"]:
        item_id = row["id"]
        symbol = row["symbol"]
        if item_id in by_id or symbol in by_symbol:
            raise ValueError(f"Duplicate legacy item gameplay definition: {item_id} / {symbol}")
        weapon = row.get("weaponFx")
        ammo = row.get("ammo")
        bas = row.get("baseAnimations")
        definition = LegacyItemGameplayDefinition(
            id=item_id,
            symbol=symbol,
            weapon_fx=LegacyWeaponFx(
                _sequences(weapon["anims"], 4), _sequences(weapon["sounds"], 4),
                weapon["blockAnim"], weapon["speed"], weapon["category"],
                weapon["projectileType"], weapon["attackRange"],
            ) if weapon is not None else None,
            ammo_fx=(ammo["projectileId"], ammo["launchGraphic"]) if ammo is not None else None,
            ammo_double_launch_graphic=ammo.get("doubleLaunchGraphic") if ammo is not None else None,
            base_animations=_sequences(bas, 7) if bas is not None else None,
            block_anim=row.get("blockAnim"),
        )
        by_id[item_id] = by_symbol[symbol] = definition
    return LegacyItemGameplayDefinitions(MappingProxyType(by_id), MappingProxyType(by_symbol))
