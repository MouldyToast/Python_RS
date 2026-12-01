"""Projectile presets, spotanim defaults, and flight timing."""

__all__ = [
    "PROJ_ARROW",
    "PROJ_BOLT",
    "PROJ_BY_NAME",
    "PROJ_MAGIC_SPELL",
    "PROJ_THROWN",
    "SPOT_BRONZE_ARROW_TRAVEL",
    "SPOT_CAST_HEIGHT",
    "SPOT_FAILEDSPELL_IMPACT",
    "SPOT_IMPACT_HEIGHT",
    "SPOT_LAUNCH_HEIGHT",
    "SPOT_WINDSTRIKE_CAST",
    "SPOT_WINDSTRIKE_IMPACT",
    "SPOT_WINDSTRIKE_TRAVEL",
    "proj_end_time",
    "proj_hit_delay",
]


# Tuple order: start height, end height, delay, angle, length adjustment, progress, step multiplier.
PROJ_MAGIC_SPELL = (172, 124, 51, 16, -5, 64, 10)
PROJ_ARROW = (163, 146, 41, 15, 5, 11, 5)
PROJ_BOLT = (155, 146, 41, 5, 5, 11, 5)
PROJ_THROWN = (163, 146, 32, 15, 0, 11, 5)
PROJ_BY_NAME = {"arrow": PROJ_ARROW, "bolt": PROJ_BOLT,
                "thrown": PROJ_THROWN, "magic_spell": PROJ_MAGIC_SPELL}

SPOT_WINDSTRIKE_CAST = 90
SPOT_WINDSTRIKE_TRAVEL = 91
SPOT_WINDSTRIKE_IMPACT = 92
SPOT_BRONZE_ARROW_TRAVEL = 10
SPOT_CAST_HEIGHT = 92
SPOT_IMPACT_HEIGHT = 124
SPOT_FAILEDSPELL_IMPACT = 85
SPOT_LAUNCH_HEIGHT = 96


def proj_end_time(cfg, distance):
    """Return the flight end time in client cycles."""
    _, _, delay, _, length_adjustment, _, step_multiplier = cfg
    return delay + length_adjustment + step_multiplier * distance


def proj_hit_delay(end_time):
    """Convert the flight end time to a hit delay in 30-cycle server ticks."""
    return 1 + end_time // 30
