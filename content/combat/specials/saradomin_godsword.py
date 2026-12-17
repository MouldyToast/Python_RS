"""Healing Blade; weapon-specific handler (TSPS SaradominGodsword.SpecialAttack.js)."""

import logging

from content.combat.special_attacks import LegacySpecialPlugin
from api.combat.combat_manager.special_attack_manager import (
    _finish_melee_hit, _generic_melee_core,
)
from api.stats.stats import STAT_HITPOINTS, STAT_PRAYER, _send_stat, base_level

logger = logging.getLogger("rsprox.combat.spec")
SPECIAL_NAME = "Healing Blade"


def attack(server, equipment, npc_combat, session, st, npc,
           spec, weapon_id, tick):
    rolled_damage, hit = _generic_melee_core(
        equipment, npc_combat, session, st, npc, spec, weapon_id, tick, return_hit=True,
    )

    def _leech_on_land(session_, st_, npc_, applied, tick_):
        heal = max(10, rolled_damage // 2)
        before_hp = session_.hp
        new_hp = min(session_.max_hp, session_.hp + heal)
        if new_hp > session_.hp:
            session_.hp = new_hp
            _, centi = session_.stats[STAT_HITPOINTS]
            _send_stat(session_, STAT_HITPOINTS, session_.hp,
                       centi // 100)

        pray_restore = max(5, rolled_damage // 4)
        cur_pray, pray_centi = session_.stats[STAT_PRAYER]
        pray_base = base_level(session_.stats, STAT_PRAYER)
        new_pray = min(pray_base, cur_pray + pray_restore)
        if new_pray > cur_pray:
            session_.stats[STAT_PRAYER] = [new_pray, pray_centi]
            _send_stat(session_, STAT_PRAYER, new_pray,
                       pray_centi // 100)

        logger.info(f"[{session_.username}] SGS leech: "
                    f"hp+{new_hp - before_hp} "
                    f"pray+{new_pray - cur_pray} "
                    f"(roll={rolled_damage})")

    _finish_melee_hit(equipment, session, st, npc, weapon_id, rolled_damage,
                      on_land=_leech_on_land if hit else None)
    return True


class SaradominGodswordSpecialPlugin(LegacySpecialPlugin):
    name = SPECIAL_NAME
    attack = staticmethod(attack)
