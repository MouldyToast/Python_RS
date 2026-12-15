"""Puncture; weapon-specific handler (TSPS DragonDagger.SpecialAttack.js)."""

import logging

from content.combat.special_attacks import LegacySpecialPlugin
from api.combat.combat_manager.special_attack_manager import (
    _finish_melee_hit, _generic_melee_core,
)

logger = logging.getLogger("rsprox.combat.spec")
SPECIAL_NAME = "Puncture"


# ═══════════════════════════════════════════════════════════════════════
# DDS — Puncture: 1.15× acc, 1.15× dmg, two independent hits
# ═══════════════════════════════════════════════════════════════════════

def attack(server, equipment, npc_combat, session, st, npc,
           spec, weapon_id, tick):
    # Two independent rolls, each with the spec multipliers.
    # Preserve both full core calls, including their existing effects.
    d1 = _generic_melee_core(equipment, npc_combat, session, st,
                              npc, spec, weapon_id, tick)
    d2 = _generic_melee_core(equipment, npc_combat, session, st,
                              npc, spec, weapon_id, tick)
    _finish_melee_hit(equipment, session, st, npc, weapon_id, d1, delay=1)
    _finish_melee_hit(equipment, session, st, npc, weapon_id, d2, delay=1)
    logger.info(f"[{session.username}] DDS: {d1}+{d2}={d1+d2}")
    return True


class DragonDaggerSpecialPlugin(LegacySpecialPlugin):
    name = SPECIAL_NAME
    attack = staticmethod(attack)
