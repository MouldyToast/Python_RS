"""Inventory-backed skill products with one XP award."""

from api.inv_plugin.inventory_api import inv_exchange
from api.skills.skill_xp import stat_advance
from engine.game import inv as inventory


def award_skilling_product(session, server, stat, xp, costs, outputs, *, xp_before_refresh=False):
    """Commit all inputs and outputs before granting the recipe's total XP."""
    if not inv_exchange(session, server, costs, outputs, refresh=not xp_before_refresh):
        return False
    if xp > 0:
        stat_advance(session, stat, xp)
    if xp_before_refresh:
        inventory.inv_send(session, inventory._get_inv(session))
    return True
