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

    return {task_id: replace(task, reward_xp=(
        bounty.get(task.bounty.target_alive) if task.task_type == 1 else courier.get(task_id)
    )) for task_id, task in by_id.items()}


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
