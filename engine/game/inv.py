"""
inv.py — the container model.  [rsmod: engine/game/inv/]

An Inv is one inventory; session.invs is the map of all of them
(rsmod Player.invMap), keyed by inv id.  session.debug_inv (93) and
session.worn (94) are cached references into that map, not separate
storage — rsmod InvMapInit.cacheCommons.

The operations below take the container explicitly, as rsmod's
api/invtx does (invAdd(inv, type, count)).  Nothing here assumes the
backpack.

The UPDATE_INV_FULL wire (_send_inv) lives in
api/player_output/output.py — its rsmod home is
api/player/output/UpdateInventory.kt, not the inv model.
"""

__all__ = [
    "INV_BANK",
    "INV_GRAVESTONE",
    "INV_CAPACITY",
    "INV_GROUP_STORAGE",
    "INV_INVENTORY",
    "INV_LOOTING_BAG",
    "INV_PLAYER_TEMP",
    "INV_SCOPE",
    "INV_SIZES",
    "INV_STACK",
    "INV_WORN",
    "ExchangePlan",
    "ExchangeResult",
    "Inv",
    "InventorySelection",
    "InventoryTargets",
    "_get_inv",
    "_stackable_ids",
    "get_inv",
    "inv_add",
    "inv_add_all",
    "inv_plan_exchange",
    "inv_plan_removal",
    "inv_slots_missing",
    "inv_count",
    "inv_has",
    "inv_has_space",
    "inv_remove",
    "inv_send",
    "inv_send_stop",
    "inv_refresh",
    "verify_inv_sizes",
]

import logging
from copy import deepcopy
from enum import Enum, auto
from pathlib import Path
from typing import NamedTuple

from api.sailing.cargo import INV_CARGO_HOLD
from engine.game.item import item_meta, item_stack

logger = logging.getLogger("rsprox.inv")


BLANK_OBJECT = 6512

INV_INVENTORY = 93
INV_WORN = 94
INV_BANK = 95
INV_LOOTING_BAG = 516
INV_GRAVESTONE = 525
INV_GROUP_STORAGE = 659
INV_PLAYER_TEMP = 660
INV_CAPACITY = 28

INV_SIZES = {INV_INVENTORY: INV_CAPACITY, INV_WORN: 14, INV_BANK: 1410,
             INV_GROUP_STORAGE: 200, INV_PLAYER_TEMP: 28,
             INV_LOOTING_BAG: 28, INV_GRAVESTONE: 120,
             **dict.fromkeys(INV_CARGO_HOLD.values(), 240),  # sailing boat holds (dump.inv)
             207: 42,                 # trail_puzzlehintinv (loadout preview)
             # Revision 243 InvType capacity. GE payouts use slots 0 and 1.
             518: 3, 519: 3, 520: 3, 521: 3,   # tradingpost_sell_0..3
             522: 3, 523: 3,                     # tradingpost_sell_4..5
             539: 3, 540: 3}                     # ge_collect_6..7

# The bank stacks everything regardless of the obj's own stackable flag
# — rsmod InvEdits.kt gives invs.bank InvStackType.Always, and
# Inventory.count() reads
#   singleStack = type.stack == Always || objType.isStackable
# inv_add / inv_has_space honour this (helpers patch).
INV_STACK = {INV_BANK: "always", INV_GROUP_STORAGE: "always",
             # GE collection invs — coins (obj 995) stack in slot 1
             518: "always", 519: "always", 520: "always", 521: "always",
             522: "always", 523: "always", 539: "always", 540: "always"}

# scope defaults to "perm", so the bank saves and restores with no
# further work — the whole point of the invMap migration.
INV_SCOPE = {             # inv_id -> "temp" | "shared"    (default "perm")
             # GE collection invs — NOT persisted in player saves;
             # the global grand_exchange.json owns this data.
             518: "temp", 519: "temp", 520: "temp", 521: "temp",
             522: "temp", 523: "temp", 539: "temp", 540: "temp"}


