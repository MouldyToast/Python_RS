"""
content/skills/agility/gnome_course.py — Gnome Stronghold Agility Course.

Course data, obstacle table, geometry constants, and 8 course-specific
visual scripts.  Split from the monolithic agility_defs/agility pair
so each course is self-contained.

All loc/seq IDs verified against rev-239 osrs-dumps.
"""

from content.skills.agility.agility_defs import (
    Obstacle, Course,
    ANIM_CLIMB, ANIM_PIPE_SQUEEZE,
    BAS_LOG_BALANCE,
    DIR_N,
)
from content.skills.agility.agility_helpers import _anim, _climb_to
from engine.game.entity.util.pathing_entity_common import exact_move, telejump
from api.player.protect.forced_walk import force_walk
from engine.game.player_queue import queue_action

# ════════════════════════════════════════════════════════════════════
# Gnome Stronghold course — Zenyte gnomecourse/, 7 obstacles.
# All level 1, non-failable.  Lap total 86.5 xp (7.5*5 + 5*2 + 39).
# ════════════════════════════════════════════════════════════════════

GNOME_COURSE = Course(key="gnome", name="Gnome Stronghold Agility Course",
                      lap_xp=39.0, count=7)

GNOME_OBSTACLES = (
    Obstacle(
        key="gnome_log_balance",
        locs=(23145,),                    # gnome_log_balance1
        verb="Walk-across", level=1, xp=7.5, duration=7,
        course="gnome", index=1,
        start_msg="You walk carefully across the slippery log...",
        end_msg="...You make it safely to the other side.",
        bas_walk=BAS_LOG_BALANCE,
        script="gnome_log_balance",
    ),
    Obstacle(
        key="gnome_wall_net",
        locs=(23134,),                    # obstical_net2 (width 2)
        verb="Climb-over", level=1, xp=7.5, duration=1,
        course="gnome", index=2,
        start_msg="You climb the netting.",
        route_rel=(0, 1),                 # Zenyte: (obj.x, obj.y + 1)
        script="gnome_wall_net",
    ),
    Obstacle(
        key="gnome_tree_branch_up",
        locs=(23559,),                    # climbing_branch
        verb="Climb", level=1, xp=5.0, duration=1,
        course="gnome", index=3,
        start_msg="You climb the tree...",
        end_msg="...to the platform above.",
        script="gnome_tree_branch_up",
    ),
    Obstacle(
        key="gnome_balancing_rope",
        locs=(23557,),                    # balancing_rope
        verb="Walk-on", level=1, xp=7.5, duration=7,
        course="gnome", index=4,
        start_msg="You carefully cross the tightrope.",
        bas_walk=BAS_LOG_BALANCE,
        script="gnome_balancing_rope",
    ),
    Obstacle(
        key="gnome_tree_branch_down",
        locs=(23560,),                    # climbing_tree
        verb="Climb-down", level=1, xp=5.0, duration=1,
        course="gnome", index=5,
        end_msg="You land on the ground.",
        script="gnome_tree_branch_down",
    ),
    Obstacle(
        key="gnome_standing_net",
        locs=(23135,),                    # obstical_net3 (width 2)
        verb="Climb-over", level=1, xp=7.5, duration=1,
        course="gnome", index=6,
        start_msg="You climb the netting.",
        route_rel=(0, -1),                # Zenyte: (obj.x, obj.y - 1)
        script="gnome_standing_net",
    ),
    Obstacle(
        key="gnome_pipe",
        locs=(23138, 23139),              # obstical_pipe3_1 / _2
        verb="Squeeze-through", level=1, xp=7.5, duration=11,
        course="gnome", index=7,
        # Zenyte getRouteEvent: 23138 → (2484, 3430), 23139 → (2487, 3430).
        # Expressed relative to the clicked pipe's tile (both at z 3431):
        route_rel=(0, -1),
        script="gnome_pipe",
    ),
)

