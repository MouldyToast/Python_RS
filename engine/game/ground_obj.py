"""
ground_obj.py — server-side ground item state + OBJ packet plumbing.

[OR: engine/game/obj/Obj.kt + api/registry/obj/ObjRegistry.kt +
 api/repo/obj/ObjRepository.kt — merged into one module because we
 have no DI; sections below mirror the three OpenRune files.]

Lives at: engine/game/ground_obj.py

Owns the OBJ_ADD_SPECIFIC / OBJ_DEL_SPECIFIC encoders that previously
lived (duplicated) in api/npc/npc_death.py `_spawn_drop` and
api/cheat/commands.py `cmd_obj`.  Wire formats verified against rsprot
osrs-239 ObjAddSpecificEncoder.kt / ObjDelSpecificEncoder.kt.

Singleton pattern matches api/instances/instance_manager:
`init_ground_objs()` in game_server startup, `get_ground_objs()`
everywhere else (game_cycle tick, combat drop rolls).
"""

__all__ = [
    "GroundObj",
    "GroundObjRegistry",
    "get_ground_objs",
    "init_ground_objs",
]

import logging
from dataclasses import dataclass, field

from net.packet_framing import JagBuf
from net.protocol_defs_r239 import ServerProt

logger = logging.getLogger("rsprox.ground_obj")


# ───────────────────────────────────────────────────────────────
# Entity  [OR: engine/game/obj/Obj.kt]
# ───────────────────────────────────────────────────────────────

@dataclass
class GroundObj:
    obj_id: int
    count: int
    x: int                    # absolute tile coord
    z: int
    level: int = 0
    receiver: str = ""        # username or "" for public
    spawn_tick: int = 0
    despawn_tick: int = -1    # absolute tick; -1 = permanent
    uid: int = field(default=-1, compare=False)

    @property
    def coord_key(self):
        return (self.x, self.z, self.level)


# ───────────────────────────────────────────────────────────────
# Registry  [OR: ObjRegistry.kt (storage) + ObjRepository.kt (timers)]
# ───────────────────────────────────────────────────────────────

