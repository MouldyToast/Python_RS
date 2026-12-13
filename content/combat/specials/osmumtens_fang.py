"""Eviscerate from TSPS OsmumtensFang.SpecialAttack.js."""

from api.config import refs
from api.combat.combat_commons import ANIM_PRIO_ATTACK
from api.player_output.output import _play_player_anim, _send_player_spotanim, _synth_sound

SPECIAL_NAME = "Eviscerate"


def attack(_server, equipment, npc_combat, session, state, target, _spec, weapon_id, tick):
    from api.combat.combat_scripts.combat_pvn import queue_melee_swing

    stance = session.varps.get_varp(refs.varps.com_mode)
    attack_type, style = equipment.stance_type_style(weapon_id, stance)
    seq = equipment.weapon_attack_animation(weapon_id, stance, attack_type, against_npc=True)
    if seq != -1:
        _play_player_anim(session, state, seq, ANIM_PRIO_ATTACK)
        _synth_sound(session, equipment.melee_attack_sound(weapon_id, stance))
    _play_player_anim(session, state, 11222, ANIM_PRIO_ATTACK)
    _send_player_spotanim(session, 2833)

    queue_melee_swing(equipment, npc_combat, session, state, target, tick, attack_type, style,
                      eviscerate=True)
    return True
