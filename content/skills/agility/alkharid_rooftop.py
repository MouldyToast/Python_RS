"""
content/skills/agility/alkharid_rooftop.py — Al Kharid Rooftop Course.

Course data, obstacle table, and 3 course-specific visual scripts
(cable, zipline, tropical_tree).

Loc IDs verified: 11633 11634 14398 14399 14402 14403 14404 14409.
"""

from content.skills.agility.agility_defs import (
    Obstacle, Course,
    ANIM_CLIMB, ANIM_JUMP_DOWN, ANIM_LAND, ANIM_ROPESWING, ANIM_RUNNING,
    ANIM_ZIPLINE_BITE, ANIM_ZIPLINE_SLIDE,
    ANIM_HANDHOLDS_MID_REV, ANIM_HANDHOLDS_LAST_REV,
    ANIM_JUMP_UP,
    BAS_LOG_BALANCE,
    DIR_E, DIR_N,
)
from content.skills.agility.agility_helpers import _anim
from engine.game.entity.util.pathing_entity_common import exact_move, telejump
from api.player.protect.forced_walk import force_walk
from engine.game.player_queue import queue_action

# ════════════════════════════════════════════════════════════════════
# Al Kharid rooftop course — Zenyte alkharidrooftop/, 8 obstacles.
# Level 20 (wiki-confirmed), non-failable in Zenyte (wiki: tightrope 1
# and zip line CAN fail — deferred until fail mechanics implemented).
# XP from wiki (Zenyte values ~83% of correct: 180 vs 216).
# ════════════════════════════════════════════════════════════════════

ALKHARID_COURSE = Course(
    key="alkharid", name="Al Kharid Rooftop Course",
    lap_xp=0.0, count=8,
    mark_locations=((3275, 3186, 3), (3267, 3170, 3),
                    (3290, 3162, 3), (3317, 3161, 1),
                    (3317, 3177, 2), (3303, 3189, 3)),
    mark_rarity=40, mark_threshold=20,
)

ALKHARID_OBSTACLES = (
    # ── 1. Rough wall (ground → rooftop) ──
    Obstacle(
        key="alkharid_rough_wall", locs=(11633,),  # rooftops_kharid_wallclimb
        verb="Climb", level=20, xp=12.0, duration=1,
        course="alkharid", index=1,
        script="simple_teleport",
        p={"anim": ANIM_CLIMB, "dest": (3273, 3192, 3)},
    ),
    # ── 2. First tightrope (south, failable in real OSRS — deferred) ──
    Obstacle(
        key="alkharid_tightrope_1", locs=(14398,),  # rooftops_kharid_tightrope_1
        verb="Cross", level=20, xp=36.0, duration=11,
        course="alkharid", index=2,
        route_abs=(3272, 3182),
        bas_walk=BAS_LOG_BALANCE,
        script="bas_walk",
        p={"axis": "z", "split": 3182,
           "dest_fwd": (3272, 3172), "dest_back": (3272, 3172)},
    ),
    # ── 3. Cable (run-up + rope swing east) ──
    Obstacle(
        key="alkharid_cable", locs=(14402,),  # rooftops_kharid_rope_swing
        verb="Swing-across", level=20, xp=48.0, duration=9,
        course="alkharid", index=3,
        route_abs=(3266, 3166),
        script="cable",
        p={"runup_dx": 3,
           "mid": (3269, 3166), "end": (3284, 3166)},
    ),
    # ── 4. Zip line (teeth grip slide east, failable — deferred) ──
    Obstacle(
        key="alkharid_zipline", locs=(14403,),  # rooftops_kharid_slide_side
        verb="Teeth-grip", level=20, xp=48.0, duration=14,
        course="alkharid", index=4,
        route_abs=(3301, 3163),
        script="zipline",
        p={"start": (3303, 3163, 1),
           "end": (3314, 3163, 1),
           "walk_end": (3315, 3163)},
    ),
    # ── 5. Tropical tree (FM + hang + swing north, plane 1 → 2) ──
    Obstacle(
        key="alkharid_tropical_tree", locs=(14404,),  # rooftops_kharid_bamboo_tree_top
        verb="Swing-across", level=20, xp=12.0, duration=9,
        course="alkharid", index=5,
        route_abs=(3318, 3165),
        script="tropical_tree",
        p={"tree": (3318, 3170, 1),
           "end": (3317, 3174, 2)},
    ),
    # ── 6. Rooftop beams (simple climb up) ──
    Obstacle(
        key="alkharid_rooftop_beams", locs=(11634,),  # rooftops_kharid_wallclimb_2
        verb="Climb", level=20, xp=6.0, duration=1,
        course="alkharid", index=6,
        script="simple_teleport",
        p={"anim": ANIM_CLIMB, "dest": (3316, 3180, 3)},
    ),
    # ── 7. Second tightrope (west) ──
    Obstacle(
        key="alkharid_tightrope_2", locs=(14409,),  # rooftops_kharid_tightrope_4
        verb="Cross", level=20, xp=18.0, duration=13,
        course="alkharid", index=7,
        route_abs=(3314, 3186),
        bas_walk=BAS_LOG_BALANCE,
        script="bas_walk",
        p={"axis": "x", "split": 3314,
           "dest_fwd": (3302, 3186), "dest_back": (3302, 3186)},
    ),
    # ── 8. Gap (jump down to ground, course finish) ──
    Obstacle(
        key="alkharid_gap", locs=(14399,),  # rooftops_kharid_leapdown
        verb="Jump", level=20, xp=36.0, duration=1,
        course="alkharid", index=8,
        route_abs=(3300, 3192),
        script="rooftop_leap",
        p={"end": (3299, 3194, 0)},
    ),
)


