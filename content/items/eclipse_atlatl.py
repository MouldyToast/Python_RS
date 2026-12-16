"""EclipseAtlatl.plugin.js normal shot effects and equipment checks."""

import random

from api.combat.combat_weapon.special_attack_registry import WeaponEffectPlugin, WeaponEffects
from api.player_output.output import _send_npc_spotanim
from api.combat.ranged.ranged_data import ATLATL_DARTS


def has_full_set(session):
    return all(session.worn[slot] is not None and session.worn[slot][0] in ids
               for slot, ids in (
                   (0, (29010, 29035, 29842)),
                   (4, (29004, 29031, 29840)),
                   (7, (29007, 29033, 29841)),
               ))


def impact_effect(session, burns):
    full_set = has_full_set(session)

    def on_land(attacker, _state, target, _damage, tick):
        _send_npc_spotanim(attacker, target.slot_id, 2796)
        if full_set and burns is not None and random.random() < 0.2:
            burns.apply(attacker, target, tick, severity="strong")

    return on_land



class EclipseAtlatlEffects(WeaponEffectPlugin):
    items = tuple(ATLATL_DARTS)
    effects = WeaponEffects(ranged_impact=impact_effect, suppress_autocast=True,
                            melee_strength=True, recheck_ammo=True)
