"""Transient zone events for retained zones, cleared after all observers.

New zones receive a reset and current LocWorld state from PlayerZoneUpdateProcessor.
"""
from engine.map.zone.zone_key import ZoneKey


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
        self.pending.append((ZoneKey.from_absolute(x, z, level).packed, 'loc_del', {
            'x': x, 'z': z, 'level': level,
            'shape': shape, 'angle': angle,
        }))

    def queue_loc_add(self, loc_id, x, z, level, shape, angle):
        self.pending.append((ZoneKey.from_absolute(x, z, level).packed, 'loc_add', {
            'loc_id': loc_id, 'x': x, 'z': z, 'level': level,
            'shape': shape, 'angle': angle,
        }))

    def queue_loc_anim(self, x, z, level, shape, angle, seq_id):
        """Transient LOC_ANIM (rope swings etc.) — correctly never
        joins LocWorld._changes: an anim that played thirty seconds
        ago must not re-fire for a late joiner (see class note)."""
        self.pending.append((ZoneKey.from_absolute(x, z, level).packed, 'loc_anim', {
            'x': x, 'z': z, 'level': level,
            'shape': shape, 'angle': angle, 'seq_id': seq_id,
        }))

    def clear_pending(self):
        """Called once per tick after ALL players have been flushed."""
        self.pending = []


if __name__ == "__main__":
    q = ZoneUpdateQueue()
    q.queue_loc_del(x=3222, z=3218, level=0, shape=10, angle=0)
    q.queue_loc_add(loc_id=1530, x=3222, z=3218, level=0, shape=10, angle=1)
    assert len(q.pending) == 2
    assert q.pending[0][0] == ZoneKey.from_zone(402, 402, 0).packed
    assert q.pending[1][1] == 'loc_add'
    assert q.pending[1][2]['loc_id'] == 1530
    q.clear_pending()
    assert q.pending == []
    print("zone_updates self-tests passed")
