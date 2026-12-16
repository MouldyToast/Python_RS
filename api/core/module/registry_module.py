from api.registry.loc.loc_registry_normal import LocRegistryNormal
from api.registry.player.player_registry import PlayerRegistry
from api.registry.region.region_registry import RegionRegistry
from api.repo.player.player_repository import PlayerRepository
from api.repo.region.region_repository import RegionRepository


class RegistryModule:
    @staticmethod
    def bind(bindings):
        bindings.bind(LocRegistryNormal, LocRegistryNormal)
        bindings.bind(PlayerRegistry, PlayerRegistry)
        bindings.bind(PlayerRepository, PlayerRepository)
        bindings.bind(RegionRegistry, RegionRegistry)
        bindings.bind(RegionRepository, RegionRepository)
