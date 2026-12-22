"""Ground item storage, delayed landings and expiry."""

__all__ = [
    "GroundObj",
    "GroundObjRegistry",
    "get_ground_objs",
    "init_ground_objs",
]

import logging
from dataclasses import dataclass

from engine.game import loc_world
from engine.game.zone_updates import zone_key

logger = logging.getLogger("rsprox.ground_obj")


# ───────────────────────────────────────────────────────────────
# Entity  [OR: engine/game/obj/Obj.kt]
# ───────────────────────────────────────────────────────────────

@dataclass(eq=False)
class GroundObj:
    obj_id: int
    count: int
    x: int                    # absolute tile coord
    z: int
    level: int = 0
    receiver: str = ""        # username or "" for public
    spawn_tick: int = 0
    despawn_tick: int = -1    # absolute tick; -1 = permanent
    uid: int = -1
    meta: dict | None = None
    op_flags: int = 0xFF

    # A targeted delivery does not change which stack is registered as public.
    recipients: frozenset[str] | None = None

    def visible_to(self, username):
        return (self.receiver in ("", username)
                and (self.recipients is None or username in self.recipients))

    @property
    def coord_key(self):
        return (self.x, self.z, self.level)


# ───────────────────────────────────────────────────────────────
# Registry  [OR: ObjRegistry.kt (storage) + ObjRepository.kt (timers)]
# ───────────────────────────────────────────────────────────────

class GroundObjRegistry:
    def __init__(self):
        self._objs = {}       # (x, z, level) → [GroundObj, ...]
        self._by_uid = {}     # uid → GroundObj (fast removal)
        self._by_zone = {}
        self._next_uid = 0
        self._scheduled_drops = []

    # ---- storage ----------------------------------------------------

    def add(self, obj_id, count, x, z, level=0,
            receiver="", despawn_ticks=-1, tick=0, *, meta=None, op_flags=0xFF, recipients=None):
        """Create a ground item, store it, return the GroundObj.

        despawn_ticks is RELATIVE (ticks from now); stored absolute.
        -1 = never expires server-side (client gets 0xFFFF).
        """
        gobj = GroundObj(
            obj_id=obj_id, count=count, x=x, z=z, level=level,
            receiver=receiver, spawn_tick=tick,
            despawn_tick=(tick + despawn_ticks) if despawn_ticks >= 0 else -1,
            uid=self._next_uid, meta=meta, op_flags=op_flags, recipients=recipients,
        )
        self._next_uid += 1
        self._objs.setdefault(gobj.coord_key, []).append(gobj)
        self._by_uid[gobj.uid] = gobj
        self._by_zone.setdefault(zone_key(x, z, level), {})[gobj.uid] = gobj
        loc_world._zone_queue.queue_obj("obj_add", gobj)
        return gobj

    def in_zone(self, key):
        return self._by_zone.get(key, {}).values()

    def delete(self, gobj, *, notify=True):
        """Remove a ground item from the registry.  Returns True if it
        was present (False = already gone — the 'Too late' race)."""
        if self._by_uid.get(gobj.uid) is not gobj:
            return False
        del self._by_uid[gobj.uid]
        bucket = self._objs[gobj.coord_key]
        bucket.remove(gobj)
        if not bucket:
            del self._objs[gobj.coord_key]
        key = zone_key(*gobj.coord_key)
        del self._by_zone[key][gobj.uid]
        if not self._by_zone[key]:
            del self._by_zone[key]
        if notify:
            loc_world._zone_queue.queue_obj("obj_del", gobj)
        else:
            loc_world._zone_queue.discard_obj(gobj)
        return True

    def find_at(self, x, z, level=0):
        """All ground items on a tile (copy — safe to mutate registry
        while iterating the result)."""
        return list(self._objs.get((x, z, level), ()))

    def find(self, obj_id, x, z, level=0, receiver=""):
        """Find a specific item type at a tile.  receiver="" matches
        public items only; pass a username to match private ones."""
        for gobj in self._objs.get((x, z, level), ()):
            if gobj.obj_id == obj_id and gobj.receiver == receiver:
                return gobj
        return None

    def find_visible(self, obj_id, x, z, level, username):
        """Resolve the player's private stack first, then a public stack."""
        objects = self._objs.get((x, z, level), ())
        for receiver in (username, ""):
            for obj in objects:
                if obj.obj_id == obj_id and obj.receiver == receiver and obj.visible_to(username):
                    return obj
        return None

    def is_visible(self, gobj, level, username):
        return (self._by_uid.get(gobj.uid) is gobj
                and gobj.level == level
                and gobj.visible_to(username))

    def clear_area(self, x_min, z_min, x_max, z_max, level=None):
        """Drop all registry state inside a rectangle (inclusive).
        No packets — used when instance regions are freed and no
        observer remains.  Returns the removed GroundObjs."""
        def in_area(x, z, lvl):
            return x_min <= x <= x_max and z_min <= z <= z_max and (level is None or lvl == level)

        self._scheduled_drops = [
            drop for drop in self._scheduled_drops if not in_area(*drop.coord_key)
        ]
        removed = []
        for key in list(self._objs):
            x, z, lvl = key
            if in_area(x, z, lvl):
                removed.extend(self._objs[key])
        for gobj in removed:
            self.delete(gobj, notify=False)
        if removed:
            logger.info(f"ground_obj: cleared {len(removed)} item(s) in "
                        f"({x_min},{z_min})..({x_max},{z_max})")
        return removed

    def schedule_drop(self, tick, receiver, obj_id, x, z, level, meta, *, count=1):
        self._scheduled_drops.append(GroundObj(
            obj_id, count, x, z, level=level, receiver=receiver, spawn_tick=tick, meta=meta))

    def tick(self, current_tick):
        """Retire due work before publishing any landings or expiring stacks."""
        due, waiting = [], []
        for drop in self._scheduled_drops:
            if drop.spawn_tick <= current_tick:
                due.append(drop)
            else:
                waiting.append(drop)
        self._scheduled_drops = waiting
        for drop in due:
            self.add(drop.obj_id, drop.count, *drop.coord_key, receiver=drop.receiver,
                     tick=current_tick, meta=drop.meta)
        expired = [g for g in self._by_uid.values()
                   if g.despawn_tick >= 0 and current_tick >= g.despawn_tick]
        for gobj in expired:
            self.delete(gobj)
        return expired


# ───────────────────────────────────────────────────────────────
# Singleton (matches instance_manager pattern)
# ───────────────────────────────────────────────────────────────

_registry = None


def init_ground_objs():
    """Called once from game_server startup.  Returns the registry."""
    global _registry
    _registry = GroundObjRegistry()
    return _registry


def get_ground_objs():
    """Module-level access for code without a server ref
    (game_cycle tick, combat drop rolls)."""
    return _registry
