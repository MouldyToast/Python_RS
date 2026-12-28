from api.bank.bank_storage import exchange_banked_items
from engine.game import inv as inventory
from engine.game.item import item_meta


def inv_grant(session, server, items):
    inv = inventory._get_inv(session)
    if not inventory.inv_add_all(inv, server, items):
        return False
    inventory.inv_send(session, inv)
    return True


def inv_exchange(session, server, costs, outputs, *, slot=None, refresh=True) -> inventory.ExchangeResult:
    """Commit once. A refresh error propagates after payment.

    Defer the refresh when a paid claim must be cleared before sending.
    """
    inv = inventory._get_inv(session)
    result, planned = inventory.inv_plan_exchange(inv, server, costs, outputs, slot=slot)
    if planned is not None:
        inv.apply(planned)
        if refresh:
            inventory.inv_send(session, inv)
    return result


def inv_replace_one(session, slot, obj_id, replacement):
    """Return one non-stackable item in the selected slot unless a remainder occupies it."""
    inv = inventory._get_inv(session)
    planned = inventory.inv_plan_removal(inv, [(obj_id, 1)], slot=slot)
    if planned is None:
        return False
    target = slot if planned[slot] is None else planned.first_free()
    if target is None:
        return False
    planned[target] = (replacement, 1)
    inv.apply(planned)
    inventory.inv_send(session, inv)
    return True


def bank_exchange(session, server, costs, outputs):
    bank = inventory.get_inv(session, inventory.INV_BANK)
    if not exchange_banked_items(session, server, bank, costs, outputs):
        return False
    inventory.inv_refresh(session, bank)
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
            drops.append(server.ground_objs.add(
                obj_id, count - added, session.cur_x, session.cur_z,
                session.cur_level, receiver=session.username, tick=server.tick,
                despawn_ticks=despawn_ticks, meta=meta, area=getattr(session, "private_area", None)))
    if changed:
        inventory.inv_send(session, inv)
    return drops
