__all__ = [
    "InvisibleLevels",
    "XpModifiers",
    "invisible_levels",
    "stat_advance",
    "xp_modifiers",
]

import logging

from api.stats.stats import _add_xp
from config import XP_RATE, XP_RATE_OVERRIDES

logger = logging.getLogger("rsprox.skills")


class XpModifiers:
    def __init__(self):
        self._outfits = {}      # {stat_id: {obj_id: percent}}

    def register_outfit(self, stat_id, pieces):
        table = self._outfits.setdefault(stat_id, {})
        for obj_id, percent in pieces.items():
            if obj_id in table:
                raise ValueError(
                    f"XP outfit piece {obj_id} registered twice for "
                    f"stat {stat_id}")
            table[obj_id] = percent

    def multiplier(self, session, stat_id):
        table = self._outfits.get(stat_id)
        if not table:
            return 1.0
        worn = getattr(session, "worn", None)
        if not worn:
            return 1.0
        total = 0
        for entry in worn:
            if entry is None:
                continue
            total += table.get(entry[0], 0)
        return 1.0 + (total / 100.0) if total else 1.0


class InvisibleLevels:
    def __init__(self):
        self._mods = {}         # {stat_id: [callable, ...]}

    def register(self, stat_id, fn):
        self._mods.setdefault(stat_id, []).append(fn)

    def get(self, session, stat_id):
        total = 0
        for fn in self._mods.get(stat_id, ()):
            try:
                total += fn(session)
            except Exception:
                logger.exception(
                    f"invisible level mod failed for stat {stat_id}")
        return total


xp_modifiers = XpModifiers()
invisible_levels = InvisibleLevels()


def stat_advance(session, stat_id, xp, mult=1.0):
    if xp <= 0:
        return 0.0
    rate = (XP_RATE
            * XP_RATE_OVERRIDES.get(stat_id, 1.0)
            * getattr(session, "xp_rate", 1.0)
            * mult
            * xp_modifiers.multiplier(session, stat_id))
    awarded = xp * rate
    _add_xp(session, stat_id, round(awarded * 100))
    return awarded
