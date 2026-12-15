"""Ice Cleave; weapon-specific handler (TSPS ZamorakGodsword.SpecialAttack.js)."""

import logging

from content.combat.special_attacks import LegacySpecialPlugin
from api.combat.combat_manager.special_attack_manager import (
    _finish_melee_hit, _generic_melee_core,
)
from engine.game.npc_world import freeze_npc

logger = logging.getLogger("rsprox.combat.spec")
SPECIAL_NAME = "Ice Cleave"


# ═══════════════════════════════════════════════════════════════════
# ZGS — Ice Cleave: 2× acc, 1.1× dmg, freeze 32 ticks (19.2s) on a
# SUCCESSFUL hit — damage 0 included, the hold is not damage-gated
# (wiki "Successful hit"). Same duration as Ice Barrage (both
# "20 seconds" on the
# wiki = 32 game ticks). The ice-block graphic (spotanim 369) comes
# from the spec registry's target_spotanim_id via _generic_melee_core.
# ═══════════════════════════════════════════════════════════════════

_ZGS_FREEZE_TICKS = 32


def attack(server, equipment, npc_combat, session, st, npc,
           spec, weapon_id, tick):
    damage, hit = _generic_melee_core(equipment, npc_combat, session,
                                      st, npc, spec, weapon_id, tick,
                                      return_hit=True)

    def _freeze_on_land(session_, st_, npc_, applied, tick_):
        # Landing-time (delay-1) hold. `applied` is unused: the hold
        # fires on a successful hit, damage 0 included — reaching
        # here already means the hit landed and the accuracy roll
        # passed (see the `if hit` gate below).
        if freeze_npc(npc_, _ZGS_FREEZE_TICKS, tick_):
            logger.info(f"[{session_.username}] ZGS freeze: "
                        f"{npc_.name} held until tick "
                        f"{npc_.frozen_until}")
        else:
            logger.info(f"[{session_.username}] ZGS freeze: "
                        f"{npc_.name} already held/immune — "
                        f"no re-hold")

    _finish_melee_hit(equipment, session, st, npc, weapon_id, damage,
                      on_land=_freeze_on_land if hit else None)
    return True


class ZamorakGodswordSpecialPlugin(LegacySpecialPlugin):
    name = SPECIAL_NAME
    attack = staticmethod(attack)
