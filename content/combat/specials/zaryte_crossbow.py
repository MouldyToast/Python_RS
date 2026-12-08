"""Evoke from TSPS ZaryteCrossbow.SpecialAttack.js."""

from content.combat.specials.crossbow import CrossbowSpecial
from engine.game.proj_types import PROJ_BOLT


EVOKE = CrossbowSpecial(
    sequence=9166, projectile=1995,
    trajectory=PROJ_BOLT._replace(start_height=176, progress=72),
    sound=2695, guaranteed_on_accuracy=True,
)
