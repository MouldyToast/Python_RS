"""Special-attack activation and weapon-specific content dispatch.

Called by combat_pvn when special attack is armed. The static catalog supplies
the spec and energy cost. Weapon-specific activation gates stay here; individual
handlers live in content.combat.specials and shared hit execution lives in
api.combat.combat_manager.

Reference: OpenRune PvNCombat.kt and PlayerCommons.kt;
TSPS server/plugins/combat/SpecialAttacks.plugin.js and specials/
(commit 7b4e860766b7f15a7c11542d6cd4631ba12e13fd).
"""
__all__ = [
    "try_spec_attack",
]

import logging

from api.config import refs
from api.combat.combat_weapon.combat_equipment import WEARPOS_QUIVER, WEARPOS_RIGHTHAND
from api.player_output.output import _msg
from api.combat.combat_manager.ranged_ammo import check_ammo
from api.combat.combat_manager.special_attack_manager import (
    _generic_melee_spec, _generic_ranged_spec,
)
from api.combat.combat_weapon.special_attack_registry import get_spec
from api.combat.ranged.blowpipe import PIPES
from api.combat.ranged.ranged_data import ROSEWOOD_BLOWPIPE
from content.combat.specials import (
    accursed_sceptre, ballista, bandos_godsword, dark_bow, dragon_claws,
    dragon_dagger, dragon_warhammer, eye_of_ayak, magic_longbow, magic_shortbow,
    osmumtens_fang, rosewood_blowpipe, saradomin_godsword, soulreaper_axe,
    toxic_blowpipe, zamorak_godsword,
)
from content.combat.specials import eclipse_atlatl as eclipse_special
from content.combat.specials import tonalztics_of_ralos as division_special
from content.combat.specials.armadyl_crossbow import ARMADYL_EYE
from content.combat.specials.zaryte_crossbow import EVOKE
from content.items.eclipse_atlatl import ATLATL_DARTS
from content.items.tonalztics_of_ralos import RALOS_IDS

logger = logging.getLogger("rsprox.combat.spec")

# ─── Varps ─────────────────────────────────────────────────────────────
VARP_SA_ENERGY = refs.varps.sa_energy   # varp sa_energy: 0-1000 (tenths of %)
VARP_SA_ATTACK = refs.varps.sa_attack   # varp sa_attack: 0 = disarmed, 1 = armed

# ═══════════════════════════════════════════════════════════════════════
# Custom handlers — Tier 2 specs with unique mechanics.
# Individual implementations are owned by content.combat.specials.
# ═══════════════════════════════════════════════════════════════════════

# dict[spec_name, handler_fn(server, equipment, npc_combat, session,
#                             st, npc, spec, weapon_id, tick) -> bool]
# Populated in the original registration order below the dispatcher.
CUSTOM_HANDLERS: dict[str, object] = {}
_QUIVER_SPECIALS = {method.SPECIAL_NAME: method for method in (ballista, magic_longbow, magic_shortbow)}
_POWERED_STAFF_SPECIALS = {accursed_sceptre.SPECIAL_NAME: accursed_sceptre, eye_of_ayak.SPECIAL_NAME: eye_of_ayak}
_CROSSBOW_SPECIALS = {"Armadyl Eye": ARMADYL_EYE, "Evoke": EVOKE}


