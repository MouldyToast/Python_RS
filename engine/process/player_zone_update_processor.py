"""Per-player zone update delivery — OpenRune PlayerZoneUpdateProcessor.kt.

Phase 2 of the game_server.py decomposition (decomposition_plan_v2/v3).
Completes Pattern 2 by adding the zone-visibility tracking that
loc_world_patch_v1 deferred, and takes ownership of all per-player zone
delivery from LocWorld (which keeps only state + the transient queue).

Two kinds of state, as before:
  transient  — loc_world._zone_queue: events that happened THIS tick
  persistent — LocWorld._changes: full current state

Per tick (called from GameCycle postTick, once per active session,
after PLAYER_INFO encoding — replaces LocWorld.flush_zone_updates):

  * If the player's current zone changed since last process() (moved
    across a zone boundary, changed level, or was reset by a rebuild):
      - compute the 7x7 visible-zone grid around the current zone,
        clipped to the build area (ZONE_VIEW_RADIUS = 3, mirroring
        PlayerZoneUpdateProcessor.ZONE_VIEW_RADIUS);
      - zones NOT previously visible get an UPDATE_ZONE_FULL_FOLLOWS
        reset followed by persistent replay of that zone's _changes;
      - zones that stay visible get this tick's transient queue
        entries. Newly-visible zones deliberately do NOT also get the
        transient entries — their persistent replay already reflects
        this tick's changes, and double delivery is what OpenRune's
        new/old split exists to prevent.
  * Otherwise every tracked visible zone gets the transient entries.

Rebuild interaction: a client map rebuild (REBUILD_NORMAL_V2) wipes all
zone modifications client-side. Callers that rebuild mid-session must
clear session.visible_zone_keys and set session.last_processed_zone =
None so the next process() re-resets and replays every visible zone.
(game_server's region-transition block does this as of Phase 2 — this
closes the doors-reset-on-region-rebuild limitation.)

Login: sessions start with empty tracking, so the first process() after
fully_ready resets + replays the full initial grid on its own — this IS
the login delivery path (the redundant direct call in add_player, and
send_persistent_zone_state itself, were removed by micro-patch 1).
"""
import logging

from engine.game.zone_updates import zone_key
from engine.game import loc_world as _lw

logger = logging.getLogger("rsprox.zoneproc")

ZONE_VIEW_RADIUS = 3          # 7x7 zone grid, OpenRune ZONE_VIEW_RADIUS
BUILD_AREA_ZONES = 13         # 104-tile build area = 13 zones per axis


class PlayerZoneUpdateProcessor:
    """Owns per-player zone delivery. One instance, shared by all
    sessions; per-session tracking lives on PlayerSession
    (visible_zone_keys, last_processed_zone — entity state in
    Phase 6)."""

    def __init__(self, loc_world):
        self.loc_world = loc_world

    # ------------------------------------------------------------------
    # Per-tick entry point (GameCycle postTick, replaces
    # LocWorld.flush_zone_updates)
    # ------------------------------------------------------------------

    def process(self, session):
        # Sailing SL4: while riding a world entity the visibility
        # anchor is the boat's LIVE root tile — worldentity_ride is
        # rewritten every tick by integrate_boats — at the ride's
        # ROOT level. session.cur is entity-world coords out at the
        # instance area, whose 7x7 grid clips to nothing against the
        # root build area (the processor was dormant while riding).
        # Deck zone events never route through here (they are
        # entity-context sends in sailing_gangplank), so root-level
        # anchoring cannot double-deliver them.
        ride = getattr(session, "worldentity_ride", None)
        if ride is not None:
            cur = zone_key(ride[1], ride[2], ride[3])
        else:
            cur = zone_key(session.cur_x, session.cur_z,
                           session.cur_level)
        if cur != session.last_processed_zone:
            curr_zones = self._visible_zones(session, cur)
            new_zones = curr_zones - session.visible_zone_keys
            for zk in sorted(new_zones):
                self._send_zone_reset(session, zk)
                self._send_zone_persistent(session, zk)
            old_zones = curr_zones - new_zones
            self._send_transient(session, old_zones)
            session.visible_zone_keys = curr_zones
        else:
            self._send_transient(session, session.visible_zone_keys)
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

    def _send_zone_persistent(self, session, zk):
        """Replay LocWorld._changes filtered to one zone. Follows the
        zone reset, restoring the zone's current dynamic state."""
        for (x, z, level, layer), entry in self.loc_world._changes.items():
            if entry is None:
                continue
            if zone_key(x, z, level) != zk:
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
