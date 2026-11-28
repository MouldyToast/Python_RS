"""
proj_types.py — projectile configs, spotanim ids/heights, and the
projectile flight-time math (S3 chunk B).

[OR: engine/game/proj (ProjAnim)] PROJ_*/SPOT_* moved verbatim from
combat_core.py; proj_end_time/proj_hit_delay moved verbatim from
combat_formulas.py — reunited with the PROJ_* tuples they consume.
The SEQ_/SYNTH_ halves of combat_core's NvP placeholder-FX block stay
in combat_core (only PROJ_*/SPOT_* are chunk B).
"""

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


# Projectile configs:
PROJ_MAGIC_SPELL = (172, 124, 51, 16, -5, 64, 10)
PROJ_ARROW = (163, 146, 41, 15, 5, 11, 5)
PROJ_BOLT = (155, 146, 41, 5, 5, 11, 5)
PROJ_THROWN = (163, 146, 32, 15, 0, 11, 5)
PROJ_BY_NAME = {"arrow": PROJ_ARROW, "bolt": PROJ_BOLT,
                "thrown": PROJ_THROWN, "magic_spell": PROJ_MAGIC_SPELL}

# Spotanim ids + heights (from combat_core's NvP placeholder FX and
# ranged blocks):
SPOT_WINDSTRIKE_CAST = 90
SPOT_WINDSTRIKE_TRAVEL = 91
SPOT_WINDSTRIKE_IMPACT = 92
SPOT_BRONZE_ARROW_TRAVEL = 10
SPOT_CAST_HEIGHT = 92
SPOT_IMPACT_HEIGHT = 124
SPOT_FAILEDSPELL_IMPACT = 85
SPOT_LAUNCH_HEIGHT = 96


def proj_end_time(cfg, distance):
    """rsmod ProjAnim.calculateEndTime (engine/game/proj/ProjAnim.kt:51):
    endTime = delay + lengthAdjustment + stepMultiplier * distance,
    in client cycles (20ms). cfg = a PROJ_* 7-tuple."""
    _, _, delay, _, length_adj, _, step_mult = cfg
    return delay + length_adj + step_mult * distance


def proj_hit_delay(end_time):
    """rsmod ProjAnim.serverCycles (ProjAnim.kt:34): the hit lands
    1 + endTime // 30 server ticks after the swing (30 client cycles =
    one 600ms tick) — the PlayerAttackManager.queueRangedHit doc's
    'hitDelay, usually calculated as 1 + (clientDelay / 30)'."""
    return 1 + end_time // 30
