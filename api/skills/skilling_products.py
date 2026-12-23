"""Inventory-backed skill products with one XP award."""

from api.inv_plugin.inventory_api import inv_exchange
from api.skills.skill_xp import stat_advance


def award_skilling_product(session, server, stat, xp, costs, outputs):
    """Commit all inputs and outputs before granting the recipe's total XP."""
    if not inv_exchange(session, server, costs, outputs):
        return False
    if xp > 0:
        stat_advance(session, stat, xp)
    return True
