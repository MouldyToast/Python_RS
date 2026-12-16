from collections.abc import Collection

from engine.game.world.world_type import WorldType


class WorldTypeGate:
    def __init__(self, world_types: Collection[WorldType]):
        self.world_types = world_types
        self._allowed = frozenset(world_types)

    @property
    def unrestricted(self) -> bool:
        return not self._allowed

    def allows(self, world_type: WorldType) -> bool:
        return self.unrestricted or world_type in self._allowed

    @staticmethod
    def served_by(served: Collection[WorldType], world_types: Collection[WorldType]) -> bool:
        return not world_types or any(mode in served for mode in world_types)