# ════════════════════════════════════════════════════════════════════
# Visual scripts — Al Kharid-specific obstacle sequences.
# ════════════════════════════════════════════════════════════════════

def _s_cable(session, ob, info):
    """Cable swing — run-up east + rope swing across.
    Al Kharid obstacle 3.  Zenyte Cable.java: addWalkSteps → run-up
    anim (1995) + short FM east → ropeswing anim (751) + tele + long FM.
    p-dict: runup_dx, mid, end."""
    p = ob.p
    sx, sz = session.cur_x, session.cur_z

    def _runup(s):
        _anim(s, ANIM_RUNNING)
        sx2, sz2 = s.cur_x, s.cur_z
        exact_move(s, sx2, sz2, sx2 + p["runup_dx"], sz2, 0, 30, DIR_E)

    def _swing(s):
        mid = p["mid"]
        end = p["end"]
        _anim(s, ANIM_ROPESWING)
        telejump(s, mid[0], mid[1])
        exact_move(s, mid[0], mid[1], end[0], end[1], 0, 60, DIR_E)

    def _land(s):
        end = p["end"]
        telejump(s, end[0], end[1])

    queue_action(session, 2, _runup)
    queue_action(session, 3, _swing)
    queue_action(session, 4, _land)


def _s_zipline(session, ob, info):
    """Zip line — jump down + teeth grip + slide east + walk off.
    Al Kharid obstacle 4.  Zenyte ZipLine.java: anim 2586 → tele to
    start + anim 1601 → anim 1602 + FM(cc300) → tele to end → walk 1.
    p-dict: start, end, walk_end."""
    p = ob.p
    start = p["start"]
    end = p["end"]
    walk = p["walk_end"]

    _anim(session, ANIM_JUMP_DOWN)

    def _grip(s):
        telejump(s, start[0], start[1], start[2] if len(start) > 2 else None)
        _anim(s, ANIM_ZIPLINE_BITE)

    def _slide(s):
        _anim(s, ANIM_ZIPLINE_SLIDE)
        exact_move(s, start[0], start[1], end[0], end[1], 0, 300, DIR_E)

    def _stop(s):
        _anim(s, -1)
        telejump(s, end[0], end[1], end[2] if len(end) > 2 else None)

    def _walk_off(s):
        force_walk(s, walk[0], walk[1])

    queue_action(session, 1, _grip)
    queue_action(session, 2, _slide)
    queue_action(session, 12, _stop)
    queue_action(session, 13, _walk_off)


def _s_tropical_tree(session, ob, info):
    """Tropical tree swing — jump to midpoint + pull-up + swing + land.
    Al Kharid obstacle 5.  Corrected from packet capture:
      t+0: jump from start to mid (1 tile south of tree), seq 2583,
           exactmove cc 35/49 angle N.
      t+2: pull-up mid→tree, seq 1122, exactmove cc 34/42 angle E.
      t+4: swing tree→end, seq 1124, exactmove cc 34/52 angle N.
      t+6: land on level 2, seq 2588.
    Phases are 2 ticks apart, not 1.
    p-dict: tree = (x, z [, level]), end = (x, z [, level])."""
    p = ob.p
    tree = p["tree"]
    end = p["end"]
    sx, sz = session.cur_x, session.cur_z
    mid_x, mid_z = tree[0], tree[1] - 1  # one tile south of tree

    # Phase 1 (t+0): jump north from start to midpoint
    _anim(session, ANIM_JUMP_UP)
    exact_move(session, sx, sz, mid_x, mid_z, 35, 49, DIR_N)

    # Phase 2 (t+2): pull-up from midpoint onto tree
    def _hang(s):
        _anim(s, ANIM_HANDHOLDS_MID_REV)
        exact_move(s, mid_x, mid_z, tree[0], tree[1], 34, 42, DIR_E)

    # Phase 3 (t+4): swing from tree to end
    def _swing(s):
        _anim(s, ANIM_HANDHOLDS_LAST_REV)
        exact_move(s, tree[0], tree[1], end[0], end[1], 34, 52, DIR_N)

    # Phase 4 (t+6): drop to level 2
    def _land(s):
        _anim(s, ANIM_LAND)
        telejump(s, end[0], end[1], end[2] if len(end) > 2 else None)

    queue_action(session, 2, _hang)
    queue_action(session, 4, _swing)
    queue_action(session, 6, _land)


SCRIPTS = {
    "cable": _s_cable,
    "zipline": _s_zipline,
    "tropical_tree": _s_tropical_tree,
}