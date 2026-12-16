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
    "INV_CAPACITY",
    "INV_GROUP_STORAGE",
    "INV_INVENTORY",
    "INV_LOOTING_BAG",
    "INV_PLAYER_TEMP",
    "INV_SCOPE",
    "INV_SIZES",
    "INV_STACK",
    "INV_WORN",
    "Inv",
    "_get_inv",
    "_stackable_ids",
    "get_inv",
    "inv_add",
    "inv_count",
    "inv_has",
    "inv_has_space",
    "inv_remove",
    "inv_send",
    "inv_send_stop",
    "verify_inv_sizes",
]

import logging
from pathlib import Path

from api.sailing.cargo import INV_CARGO_HOLD
from engine.game.item import item_meta, item_stack

logger = logging.getLogger("rsprox.inv")


INV_INVENTORY = 93        # backpack
INV_WORN = 94             # equipment  (also defined in
                          # api/combat/combat_weapon/combat_equipment.py
                          # as INV_WORN — engine cannot import that, and
                          # retiring the duplicate is its own patch)
INV_BANK = 95             # bank
# Group Ironman shared storage.  BOTH ids are hardcoded in the
# rev-239 clientscripts and cannot be substituted:
# [proc,shared_bank_update] reads inv_getobj(inv_group_temp, ...) and
# [proc,shared_bank_side_build] reads inv_size(inv_player_temp).  The
# shared bank's side panel is a SECOND container, not inv 93.
INV_GROUP_STORAGE = 659   # inv_group_temp,  dump.inv size=200
INV_PLAYER_TEMP = 660     # inv_player_temp, dump.inv size=28
# [clientscript,bankside_init] draws 15:11 from this inv directly —
# ~bankside_bag_draw($lootingbag_items, looting_bag) plus an
# if_setoninvtransmit over {looting_bag} — so transmitting it is the
# whole of populating the panel.
INV_LOOTING_BAG = 516     # looting_bag, dump.inv size=28
INV_CAPACITY = 28         # legacy alias for INV_SIZES[INV_INVENTORY]

