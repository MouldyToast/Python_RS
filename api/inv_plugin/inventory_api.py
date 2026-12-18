from api.bank.bank_storage import exchange_banked_items
from engine.game import inv as inventory
from engine.game.item import item_meta


def inv_grant(session, server, items):
    inv = inventory._get_inv(session)
    if not inventory.inv_add_all(inv, server, items):
        return False
    inventory.inv_send(session, inv)
    return True


def inv_exchange(session, server, costs, outputs, *, slot=None):
    inv = inventory._get_inv(session)
    planned = inventory.inv_plan_exchange(inv, server, costs, outputs, slot=slot)
    if planned is None:
        return False
    inv.apply(planned)
    inventory.inv_send(session, inv)
    return True


def bank_exchange(session, server, costs, outputs):
    bank = inventory.get_inv(session, inventory.INV_BANK)
    if not exchange_banked_items(session, server, bank, costs, outputs):
        return False
    if bank.inv_id in getattr(session, "inv_transmitted", ()):
        inventory.inv_send(session, bank)
    return True


def inv_add_or_drop(session, server, items, *, despawn_ticks=200):
    inv = inventory._get_inv(session)
    drops = []
    changed = False
    for item in items:
        obj_id, count = item
        meta = item_meta(item)
        added = inventory.inv_add(inv, server, obj_id, count, meta=meta)
        if added:
            changed = True
        if count > added:
            drops.append(server.ground_objs.spawn_and_send(
                session, obj_id, count - added, session.cur_x, session.cur_z,
                session.cur_level, receiver=session.username, tick=server.tick,
                despawn_ticks=despawn_ticks, meta=meta))
    if changed:
        inventory.inv_send(session, inv)
    return drops
