"""Resolved recipes for the existing shipyard workbench.

TSPS 62775a1694d0c48baf44417f17206b018c784553:
ShipwrightsWorkbench.Sailing.js resolves symbols at startup and keeps authored
materials, yields, XP and cycle lengths separate from the item definitions.
The shipped rev243 objects supply the product name and construction level.
"""

from dataclasses import dataclass

from api.cache.cache_store import ArchiveIndex
from api.parsers.sym_resolve import load_sym_names
from api.stats.stats import STAT_CONSTRUCTION


# Supplemental recipe rules, not packed OBJ fields. Grouped by material tier
# so regular and large hull parts do not carry duplicate ingredient IDs.
@dataclass(frozen=True)
class _Tier:
    suffix: str
    plank: str
    kit: str
    nails: str
    kit_planks: int
    kit_nails: int
    kit_amount: int
    hull_xp: float
    kit_xp: float


_TIERS = (
    _Tier("wooden", "woodplank", "boat_repair_kit", "nails_bronze", 2, 10, 2, 72.5, 43.5),
    _Tier("oak", "plank_oak", "boat_repair_kit_oak", "nails_iron", 2, 10, 2, 150, 90),
    _Tier("teak", "plank_teak", "boat_repair_kit_teak", "nails", 2, 10, 2, 225, 135),
    _Tier("mahogany", "plank_mahogany", "boat_repair_kit_mahogany", "nails_mithril", 2, 10, 2, 350, 210),
    _Tier("camphor", "plank_camphor", "boat_repair_kit_camphor", "nails_adamant", 2, 10, 2, 400, 255),
    _Tier("ironwood", "plank_ironwood", "boat_repair_kit_ironwood", "nails_rune", 1, 10, 3, 437.5, 300),
    _Tier("rosewood", "plank_rosewood", "boat_repair_kit_rosewood", "nails_dragon", 1, 5, 3, 475, 330),
)


@dataclass(frozen=True)
class WorkbenchRecipe:
    product: int
    name: str
    materials: tuple[tuple[int, int], ...]
    amount: int
    level: int
    xp: float
    ticks: int


@dataclass(frozen=True)
class WorkbenchDefinitions:
    hull: tuple[WorkbenchRecipe, ...]
    kits: tuple[WorkbenchRecipe, ...]
    workbenches: tuple[int, ...]
    hammers: frozenset[int]
    saws: frozenset[int]
    animation: int
    sound: int

    def recipes(self, category: str) -> tuple[WorkbenchRecipe, ...]:
        if category == "hull":
            return self.hull
        if category == "kits":
            return self.kits
        raise ValueError(f"Unknown workbench category {category!r}")


def has_build_tools(session, definitions):
    """TSPS hasTool: saw and hammer in the backpack or either hand."""
    from engine.game.inv import INV_INVENTORY, INV_WORN, get_inv

    held = {item[0] for item in get_inv(session, INV_INVENTORY) if item is not None}
    worn = get_inv(session, INV_WORN)
    held.update(worn[slot][0] for slot in (3, 5) if worn[slot] is not None)
    return bool(held & definitions.hammers) and bool(held & definitions.saws)


def load_workbench_definitions(cache, obj_types, dumps_path) -> WorkbenchDefinitions:
    """Resolve exact symbols against the shipped cache; missing data fails boot."""
    symbols = {kind: load_sym_names(dumps_path, kind + ".sym")
               for kind in ("obj", "loc", "seq")}
    index = ArchiveIndex.parse(cache, 2)
    sound = 938
    if sound not in ArchiveIndex.parse(cache, 4).group_file_ids:
        raise ValueError(f"Cache {cache.cache_dir}: missing workbench sound {sound}")

    def resolve(kind, symbol, ids):
        value = symbols[kind].get(symbol)
        if value is None or value not in ids:
            raise ValueError(f"Cache {cache.cache_dir}: missing workbench {kind} {symbol}")
        return value

    def obj(symbol):
        return resolve("obj", symbol, obj_types)

    def recipe(product, materials, amount, xp, ticks):
        product_id = obj(product)
        definition = obj_types[product_id]
        # OBJ params 434/436 select the product's skill and required level.
        level = definition.params.get(436)
        if definition.params.get(434) != STAT_CONSTRUCTION or type(level) is not int or not 1 <= level <= 99:
            raise ValueError(f"Cache {cache.cache_dir}: invalid workbench level/skill for {product}")
        if not definition.name or definition.name == "null":
            raise ValueError(f"Cache {cache.cache_dir}: workbench product {product} has no name")
        resolved = tuple((obj(material), count) for material, count in materials)
        if (amount <= 0 or ticks <= 0 or any(count <= 0 for _, count in resolved)
                or len({i for i, _ in resolved}) != len(resolved)):
            raise ValueError(f"Invalid supplemental workbench recipe {product}")
        return WorkbenchRecipe(product_id, definition.name, resolved, amount, level, xp, ticks)

    regular, large, kits = [], [], []
    for tier in _TIERS:
        part = f"sailing_boat_hull_part_{tier.suffix}"
        regular.append(recipe(part, ((tier.plank, 5),), 1, tier.hull_xp, 4))
        large.append(recipe(f"sailing_boat_large_hull_part_{tier.suffix}",
                            ((part, 5),), 1, 2.5, 5))
        kits.append(recipe(tier.kit, ((tier.plank, tier.kit_planks),
                                      (tier.nails, tier.kit_nails),
                                      ("swamppaste", 5)),
                           tier.kit_amount, tier.kit_xp, 4))
    return WorkbenchDefinitions(
        tuple(regular + large), tuple(kits),
        tuple(resolve("loc", symbol, index.group_file_ids[6])
              for symbol in ("shipwright_workbench", "shipwright_workbench_small")),
        frozenset(obj(symbol) for symbol in ("hammer", "imcando_hammer", "imcando_hammer_offhand")),
        frozenset(obj(symbol) for symbol in ("poh_saw", "eyeglo_crystal_saw", "wearable_saw", "wearable_saw_offhand")),
        resolve("seq", "human_poh_build", index.group_file_ids[12]),
        sound,
    )
