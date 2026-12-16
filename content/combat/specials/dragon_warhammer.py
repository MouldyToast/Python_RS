"""Smash; weapon-specific handler (TSPS DragonWarhammer.SpecialAttack.js)."""

import logging

from content.combat.special_attacks import LegacySpecialPlugin
from api.combat.combat_manager.special_attack_manager import (
    _finish_melee_hit, _generic_melee_core,
)
from engine.game.npc_world import drain_npc_level, npc_effective_level

logger = logging.getLogger("rsprox.combat.spec")
SPECIAL_NAME = "Smash"


# ═══════════════════════════════════════════════════════════════════════
# DWH — Smash: 1.5× damage, drain 30% of NPC's current defence on hit
# ═══════════════════════════════════════════════════════════════════════

def attack(server, equipment, npc_combat, session, st, npc,
           spec, weapon_id, tick):
    damage = _generic_melee_core(equipment, npc_combat, session, st,
                                 npc, spec, weapon_id, tick)

    def _drain_on_land(session_, st_, npc_, applied, tick_):
        """PendingHit.on_land. DWH is the documented exception to the
        "a successful roll is enough" rule — the hit has to DEAL
        DAMAGE, so a successful roll of 0 drains nothing (Mod Ash,
        29 May 2017). Reading defence at LANDING rather than at swing
        time is what makes back-to-back specs stack off the already
        drained value: 70% -> 49% -> 34.3% of the original."""
        if applied <= 0:
            return
        defs = npc_combat.get(npc_.type_id)
        current_def = npc_effective_level(npc_, defs, "defence")
        drain = current_def * 30 // 100     # floored — wiki rounds down
        if drain > 0:
            drain_npc_level(npc_, defs, "defence", drain)
            logger.info(f"[{session_.username}] DWH drain: "
                        f"defence {current_def} -> "
                        f"{npc_effective_level(npc_, defs, 'defence')}")

    _finish_melee_hit(equipment, session, st, npc, weapon_id, damage,
                      on_land=_drain_on_land)
    return True


class DragonWarhammerSpecialPlugin(LegacySpecialPlugin):
    name = SPECIAL_NAME
    attack = staticmethod(attack)
