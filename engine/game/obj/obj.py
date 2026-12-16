"""Ground objects with observer identity and absolute cycle timers."""
from dataclasses import dataclass, field

from engine.game.map_clock import MapClock
from engine.game.obj.obj_entity import ObjEntity
from engine.game.obj.obj_scope import ObjScope
from engine.map.coord_grid import CoordGrid
from engine.utils_bits.bits import int32


def _observer_id(player) -> int:
    if player.observer_uuid is None:
        raise RuntimeError("Player observer_uuid is unset")
    return player.observer_uuid


def _entity(obj, count, scope: ObjScope) -> ObjEntity:
    # Python inventory stacks store (id, count) followed by optional metadata.
    if isinstance(obj, tuple):
        return ObjEntity.from_parts(obj[0], obj[1], scope.id)
    obj_id = obj if isinstance(obj, int) else obj.id
    return ObjEntity.from_parts(obj_id, obj.count if count is None else count, scope.id)


@dataclass(eq=False, slots=True)
class Obj:
    NULL_OBSERVER_ID = -(1 << 63)
    NO_TIMER = (1 << 31) - 1
    MAX_TIMER = 65535

    coords: CoordGrid
    entity: ObjEntity
    creation_cycle: int
    receiver_id: int
    owner_id: int = NULL_OBSERVER_ID
    timer_cycle: int = field(default=NO_TIMER, init=False)
    reveal_cycle: int = field(default=NO_TIMER, init=False)
    despawn_cycle: int = field(default=NO_TIMER, init=False)

    @property
    def x(self) -> int:
        return self.coords.x

    @property
    def z(self) -> int:
        return self.coords.z

    @property
    def level(self) -> int:
        return self.coords.level

    @property
    def type(self) -> int:
        return self.entity.id

    @property
    def count(self) -> int:
        return self.entity.count

    @property
    def scope(self) -> ObjScope:
        return ObjScope(self.entity.scope)

    @property
    def is_private(self) -> bool:
        return self.entity.scope == ObjScope.Private.id

    @property
    def is_public(self) -> bool:
        return not self.is_private

    @property
    def nullable_receiver_id(self) -> int | None:
        return None if self.receiver_id == self.NULL_OBSERVER_ID else self.receiver_id

    @property
    def nullable_owner_id(self) -> int | None:
        return None if self.owner_id == self.NULL_OBSERVER_ID else self.owner_id

    @property
    def never_becomes_public(self) -> bool:
        return self.is_private and self.despawn_cycle != self.NO_TIMER and self.reveal_cycle == self.NO_TIMER

    def set_timers(self, cycle: int, reveal_cycle: int, despawn_cycle: int):
        self.timer_cycle = cycle
        self.reveal_cycle = reveal_cycle
        self.despawn_cycle = despawn_cycle

    def copy_timers(self, other: "Obj"):
        self.set_timers(other.timer_cycle, other.reveal_cycle, other.despawn_cycle)

    def time_until_public(self, cycle: int) -> int:
        if not self.is_private or self.reveal_cycle == self.NO_TIMER:
            return 0
        return min(self.MAX_TIMER, max(0, int32(self.reveal_cycle - cycle)))

    def time_until_despawn(self, cycle: int) -> int:
        if self.despawn_cycle == self.NO_TIMER:
            return 0
        return min(self.MAX_TIMER, max(0, int32(self.despawn_cycle - cycle)))

    def reveal(self):
        self.entity = self.entity.copy(scope=ObjScope.Temp.id)

    def change(self, count: int):
        self.entity = self.entity.copy(count=count)

    def is_visible_to(self, observer) -> bool:
        return self.is_public or getattr(observer, "observer_uuid", observer) == self.nullable_receiver_id

    def is_original_owner(self, observer) -> bool:
        return getattr(observer, "observer_uuid", observer) == self.nullable_owner_id

    @classmethod
    def from_pvp(cls, killer, target, obj, count=None) -> "Obj":
        return cls(target.coords, _entity(obj, count, ObjScope.Private), killer.current_map_clock,
                   _observer_id(killer), _observer_id(target))

    @classmethod
    def from_pvn(cls, killer, target, obj, count=None) -> "Obj":
        return cls.from_owner(killer, target.coords, obj, count)

    @classmethod
    def from_owner(cls, player, coords: CoordGrid, obj, count=None) -> "Obj":
        entity = _entity(obj, count, ObjScope.Private)
        observer = _observer_id(player)
        return cls(coords, entity, player.current_map_clock, observer, observer)

    @classmethod
    def from_server(cls, clock: MapClock, coords: CoordGrid, obj, count=None) -> "Obj":
        return cls(coords, _entity(obj, count, ObjScope.Temp), clock.cycle, cls.NULL_OBSERVER_ID)