# Container rules, keyed by inv id.  rsmod reads these off the cache
# InvType (dump.inv `size=`) plus per-inv overrides in
# api/config/editors/InvEdits.kt.  dump.inv is already parsed by
# api/parsers/entity_defs.py (`invs[id].raw["size"]`); sourcing
# INV_SIZES from it lands with the bank, when a 1410-slot container
# makes the literal untenable.
# 95 = 1410 in dump.inv, not the 800 rsmod calls "capacity".  The array
# is the full 1410; usable capacity is gated separately — rsmod puts it
# behind the `bank_capacity` varbit on a SYNTHETIC varp
# (inv_capacity_65530, built in VarpBuilds.kt, absent from the cache),
# so it is pure server state the client never sees.  Not needed to
# render the interface; it lands with the deposit path.
INV_SIZES = {INV_INVENTORY: 28, INV_WORN: 14, INV_BANK: 1410,
             INV_GROUP_STORAGE: 200, INV_PLAYER_TEMP: 28,
             INV_LOOTING_BAG: 28,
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
    """One inventory container.  [rsmod: game/inv/Inventory.kt]

    rsmod's Inventory carries `type: UnpackedInvType`, so size, stack
    rule and scope travel with the container instead of being known at
    every call site.  Same here.

      slots    -- [(obj_id, count) | None] * size
      modified -- slot indices changed since the last transmit
                  (rsmod Inventory.modifiedSlots BitSet).  Written by
                  __setitem__; nothing reads it yet.
      stack    -- "normal" | "always" | "never"   (InvStackType).
                  The bank is "always": every obj stacks there
                  regardless of its own stackable flag.
      scope    -- "perm" | "temp" | "shared"      (InvScope).  Only
                  "perm" containers are saved.

    The dunder surface exists so the ~150 existing
    `session.worn[...]` / `session.debug_inv[...]` sites keep working
    against a container object instead of a list.
    """

    __slots__ = ("inv_id", "size", "stack", "scope", "slots", "modified")

    def __init__(self, inv_id, size, stack="normal", scope="perm"):
        self.inv_id = inv_id
        self.size = size
        self.stack = stack
        self.scope = scope
        self.slots = [None] * size
        self.modified = set()

    # ── list-compatible surface ─────────────────────────────────────

    def __len__(self):
        return self.size

    def __iter__(self):
        return iter(self.slots)

    def __getitem__(self, i):
        return self.slots[i]

    def __setitem__(self, i, value):
        if isinstance(i, slice):
            # alchemy.py commits its shadow copy with `inv[:] = work`.
            self.slots[i] = value
            if len(self.slots) != self.size:
                raise ValueError(
                    f"inv {self.inv_id}: slice assignment resized the "
                    f"container ({self.size} -> {len(self.slots)})")
            self.modified.update(range(*i.indices(self.size)))
            return
        if self.slots[i] != value or item_meta(self.slots[i]) != item_meta(value):
            self.slots[i] = value
            self.modified.add(i)

    def index(self, value):
        """list.index — kept for combat_equipment_ops._first_free."""
        return self.slots.index(value)

    def __repr__(self):
        return (f"Inv(id={self.inv_id}, size={self.size}, "
                f"used={self.occupied_space()})")

    # ── rsmod Inventory helpers ─────────────────────────────────────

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

    def clear_modified(self):
        """[rsmod Inventory.clearModifiedSlots] — called after a
        transmit.  No caller yet; see the patch header."""
        self.modified.clear()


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
    """Lazily build the set of obj ids that merge into a single
    inventory slot.

    rsmod UnpackedObjType.isStackable:
        (stackable || certtemplate > 0) && objvar.isEmpty()

    The certtemplate half is the part the cache never spells out. A
    noted item carries NO stackable opcode — obj 1520 `cert_willow_logs`
    is literally just `certlink` + `certtemplate`. The client stacks it
    because ItemComposition.toNote() copies the note template (obj 799)
    over the type and forces isStackable = 1. 4,642 obj ids in rev 239
    are notes and NOT ONE of them sets opcode 11 / `stackable=yes`, so
    testing that flag alone gives every note its own slot.

    Primary source is server.obj_types — the binary decode_all_objs()
    registry built at startup, which carries `stackable` (opcode 11)
    and `certtemplate` (opcode 98) directly. The dump.obj text parse
    stays as the fallback for a server booted without a decoded cache;
    it applies the same two-part rule."""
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


# ───────────────────────────────────────────────────────────────
# Container operations  [rsmod: api/invtx (subset)]
#
# Every one takes the container explicitly, as rsmod's
# Player.invAdd(inv, type, count) does. Content code calls these
# instead of touching inv.slots.
#
# `server` is required only where stackability matters
# (_stackable_ids needs dumps_loader); containers carry no server ref.
# `session` is required only by inv_send, which needs somewhere to
# write the packet.
#
# NOT IMPLEMENTED: stack == "never" (rsmod InvStackType.Never). No
# container uses it, and what it should mean for an obj that is itself
# stackable is a decision rather than a derivation. Anything that sets
# it today will silently get "normal" behaviour.
# ───────────────────────────────────────────────────────────────

def inv_add(inv, server, obj_id, count=1, *, meta=None, slot_limit=None):
    """Add item(s) to a container. Stackables merge into an existing
    stack (or claim one free slot); non-stackables take one slot each.
    Returns the number actually added (0 if full).
    slot_limit bounds the usable prefix of a fixed-size inventory.
    Does NOT send — call inv_send() after a batch of changes.

    A container with stack == "always" merges everything regardless of
    the obj's own flag — rsmod InvEdits.kt gives the bank
    InvStackType.Always, and Inventory.count() reads
    `singleStack = type.stack == Always || objType.isStackable`.
    Inert until INV_STACK has an entry."""
    stackable = not meta and inv.stack != "always" and obj_id in _stackable_ids(server)
    return place_items(inv, obj_id, count, stackable, meta=meta, slot_limit=slot_limit)


def place_items(inv, obj_id, count, stackable, *, meta=None, slot_limit=None):
    """Shared slot placement for direct and prepared writes."""
    limit = inv.size if slot_limit is None else min(inv.size, slot_limit)
    if limit <= 0:
        return 0
    if meta:
        free = inv.first_free(limit)
        if free is None or count != 1:
            return 0
        inv[free] = item_stack(obj_id, count, meta)
        return count
    if inv.stack == "always" or stackable:
        for i in range(limit):
            slot = inv[i]
            if slot is not None and slot[0] == obj_id and not item_meta(slot):
                inv[i] = (obj_id, slot[1] + count)
                return count
        free = inv.first_free(limit)
        if free is None:
            return 0
        inv[free] = (obj_id, count)
        return count
    placed = 0
    for _ in range(count):
        free = inv.first_free(limit)
        if free is None:
            break
        inv[free] = (obj_id, 1)
        placed += 1
    return placed


def inv_remove(inv, obj_id, count=1):
    """Remove up to `count` of an item. Drains stacks partially and
    clears emptied slots. Returns the number actually removed."""
    left = count
    for i, slot in enumerate(inv):
        if left <= 0:
            break
        if slot is None or slot[0] != obj_id:
            continue
        take = min(slot[1], left)
        remaining = slot[1] - take
        inv[i] = item_stack(obj_id, remaining, item_meta(slot)) if remaining > 0 else None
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
    """True if inv_add(inv, server, obj_id, count) would fully fit:
    stackables need an existing stack OR one free slot; non-stackables
    need `count` free slots. Mirrors inv_add's always-stack rule."""
    free = inv.free_space()
    if inv.stack == "always" or obj_id in _stackable_ids(server):
        if any(slot is not None and slot[0] == obj_id for slot in inv):
            return True
        return free >= 1
    return free >= count


def _transmitted(session):
    """Inv ids that have had a full update this session.  Lives on the
    session, so a new connection starts clean with no login hook."""
    sent = getattr(session, "inv_transmitted", None)
    if sent is None:
        sent = set()
        session.inv_transmitted = sent
    return sent


def inv_send(session, inv, force_full=False, other=False):
    """Send a container: full on the first transmit, changed slots
    after.  [rsmod Player.startInvTransmit / Inventory.modifiedSlots]

    Driven by Inv.modified.  Nothing outside this module writes
    Inv.slots, and all three writes here mark, so the record is
    complete.

    An empty modified set on an already-transmitted container sends
    FULL, not nothing.  bank.py's four 'rsmod resendSlot — resync'
    sites (1314, 1590, 2259, 2395) reject a client action WITHOUT
    mutating anything — their job is to overwrite what the client drew
    speculatively, and a partial carrying zero slots would leave it
    wrong with nothing logged anywhere.  The DEBUG line names any hot
    path worth converting to an explicit slot mark later.
    """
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


def inv_send_stop(session, inv):
    """Tell the client to stop listening to a container and drop its
    cached copy.  [rsmod Player.stopInvTransmit]

    Forget the previous transmit so the next inv_send sends a full
    snapshot even if only one slot changed.
    """
    from api.player_output.output import _send_inv_stop
    _transmitted(session).discard(inv.inv_id)
    _send_inv_stop(session, inv.inv_id)
