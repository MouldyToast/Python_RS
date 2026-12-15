"""Rapid Burst from TSPS RosewoodBlowpipe.SpecialAttack.js."""

from api.config import refs
from api.combat.combat_manager.ranged_ammo import check_ammo
from api.combat.combat_weapon.combat_equipment import WEARPOS_QUIVER
from api.combat.combat_weapon.special_attack_registry import SpecialAttackPlugin
from api.combat.combat_weapon.special_attack_types import CombatSpecial, SpecType
from api.combat.ranged.ranged_data import ROSEWOOD_BLOWPIPE


def can_attack(server, equipment, session, weapon):
    return check_ammo(equipment, session, weapon[0], session.worn[WEARPOS_QUIVER])


def attack(server, equipment, npc_combat, session, st, npc, spec, weapon, tick, energy_after):
    from api.combat.combat_scripts.combat_pvn import swing_ranged
    session.varps.set_varp(refs.varps.sa_energy, energy_after)
    return swing_ranged(equipment, npc_combat, session, st, npc, tick, special=spec)


SPECIAL = CombatSpecial(
    id="rosewood_blowpipe",
    item_ids=(ROSEWOOD_BLOWPIPE,),  # 31584 is a bank placeholder in revision 243.
    energy_tenths=250,
    profile=SpecType(name="Rapid Burst", accuracy_mult=0.8, damage_mult=1.1,
                     hit_count=2, effects=("double_hit",), seq_id=13145, player_spotanim_id=3486),
    can_attack=can_attack,
    attack=attack,
)


class RosewoodBlowpipeSpecialPlugin(SpecialAttackPlugin):
    special = SPECIAL
