"""Coin charges against one eligible container (never combine balances)."""

from engine.game.inv import INV_BANK, INV_INVENTORY, get_inv, inv_count, inv_remove

COINS = 995


def pay_service_fee(session, fee, *, bank_first=False):
    """Return the debited container or None without changing either balance.

    Bank debits go through the existing bank's slot/tab maintenance.
    The current server does not implement Bank PIN; any future PIN
    authorisation must occur before invoking this helper.
    """
    if fee <= 0:
        raise ValueError("service fee must be positive")
    order = (INV_BANK, INV_INVENTORY) if bank_first else (INV_INVENTORY, INV_BANK)
    for inv_id in order:
        inv = get_inv(session, inv_id)
        if inv_count(inv, COINS) < fee:
            continue
        if inv_id == INV_BANK:
            from content.interfaces.bank.bank import remove_banked_item
            remove_banked_item(session, inv, COINS, fee)
        else:
            inv_remove(inv, COINS, fee)
        return inv
    return None
