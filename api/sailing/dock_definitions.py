"""Physical sailing docks and their revision-243 table 194 metadata."""

import json
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

DOCK_TABLE = 194
QUEST_TABLE = 0


@dataclass(frozen=True)
class DockDef:
    """Shore geometry and stable save key for a dock with a placed gangplank."""

    name: str
    ret: tuple[int, int]
    loc: tuple[int, int]
    boat: tuple[int, int]
    dbrow: int
    gangplank_loc_id: int
    angle: int = 0
    level: int = 0
    noticeboard_loc_id: int = -1
    ledger_loc_id: int = 0
    nav: tuple[int, int] = (0, 0)
    boat_type_key: str = "raft"
    confirmed: bool = False
    large_boat: tuple[int, int] | None = None
    # Supplemental association for an already-placed service NPC. The packed
    # dock table has no NPC reference (TSPS sailing-docks.json, 62775a1694d0).
    shipwright_npc_id: int | None = None

    @property
    def is_mooring_point(self) -> bool:
        return 59867 <= self.gangplank_loc_id <= 59893

    @property
    def return_coords(self) -> tuple[int, int, int]:
        return (*self.ret, self.level)

    @property
    def boat_fine_x(self) -> int:
        return self.boat[0] * 128 + 64

    @property
    def boat_fine_z(self) -> int:
        return self.boat[1] * 128 + 64

    @property
    def disembark_message(self) -> str:
        return f"You disembark at {self.name}."


def _load_physical_docks():
    data_path = Path(__file__).resolve().parents[2] / "data" / "sailing_docks.json"
    with data_path.open(encoding="utf-8") as file:
        rows = json.load(file)["docks"]
    for row in rows:
        for field in ("ret", "loc", "boat", "nav", "large_boat"):
            if field in row:
                row[field] = tuple(row[field])
    return tuple(DockDef(**row) for row in rows)


DOCK_LIST = _load_physical_docks()
# Stable save names and placed gangplanks refer to the same physical dock records.
DOCK_BY_NAME = MappingProxyType({dock.name: dock for dock in DOCK_LIST})
DOCK_BY_GANGPLANK_ID = MappingProxyType({dock.gangplank_loc_id: dock for dock in DOCK_LIST
                                        if dock.gangplank_loc_id})


def _index_shipwrights(docks):
    result = {}
    for dock in docks:
        npc_id = dock.shipwright_npc_id
        if npc_id is None:
            continue
        if npc_id in result:
            raise ValueError(f"Shipwright NPC {npc_id} is assigned to more than one dock")
        result[npc_id] = dock
    return MappingProxyType(result)


DOCK_BY_SHIPWRIGHT_ID = _index_shipwrights(DOCK_LIST)


def validate_shipwright_npcs(npc_types):
    """Validate configured service bindings against the already-decoded NPC archive."""
    for npc_id, dock in DOCK_BY_SHIPWRIGHT_ID.items():
        npc = npc_types.get(npc_id)
        if npc is None or npc.ops.get(3) != "Buy-boat" or npc.ops.get(4) != "Customise-boat":
            raise ValueError(f"Dock {dock.name}: NPC {npc_id} lacks the packed shipwright service ops")


@dataclass(frozen=True)
class SailingDockDefinition:
    dock_id: int
    name: str
    inline_name: str
    level_required: int
    quest_row: int | None
    sprite_id: int


def load_sailing_dock_definitions(db):
    rows = db.get_rows(DOCK_TABLE)
    if not rows:
        raise ValueError(f"Cache {db.cache_dir}: missing entries for table {DOCK_TABLE}")
    definitions = {}
    dock_ids = set()
    quest_rows = {row.id: row for row in db.get_rows(QUEST_TABLE)}
    for row in rows:
        dock_id = db.require_scalar(row, 0, 0)
        if dock_id in dock_ids:
            raise ValueError(f"Cache {db.cache_dir}: table {DOCK_TABLE}, row {row.id}, column 0: "
                             f"duplicate dock ID {dock_id}")
        dock_ids.add(dock_id)
        quest_row = db.require_scalar(row, 5, 74) if db.get_column(row, 5) is not None else None
        if quest_row is not None:
            db.require_reference(quest_rows, row, 5, quest_row, QUEST_TABLE)
        definitions[row.id] = SailingDockDefinition(
            dock_id=dock_id,
            name=db.require_scalar(row, 1, 36),
            inline_name=db.require_scalar(row, 2, 36),
            level_required=db.require_scalar(row, 4, 0),
            quest_row=quest_row,
            sprite_id=db.require_scalar(row, 13, 23),
        )
    for dock in DOCK_LIST:
        if dock.dbrow not in definitions:
            raise ValueError(f"Cache {db.cache_dir}: table {DOCK_TABLE} is missing row {dock.dbrow} ({dock.name})")
    return MappingProxyType(definitions)
