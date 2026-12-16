"""Warstrike; weapon-specific handler (TSPS BandosGodsword.SpecialAttack.js)."""

import logging

from content.combat.special_attacks import LegacySpecialPlugin
from api.combat.combat_manager.special_attack_manager import (
    _finish_melee_hit, _generic_melee_core,
)
from engine.game.npc_world import drain_npc_level

logger = logging.getLogger("rsprox.combat.spec")
SPECIAL_NAME = "Warstrike"


# ═══════════════════════════════════════════════════════════════════════
# BGS — Warstrike: 2× acc, 1.21× dmg, drain stats in order by damage
#
# Drain order (wiki): defence → strength → PRAYER → attack → magic →
# ranged. The damage dealt is distributed across stats in order; each
# stat is drained to 0 before spilling into the next. NPCs carry no
# prayer level, so that slot is a no-op here (drain_npc_level returns
# 0 for a stat outside _STAT_FIELDS) — it is listed in its real
# position so the order is already correct for the PvP path.
# ═══════════════════════════════════════════════════════════════════════

_BGS_DRAIN_ORDER = ("defence", "strength", "prayer", "attack",
                    "magic", "ranged")


def attack(server, equipment, npc_combat, session, st, npc,
           spec, weapon_id, tick):
    damage = _generic_melee_core(equipment, npc_combat, session, st,
                                 npc, spec, weapon_id, tick)

    def _drain_on_land(session_, st_, npc_, applied, tick_):
        """PendingHit.on_land. Drains "equivalent to the damage hit",
        so the APPLIED damage — unlike SGS, the wiki gives Warstrike
        no pre-cap / pre-immunity carve-out, and singling SGS out is
        what implies the rest use damage actually dealt."""
        if applied <= 0:
            return
        defs = npc_combat.get(npc_.type_id)
        remaining = applied
        drained = []
        for stat in _BGS_DRAIN_ORDER:
            if remaining <= 0:
                break
            actual = drain_npc_level(npc_, defs, stat, remaining)
            if actual > 0:
                remaining -= actual
                drained.append(f"{stat}-{actual}")
        if drained:
            logger.info(f"[{session_.username}] BGS drain: "
                        f"{', '.join(drained)} (dmg={applied})")

    _finish_melee_hit(equipment, session, st, npc, weapon_id, damage,
                      on_land=_drain_on_land)
    return True


class BandosGodswordSpecialPlugin(LegacySpecialPlugin):
    name = SPECIAL_NAME
    attack = staticmethod(attack)
