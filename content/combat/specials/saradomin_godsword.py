"""Healing Blade; weapon-specific handler (TSPS SaradominGodsword.SpecialAttack.js)."""

import logging

from content.combat.special_attacks import LegacySpecialPlugin
from api.combat.combat_manager.special_attack_manager import (
    _finish_melee_hit, _generic_melee_core,
)
from api.stats.stats import STAT_HITPOINTS, STAT_PRAYER, _send_stat

logger = logging.getLogger("rsprox.combat.spec")
SPECIAL_NAME = "Healing Blade"


# ═══════════════════════════════════════════════════════════════════════
# SGS — Healing Blade: 2× acc, 1.1× dmg, heal 50% (min 10), prayer 25% (min 5)
# ═══════════════════════════════════════════════════════════════════════

def attack(server, equipment, npc_combat, session, st, npc,
           spec, weapon_id, tick):
    damage, hit = _generic_melee_core(equipment, npc_combat, session,
                                      st, npc, spec, weapon_id, tick,
                                      return_hit=True)

    def _leech_on_land(session_, st_, npc_, applied, tick_):
        """PendingHit.on_land. `applied` is deliberately IGNORED: the
        leech is computed from the swing's damage ROLL, before
        overkill capping and before damage immunities. A roll of 40
        into a target with 2 hp left still heals 20/10, and a roll of
        40 into a kurask heals 20/10 while dealing nothing. The roll
        is closed over from the swing."""
        # Heal HP: 50% of the roll, minimum 10
        heal = max(10, damage // 2)
        before_hp = session_.hp
        new_hp = min(session_.max_hp, session_.hp + heal)
        if new_hp > session_.hp:
            session_.hp = new_hp
            _, centi = session_.stats[STAT_HITPOINTS]
            _send_stat(session_, STAT_HITPOINTS, session_.hp,
                       centi // 100)

        # Restore prayer: 25% of the roll, minimum 5
        pray_restore = max(5, damage // 4)
        cur_pray, pray_centi = session_.stats[STAT_PRAYER]
        # Base prayer level from XP (cap for restoration)
        from api.stats.stats import xp_for_level
        pray_base = 1
        while pray_base < 99 and pray_centi // 100 >= xp_for_level(
                pray_base + 1):
            pray_base += 1
        new_pray = min(pray_base, cur_pray + pray_restore)
        if new_pray > cur_pray:
            session_.stats[STAT_PRAYER] = [new_pray, pray_centi]
            _send_stat(session_, STAT_PRAYER, new_pray,
                       pray_centi // 100)

        logger.info(f"[{session_.username}] SGS leech: "
                    f"hp+{new_hp - before_hp} "
                    f"pray+{new_pray - cur_pray} "
                    f"(roll={damage})")

    # Fires on a SUCCESSFUL hit, damage 0 included — not on a miss.
    # Gating on `hit` rather than `damage > 0` is the whole reason
    # _generic_melee_core grew return_hit.
    _finish_melee_hit(equipment, session, st, npc, weapon_id, damage,
                      on_land=_leech_on_land if hit else None)
    return True


class SaradominGodswordSpecialPlugin(LegacySpecialPlugin):
    name = SPECIAL_NAME
    attack = staticmethod(attack)
