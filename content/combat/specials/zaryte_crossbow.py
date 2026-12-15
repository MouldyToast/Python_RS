"""Evoke from TSPS ZaryteCrossbow.SpecialAttack.js."""

from api.combat.combat_weapon.special_attack_registry import get_spec_type
from content.combat.specials.crossbow import CrossbowSpecial
from engine.game.proj_types import PROJ_BOLT


_PROFILE = get_spec_type("Evoke")

EVOKE = CrossbowSpecial(
    sequence=_PROFILE.seq_id, projectile=_PROFILE.projectile_spotanim_id,
    trajectory=PROJ_BOLT._replace(start_height=176, progress=72),
    sound=_PROFILE.attack_synth_id, guaranteed_on_accuracy=True,
)