class GroundObjRegistry:
    """Server-side ground item state.  Owns all add/del/find operations
    and the OBJ_ADD_SPECIFIC / OBJ_DEL_SPECIFIC packet encoders."""

    def __init__(self):
        self._objs = {}       # (x, z, level) → [GroundObj, ...]
        self._by_uid = {}     # uid → GroundObj (fast removal)
        self._next_uid = 0

    # ---- storage ----------------------------------------------------

    def add(self, obj_id, count, x, z, level=0,
            receiver="", despawn_ticks=-1, tick=0):
        """Create a ground item, store it, return the GroundObj.

        despawn_ticks is RELATIVE (ticks from now); stored absolute.
        -1 = never expires server-side (client gets 0xFFFF).
        """
        gobj = GroundObj(
            obj_id=obj_id, count=count, x=x, z=z, level=level,
            receiver=receiver, spawn_tick=tick,
            despawn_tick=(tick + despawn_ticks) if despawn_ticks >= 0 else -1,
            uid=self._next_uid,
        )
        self._next_uid += 1
        self._objs.setdefault(gobj.coord_key, []).append(gobj)
        self._by_uid[gobj.uid] = gobj
        return gobj

    def delete(self, gobj):
        """Remove a ground item from the registry.  Returns True if it
        was present (False = already gone — the 'Too late' race)."""
        if self._by_uid.pop(gobj.uid, None) is None:
            return False
        bucket = self._objs.get(gobj.coord_key)
        if bucket is not None:
            try:
                bucket.remove(gobj)
            except ValueError:
                pass
            if not bucket:
                del self._objs[gobj.coord_key]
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

    def clear_area(self, x_min, z_min, x_max, z_max, level=None):
        """Drop all registry state inside a rectangle (inclusive).
        No packets — used when instance regions are freed and no
        observer remains.  Returns the removed GroundObjs."""
        removed = []
        for key in list(self._objs):
            x, z, lvl = key
            if x_min <= x <= x_max and z_min <= z <= z_max \
                    and (level is None or lvl == level):
                removed.extend(self._objs[key])
        for gobj in removed:
            self.delete(gobj)
        if removed:
            logger.info(f"ground_obj: cleared {len(removed)} item(s) in "
                        f"({x_min},{z_min})..({x_max},{z_max})")
        return removed

    def tick(self, current_tick):
        """Expire items past their despawn_tick.  Called once per game
        tick (game_cycle postTick, beside loc_world.process_reverts —
        rsmod entityLifecycle → objRepo.processDurations).

        No OBJ_DEL is sent: the client received the same
        timeUntilDespawn in OBJ_ADD and despawns the item itself on
        the matching tick.  This only reconciles server state."""
        expired = [g for g in self._by_uid.values()
                   if g.despawn_tick >= 0 and current_tick >= g.despawn_tick]
        for gobj in expired:
            self.delete(gobj)
        return expired

    # ---- packet encoders (extracted from npc_death + commands) ------
    #
    # OBJ_ADD_SPECIFIC (78, 17B) — rsprot ObjAddSpecificEncoder.kt:
    #   p2(timeUntilPublic) + p2Alt1(id) + p2Alt1(timeUntilDespawn) +
    #   p1Alt3(neverBecomesPublic) + p1(ownershipType) + p1Alt2(opFlags)
    #   + p4Alt2(coordGrid) + p4Alt3(quantity)
    # OBJ_DEL_SPECIFIC (41, 10B) — rsprot ObjDelSpecificEncoder.kt:
    #   p2Alt2(id) + p4(quantity) + p4(coordGrid)
    # coordGrid packed = (level<<28) | (x<<14) | z

    @staticmethod
    def send_obj_add(session, obj_id, count, x, z, level=0,
                     time_until_public=0, time_until_despawn=0xFFFF,
                     never_becomes_public=0, ownership_type=0,
                     op_flags=0xFF):
        """Encode + send OBJ_ADD_SPECIFIC to one player."""
        from api.player_output.output import _send
        buf = JagBuf(capacity=17)
        buf.p2(time_until_public)
        buf.p2_alt1(obj_id & 0xFFFF)
        buf.p2_alt1(time_until_despawn & 0xFFFF)
        buf.p1_alt3(never_becomes_public & 0xFF)
        buf.p1(ownership_type & 0xFF)
        buf.p1_alt2(op_flags & 0xFF)
        buf.p4_alt2((level << 28) | (x << 14) | z)
        buf.p4_alt3(count)
        _send(session, ServerProt.OBJ_ADD_SPECIFIC, buf.to_bytes(),
              f"OBJ_ADD({obj_id}x{count})")

    @staticmethod
    def send_obj_del(session, obj_id, count, x, z, level=0):
        """Encode + send OBJ_DEL_SPECIFIC to one player.  count must
        match what the client sees or the del is ignored."""
        from api.player_output.output import _send
        buf = JagBuf(capacity=10)
        buf.p2_alt2(obj_id & 0xFFFF)
        buf.p4(count)
        buf.p4((level << 28) | (x << 14) | z)
        _send(session, ServerProt.OBJ_DEL_SPECIFIC, buf.to_bytes(),
              f"OBJ_DEL({obj_id}x{count})")

    # ---- convenience: registry + wire in one call -------------------

    @staticmethod
    def _iter_sessions(session_or_players):
        if session_or_players is None:
            return ()
        if hasattr(session_or_players, "writer"):    # single session
            return (session_or_players,)
        return session_or_players

    def spawn_and_send(self, session_or_players, obj_id, count,
                       x, z, level=0, receiver="",
                       despawn_ticks=-1, tick=0, op_flags=0xFF):
        """Add to registry + send OBJ_ADD to the specified players.
        The wire despawn matches the registry despawn so client and
        server agree on expiry."""
        gobj = self.add(obj_id, count, x, z, level=level,
                        receiver=receiver, despawn_ticks=despawn_ticks,
                        tick=tick)
        wire_despawn = despawn_ticks if despawn_ticks >= 0 else 0xFFFF
        for session in self._iter_sessions(session_or_players):
            self.send_obj_add(session, obj_id, count, x, z, level=level,
                              time_until_despawn=wire_despawn,
                              op_flags=op_flags)
        return gobj

    def remove_and_send(self, session_or_players, gobj):
        """Delete from registry + send OBJ_DEL to the specified players.
        Returns False if the item was already gone (pickup race)."""
        if not self.delete(gobj):
            return False
        for session in self._iter_sessions(session_or_players):
            self.send_obj_del(session, gobj.obj_id, gobj.count,
                              gobj.x, gobj.z, level=gobj.level)
        return True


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
