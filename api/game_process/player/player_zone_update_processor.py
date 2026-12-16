"""Reset and replay new zones before sending transient updates to retained zones."""
from engine.map.zone.zone_grid import ZoneGrid
from engine.map.zone.zone_key import ZoneKey
from api.registry.zone.zone_update_map import ZoneUpdateMap
from api.registry.zone.zone_update_transformer import ZoneUpdateTransformer
from api.utils.zone.shared_zone_enclosed_buffers import SharedZoneEnclosedBuffers
from engine.game.loc_world import LocWorld, _build_origin
from engine.module.injector import inject
from net import zone_codecs as zones
from net.session_output import send
from engine.process.player_build_area_processor import root_position


ZONE_VIEW_RADIUS = 3          # 7x7 zone grid, OpenRune ZONE_VIEW_RADIUS
BUILD_AREA_ZONES = 13         # 104-tile build area = 13 zones per axis


@inject
class PlayerZoneUpdateProcessor:
    def __init__(self, updates: ZoneUpdateMap, loc_reg: LocWorld,
                 enclosed_buffers: SharedZoneEnclosedBuffers):
        self.updates = updates
        self.loc_reg = loc_reg
        self.enclosed_buffers = enclosed_buffers

    def compute_enclosed_buffers(self):
        self.enclosed_buffers.compute_shared_buffers()

    def clear_enclosed_buffers(self):
        self.enclosed_buffers.clear()

    def clear_pending_zone_updates(self):
        self.updates.clear()

    def process(self, session):
        cur = ZoneKey.from_absolute(*root_position(session))
        visible = session.visible_zone_keys
        if cur != session.last_processed_zone:
            current = self._visible_zones(session, cur)
            previous = set(visible)
            for packed in current:
                if packed not in previous:
                    zone = ZoneKey(packed)
                    self._send_zone_reset(session, zone)
                    self._send_zone_persistent(session, zone)
            visible[:] = current
            self._send_transient(session, (key for key in current if key in previous))
        else:
            self._send_transient(session, visible)
        session.last_processed_zone = cur

    def _visible_zones(self, session, cur):
        """The 7x7 zone grid around `cur`, clipped to the session's
        build area, all at the session's current level."""
        cx, cz, level = cur
        xs = self._visible_axis(cx, session.build_center_x, ZoneKey.X_BIT_MASK)
        zs = self._visible_axis(cz, session.build_center_z, ZoneKey.Z_BIT_MASK)
        return [ZoneKey.from_zone(x, z, level).packed for x in xs for z in zs]

    @staticmethod
    def _visible_axis(center, build_center, maximum):
        base = build_center // ZoneGrid.LENGTH - BUILD_AREA_ZONES // 2
        start = max(0, base, center - ZONE_VIEW_RADIUS)
        stop = min(maximum + 1, base + BUILD_AREA_ZONES, center + ZONE_VIEW_RADIUS + 1)
        return range(start, stop)

    @staticmethod
    def _send_zone_reset(session, zone):
        base = zone.to_coords()
        send(session, *zones.full_header(*_build_origin(session), base.x, base.z, base.level), "ZONE_RESET")

    def _send_zone_persistent(self, session, zone):
        for loc in self.loc_reg.visual_changes(zone):
            prot = ZoneUpdateTransformer.to_persistent_loc_change(loc)
            send(session, *prot, "ZONE_PERSISTENT_LOC")

    def _send_transient(self, session, visible):
        for packed in visible:
            zone = ZoneKey(packed)
            payload = self.enclosed_buffers.get(zone)
            if payload is None:
                continue
            base = zone.to_coords()
            packet = zones.partial_enclosed(*_build_origin(session), base.x, base.z, base.level, payload)
            send(session, *packet, "ZONE_ENCLOSED")
