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


def try_spec_attack(server, equipment, npc_combat, session, st, npc,
                    mode, tick):
    weapon = session.worn[WEARPOS_RIGHTHAND]
    if weapon is None:
        return None

    weapon_id = weapon[0]
    registry = registry_for(server)
    result = registry.get_for_weapon_id(weapon_id)
    if result is None:
        return None

    spec, base_cost, method = result
    if method is None:
        custom, accepts = registry.legacy_handlers.get(spec.name, (None, None))
        if accepts is not None and not accepts(mode, st):
            return None
        session.varps.set_varp(refs.varps.sa_attack, 0)
    elif st.cast_spell is not None:
        return None

    energy = adjusted_cost(server, session, base_cost)
    current = special_energy(session)
    if current < energy:
        _msg(session, "You don't have enough power left.")
        session.varps.set_varp(refs.varps.sa_attack, 0)
        return False

    if method is not None:
        if not method.can_attack(server, equipment, session, weapon):
            return False
        result = method.attack(server, equipment, npc_combat, session, st, npc, spec,
                               weapon, tick, current - energy)
        session.varps.set_varp(refs.varps.sa_attack, 0)
        return result

    take_special_energy(session, energy)
    fx = equipment.weapon_fx(weapon_id)
    com_mode = session.varps.get_varp(refs.varps.com_mode)
    rapid = mode == "ranged" and equipment.ranged_fight_style(weapon_id, com_mode).name == "rapid"
    session.action_delay = tick + (max(1, fx.speed - 1) if rapid
                              else fx.speed)

    logger.info(f"[{session.username}] spec '{spec.name}' "
                f"energy {current}-{energy}={current - energy} "
                f"weapon={equipment.name(weapon_id)} "
                f"next_swing=tick {session.action_delay}")

    if custom is not None:
        return custom(server, equipment, npc_combat, session, st,
                      npc, spec, weapon_id, tick)

    if mode == "ranged":
        return _generic_ranged_spec(equipment, npc_combat, session,
                                    st, npc, spec, weapon_id, tick)

    return _generic_melee_spec(equipment, npc_combat, session, st,
                               npc, spec, weapon_id, tick)


class SpecialAttackDispatcher(CombatPlugin):
    def startup(self, bus, server):
        server.special_attack_registry.dispatch = try_spec_attack
