"""Armadyl Eye from TSPS ArmadylCrossbow.SpecialAttack.js."""

from api.combat.combat_weapon.special_attack_registry import SpecialAttackPlugin
from api.combat.combat_weapon.special_attack_types import CombatSpecial, SpecType
from content.combat.specials.crossbow import CrossbowSpecial
from engine.game.proj_types import PROJ_BOLT


_PROFILE = SpecType(
    name="Armadyl Eye",
    accuracy_mult=2.0,
    effects=("double_bolt_proc_chance",),
    seq_id=4230,
    projectile_spotanim_id=301,
    attack_synth_id=3892,
)

ARMADYL_EYE = CrossbowSpecial(
    sequence=_PROFILE.seq_id, projectile=_PROFILE.projectile_spotanim_id, trajectory=PROJ_BOLT,
    sound=_PROFILE.attack_synth_id, sound_radius=1, sound_delay=15, bolt_chance=2.0,
)


SPECIAL = CombatSpecial(
    id="armadyl_crossbow",
    item_ids=(11785, 23611),
    profile=_PROFILE,
    energy_tenths=500,
    can_attack=ARMADYL_EYE.can_attack,
    attack=ARMADYL_EYE.attack,
)


class ArmadylCrossbowSpecialPlugin(SpecialAttackPlugin):
    special = SPECIAL
