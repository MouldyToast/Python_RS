from engine.game.npc_activity import mark_pending
from engine.routefinder.reach_strategy import melee_reached


def _edge_tile(npc, target):
    x, z = npc.cur_x, npc.cur_z
    west, south = target.cur_x - npc.size, target.cur_z - npc.size
    east, north = target.cur_x + target.size, target.cur_z + target.size
    if max(west - x, x - east) >= max(south - z, z - north):
        return min(east, max(west, x)), min(north - 1, max(south + 1, z))
    return min(east - 1, max(west + 1, x)), min(north, max(south, z))


def approach_edge(npc, target):
    """Face the target and request an edge tile until the footprints touch."""
    npc.route_destination = None
    if target is None or npc.level != target.level or npc.target_index is not None:
        return False
    npc.face_tile(target.cur_x + target.size // 2, target.cur_z + target.size // 2)
    if melee_reached(None, npc.level, npc.cur_x, npc.cur_z, npc.size,
                     target.cur_x, target.cur_z, target.size):
        return True
    mark_pending(npc)
    npc.route_destination = _edge_tile(npc, target)
    return False
