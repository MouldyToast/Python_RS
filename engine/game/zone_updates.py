"""Ordered world changes for retained zones. Registries own persistent replay."""


def zone_key(x, z, level):
    """Zone key for an absolute tile coordinate. Zones are 8x8 tiles."""
    return (x >> 3, z >> 3, level)


class ZoneUpdateQueue:
    def __init__(self):
        self.pending = []

    def discard_area(self, area):
        self.pending[:] = [event for event in self.pending if event[2].get("area") is not area]

    def queue_obj(self, kind, obj):
        if obj.area is not None and kind == "obj_add":
            # An item can merge again before this tick is delivered.
            from dataclasses import replace
            obj = replace(obj)
        self.pending.append((zone_key(*obj.coord_key), kind, {
            "x": obj.x, "z": obj.z, "obj": obj, "area": obj.area,
        }))

    def discard_obj(self, obj):
        # A silent teardown can happen in the same cycle as placement.
        self.pending = [event for event in self.pending if event[2].get("obj") is not obj]

    def queue_sound(self, x, z, level, sound_id, viewers, radius=0, *, delay=0, drop_off=0,
                    limit_range=True, area=None):
        broadcast_radius = max(15, radius + 1)
        listeners = {id(v) for v in viewers if v.cur_level == level and (
            not limit_range or max(abs(v.cur_x - x), abs(v.cur_z - z)) <= broadcast_radius)}
        if listeners:
            self.pending.append((zone_key(x, z, level), "sound", {
                "x": x, "z": z, "level": level, "sound_id": sound_id,
                "listeners": listeners, "area": area, "radius": radius, "delay": delay, "drop_off": drop_off,
            }))

    def queue_loc_del(self, x, z, level, shape, angle, *, area=None):
        self.pending.append((zone_key(x, z, level), 'loc_del', {
            'x': x, 'z': z, 'level': level, 'area': area,
            'shape': shape, 'angle': angle,
        }))

    def queue_loc_add(self, loc_id, x, z, level, shape, angle, *, area=None):
        self.pending.append((zone_key(x, z, level), 'loc_add', {
            'loc_id': loc_id, 'x': x, 'z': z, 'level': level, 'area': area,
            'shape': shape, 'angle': angle,
        }))

    def queue_loc_anim(self, x, z, level, shape, angle, seq_id, *, area=None):
        """Transient LOC_ANIM (rope swings etc.) — correctly never
        joins LocWorld._changes: an anim that played thirty seconds
        ago must not re-fire for a late joiner."""
        self.pending.append((zone_key(x, z, level), 'loc_anim', {
            'x': x, 'z': z, 'level': level, 'area': area,
            'shape': shape, 'angle': angle, 'seq_id': seq_id,
        }))

    def clear_rect(self, x0, z0, x1, z1, *, area=None):
        self.pending = [event for event in self.pending
                        if not (event[2].get("area") is area and x0 <= event[2]["x"] < x1 and z0 <= event[2]["z"] < z1)]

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
