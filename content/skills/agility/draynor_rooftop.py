"""
content/skills/agility/draynor_rooftop.py — Draynor Village Rooftop Course.

Course data and obstacle table.  All scripts are generic (simple_teleport,
bas_walk, rooftop_wall, rooftop_leap, rooftop_descent) — no SCRIPTS dict.

All loc IDs verified: 11404 11405 11406 11430 11630 11631 11632.
"""

from content.skills.agility.agility_defs import (
    Obstacle, Course,
    ANIM_CLIMB, ANIM_SIDESTEP_IN_L,
    BAS_LOG_BALANCE,
    BAS_SIDESTEP_L_READY, BAS_SIDESTEP_L_WALK,
)

# ════════════════════════════════════════════════════════════════════
# Draynor Village rooftop course — Zenyte draynorrooftop/, 7 obstacles.
# All level 10, non-failable.  Total obstacle xp 121.0 (no lap bonus).
# ════════════════════════════════════════════════════════════════════

DRAYNOR_COURSE = Course(
    key="draynor", name="Draynor Village Rooftop Course",
    lap_xp=0.0, count=7,
    mark_locations=((3101, 3278, 3), (3091, 3275, 3),
                    (3093, 3266, 3), (3098, 3259, 3)),
    mark_rarity=40, mark_threshold=10,
)

DRAYNOR_OBSTACLES = (
    # ── 1. Rough wall (ground → rooftop) ──
    Obstacle(
        key="draynor_rough_wall", locs=(11404,),  # rooftops_draynor_wallclimb
        verb="Climb", level=10, xp=5.0, duration=1,
        course="draynor", index=1,
        script="simple_teleport",
        p={"anim": ANIM_CLIMB, "dest": (3102, 3279, 3)},
    ),
    # ── 2. First tightrope (east → west) ──
    Obstacle(
        key="draynor_tightrope_1", locs=(11405,),  # rooftops_draynor_tightrope_1
        verb="Cross", level=10, xp=8.0, duration=10,
        course="draynor", index=2,
        route_abs=(3099, 3277),
        bas_walk=BAS_LOG_BALANCE,
        script="bas_walk",
        p={"axis": "x", "split": 3099,
           "dest_fwd": (3090, 3277), "dest_back": (3090, 3277)},
    ),
    # ── 3. Second tightrope (north → south, slight diagonal) ──
    Obstacle(
        key="draynor_tightrope_2", locs=(11406,),  # rooftops_draynor_tightrope_2
        verb="Cross", level=10, xp=8.0, duration=10,
        course="draynor", index=3,
        route_abs=(3091, 3276),
        bas_walk=BAS_LOG_BALANCE,
        script="bas_walk",
        p={"axis": "z", "split": 3276,
           "dest_fwd": (3092, 3267), "dest_back": (3092, 3267)},
    ),
    # ── 4. Narrow wall (sidestep balance south-west) ──
    Obstacle(
        key="draynor_narrow_wall", locs=(11430,),  # rooftops_draynor_wallcrossing
        verb="Balance", level=10, xp=7.0, duration=5,
        course="draynor", index=4,
        route_abs=(3089, 3265),
        bas_full=(BAS_SIDESTEP_L_READY, BAS_SIDESTEP_L_READY,
                  BAS_SIDESTEP_L_WALK, BAS_SIDESTEP_L_WALK,
                  BAS_SIDESTEP_L_WALK, BAS_SIDESTEP_L_WALK, -1),
        script="bas_walk",
        p={"axis": "z", "split": 3265,
           "dest_fwd": (3088, 3261), "dest_back": (3088, 3261),
           "waypoints_fwd": [(3089, 3264), (3089, 3263),
                             (3089, 3262), (3088, 3261)],
           "start_anim_fwd": ANIM_SIDESTEP_IN_L},
    ),
    # ── 5. Wall (jump-up scramble south) ──
    Obstacle(
        key="draynor_wall", locs=(11630,),  # rooftops_draynor_wallscramble
        verb="Jump-up", level=10, xp=10.0, duration=3,
        course="draynor", index=5,
        route_abs=(3088, 3257),
        script="rooftop_wall",
        p={"mid": (3088, 3256), "end": (3088, 3255)},
    ),
    # ── 6. Gap (leap across to next building) ──
    Obstacle(
        key="draynor_gap", locs=(11631,),  # rooftops_draynor_leapdown
        verb="Jump", level=10, xp=4.0, duration=1,
        course="draynor", index=6,
        route_abs=(3094, 3255),
        script="rooftop_leap",
        p={"end": (3096, 3256, 3)},
    ),
    # ── 7. Crate (two-phase jump-down to ground, course finish) ──
    Obstacle(
        key="draynor_crate", locs=(11632,),  # rooftops_draynor_crate
        verb="Climb-down", level=10, xp=79.0, duration=5,
        course="draynor", index=7,
        route_abs=(3101, 3261),
        script="rooftop_descent",
        p={"phases": [(3102, 3261, 1), (3103, 3261, 0)]},
    ),
)