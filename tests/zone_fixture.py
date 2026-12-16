from api.game_process.player.player_zone_update_processor import PlayerZoneUpdateProcessor
from api.utils.zone.shared_zone_enclosed_buffers import SharedZoneEnclosedBuffers
from net.zone_codecs import ZonePartialEnclosedCacheBuffer


def zone_processor(world):
    buffers = SharedZoneEnclosedBuffers(world.updates, ZonePartialEnclosedCacheBuffer())
    return PlayerZoneUpdateProcessor(world.updates, world, buffers)


def region_registry(loader):
    from api.registry.loc.loc_registry_normal import LocRegistryNormal
    from api.registry.region.region_registry import RegionRegistry
    from api.registry.zone.zone_activity_bit_set import ZonePlayerActivityBitSet
    from api.registry.zone.zone_update_map import ZoneUpdateMap

    normal = LocRegistryNormal(ZoneUpdateMap(), loader.collision, loader.loc_zones, loader)
    from engine.game.region.region_list import RegionListSmall, RegionListLarge, RegionListWorldEntity

    return RegionRegistry(RegionListSmall(), RegionListLarge(), RegionListWorldEntity(),
                          normal, loader.collision, loader.loc_zones, ZonePlayerActivityBitSet(), loader)


def deck(x, z, length=1):
    from engine.game.region.region import Region
    from engine.game.region.zone.region_zone_copy import RegionZoneCopy
    from engine.map.coord_grid import CoordGrid
    from engine.map.zone.zone_key import ZoneKey

    base = CoordGrid.from_coords(x, z)
    region = Region(base, base.translate(64, 64), 0, 0)
    for dz in range(length):
        source = ZoneKey.from_zone(480, 804 + dz, 0)
        region.register_zone(RegionZoneCopy.from_zone(source, 0), region.south_west_zone.translate_z(dz))
    return region


def template_for(placements):
    from api.repo.region.region_template import RegionTemplate
    from engine.game.region.zone.region_zone_copy import RegionZoneCopy
    from engine.map.zone.zone_key import ZoneKey

    template = RegionTemplate.create()
    for x, z, level, sx, sz, sl, rot in placements:
        template[x, z, level] = RegionZoneCopy.from_zone(ZoneKey.from_zone(sx, sz, sl), rot)
    return template
