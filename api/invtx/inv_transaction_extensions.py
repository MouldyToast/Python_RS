from functools import partial

from engine.game.inv import place_items
from engine.objtx.transaction_inventory import TransactionInventory
from engine.objtx.transaction_result_list import TransactionResultList


def inv_add(player, inventory, obj_type, count, *, interceptor, meta=None, auto_commit=True):
    transaction = TransactionInventory(inventory)
    staged = transaction.staged
    stackable = obj_type.stackable or obj_type.certtemplate > 0
    placed = place_items(staged, obj_type.id, count, stackable, meta=meta) if count > 0 else 0
    success = placed == count and count > 0 and all(
        staged[slot][1] <= 2_147_483_647 for slot in staged.modified
    )
    result = TransactionResultList((transaction,), success, partial(interceptor.intercept, player))
    if auto_commit and success:
        result.commit_all()
    return result
