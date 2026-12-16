"""Division's swing and after-hit effects from TonalzticsOfRalos.SpecialAttack.js."""

from content.combat.special_attacks import LegacySpecialPlugin
from api.combat.combat_weapon.special_attack_registry import WeaponHooks
from api.combat.combat_commons import ANIM_PRIO_ATTACK
from api.player_output.output import _play_player_anim, _send_npc_spotanim, _send_player_spotanim
from engine.game.npc_world import drain_npc_level, npc_effective_level


def play_special(session, state, charged):
    _play_player_anim(session, state, 10914 if charged else 10916, ANIM_PRIO_ATTACK)
    _send_player_spotanim(session, 2725 if charged else 2726)


def _drain(npc, defs):
    return npc_effective_level(npc, defs, "magic") // 8


def projected_defence(npc, defs, previous_damage):
    if previous_damage <= 0:
        return None
    drain = _drain(npc, defs)
    if drain <= 0:
        return None
    return max(0, npc_effective_level(npc, defs, "defence") - drain)


def impact_effect(npc_combat, accurate):
    def on_land(session, npc, splats):
        if accurate:
            _send_npc_spotanim(session, npc.slot_id, 2731)
        defs = npc_combat.get(npc.type_id)
        amount = _drain(npc, defs) * sum(damage > 0 for damage in splats)
        if amount:
            drain_npc_level(npc, defs, "defence", amount)

    return on_land


def attack(server, equipment, npc_combat, session, state, npc, spec, _weapon_id, tick):
    from api.combat.combat_scripts.combat_pvn import swing_ranged
    equip_ctx = getattr(getattr(server, "combat_system", None), "equip_ctx", None)
    return swing_ranged(equipment, npc_combat, session, state, npc, tick,
                        equip_ctx=equip_ctx, special=spec)


class TonalzticsOfRalosSpecialPlugin(LegacySpecialPlugin):
    name = "Division"
    hooks = WeaponHooks(extra_animation=play_special, projected_defence=projected_defence,
                        splat_effect=impact_effect)
    attack = staticmethod(attack)

    @staticmethod
    def accepts(mode, state):
        return state.cast_spell is None
