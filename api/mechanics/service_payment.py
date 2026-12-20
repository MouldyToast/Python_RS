from api.bank.bank_storage import remove_banked_item
from engine.game.inv import INV_BANK, INV_INVENTORY, get_inv, inv_plan_removal

COINS = 995


def pay_service_fee(session, fee, *, bank_first=False):
    """Charge one container in full and return it, or return None."""
    if fee <= 0:
        raise ValueError("service fee must be positive")
    order = (INV_BANK, INV_INVENTORY) if bank_first else (INV_INVENTORY, INV_BANK)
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