# ── Pipe script geometry (Zenyte ObstaclePipe WorldTask) ──
# Offsets from the route/start tile: crawl +3z over 90cc, +6z over 150cc,
# pop +7z.
GNOME_PIPE_HOP1 = (0, 3, 90)     # (dx, dz, client-cycles)
GNOME_PIPE_HOP2 = (0, 6, 150)
GNOME_PIPE_EXIT = (0, 7)

# ── Fixed destinations (Zenyte useStairs / addWalkSteps targets) ──
GNOME_LOG_DEST = (2474, 3429)            # walk along the log
GNOME_WALL_NET_Z, GNOME_WALL_NET_LEVEL = 3423, 1
GNOME_BRANCH_UP_DEST = (2473, 3420, 2)
GNOME_ROPE_DEST = (2483, 3420)           # tightrope walk (plane 2)
GNOME_BRANCH_DOWN_DEST = (2487, 3420, 0)
GNOME_STANDING_NET_Z = 3427              # keep player x, plane 0


# ════════════════════════════════════════════════════════════════════
# Visual scripts — gnome-course-specific obstacle sequences.
# ════════════════════════════════════════════════════════════════════

def _s_gnome_log_balance(session, ob, info):
    force_walk(session, *GNOME_LOG_DEST)


def _s_gnome_wall_net(session, ob, info):
    # Zenyte useStairs(828, (player.x, 3423, 1), 1, 2) — the climb
    # keeps the player's x (they stand at the clicked net's tile).
    x = session.cur_x
    _anim(session, ANIM_CLIMB)
    queue_action(session, 1,
                 lambda s: telejump(s, x, GNOME_WALL_NET_Z,
                                    GNOME_WALL_NET_LEVEL))


def _s_gnome_tree_branch_up(session, ob, info):
    _climb_to(session, *GNOME_BRANCH_UP_DEST)


def _s_gnome_balancing_rope(session, ob, info):
    force_walk(session, *GNOME_ROPE_DEST)


def _s_gnome_tree_branch_down(session, ob, info):
    _climb_to(session, *GNOME_BRANCH_DOWN_DEST)


def _s_gnome_standing_net(session, ob, info):
    x = session.cur_x
    _anim(session, ANIM_CLIMB)
    queue_action(session, 1,
                 lambda s: telejump(s, x, GNOME_STANDING_NET_Z, 0))


def _s_gnome_pipe(session, ob, info):
    """Zenyte ObstaclePipe WorldTask, attached-object visuals deferred.

    Origin = the start tile the runner routed us to (south mouth of
    the clicked pipe).  Zenyte's FM-at-t1 + setLocation-at-t4 pairs
    collapse into single exact_move calls (rsmod semantics — see the
    A1 patch)."""
    ox, oz = session.cur_x, session.cur_z
    _anim(session, ANIM_PIPE_SQUEEZE)

    def _hop1(s):
        dx, dz, cc = GNOME_PIPE_HOP1
        exact_move(s, s.cur_x, s.cur_z, ox + dx, oz + dz, 0, cc, DIR_N)

    def _hop2(s):
        dx, dz, cc = GNOME_PIPE_HOP2
        exact_move(s, s.cur_x, s.cur_z, ox + dx, oz + dz, 0, cc, DIR_N)

    def _exit_anim(s):
        _anim(s, ANIM_PIPE_SQUEEZE)

    def _exit_pop(s):
        dx, dz = GNOME_PIPE_EXIT
        telejump(s, ox + dx, oz + dz)

    queue_action(session, 1, _hop1)
    queue_action(session, 5, _hop2)
    queue_action(session, 8, _exit_anim)
    queue_action(session, 10, _exit_pop)


SCRIPTS = {
    "gnome_log_balance": _s_gnome_log_balance,
    "gnome_wall_net": _s_gnome_wall_net,
    "gnome_tree_branch_up": _s_gnome_tree_branch_up,
    "gnome_balancing_rope": _s_gnome_balancing_rope,
    "gnome_tree_branch_down": _s_gnome_tree_branch_down,
    "gnome_standing_net": _s_gnome_standing_net,
    "gnome_pipe": _s_gnome_pipe,
}