def verify_inv_sizes(server):
    """Check INV_SIZES against dump.inv.  Returns the mismatches.

    A tripwire, not a loader.  The literals above are rev-243 cache
    facts (93=28, 94=14, 95=1410, all confirmed against dump.inv), and
    sourcing them at runtime would need a boot-ordering dependency
    get_inv(session, id) cannot express — it has no `server`, unlike
    _stackable_ids(server).

    It matters because character_data._inv_rows validates saved slot
    rows against INV_SIZES: a container silently shrinking across a
    cache revision bump would start rejecting saves rather than fail
    visibly.  Call once at boot, after entity_defs loads.
    """
    defs = getattr(server, "entity_defs", None)
    if defs is None:
        logger.warning("inv: no entity_defs — sizes unverified")
        return []
    mismatches = []
    for inv_id, size in sorted(INV_SIZES.items()):
        defn = defs.invs.get(inv_id)
        if defn is None:
            logger.warning(f"inv: {inv_id} absent from dump.inv")
            continue
        raw = defn.raw.get("size")
        if raw is None or not raw.isdigit():
            logger.warning(f"inv: {inv_id} has no usable size= in dump.inv")
            continue
        actual = int(raw)
        if actual != size:
            logger.warning(
                f"inv: {inv_id} SIZE MISMATCH — INV_SIZES has {size}, "
                f"dump.inv has {actual}. Saved slot rows validate "
                f"against INV_SIZES; fix before loading characters.")
            mismatches.append((inv_id, size, actual))
    return mismatches


class Inv:
    __slots__ = ("inv_id", "size", "stack", "scope", "slots", "modified")

    def __init__(self, inv_id, size, stack="normal", scope="perm"):
        self.inv_id = inv_id
        self.size = size
        self.stack = stack
        self.scope = scope
        self.slots = [None] * size
        self.modified = set()

    def __len__(self):
        return self.size

    def __iter__(self):
        return iter(self.slots)

    def __getitem__(self, i):
        return self.slots[i]

    def __setitem__(self, i, value):
        if isinstance(i, slice):
            self.slots[i] = value
            if len(self.slots) != self.size:
                raise ValueError(
                    f"inv {self.inv_id}: slice assignment resized the "
                    f"container ({self.size} -> {len(self.slots)})")
            self.modified.update(range(*i.indices(self.size)))
            return
        if self.slots[i] != value or item_meta(self.slots[i]) != item_meta(value):
            self.modified.add(i)
        self.slots[i] = value

    def __repr__(self):
        return (f"Inv(id={self.inv_id}, size={self.size}, "
                f"used={self.occupied_space()})")

    def is_current(self, session):
        return session.invs.get(self.inv_id) is self

    def slot_of(self, item):
        if item is None:
            return None
        return next((slot for slot, held in enumerate(self.slots) if held is item), None)

    def matches(self, slot, obj):
        return 0 <= slot < self.size and self[slot] is not None and self[slot][0] == obj

    def matches_drop(self, slot, obj):
        if not 0 <= slot < self.size:
            return False
        if self[slot] is None:
            return obj in (-1, BLANK_OBJECT)
        return self.matches(slot, obj)

    def matches_drag(self, source, target, source_obj, target_obj, *, insert=False, allow_redraw=True):
        if not (0 <= source < self.size and 0 <= target < self.size) or source == target:
            return False
        if self.matches(source, source_obj) and self.matches_drop(target, target_obj):
            return True
        if not allow_redraw or not self.matches(source, target_obj):
            return False
        # Drag-complete scripts can redraw both widgets before IF_BUTTOND.
        replacement = target
        if insert and self[target] is not None:
            replacement = source + (1 if source < target else -1)
        return self.matches_drop(replacement, source_obj)

    def reorder(self, source, target, *, insert=False):
        if not insert or abs(target - source) == 1:
            self[source], self[target] = self[target], self[source]
            return
        moved = self[source]
        step = 1 if source < target else -1
        for slot in range(source, target, step):
            self[slot] = self[slot + step]
        self[target] = moved

    def compact(self, start=0, end=None):
        """Close gaps in [start, end), shifting later slots as a block."""
        if end is None:
            end = self.size
        if not 0 <= start <= end <= self.size:
            raise ValueError("Invalid inventory range")
        last = self.size
        while last > start and self[last - 1] is None:
            last -= 1
        write = start
        for read in range(start, last):
            item = self[read]
            if item is None and read < end:
                continue
            if read != write:
                self[write] = item
            write += 1
        for slot in range(write, last):
            self[slot] = None
        return write != last

    def is_empty(self):
        return all(s is None for s in self.slots)

    def is_full(self):
        return all(s is not None for s in self.slots)

    def free_space(self):
        return self.slots.count(None)

    def occupied_space(self):
        return self.size - self.slots.count(None)

    def has_free_space(self):
        return any(s is None for s in self.slots)

    def first_free(self, slot_limit=None):
        """Lowest empty slot index, or None if full."""
        try:
            return self.slots.index(None, 0, self.size if slot_limit is None else slot_limit)
        except ValueError:
            return None

    def clear(self):
        """Empty the container.  [rsmod Inventory.fillNulls] — marks
        only the slots that actually changed."""
        for i, slot in enumerate(self.slots):
            if slot is not None:
                self.slots[i] = None
                self.modified.add(i)

    def copy(self):
        planned = Inv(self.inv_id, self.size, stack=self.stack, scope="temp")
        planned.slots = self.slots.copy()
        return planned

    def apply(self, planned):
        for slot in planned.modified:
            self[slot] = planned[slot]

    def clear_modified(self):
        self.modified.clear()


