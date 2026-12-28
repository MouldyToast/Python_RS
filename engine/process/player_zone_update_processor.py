"""Replay persistent scenery and items in new zones and send transient changes to retained zones."""
from engine.process.player_build_area_processor import root_position
from engine.game.zone_updates import zone_key
from engine.game import loc_world as _lw
from net import zone_codecs
from net.session_output import send

ZONE_VIEW_RADIUS = 3          # 7x7 zone grid, OpenRune ZONE_VIEW_RADIUS
BUILD_AREA_ZONES = 13         # 104-tile build area = 13 zones per axis


class PlayerZoneUpdateProcessor:
    def __init__(self, loc_world):
        self.loc_world = loc_world
        self.world = loc_world.world

    def process(self, session, tick=0):
        # Deck events are sent separately in entity context.
        cur = zone_key(*root_position(session))
        area = getattr(session, "private_area", None)
        changed = getattr(session, "replayed_area", None) is not area
        if changed or cur != session.last_processed_zone:
            curr_zones = self._visible_zones(session, cur)
            new_zones = curr_zones if changed else curr_zones - session.visible_zone_keys
            for zk in sorted(new_zones):
                self.replay_zone(session, zk, tick)
            old_zones = curr_zones - new_zones
            self._send_transient(session, old_zones, tick)
            session.visible_zone_keys = curr_zones
        else:
            self._send_transient(session, session.visible_zone_keys, tick)
        session.replayed_area = area
        session.last_processed_zone = cur

    def replay_zone(self, session, zk, tick):
        """Restore one observer's cache layer, persistent scenery and ground items."""
        self._send_zone_reset(session, zk)
        self._send_zone_persistent(session, zk, tick)

    def clear_pending_zone_updates(self):
        """Drop this tick's transient queue. Called once per tick from
        GameCycle AFTER every active session has been processed.
        (Moved from LocWorld; OpenRune finalizePostTick calls
        zoneUpdates.clearPendingZoneUpdates().)"""
        self.world.zone_updates.clear_pending()

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _visible_zones(self, session, cur):
        """The 7x7 zone grid around `cur`, clipped to the session's
        build area, all at the session's current level."""
        cx, cz, level = cur
        ba_zx = (session.build_center_x >> 3) - 6
        ba_zz = (session.build_center_z >> 3) - 6
        zones = set()
        for dx in range(-ZONE_VIEW_RADIUS, ZONE_VIEW_RADIUS + 1):
            for dz in range(-ZONE_VIEW_RADIUS, ZONE_VIEW_RADIUS + 1):
                zx, zz = cx + dx, cz + dz
                if (ba_zx <= zx < ba_zx + BUILD_AREA_ZONES and
                        ba_zz <= zz < ba_zz + BUILD_AREA_ZONES):
                    zones.add((zx, zz, level))
        return zones

    def _send_zone_reset(self, session, zk):
        zx, zz, level = zk
        _lw._send_zone_reset_to(session, zx << 3, zz << 3, level)

    def _send_zone_persistent(self, session, zk, tick=0):
        """Replay LocWorld._changes filtered to one zone. Follows the
        zone reset, restoring the zone's current dynamic state."""
        for (x, z, level, layer), entry in _lw.locs_for(session, self.loc_world).visual_changes(zk):
            if entry is None or zone_key(x, z, level) != zk:
                continue
            if entry.get("deleted"):
                _lw._send_loc_del_to(session, x, z, level,
                                     entry["shape"], entry["angle"])
            else:
                _lw._send_loc_add_to(session, entry["id"], x, z, level,
                                     entry["shape"], entry["angle"])

        registry = self.world.ground_objs
        if registry is not None:
            for obj in registry.in_zone(zk):
                self._send_obj(session, obj, "obj_add", tick)

    @staticmethod
    def _send_obj(session, obj, kind, tick):
        if not obj.visible_to(session.username, getattr(session, "private_area", None)):
            return
        if kind == "obj_del":
            packet = zone_codecs.obj_del(obj.obj_id, obj.count, *obj.coord_key)
        else:
            remaining = 0xFFFF
            if obj.despawn_tick >= 0:
                remaining = max(0, obj.despawn_tick - tick)
            packet = zone_codecs.obj_add(obj.obj_id, obj.count, *obj.coord_key,
                                         0, remaining, 0, 0, obj.op_flags)
        send(session, *packet, f"{kind.upper()}({obj.obj_id}x{obj.count})")

    def _send_transient(self, session, zones, tick):
        """Send this tick's queued zone events whose zone is in
        `zones`. Zone membership subsumes the old _session_sees()
        build-area + level check: the visible set is built at the
        session's level and clipped to their build area."""
        for zkey, kind, p in self.world.zone_updates.pending:
            if zkey not in zones or p.get("area") is not getattr(session, "private_area", None):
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
            elif kind in ("obj_add", "obj_del"):
                self._send_obj(session, p["obj"], kind, tick)
            elif kind == "sound" and id(session) in p["listeners"]:
                _lw._send_sound_area_to(session, p["sound_id"], p["x"], p["z"], p["level"],
                                        range_tiles=p["radius"], delay=p["delay"], drop_off=p["drop_off"])
