"""Special-attack activation and weapon-specific content dispatch.

Called by combat_pvn when special attack is armed. The shared registry supplies
the profile, cost and registered method. Migrated methods own their gates
in content.combat.specials. Shared hit execution lives in
api.combat.combat_manager.

Reference: OpenRune PvNCombat.kt and PlayerCommons.kt;
TSPS server/plugins/combat/SpecialAttacks.plugin.js and specials/
(commit d23a56ae564b13b01c608516611040adcc9c2306).
"""
__all__ = [
    "try_spec_attack",
]

import logging

from api.config import refs
from api.combat.combat_weapon.special_attack_energy import (
    adjusted_cost, special_energy, take_special_energy,
)
from api.combat.combat_weapon.combat_equipment import WEARPOS_RIGHTHAND
from api.player_output.output import _msg
from api.combat.combat_manager.special_attack_manager import (
    _generic_melee_spec, _generic_ranged_spec,
)
from api.combat.combat_weapon.special_attack_registry import CombatPlugin, registry_for

logger = logging.getLogger("rsprox.combat.spec")

# ─── Varps ─────────────────────────────────────────────────────────────
VARP_SA_ATTACK = refs.varps.sa_attack   # varp sa_attack: 0 = disarmed, 1 = armed


def try_spec_attack(server, equipment, npc_combat, session, st, npc,
                    mode, tick):
    """Called from combat_pvn when varp 301 (sa_attack) != 0.

    Returns:
        True  — spec fired, continue combat
        False — spec fired but combat should stop (energy fail, etc.)
        None  — weapon has no spec, caller does normal swing

    OpenRune reference: PvNCombat.kt:68-88 (delay before spec),
    PlayerCommons.kt:143-158 (energy check + deduct).
    """
    weapon = session.worn[WEARPOS_RIGHTHAND]
    weapon_id = weapon[0] if weapon is not None else None
    if weapon_id is None:
        return None  # unarmed — no spec

    registry = registry_for(server)
    result = registry.get_for_weapon_id(weapon_id)
    if result is None:
        return None  # weapon has no spec registered

    spec, energy, method = result
    if method is not None:
        # CombatFactory selects explicit spells before specials. Permission
        # (including affordability) precedes the method's canAttack check.
        if st.cast_spell is not None:
            return None
        energy = adjusted_cost(server, session, energy)
        current = special_energy(session)
        if current < energy:
            _msg(session, "You don't have enough power left.")
            session.varps.set_varp(VARP_SA_ATTACK, 0)
            return False
        if not method.can_attack(server, equipment, session, weapon):
            return False
        result = method.attack(server, equipment, npc_combat, session, st, npc, spec,
                               weapon, tick, current - energy)
        session.varps.set_varp(VARP_SA_ATTACK, 0)
        return result

    # Legacy handlers retain their original activation and payment order.
    custom, accepts = registry.legacy_handlers.get(spec.name, (None, None))
    if accepts is not None and not accepts(mode, st):
        return None

    session.varps.set_varp(VARP_SA_ATTACK, 0)

    # ── Energy check ──
    # OpenRune PlayerCommons.kt:143-148
    energy = adjusted_cost(server, session, energy)
    current = special_energy(session)
    if current < energy:
        _msg(session, "You don't have enough power left.")
        logger.info(f"[{session.username}] spec '{spec.name}' FAILED: "
                    f"energy {current}/{energy}")
        return False

    # ── Deduct energy ──
    # OpenRune deducts after the spec body returns True; we deduct
    # upfront (simpler, same observable result for all Sitting 1 specs).
    take_special_energy(session, energy)

    # ── Set attack delay BEFORE the spec body ──
    # OpenRune PvNCombat.kt: setNextAttackDelay runs before
    # activateMeleeSpecial. Delay applies even if the spec fails a
    # condition check after this point.
    fx = equipment.weapon_fx(weapon_id)
    com_mode = session.varps.get_varp(refs.varps.com_mode)  # varp com_mode
    rapid = mode == "ranged" and equipment.ranged_fight_style(weapon_id, com_mode).name == "rapid"
    st.action_delay = tick + (max(1, fx.speed - 1) if rapid
                              else fx.speed)

    logger.info(f"[{session.username}] spec '{spec.name}' "
                f"energy {current}-{energy}={current - energy} "
                f"weapon={equipment.name(weapon_id)} "
                f"next_swing=tick {st.action_delay}")

    # ── Dispatch: custom handler or generic pipeline ──
    if custom is not None:
        return custom(server, equipment, npc_combat, session, st,
                      npc, spec, weapon_id, tick)

    # Ranged specials without their own method use the generic pipeline.
    if mode == "ranged":
        return _generic_ranged_spec(equipment, npc_combat, session,
                                    st, npc, spec, weapon_id, tick)

    return _generic_melee_spec(equipment, npc_combat, session, st,
                               npc, spec, weapon_id, tick)


class SpecialAttackDispatcher(CombatPlugin):
    def startup(self, bus, server):
        server.special_attack_registry.dispatch = try_spec_attack
