"""
Zone update queue — OpenRune ZoneUpdateMap.kt equivalent.

During the tick, game logic (door handlers, etc.) queues zone protocol
events here instead of broadcasting them immediately. In post-tick,
the tick loop flushes the queue once per player (filtered to each
player's build area), then clears it after ALL players are done.

This replaces the old immediate-broadcast pattern (_nearby_sessions)
which conflicted with login replay: replay_changes_for() re-broadcast
historical changes to every online player, and the fully_ready filter
inside _nearby_sessions skipped the late joiner it was replaying FOR.

Two kinds of state, mirroring PlayerZoneUpdateProcessor.kt:
  transient  — this queue; events that happened THIS tick
  persistent — LocWorld._changes; full current state, replayed to a
               session when zones become newly visible (login for now,
               per-zone visibility tracking is a later sitting)
"""


def zone_key(x, z, level):
    """Zone key for an absolute tile coordinate. Zones are 8x8 tiles."""
    return (x >> 3, z >> 3, level)


class ZoneUpdateQueue:
    """Per-tick queue of zone protocol events.

    Entries: (zone_key, kind, payload_dict)
      kind 'loc_del':     payload {x, z, level, shape, angle}
      kind 'loc_add':     payload {loc_id, x, z, level, shape, angle}
      kind 'loc_anim':    payload {x, z, level, shape, angle, seq_id}

    NOTE any transient (non-persistent) kind added here must stay on
    this queue and never join LocWorld._changes: a tree that fell thirty
    seconds ago should be a stump for a late joiner, not a re-fired
    effect. The
    transient/persistent split in this module is what gets that right
    for free.
    """

    def __init__(self):
        self.pending = []

    def queue_loc_del(self, x, z, level, shape, angle):
        self.pending.append((zone_key(x, z, level), 'loc_del', {
            'x': x, 'z': z, 'level': level,
            'shape': shape, 'angle': angle,
        }))

    def queue_loc_add(self, loc_id, x, z, level, shape, angle):
        self.pending.append((zone_key(x, z, level), 'loc_add', {
            'loc_id': loc_id, 'x': x, 'z': z, 'level': level,
            'shape': shape, 'angle': angle,
        }))

    def queue_loc_anim(self, x, z, level, shape, angle, seq_id):
        """Transient LOC_ANIM (rope swings etc.) — correctly never
        joins LocWorld._changes: an anim that played thirty seconds
        ago must not re-fire for a late joiner (see class note)."""
        self.pending.append((zone_key(x, z, level), 'loc_anim', {
            'x': x, 'z': z, 'level': level,
            'shape': shape, 'angle': angle, 'seq_id': seq_id,
        }))

    def clear_rect(self, x0, z0, x1, z1):
        self.pending = [event for event in self.pending
                        if not (x0 <= event[2]["x"] < x1 and z0 <= event[2]["z"] < z1)]

    def clear_pending(self):
        """Called once per tick after ALL players have been flushed."""
        self.pending = []


if __name__ == "__main__":
    q = ZoneUpdateQueue()
    q.queue_loc_del(x=3222, z=3218, level=0, shape=10, angle=0)
    q.queue_loc_add(loc_id=1530, x=3222, z=3218, level=0, shape=10, angle=1)
    assert len(q.pending) == 2
    assert q.pending[0][0] == (3222 >> 3, 3218 >> 3, 0)
    assert q.pending[1][1] == 'loc_add'
    assert q.pending[1][2]['loc_id'] == 1530
    q.clear_pending()
    assert q.pending == []
    print("zone_updates self-tests passed")
