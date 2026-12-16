"""Reset and replay new zones before sending transient updates to retained zones."""
from engine.map.zone.zone_grid import ZoneGrid
from engine.map.zone.zone_key import ZoneKey
from engine.game import loc_world as _lw
from engine.process.player_build_area_processor import root_position


ZONE_VIEW_RADIUS = 3          # 7x7 zone grid, OpenRune ZONE_VIEW_RADIUS
BUILD_AREA_ZONES = 13         # 104-tile build area = 13 zones per axis


class PlayerZoneUpdateProcessor:
    def __init__(self, loc_world):
        self.loc_world = loc_world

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
            self._send_transient(session, previous.intersection(current))
        else:
            self._send_transient(session, visible)
        session.last_processed_zone = cur

    def clear_pending_zone_updates(self):
        """Drop this tick's transient queue. Called once per tick from
        GameCycle AFTER every active session has been processed.
        (Moved from LocWorld; OpenRune finalizePostTick calls
        zoneUpdates.clearPendingZoneUpdates().)"""
        _lw._zone_queue.clear_pending()

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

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

    def _send_zone_reset(self, session, zk):
        base = zk.to_coords()
        _lw._send_zone_reset_to(session, base.x, base.z, base.level)

    def _send_zone_persistent(self, session, zk):
        """Replay LocWorld._changes filtered to one zone. Follows the
        zone reset, restoring the zone's current dynamic state."""
        for (x, z, level, layer), entry in self.loc_world.visual_changes():
            if entry is None:
                continue
            if ZoneKey.from_absolute(x, z, level) != zk:
                continue
            if entry.get("deleted"):
                _lw._send_loc_del_to(session, x, z, level,
                                     entry["shape"], entry["angle"])
            else:
                _lw._send_loc_add_to(session, entry["id"], x, z, level,
                                     entry["shape"], entry["angle"])

    def _send_transient(self, session, zones):
        """Send this tick's queued zone events whose zone is in
        `zones`. Zone membership subsumes the old _session_sees()
        build-area + level check: the visible set is built at the
        session's level and clipped to their build area."""
        for zkey, kind, p in _lw._zone_queue.pending:
            if zkey not in zones:
                continue
            if kind == 'loc_del':
                _lw._send_loc_del_to(session, p['x'], p['z'], p['level'],
                                     p['shape'], p['angle'])
            elif kind == 'loc_add':
                _lw._send_loc_add_to(session, p['loc_id'], p['x'], p['z'],
                                     p['level'], p['shape'], p['angle'])
            elif kind == 'loc_anim':
                _lw._send_loc_anim_to(session, p['x'], p['z'], p['level'],
                                      p['shape'], p['angle'],
                                      p['seq_id'])
