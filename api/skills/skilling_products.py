"""Inventory-backed skill products with one XP award."""

from api.inv_plugin.inventory_api import inv_exchange
from api.player_output.ui_api import mes
from api.skills.skill_xp import stat_advance
from engine.game import inv as inventory


def award_skilling_product(session, server, stat, xp, costs, outputs, *,
                           full_message=None, xp_before_refresh=False) -> inventory.ExchangeResult:
    """Report payment only. Content decides whether a paid attempt can repeat."""
    result = inv_exchange(session, server, costs, outputs, refresh=not xp_before_refresh)
    if not result:
        if result is inventory.ExchangeResult.NO_SPACE and full_message:
            mes(session, full_message)
        return result
    if xp > 0:
        stat_advance(session, stat, xp)
    if xp_before_refresh:
        inventory.inv_send(session, inventory._get_inv(session))
    return result
