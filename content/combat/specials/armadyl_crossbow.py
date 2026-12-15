"""Armadyl Eye from TSPS ArmadylCrossbow.SpecialAttack.js."""

from api.combat.combat_weapon.special_attack_registry import get_spec_type
from content.combat.specials.crossbow import CrossbowSpecial
from engine.game.proj_types import PROJ_BOLT


_PROFILE = get_spec_type("Armadyl Eye")

ARMADYL_EYE = CrossbowSpecial(
    sequence=_PROFILE.seq_id, projectile=_PROFILE.projectile_spotanim_id, trajectory=PROJ_BOLT,
    sound=_PROFILE.attack_synth_id, sound_radius=1, sound_delay=15, bolt_chance=2.0,
)
