from api.bank.bank_storage import remove_banked_item
from engine.game.inv import INV_BANK, INV_INVENTORY, get_inv, inv_plan_removal, inv_remove

COINS = 995


def pay_service_fee(session, fee, *, bank_first=False, allow_bank=True):
    """Charge one container in full and return it, or return None."""
    if fee <= 0:
        raise ValueError("service fee must be positive")
    order = (INV_BANK, INV_INVENTORY) if bank_first else (INV_INVENTORY, INV_BANK)
    if not allow_bank:
        order = (INV_INVENTORY,)
    for inv_id in order:
        inv = get_inv(session, inv_id)
        if inv_id == INV_BANK:
            if remove_banked_item(session, inv, COINS, fee):
                return inv
        else:
            planned = inv_plan_removal(inv, [(COINS, fee)])
            if planned is not None:
                inv.apply(planned)
                return inv
    return None


def pay_split_fee(session, fee):
    """Spend carried coins first. Return the carried amount, or None on shortfall."""
    if fee < 0:
        raise ValueError("service fee cannot be negative")
    inv = get_inv(session, INV_INVENTORY)
    planned = inv.copy()
    carried = inv_remove(planned, COINS, fee)
    remainder = fee - carried
    if remainder and not remove_banked_item(session, get_inv(session, INV_BANK), COINS, remainder):
        return None
    if carried:
        inv.apply(planned)
    return carried
