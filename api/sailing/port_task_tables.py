"""Read-only packed task identities, referenced ports and board layouts.

Keep the unique task ID separate from its DB-row ID, and preserve omitted
fields rather than substituting zero or gameplay rules. XP rewards are
server-only supplemental data, joined to the validated packed identities.
"""

from collections.abc import Mapping
from dataclasses import dataclass, replace
import json
from pathlib import Path
from types import MappingProxyType

from api.cache.db_repository import DbRepository, DbTableView, read_db_table
from api.parsers.sym_resolve import load_sym_names

TASK_TABLE = 197
BOARD_LAYOUT_TABLE = 198
PORT_TABLE = 194


@dataclass(frozen=True)
class BountyDescriptor:
    target_alive: int | None
    target_dead: int | None
    object_id: int | None
    amount: int | None
    rarity: int | None


@dataclass(frozen=True)
class PortTaskDescriptor:
    row_id: int
    task_id: int
    name: str
    task_type: int
    level_required: int
    starting_port: int | None
    cargo_port: int | None
    ending_port: int
    cargo: tuple[tuple[int, int], ...]
    bounty: BountyDescriptor
    reward_xp: int | None = None
    no_reward: bool = False
    quest_delivery: bool = False
    cancellable: bool = True

    @property
    def cargo_item_id(self) -> int | None:
        """Only the supported single-cargo courier records identify a crate."""
        if self.task_type == 0 and len(self.cargo) == 1 and self.cargo[0][0] > 0:
            return self.cargo[0][0]
        return None

    @property
    def cargo_amount(self) -> int:
        """The packed quantity if it fits the five-bit courier counters."""
        if self.cargo_item_id is not None:
            amount = self.cargo[0][1]
            if 1 <= amount <= 31:
                return amount
        return 0


@dataclass(frozen=True)
class BoardLayoutDescriptor:
    row_id: int
    layout_id: int
    styles: tuple[tuple[int, int], ...]
    first_row: int
    subsequent_rows: int


@dataclass(frozen=True)
class PortTaskTables:
    tasks: DbTableView
    layouts: DbTableView
    by_id: Mapping[int, PortTaskDescriptor]
    by_row: Mapping[int, PortTaskDescriptor]
    rows_by_starting_port: Mapping[int, tuple[int, ...]]
    layouts_by_id: Mapping[int, BoardLayoutDescriptor]
    cargo_item_ids: frozenset[int]


def load_ledger_loc_ids(docks, loc_types, multiloc_table):
    """Use the dock's physical parent and packed Ledger table variants.

    TSPS Ledger.PortTasks.js binds all four actions by the visible loc op.
    Verify the exact packed op numbers before registration.
    """
    from api.sailing.cargo import resolve_carrying_loc_ids

    return resolve_carrying_loc_ids(
        (dock.ledger_loc_id for dock in docks if dock.ledger_loc_id > 0),
        loc_types, multiloc_table, (
            {1: "Take-cargo", 2: "Take-last-cargo", 3: "Take-any-cargo"},
            {1: "Deposit-cargo"},
        ),
    )


def _join_reward_xp(by_id: dict[int, PortTaskDescriptor], supplemental: dict) -> dict[int, PortTaskDescriptor]:
    """Join courier XP by task ID and row; bounty XP by packed living NPC.

    TSPS Common.PortTasks.js, Ledger.PortTasks.js and Bounty.PortTasks.js
    (62775a1694d0): the reward columns are not shipped in table 197.
    Do not load a parallel task catalog or guess XP for a missing bounty.
    """
    courier = {}
    for task_id, row_id, xp in supplemental["courier"]:
        task = by_id.get(task_id)
        if (task is None or task.row_id != row_id or task.cargo_item_id is None
                or task_id in courier or type(xp) is not int or xp <= 0):
            raise ValueError(f"Invalid supplemental courier reward: task {task_id}, row {row_id}")
        courier[task_id] = xp
    expected = {task_id for task_id, task in by_id.items() if task.cargo_item_id is not None}
    if courier.keys() != expected:
        raise ValueError(f"Missing supplemental courier rewards: {sorted(expected - courier.keys())}")

    bounty = {}
    targets = {task.bounty.target_alive for task in by_id.values() if task.task_type == 1}
    for target, xp in supplemental["bounty"]:
        if (target is None or target not in targets or target in bounty
                or type(xp) is not int or xp <= 0):
            raise ValueError(f"Invalid supplemental bounty reward: NPC {target}")
        bounty[target] = xp

    joined = {task_id: replace(task, reward_xp=(
        bounty.get(task.bounty.target_alive) if task.task_type == 1 else courier.get(task_id)
    )) for task_id, task in by_id.items()}
    # TSPS port-tasks.json has two quest-only courier records; their flags
    # are absent from the packed table. Join by both identities as for XP.
    seen = set()
    for entry in supplemental.get("quest_deliveries", ()):
        task_id = entry["task_id"]
        task = joined.get(task_id)
        if (task_id in seen or task is None or task.row_id != entry["row_id"]
                or task.cargo_item_id is None or task.starting_port is not None
                or not entry["no_reward"] or any(type(entry[key]) is not bool for key in
                    ("no_reward", "quest_delivery", "cancellable"))):
            raise ValueError(f"Invalid supplemental quest delivery: {entry}")
        seen.add(task_id)
        joined[task_id] = replace(task, no_reward=entry["no_reward"],
                                  quest_delivery=entry["quest_delivery"], cancellable=entry["cancellable"])
    return joined


