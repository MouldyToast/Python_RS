"""Normal shot overrides from TSPS KingsBarrage.plugin.js."""

from engine.game.proj_types import PROJ_BOLT


KINGS_BARRAGE = 33251
ATTACK_ANIMATIONS = (7218, 7555)
PROJECTILE_ID = 3738
PROJECTILE = PROJ_BOLT._replace(start_height=145, end_height=124, progress=70)
LANDING_OFFSET = 15
