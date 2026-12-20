from engine.routefinder.reach_strategy import melee_reached


def _edge_tile(npc, target):
    x, z = npc.cur_x, npc.cur_z
    west, south = target.cur_x - npc.size, target.cur_z - npc.size
    east, north = target.cur_x + target.size, target.cur_z + target.size
    if max(west - x, x - east) >= max(south - z, z - north):
        return min(east, max(west, x)), min(north - 1, max(south + 1, z))
    return min(east - 1, max(west + 1, x)), min(north, max(south, z))


class NpcApproach:
    def __init__(self):
        self._previous = None

    def crawl_to(self, npc, target):
        position = npc.cur_x, npc.cur_z
        moved = self._previous is not None and self._previous != position
        self._previous = None
        npc.route_destination = None
        if target is None or npc.level != target.level or npc.target_index is not None:
            return False
        npc.face_tile(target.cur_x + target.size // 2, target.cur_z + target.size // 2)
        if melee_reached(None, npc.level, *position, npc.size, target.cur_x, target.cur_z, target.size):
            return True
        if not moved:
            npc.route_destination = _edge_tile(npc, target)
            self._previous = position
        return False
