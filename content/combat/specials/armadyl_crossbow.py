"""Armadyl Eye from TSPS ArmadylCrossbow.SpecialAttack.js."""

from content.combat.specials.crossbow import CrossbowSpecial
from engine.game.proj_types import PROJ_BOLT


ARMADYL_EYE = CrossbowSpecial(
    sequence=4230, projectile=301, trajectory=PROJ_BOLT,
    sound=3892, sound_radius=1, sound_delay=15, bolt_chance=2.0,
)
