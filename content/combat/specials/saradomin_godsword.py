"""Healing Blade; weapon-specific handler (TSPS SaradominGodsword.SpecialAttack.js)."""

import logging

from content.combat.special_attacks import LegacySpecialPlugin
from api.combat.combat_manager.special_attack_manager import (
    _finish_melee_hit, _generic_melee_core,
)
from api.stats.stats import STAT_PRAYER, base_level, heal_hitpoints, set_current_level

logger = logging.getLogger("rsprox.combat.spec")
SPECIAL_NAME = "Healing Blade"


def attack(server, equipment, npc_combat, session, st, npc,
           spec, weapon_id, tick):
    rolled_damage, hit = _generic_melee_core(
        equipment, npc_combat, session, st, npc, spec, weapon_id, tick, return_hit=True,
    )

    def _leech_on_land(session_, st_, npc_, applied, tick_):
        before_hp = session_.hp
        heal_hitpoints(session_, max(10, rolled_damage // 2))
        prayer = session_.stats[STAT_PRAYER][0]
        maximum = base_level(session_.stats, STAT_PRAYER)
        if prayer < maximum:
            restore = max(5, rolled_damage // 4)
            set_current_level(session_, STAT_PRAYER, min(maximum, prayer + restore))
        logger.info("[%s] SGS leech: hp+%s pray+%s (roll=%s)", session_.username,
                    session_.hp - before_hp, session_.stats[STAT_PRAYER][0] - prayer, rolled_damage)

    _finish_melee_hit(equipment, session, st, npc, weapon_id, rolled_damage,
                      on_land=_leech_on_land if hit else None)
    return True


class SaradominGodswordSpecialPlugin(LegacySpecialPlugin):
    name = SPECIAL_NAME
    attack = staticmethod(attack)