# The bag identities, tiers and Open operations are shipped ObjTypes. The
# loot weights/ranges are server-only TSPS Loot.PortTasks.js supplemental data.
BAG_XP = (400, 1000, 2500, 6000)
COIN_BAG_RANGES = ((800, 1200), (1600, 2400), (2400, 3600), (3600, 5400), (6400, 9600))
_BAG_SIZES = ("Tiny", "Small", "Medium", "Large", "Huge")


@dataclass(frozen=True)
class RewardDrop:
    item_id: int
    minimum: int
    maximum: int
    weight: int

    def accepts(self, reward):
        return (reward[0] == self.item_id and self.minimum <= reward[1] <= self.maximum)


@dataclass(frozen=True)
class RewardBagLoot:
    total_weight: int
    shared: tuple[RewardDrop, ...]
    local: tuple[RewardDrop, ...]


@dataclass(frozen=True)
class PortTaskRewards:
    coin_bags: tuple[int, ...]
    reward_bags: Mapping[int, tuple[int, ...]]
    loot_by_bag: Mapping[int, RewardBagLoot]
    open_ops: Mapping[int, int]
    coins: int
    shark_paint: int

    def tier(self, xp):
        return sum(xp >= threshold for threshold in BAG_XP)

    def coin_range(self, item_id):
        if item_id in self.coin_bags:
            return COIN_BAG_RANGES[self.coin_bags.index(item_id)]
        return None


def load_port_task_rewards(tasks, docks, obj_types, dumps_path) -> PortTaskRewards:
    """Resolve packed bag identities and symbol-based TSPS loot (62775a1694d0).

    Read every valid port/size ObjType, including combinations absent from the
    supported loot data. Never award a bag whose reachable task lacks a table.
    """
    symbols = load_sym_names(dumps_path, "obj.sym")
    path = Path(__file__).resolve().parents[2] / "data" / "sailing_port_reward_bags.json"
    with path.open(encoding="utf-8") as file:
        source = json.load(file)
    raw_tiers = source["tiers"]
    if tuple(entry["size"] for entry in raw_tiers) != _BAG_SIZES:
        raise ValueError("Invalid supplemental port reward bag tiers")

    def item(symbol):
        id = symbols.get(symbol)
        if id is None or id not in obj_types:
            raise ValueError(f"Missing packed port reward item {symbol}")
        return id

    open_ops = {}
    def bag(size, port):
        # Table 194 and TSPS use "the_summer_shore"; the bag's
        # packed name and symbol omit "the".
        if port == "the_summer_shore":
            port = "summer_shore"
        id = item(f"port_task_lootsack_t{size}_{port}")
        typ = obj_types[id]
        expected = f"{_BAG_SIZES[size]} port coin bag" if port == "coins" else (
            f"{_BAG_SIZES[size]} port reward bag ({port.replace('_', ' ')})")
        if (typ.name.lower() != expected.lower() or not typ.stackable
                or typ.iop.get(0) != "Open" or id in open_ops):
            raise ValueError(f"Invalid packed reward bag {id}: {typ.name}, {typ.iop}")
        open_ops[id] = 1  # packed iop index 0 = held op1
        return id

    # Map the TSPS port keys to the authoritative packed table-194 names.
    # The two apostrophes are removed in the packed item symbols.
    keys = {port.name.lower().replace("'", "").replace(" ", "_"): row for row, port in docks.items()}
    ports = {port for entry in raw_tiers for port in entry["ports"]}
    if not ports <= keys.keys():
        raise ValueError(f"Unknown port reward bag docks: {sorted(ports - keys.keys())}")
    coin_bags = tuple(bag(size, "coins") for size in range(5))
    reward_bags = {keys[port]: tuple(bag(size, port) for size in range(5)) for port in sorted(ports)}

    def drops(rows):
        result = []
        for row in rows:
            minimum, maximum, weight = (row[key] for key in ("min", "max", "weight"))
            if (any(type(value) is not int for value in (minimum, maximum, weight))
                    or not 0 < minimum <= maximum or weight <= 0):
                raise ValueError(f"Invalid port reward loot row {row}")
            result.append(RewardDrop(item(row["item"]), minimum, maximum, weight))
        return tuple(result)

    loot = {}
    for size, entry in enumerate(raw_tiers):
        shared = drops(entry["shared"])
        total, local_weight = entry["totalWeight"], entry["localWeight"]
        if (type(total) is not int or type(local_weight) is not int
                or local_weight <= 0 or sum(row.weight for row in shared) + local_weight != total):
            raise ValueError(f"Invalid port reward weights for tier {size}")
        for port, rows in entry["ports"].items():
            local = drops(rows)
            # The tier's localWeight is the chance of reaching the table;
            # local rows are independently weighted, as in Loot.roll.
            if not local:
                raise ValueError(f"Empty port reward table for {port}, tier {size}")
            loot[reward_bags[keys[port]][size]] = RewardBagLoot(total, shared, local)

    catalog = PortTaskRewards(coin_bags, MappingProxyType(reward_bags), MappingProxyType(loot),
                              MappingProxyType(open_ops), item("coins"), item("sailing_paint_shark"))
    for task in tasks.by_id.values():
        if task.cargo_amount and not task.no_reward and task.ending_port in reward_bags:
            id = reward_bags[task.ending_port][catalog.tier(task.reward_xp)]
            if id not in loot:
                raise ValueError(f"Task {task.task_id} can award an unsupported bag {id}")
    return catalog


