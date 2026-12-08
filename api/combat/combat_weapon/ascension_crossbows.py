"""Revision-243 Ascension crossbow shot data."""


ASCENSION_CROSSBOWS = 34681
DIAMOND_ASCENSION_BOLTS_ENCHANTED = 34696
ONYX_ASCENSION_BOLTS_ENCHANTED = 34708
ASCENSION_BOLT_PROJECTILES = {
    34684: 4437,  # Plain
    34690: 4439,  # Diamond
    DIAMOND_ASCENSION_BOLTS_ENCHANTED: 4439,
    34702: 4438,  # Onyx
    ONYX_ASCENSION_BOLTS_ENCHANTED: 4438,
}


def shot_animation(combat, left_sequence):
    """TSPS starts with the right crossbow and remembers the side across targets."""
    combat.ascension_last_shot_right = not combat.ascension_last_shot_right
    return 15116 if combat.ascension_last_shot_right else left_sequence
