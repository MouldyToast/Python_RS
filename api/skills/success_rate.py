"""
api/skills/success_rate.py — the canonical OSRS skilling success roll.

Verbatim port of rsmod
api/utils/src/main/kotlin/org/rsmod/api/utils/skills/SkillingSuccessRate.kt
plus Player.statRandom from
api/player/src/main/kotlin/org/rsmod/api/player/stat/PlayerStatExtensions.kt.

DO NOT APPROXIMATE THIS. Every gathering skill's rates are expressed as a
(low, high) pair in 0..255 taken from the wiki, and they only produce the
right per-level curve when fed through this exact interpolation. A
"close enough" curve silently changes every rate table in the project.

The shape: `low` is the success weight at level 1, `high` the weight at
level 99, linearly interpolated on the player's EFFECTIVE level (visible
level clamped to 1..99, plus invisible boosts such as the Woodcutting
Guild's +7 or a Dragon axe spec), then +1 and /256.
"""

__all__ = ["high_rate", "low_rate", "stat_random", "success_rate"]

import math

MAX_LEVEL = 99


def low_rate(low, level, max_level=MAX_LEVEL):
    """rsmod SkillingSuccessRate.lowRate."""
    return (low * (max_level - level)) / (max_level - 1.0)


def high_rate(high, level, max_level=MAX_LEVEL):
    """rsmod SkillingSuccessRate.highRate."""
    return (high * (level - 1)) / (max_level - 1.0)


def success_rate(low, high, level, max_level=MAX_LEVEL):
    """Probability in 0.0..1.0 of one attempt succeeding.

    rsmod SkillingSuccessRate.successRate:
        (1.0 + floor(lowRate + highRate + 0.5)) / 256.0
    """
    return (1.0 + math.floor(low_rate(low, level, max_level)
                             + high_rate(high, level, max_level)
                             + 0.5)) / 256.0


def stat_random(session, stat_id, low, high, rng, invisible_boost=0):
    """One success roll — rsmod Player.statRandom.

    `rng` is passed in rather than taken from the `random` module so
    tests can seed it and force a deterministic success or failure
    (drop_roll.py uses random.Random(239) for the same reason). Never
    branch on a test flag inside the driver; seed this instead.
    """
    visible = session.stats[stat_id][0]
    effective = max(1, min(visible, MAX_LEVEL)) + invisible_boost
    return success_rate(low, high, effective) > rng.random()