def load_sailing_port_task_tables(db: DbRepository) -> PortTaskTables:
    tasks = read_db_table(db, TASK_TABLE, {
        0: (0,), 1: (36,), 2: (0,), 3: (0,), 4: (74,), 5: (74,), 6: (74,),
        17: (13, 0), 19: (32,), 20: (32,), 21: (13,), 22: (0,), 23: (0,),
    })
    layouts = read_db_table(db, BOARD_LAYOUT_TABLE, {0: (0,), 1: (0, 0), 2: (0,), 3: (0,)})
    ports = read_db_table(db, PORT_TABLE)
    by_id = {}
    by_port = {}
    for task_id, row in tasks.integer_index(0).items():
        row_id = row.id
        references = tuple(tasks.scalar(row_id, column, optional=column != 6)
                           for column in (4, 5, 6))
        for column, target in zip((4, 5, 6), references):
            if target is not None and target not in ports.rows:
                raise ValueError(f"Cache {db.cache_dir}: table {TASK_TABLE}, row {row_id}, "
                                 f"column {column}: missing table {PORT_TABLE} row {target}")
        start, cargo_port, end = references
        by_id[task_id] = PortTaskDescriptor(
            row_id, task_id, tasks.scalar(row_id, 1), tasks.scalar(row_id, 2), tasks.scalar(row_id, 3),
            start, cargo_port, end, tasks.field(row_id, 17).values,
            BountyDescriptor(*(tasks.scalar(row_id, column, optional=True)
                               for column in (19, 20, 21, 22, 23))),
        )
        if start is not None:
            by_port.setdefault(start, []).append(row_id)

    by_layout = {}
    for layout_id, row in layouts.integer_index(0).items():
        row_id = row.id
        by_layout[layout_id] = BoardLayoutDescriptor(
            row_id, layout_id, layouts.field(row_id, 1).values,
            layouts.scalar(row_id, 2), layouts.scalar(row_id, 3),
        )

    path = Path(__file__).resolve().parents[2] / "data" / "sailing_task_rewards.json"
    with path.open(encoding="utf-8") as file:
        by_id = _join_reward_xp(by_id, json.load(file))

    return PortTaskTables(
        tasks, layouts, MappingProxyType(by_id),
        MappingProxyType({entry.row_id: entry for entry in by_id.values()}),
        MappingProxyType({key: tuple(value) for key, value in by_port.items()}),
        MappingProxyType(by_layout),
        frozenset(task.cargo_item_id for task in by_id.values() if task.cargo_item_id is not None),
    )