class InventorySelection:
    def __init__(self, inventory, item, slot=None):
        self.inventory = inventory
        self.item = item
        self.slot = slot
        self.metadata = deepcopy(item_meta(item))

    def current_slot(self, session, *, allow_count_change=False):
        inv = self.inventory
        if not inv.is_current(session):
            return None
        slot = inv.slot_of(self.item) if self.slot is None else self.slot
        if slot is None or not 0 <= slot < len(inv):
            return None
        current = inv[slot]
        if current is None or item_meta(current) != self.metadata:
            return None
        if current is self.item:
            return slot
        if not allow_count_change or self.metadata is not None:
            return None
        obj, count = self.item
        if current[0] == obj and current[1] != count and count > 0 and current[1] > 0:
            return slot
        return None


class InventoryTargets:
    def __init__(self, inventory, matches=None):
        self.inventory = inventory
        self.matches = matches
        self.slots = self._matching_slots()
        self._selected = [InventorySelection(inventory, inventory[slot], slot) for slot in self.slots]

    def _matching_slots(self):
        return tuple(slot for slot, item in enumerate(self.inventory)
                     if item is not None and (self.matches is None or self.matches(item[0])))

    def is_current(self, session):
        return (self.inventory.is_current(session)
                and self._matching_slots() == self.slots
                and all(selection.current_slot(session) is not None for selection in self._selected))


def get_inv(session, inv_id):
    """Fetch-or-create a container.  [rsmod InventoryMap.getOrPut]

    The only way an Inv comes into existence.  Creating inv 93 or 94
    also points the legacy attribute name at the same object
    (rsmod InvMapInit.cacheCommons), so no existing call site changes.
    """
    inv = session.invs.get(inv_id)
    if inv is None:
        inv = Inv(inv_id,
                  INV_SIZES.get(inv_id, INV_CAPACITY),
                  stack=INV_STACK.get(inv_id, "normal"),
                  scope=INV_SCOPE.get(inv_id, "perm"))
        session.invs[inv_id] = inv
        if inv_id == INV_INVENTORY:
            session.debug_inv = inv
        elif inv_id == INV_WORN:
            session.worn = inv
    return inv


def _get_inv(session):
    """The backpack (inv 93).  [rsmod Player.inv]"""
    return get_inv(session, INV_INVENTORY)


_STACKABLE = None   # obj ids that occupy ONE slot regardless of count


def _stackable_ids(server):
    global _STACKABLE
    if _STACKABLE is not None:
        return _STACKABLE

    obj_types = getattr(server, "obj_types", None)
    if obj_types:
        _STACKABLE = {obj_id for obj_id, t in obj_types.items()
                      if t.stackable or t.certtemplate > 0}
        noted = sum(1 for obj_id in _STACKABLE
                    if obj_types[obj_id].certtemplate > 0)
        logger.info(f"inv: {len(_STACKABLE)} stackable obj ids "
                    f"({noted} noted) from obj_types")
        return _STACKABLE

    _STACKABLE = set()
    loader = getattr(server, "dumps_loader", None)
    if loader is not None:
        path = Path(loader.path) / "config" / "dump.obj"
        if path.exists():
            cur_id = None
            with open(path, encoding="utf-8", errors="replace") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("// ") and line[3:].isdigit():
                        cur_id = int(line[3:])
                    elif cur_id is None:
                        continue
                    elif line == "stackable=yes":
                        _STACKABLE.add(cur_id)
                    elif line.startswith("certtemplate="):
                        _STACKABLE.add(cur_id)   # note -> always stacks
            logger.info(f"inv: {len(_STACKABLE)} stackable obj ids "
                        f"from dump.obj fallback")
    return _STACKABLE


MAX_STACK_SIZE = 0x7FFFFFFF


def _stack_slot(inv, obj_id, limit):
    for slot in range(limit):
        item = inv[slot]
        if item and item[0] == obj_id and not item_meta(item):
            return slot
    return None


def _stacks(inv, server, obj_id):
    return inv.stack == "always" or obj_id in _stackable_ids(server)


