from api.game_process.player.player_zone_update_processor import PlayerZoneUpdateProcessor
from api.utils.zone.shared_zone_enclosed_buffers import SharedZoneEnclosedBuffers
from net.zone_codecs import ZonePartialEnclosedCacheBuffer


def zone_processor(world):
    buffers = SharedZoneEnclosedBuffers(world.updates, ZonePartialEnclosedCacheBuffer())
    return PlayerZoneUpdateProcessor(world.updates, world, buffers)
