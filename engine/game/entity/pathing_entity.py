"""Transient pathing state and the single active script on each entity."""
from dataclasses import dataclass, field

from engine.coroutine.game_coroutine import GameCoroutine
from engine.map.coord_grid import CoordGrid
from engine.map.zone.zone_key import ZoneKey
from engine.routefinder.collision_map import CollisionFlagMap
from engine.utils_bits.bits import int32
from engine.game.entity.player.protected_access_lost_exception import ProtectedAccessLostException


@dataclass
class PathingEntity:
    INVALID_SLOT = -1
    block_walk_collision_flag = None

    slot_id: int = INVALID_SLOT
    # Input schedules against the current cycle, but cannot release a delay
    # until the entity reaches its own main phase.
    current_map_clock: int = field(default=-1, init=False, compare=False)
    processed_map_clock: int = field(default=-1, init=False, compare=False)
    delay: int = field(default=-(1 << 31), init=False, compare=False)
    last_processed_zone: ZoneKey = field(default=ZoneKey.NULL, init=False, compare=False)
    hidden: bool = field(default=False, init=False, compare=False)
    active_coroutine: GameCoroutine | None = field(default=None, init=False, repr=False, compare=False)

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
