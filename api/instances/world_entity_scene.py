"""Generic world-entity scene descriptor shared by live and preview instances.

Config dimensions are presentation metadata, not instance zone counts or
movement collision bounds. Each of those has separate ownership and units.
"""

from dataclasses import dataclass

from api.cache.world_entity_repository import WorldEntityRepository, WorldEntityType


@dataclass(frozen=True)
class WorldEntityScene:
    type_id: int
    size_x: int
    size_z: int
    definition: WorldEntityType | None = None

    def __post_init__(self):
        if not 0 <= self.type_id <= 0xffff:
            raise ValueError(f"World entity scene type {self.type_id} is outside unsigned-short range")
        if not (1 <= self.size_x <= 15 and 1 <= self.size_z <= 15):
            raise ValueError(f"World entity scene {self.type_id} has invalid zone dimensions "
                             f"{self.size_x}x{self.size_z}; expected 1..15 per axis")
        if self.definition is not None and self.definition.id != self.type_id:
            raise ValueError(f"World entity definition ID does not match scene type {self.type_id}")

    @classmethod
    def resolve(cls, type_id: int, size: tuple[int, int],
                repository: WorldEntityRepository | None = None):
        definition = None
        if repository is not None:
            definition = repository.get(type_id)
            if definition is None:
                raise ValueError(f"Missing world entity definition {type_id}")
        return cls(type_id, *size, definition)

    def require_layout(self, type_id: int, size: tuple[int, int]):
        """A rebuild of an existing view cannot change its ADD identity or size."""
        if (self.type_id, self.size_x, self.size_z) != (type_id, *size):
            raise ValueError("World entity scene does not match its type or zone dimensions")

    def local_add(self, index, fine_x, fine_z, level, angle, center_x, center_z):
        from net.worldentity_codecs import add_local_boat
        return add_local_boat(index, self.type_id, self.size_x, self.size_z,
                              fine_x, fine_z, level, angle, center_x, center_z)

    def rebuild(self, region, zone_lookup):
        from net.rebuild import world_entity_payload
        return world_entity_payload(region.base_x, region.base_z, self.size_x,
                                    self.size_z, zone_lookup=zone_lookup)
