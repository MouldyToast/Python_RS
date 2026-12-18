from engine.game.inv import _get_inv, inv_add, inv_add_all, inv_send
from engine.game.item import item_meta


def inv_grant(session, server, items):
    inv = _get_inv(session)
    if not inv_add_all(inv, server, items):
        return False
    inv_send(session, inv)
    return True


def inv_add_or_drop(session, server, items, *, despawn_ticks=200):
    inv = _get_inv(session)
    drops = []
    changed = False
    for item in items:
        obj_id, count = item
        meta = item_meta(item)
        added = inv_add(inv, server, obj_id, count, meta=meta)
        if added:
            changed = True
        if count > added:
            drops.append(server.ground_objs.spawn_and_send(
                session, obj_id, count - added, session.cur_x, session.cur_z,
                session.cur_level, receiver=session.username, tick=server.tick,
                despawn_ticks=despawn_ticks, meta=meta))
    if changed:
        inv_send(session, inv)
    return drops
