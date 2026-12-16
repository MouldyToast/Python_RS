from api.registry.zone.zone_update_map import ZoneUpdateMap
from api.registry.zone.zone_update_transformer import ZoneUpdateTransformer
from engine.map.zone.zone_key import ZoneKey
from engine.module.injector import inject
from net.zone_codecs import ZonePartialEnclosedCacheBuffer


@inject
class SharedZoneEnclosedBuffers:
    """Both transports consume the same immutable revision-243 desktop payload."""

    def __init__(self, zone_updates: ZoneUpdateMap, enclosed_cache: ZonePartialEnclosedCacheBuffer):
        self.zone_updates = zone_updates
        self.enclosed_cache = enclosed_cache
        self.buffers: dict[int, bytes] = {}

    def compute_shared_buffers(self):
        for zone, updates in self.zone_updates.updated_zones.items():
            shared = ZoneUpdateTransformer.collect_enclosed_prot_list(updates)
            if shared:
                self.buffers[zone] = self.enclosed_cache.compute_zone(shared)

    def get(self, zone: ZoneKey) -> bytes | None:
        return self.buffers.get(zone.packed)

    def clear(self):
        self.buffers.clear()
