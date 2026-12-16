from api.registry.loc.loc_registry_normal import LocRegistryNormal
from api.registry.region.region_registry import RegionRegistry
from api.repo.region.region_repository import RegionRepository


class RegistryModule:
    @staticmethod
    def bind(bindings):
        bindings.bind(LocRegistryNormal, LocRegistryNormal)
        bindings.bind(RegionRegistry, RegionRegistry)
        bindings.bind(RegionRepository, RegionRepository)
