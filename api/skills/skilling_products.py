"""Inventory-backed skill products with one XP award."""

from collections.abc import Callable

from api.inv_plugin.inventory_api import inv_exchange
from api.player_output.ui_api import mes
from api.skills.skill_xp import stat_advance
from engine.game import inv as inventory


def award_skilling_product(session, server, stat, xp, costs, outputs, *,
                           full_message=None, xp_before_refresh=False,
                           on_award: Callable[[], None] | None = None) -> inventory.ExchangeResult:
    """Apply the whole exchange before XP or any success effects.

    Gathering completes its resource changes and bonus rolls before one
    inventory refresh. A failed refresh cannot undo a completed award.
    """
    defer_refresh = xp_before_refresh or on_award is not None
    result = inv_exchange(session, server, costs, outputs, refresh=not defer_refresh)
    if not result:
        if result is inventory.ExchangeResult.NO_SPACE and full_message:
            mes(session, full_message)
        return result
    if xp > 0:
        stat_advance(session, stat, xp)
    if on_award is not None:
        on_award()
    if defer_refresh:
        # A pet placed in the backpack may already have sent these slots.
        inv = inventory._get_inv(session)
        if inv.modified:
            inventory.inv_send(session, inv)
    return result
