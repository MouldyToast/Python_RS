# OpenRune-Server: engine/game/src/main/kotlin/org/rsmod/game/entity/PathingEntity.kt
"""Transient pathing state and the single active script on each entity."""
from dataclasses import dataclass, field

from engine.coroutine.game_coroutine import GameCoroutine
from engine.game.entity.pathing_entity_avatar import PathingEntityAvatar
from engine.game.movement.move_speed import MoveSpeed
from engine.game.movement.route_destination import RouteDestination
from engine.game.movement.route_request import RouteRequest
from engine.map.coord_grid import CoordGrid
from engine.map.util.bounds import Bounds
from engine.map.zone.zone_key import ZoneKey
from engine.routefinder.collision.collision_flag_map import CollisionFlagMap
from engine.utils_bits.bits import int32
from engine.game.entity.player.protected_access_lost_exception import ProtectedAccessLostException


class AvatarCoordinate:
    """Keep the scalar dataclass constructor and save fields backed by one avatar."""

    def __init__(self, axis: str, default: int, *, previous=False):
        self.axis = axis
        self.default = default
        self.previous = previous

    def __get__(self, entity, owner):
        if entity is None:
            return self.default
        coords = entity.previous_coords if self.previous else entity.coords
        return getattr(coords, self.axis)

    def __set__(self, entity, value):
        if self.previous:
            entity.previous_coords = entity.previous_coords.copy(**{self.axis: value})
        else:
            setattr(entity.avatar, self.axis, value)


@dataclass
class PathingEntity:
    INVALID_SLOT = -1
    DEFAULT_AP_RANGE = 10
    block_walk_collision_flag = None

    slot_id: int = INVALID_SLOT
    avatar: PathingEntityAvatar = field(default_factory=lambda: PathingEntityAvatar(1),
                                         init=False, repr=False)
    # Input schedules against the current cycle, but cannot release a delay
    # until the entity reaches its own main phase.
    current_map_clock: int = field(default=-1, init=False, compare=False)
    processed_map_clock: int = field(default=-1, init=False, compare=False)
    delay: int = field(default=-(1 << 31), init=False, compare=False)
    last_movement: int = field(default=-(1 << 31), init=False, compare=False)
    route_destination: RouteDestination = field(default_factory=RouteDestination, init=False,
                                                repr=False, compare=False)
    route_request: RouteRequest | None = field(default=None, init=False, repr=False, compare=False)
    forced_route: bool = field(default=False, init=False, compare=False)
    temp_move_speed: MoveSpeed | None = field(default=None, init=False, compare=False)
    move_speed: MoveSpeed = field(default=MoveSpeed.Stationary, init=False, compare=False)
    cached_move_speed: MoveSpeed = field(default=MoveSpeed.Stationary, init=False, compare=False)
    last_processed_coord: CoordGrid = field(default=CoordGrid.NULL, init=False, compare=False)
    pending_step_count: int = field(default=0, init=False, compare=False)
    last_processed_zone: ZoneKey = field(default=ZoneKey.NULL, init=False, compare=False)
    hidden: bool = field(default=False, init=False, compare=False)
    active_coroutine: GameCoroutine | None = field(default=None, init=False, repr=False, compare=False)

    @property
    def size(self) -> int:
        return self.avatar.size

    @property
    def coords(self) -> CoordGrid:
        return self.avatar.coords

    @coords.setter
    def coords(self, value: CoordGrid):
        self.avatar.coords = value

    @property
    def previous_coords(self) -> CoordGrid:
        return self.avatar.previous_coords

    @previous_coords.setter
    def previous_coords(self, value: CoordGrid):
        self.avatar.previous_coords = value

    x = AvatarCoordinate("x", 0)
    z = AvatarCoordinate("z", 0)
    level = AvatarCoordinate("level", 0)

    def bounds(self) -> Bounds:
        return self.avatar.bounds()

    def distance_to(self, target, width: int = 1, length: int = 1) -> int:
        bounds = Bounds.from_coord_grid(target, width, length) if isinstance(target, CoordGrid) else target.bounds()
        return self.avatar.distance_to(bounds)

    def is_within_distance(self, target, distance: int, width: int = 1, length: int = 1) -> bool:
        bounds = Bounds.from_coord_grid(target, width, length) if isinstance(target, CoordGrid) else target.bounds()
        return self.avatar.is_within_distance(bounds, distance)

    @property
    def is_slot_assigned(self) -> bool:
        return self.slot_id != self.INVALID_SLOT

    @property
    def is_visible(self) -> bool:
        return not self.hidden

    @property
    def is_invisible(self) -> bool:
        return self.hidden

    @property
    def is_delayed(self) -> bool:
        return self.delay > self.processed_map_clock

    @property
    def is_not_delayed(self) -> bool:
        return not self.is_delayed

    @property
    def has_moved_this_cycle(self) -> bool:
        return self.last_movement >= self.processed_map_clock

    @property
    def has_moved_previous_cycle(self) -> bool:
        return self.last_movement == int32(self.processed_map_clock - 1)

    @property
    def cycles_without_movement(self) -> int:
        return int32(self.processed_map_clock - self.last_movement)

    def abort_route(self) -> None:
        self.route_request = None
        self.temp_move_speed = None
        self.route_destination.clear()
        self.forced_route = False

    def add_block_walk_collision(self, collision: CollisionFlagMap, base: CoordGrid) -> None:
        self._change_block_walk_collision(collision.add, base)

    def remove_block_walk_collision(self, collision: CollisionFlagMap, base: CoordGrid) -> None:
        self._change_block_walk_collision(collision.remove, base)

    def _change_block_walk_collision(self, change, base: CoordGrid) -> None:
        flag = self.block_walk_collision_flag
        if flag is None:
            return
        for z in range(self.size):
            for x in range(self.size):
                change(base.x + x, base.z + z, base.level, flag)

    def destroy(self):
        cancel_active_coroutine(self)


def delay(entity: PathingEntity, cycles: int = 1) -> None:
    """Set the absolute deadline. Kotlin permits delay as both field and function."""
    entity.delay = int32(entity.current_map_clock + cycles)


def launch(entity, block, *, coroutine=None):
    cancel_active_coroutine(entity)
    if coroutine is None:
        coroutine = GameCoroutine()
    coroutine.start(block)
    if coroutine.is_suspended:
        entity.active_coroutine = coroutine
    return coroutine


def launch_beside(entity, block):
    """Only the main script can remain suspended across cycles."""
    coroutine = GameCoroutine()
    coroutine.start(block)
    if coroutine.is_suspended:
        coroutine.cancel()
        return False
    return True


def advance_active_coroutine(entity):
    _run_active(entity, GameCoroutine.advance)


def resume_active_coroutine(entity, value):
    _run_active(entity, GameCoroutine.resume_with, value)


def _run_active(entity, operation, *args):
    active = getattr(entity, "active_coroutine", None)
    if active is None:
        return
    try:
        operation(active, *args)
    except ProtectedAccessLostException:
        pass
    finally:
        # A continuation can launch another dialog before it returns.
        if active.is_idle and entity.active_coroutine is active:
            entity.active_coroutine = None


def cancel_active_coroutine(entity):
    active = getattr(entity, "active_coroutine", None)
    if active is not None:
        active.cancel()
        if entity.active_coroutine is active:
            entity.active_coroutine = None
