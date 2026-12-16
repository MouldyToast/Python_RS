from api.game_process.player.player_zone_update_processor import PlayerZoneUpdateProcessor
from api.utils.zone.shared_zone_enclosed_buffers import SharedZoneEnclosedBuffers
from net.zone_codecs import ZonePartialEnclosedCacheBuffer


def zone_processor(world):
    buffers = SharedZoneEnclosedBuffers(world.updates, ZonePartialEnclosedCacheBuffer())
    return PlayerZoneUpdateProcessor(world.updates, world, buffers)


def region_registry(loader):
    from api.registry.loc.loc_registry_normal import LocRegistryNormal
    from api.registry.region.region_registry import RegionRegistry
    from api.registry.zone.zone_update_map import ZoneUpdateMap

    normal = LocRegistryNormal(ZoneUpdateMap(), loader.collision, loader.loc_zones, loader)
    return RegionRegistry(loader, normal, loader.collision, loader.loc_zones)