def inv_add(inv, server, obj_id, count=1, *, meta=None, slot_limit=None):
    limit = inv.size if slot_limit is None else min(inv.size, slot_limit)
    if count <= 0 or limit <= 0 or (meta and count != 1):
        return 0
    if not meta and _stacks(inv, server, obj_id):
        slot = _stack_slot(inv, obj_id, limit)
        if slot is not None:
            count = min(count, MAX_STACK_SIZE - inv[slot][1])
            if count <= 0:
                return 0
            inv[slot] = (obj_id, inv[slot][1] + count)
            return count
        slot = inv.first_free(limit)
        if slot is None:
            return 0
        count = min(count, MAX_STACK_SIZE)
        inv[slot] = (obj_id, count)
        return count
    placed = 0
    for slot in range(limit):
        if inv[slot] is None:
            inv[slot] = item_stack(obj_id, 1, meta)
            placed += 1
            if placed == count:
                break
    return placed


def inv_slots_missing(inv, server, items):
    needed = 0
    stacks = set()
    for item in items:
        obj_id, count = item
        if item_meta(item) or not _stacks(inv, server, obj_id):
            needed += count
        elif obj_id not in stacks:
            stacks.add(obj_id)
            if _stack_slot(inv, obj_id, inv.size) is None:
                needed += 1
    return max(0, needed - inv.free_space())


def inv_plan_removal(inv, costs, *, slot=None):
    planned = inv.copy()
    for obj_id, count in costs:
        if count <= 0 or inv_remove(planned, obj_id, count, slot=slot) != count:
            return None
    return planned


class ExchangeResult(Enum):
    """Only success is truthy for callers that need no refusal detail."""
    SUCCESS = auto()
    MISSING_INPUT = auto()
    NO_SPACE = auto()

    def __bool__(self):
        return self is ExchangeResult.SUCCESS


class ExchangePlan(NamedTuple):
    result: ExchangeResult
    inventory: Inv | None


def inv_plan_exchange(inv, server, costs, outputs, *, slot=None) -> ExchangePlan:
    """Only a complete exchange exposes a copy that can be applied."""
    planned = inv_plan_removal(inv, costs, slot=slot)
    if planned is None:
        return ExchangePlan(ExchangeResult.MISSING_INPUT, None)
    for item in outputs:
        obj_id, count = item
        if count <= 0 or inv_add(planned, server, obj_id, count, meta=item_meta(item)) != count:
            return ExchangePlan(ExchangeResult.NO_SPACE, None)
    return ExchangePlan(ExchangeResult.SUCCESS, planned)


def inv_add_all(inv, server, items):
    planned = inv_plan_exchange(inv, server, (), items).inventory
    if planned is None:
        return False
    inv.apply(planned)
    return True


def inv_remove(inv, obj_id, count=1, *, slot=None):
    """Remove up to count, confined to the specified slot when given."""
    if slot is not None and not 0 <= slot < len(inv):
        return 0
    indices = range(len(inv)) if slot is None else (slot,)
    left = count
    for index in indices:
        if left <= 0:
            break
        item = inv[index]
        if item is None or item[0] != obj_id or item[1] <= 0:
            continue
        take = min(item[1], left)
        remaining = item[1] - take
        inv[index] = item_stack(obj_id, remaining, item_meta(item)) if remaining else None
        left -= take
    return count - left


def inv_count(inv, obj_id):
    """Total count of an item across all slots (stacks summed)."""
    return sum(slot[1] for slot in inv
               if slot is not None and slot[0] == obj_id)


def inv_has(inv, obj_id, count=1):
    """True if the container holds at least `count` of the item."""
    return inv_count(inv, obj_id) >= count


def inv_has_space(inv, server, obj_id, count=1):
    return inv_plan_exchange(inv, server, (), [(obj_id, count)]).inventory is not None


def _transmitted(session):
    """Inv ids that have had a full update this session.  Lives on the
    session, so a new connection starts clean with no login hook."""
    sent = getattr(session, "inv_transmitted", None)
    if sent is None:
        sent = set()
        session.inv_transmitted = sent
    return sent


def inv_send(session, inv, force_full=False, other=False):
    from api.player_output.output import _send_inv, _send_inv_partial
    sent = _transmitted(session)
    slots = sorted(inv.modified)
    if force_full or inv.inv_id not in sent:
        _send_inv(session, inv.inv_id, inv, other=other)
        sent.add(inv.inv_id)
    elif slots:
        _send_inv_partial(session, inv.inv_id, inv, slots, other=other)
    else:
        logger.debug(f"inv {inv.inv_id}: full resend, no modified "
                     f"slots (resync path)")
        _send_inv(session, inv.inv_id, inv, other=other)
    inv.clear_modified()


def inv_refresh(session, inv):
    if inv.inv_id in _transmitted(session):
        inv_send(session, inv)


def inv_send_stop(session, inv, *, notify=True):
    from api.player_output.output import _send_inv_stop
    _transmitted(session).discard(inv.inv_id)
    if notify:
        _send_inv_stop(session, inv.inv_id)
