"""Revision-243 Ascension crossbow shot behaviour."""

from api.combat.ranged.ranged_data import ASCENSION_BOLT_PROJECTILES


ASCENSION_CROSSBOWS = 34681
DIAMOND_ASCENSION_BOLTS_ENCHANTED = 34696
ONYX_ASCENSION_BOLTS_ENCHANTED = 34708


def shot_animation(combat, left_sequence):
    """TSPS starts with the right crossbow and remembers the side across targets."""
    combat.ascension_last_shot_right = not combat.ascension_last_shot_right
    return 15116 if combat.ascension_last_shot_right else left_sequence