# ═══════════════════════════════════════════════════════════════════════
# Entry point — called from combat_pvn.py when varp 301 != 0
# ═══════════════════════════════════════════════════════════════════════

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

    result = get_spec(weapon_id)
    if result is None:
        return None  # weapon has no spec registered

    spec, energy = result
    if spec.name == soulreaper_axe.SPECIAL_NAME and (mode != "melee" or st.cast_spell is not None):
        return None
    if spec.name == osmumtens_fang.SPECIAL_NAME and st.cast_spell is not None:
        return None
    powered_staff_special = _POWERED_STAFF_SPECIALS.get(spec.name)
    if powered_staff_special is not None:
        if st.cast_spell is not None:
            return None
        session.varps.set_varp(VARP_SA_ATTACK, 0)
        current = session.varps.get_varp(VARP_SA_ENERGY)
        if current < energy:
            _msg(session, "You don't have enough power left.")
            return False
        return powered_staff_special.attack(
            server, equipment, npc_combat, session, st, npc, weapon, tick, current - energy)
    quiver_special = _QUIVER_SPECIALS.get(spec.name)
    if quiver_special is not None:
        if st.cast_spell is not None:
            return None
        if not quiver_special.can_attack(equipment, session, weapon_id):
            return False
    crossbow = _CROSSBOW_SPECIALS.get(spec.name)
    if crossbow is not None:
        if st.cast_spell is not None:
            return None
        if not check_ammo(equipment, session, weapon_id, session.worn[WEARPOS_QUIVER]):
            return False
    if spec.name == dark_bow.SPECIAL_NAME and not dark_bow.can_attack(equipment, session, weapon_id):
        return False
    owns_start = quiver_special or crossbow
    if weapon_id in RALOS_IDS and st.cast_spell is not None:
        return None
    if weapon_id in ATLATL_DARTS:
        if st.cast_spell is not None:
            return None
        if not eclipse_special.can_attack(session):
            return False
    if weapon_id in PIPES or weapon_id == ROSEWOOD_BLOWPIPE:
        if not check_ammo(equipment, session, weapon_id, session.worn[WEARPOS_QUIVER]):
            return False

    # Dedicated TSPS methods stay armed through their hit rolls.
    if owns_start is None:
        session.varps.set_varp(VARP_SA_ATTACK, 0)

    # ── Energy check ──
    # OpenRune PlayerCommons.kt:143-148
    current = session.varps.get_varp(VARP_SA_ENERGY)
    if current < energy:
        if owns_start is not None:
            session.varps.set_varp(VARP_SA_ATTACK, 0)
        _msg(session, "You don't have enough power left.")
        logger.info(f"[{session.username}] spec '{spec.name}' FAILED: "
                    f"energy {current}/{energy}")
        return False

    if owns_start is not None:
        result = owns_start.attack(equipment, npc_combat, session, st, npc, spec,
                                   weapon_id, tick, current - energy)
        session.varps.set_varp(VARP_SA_ATTACK, 0)
        return result

    if weapon_id in ATLATL_DARTS:
        return eclipse_special.attack(server, equipment, npc_combat, session, st,
                                      npc, spec, weapon_id, tick, current - energy)

    # ── Deduct energy ──
    # OpenRune deducts after the spec body returns True; we deduct
    # upfront (simpler, same observable result for all Sitting 1 specs).
    session.varps.set_varp(VARP_SA_ENERGY, current - energy)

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
    custom = CUSTOM_HANDLERS.get(spec.name)
    if custom is not None:
        return custom(server, equipment, npc_combat, session, st,
                      npc, spec, weapon_id, tick)

    # Ranged specials without their own method use the generic pipeline.
    if mode == "ranged":
        return _generic_ranged_spec(equipment, npc_combat, session,
                                    st, npc, spec, weapon_id, tick)

    return _generic_melee_spec(equipment, npc_combat, session, st,
                               npc, spec, weapon_id, tick)


# Register weapon-specific handlers (original order).
CUSTOM_HANDLERS[dragon_warhammer.SPECIAL_NAME] = dragon_warhammer.attack
CUSTOM_HANDLERS[dragon_dagger.SPECIAL_NAME] = dragon_dagger.attack
CUSTOM_HANDLERS[dragon_claws.SPECIAL_NAME] = dragon_claws.attack
CUSTOM_HANDLERS[saradomin_godsword.SPECIAL_NAME] = saradomin_godsword.attack
CUSTOM_HANDLERS[bandos_godsword.SPECIAL_NAME] = bandos_godsword.attack
CUSTOM_HANDLERS[zamorak_godsword.SPECIAL_NAME] = zamorak_godsword.attack
CUSTOM_HANDLERS[dark_bow.SPECIAL_NAME] = dark_bow.attack
CUSTOM_HANDLERS[toxic_blowpipe.SPECIAL_NAME] = toxic_blowpipe.attack
CUSTOM_HANDLERS[rosewood_blowpipe.SPECIAL_NAME] = rosewood_blowpipe.attack
CUSTOM_HANDLERS["Division"] = division_special.attack
CUSTOM_HANDLERS[osmumtens_fang.SPECIAL_NAME] = osmumtens_fang.attack
CUSTOM_HANDLERS[soulreaper_axe.SPECIAL_NAME] = soulreaper_axe.attack
