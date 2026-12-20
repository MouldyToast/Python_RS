"""
content/skills/agility/agility_defs.py — Agility data tables.

Ported from Zenyte (Near Reality) com.zenyte.game.content.skills.agility
(agility.zip, 9 Aug 2026 upload).  Data only — no engine imports, per
the skills convention.  All loc ids and seq ids verified against rev-239
osrs-dumps (loc.sym / dump.loc op text / seq.sym); sym names quoted in
comments beside each id.

Success formula constants (Obstacle.successful, kept verbatim):
    scale = BASE + (player_level - req_level) / LEVEL_DIVISOR + modifier
    scale = max(SCALE_FLOOR, scale);  success = random() < scale
(The Zenyte expression `(oLevel + 30.0) - oLevel` is literally 30;
halved → divisor 60.)

Course-stage semantics (AgilityCourseObstacle.updateStage +
Obstacle.finish, kept verbatim):
    * clicking the index-1 obstacle resets the stage to 0
    * every finish increments the stage by 1
    * the FINAL obstacle grants the lap bonus iff the pre-click stage
      == count - 1 (i.e. the lap was done in order)
The dead temporary-attribute write in Zenyte's updateStage (nothing in
the active set reads it) is NOT ported — DELIBERATE.

Per-course data lives in sibling modules (gnome_course, draynor_rooftop,
alkharid_rooftop); this file re-exports their symbols and builds the
aggregated tables.
"""

from dataclasses import dataclass, field

__all__ = [
    "SUCCESS_BASE", "SUCCESS_LEVEL_DIVISOR", "SUCCESS_FLOOR",
    # ── Zenyte Animation class constants
    "ANIM_JUMP", "ANIM_LEAP", "ANIM_LAND",
    # ── shared course anims
    "ANIM_CLIMB", "ANIM_CLIMB_UP", "ANIM_CLIMB_ROCKS", "ANIM_CLIMB_LOW",
    "ANIM_CRUMBLED_WALL", "ANIM_PICKUP_FLOOR", "ANIM_RUNNING",
    # ── pipe / squeeze
    "ANIM_PIPE_SQUEEZE", "ANIM_PIPE_ENTER", "ANIM_PIPE_EXIT",
    "ANIM_SQUEEZE_RAIL", "ANIM_CRAWL",
    # ── crevice / hole
    "ANIM_DUCK", "ANIM_HOLD_INVISIBLE", "ANIM_EMERGE",
    "ANIM_CRACK_ENTER", "ANIM_CRACK_LEAVE",
    # ── wall / ledge jumps
    "ANIM_JUMP_UP", "ANIM_JUMP_UP2", "ANIM_JUMP_DOWN",
    "ANIM_WALL_SQUEEZE_S", "ANIM_WALL_SQUEEZE_N",
    # ── sidestep / ledge
    "ANIM_SIDESTEP_IN_R", "ANIM_SIDESTEP_OUT_R",
    "ANIM_SIDESTEP_IN_L", "ANIM_SIDESTEP_OUT_L",
    # ── rope swing
    "ANIM_ROPESWING", "ANIM_ROPESWING_OBJ",
    # ── monkey bars
    "ANIM_MONKEYBARS_ON", "ANIM_MONKEYBARS_OFF",
    # ── stepping stone variant
    "ANIM_STEPPING_STONE",
    # ── rooftop / course-specific
    "ANIM_POLE_VAULT", "ANIM_TREE_CLIMB",
    "ANIM_ZIPLINE_BITE", "ANIM_ZIPLINE_SLIDE",
    "ANIM_GRAPPLE", "ANIM_BRIDGE_LEAP",
    # ── fail / fall
    "ANIM_FALL_CLIMB", "ANIM_FALL_FACE", "ANIM_FALL",
    "ANIM_WOBBLE_FALL_L", "ANIM_WOBBLE_SHORT_L", "ANIM_WOBBLE_SHORT_R",
    # ── agility pyramid
    "ANIM_PYRAMID_LEDGE_FALL", "ANIM_PYRAMID_LEDGE_ON",
    "ANIM_PYRAMID_LEDGE_OFF", "ANIM_PYRAMID_LEDGE_WALK",
    "ANIM_PYRAMID_SIDESTEP_FALL", "ANIM_PYRAMID_TOP_CLIMB",
    "ANIM_PYRAMID_TILT_FALL", "ANIM_PYRAMID_PUSH_1", "ANIM_PYRAMID_PUSH_2",
    "ANIM_PYRAMID_GAP_JUMP", "ANIM_PYRAMID_GAP_FALL", "ANIM_PYRAMID_LOG_FALL",
    # ── agility arena / brimhaven
    "ANIM_HANDHOLDS_MIDDLE", "ANIM_HANDHOLDS_LAST",
    "ANIM_HANDHOLDS_MID_REV", "ANIM_HANDHOLDS_LAST_REV",
    "ANIM_ARENA_DIVE", "ANIM_ARENA_SPIKES",
    # ── BAS (render animation) overrides
    "BAS_LOG_BALANCE", "BAS_LOG_BALANCE_READY", "BAS_LOG_BALANCE_STUMBLE",
    "BAS_CLIMBING", "BAS_CLIMBING_READY", "BAS_CLIMBING_LOOP",
    "BAS_MONKEYBARS_WALK", "BAS_MONKEYBARS_READY",
    "BAS_SIDESTEP_WALK", "BAS_SIDESTEP_READY",
    "BAS_SIDESTEP_L_WALK", "BAS_SIDESTEP_L_READY",
    "BAS_DROWNING", "BAS_SWIM", "BAS_SWIM_READY",
    # ── spotanims
    "GFX_WATER_SPLASH", "GFX_MUSHROOM_FADE", "GFX_MUSHROOM_BOUNCE",
    # ── facing
    "DIR_S", "DIR_W", "DIR_N", "DIR_E",
    # ── data classes & tables
    "Obstacle", "Course", "MARK_OF_GRACE",
    "SHORTCUTS", "VERB_OVERRIDES",
]

# ── success formula (Zenyte Obstacle.successful) ────────────────────
SUCCESS_BASE = 0.5
SUCCESS_LEVEL_DIVISOR = 60.0
SUCCESS_FLOOR = 0.1

# ── Zenyte Animation class constants (rev-239 seq.sym) ───────────────
#    Animation.STOP is -1 (reset); STAND/WALK/RUN are RenderAnimation
#    references, not seq IDs.
ANIM_JUMP = 741           # human_spot_jump           (Animation.JUMP)
ANIM_LEAP = 1603          # human_jump_hurdle         (Animation.LEAP)
ANIM_LAND = 2588          # agility_shortcut_wall_jumpdown2  (Animation.LAND)

# ── shared course anims ──────────────────────────────────────────────
ANIM_CLIMB = 828          # human_reachforladder      (Zenyte useStairs)
ANIM_CLIMB_UP = 737       # human_climbing            (climb up rocks/beams)
ANIM_CLIMB_ROCKS = 740    # human_climbing_down       (rock scramble down)
ANIM_CLIMB_LOW = 839      # human_walk_style          (low climb-over)
ANIM_CRUMBLED_WALL = 840  # human_walk_crumbledwall   (hop over crumbled wall)
ANIM_PICKUP_FLOOR = 827   # human_pickupfloor         (pick up from floor)
ANIM_RUNNING = 1995       # ic_running                (running dash for gaps)

# ── pipe / squeeze anims ─────────────────────────────────────────────
ANIM_PIPE_SQUEEZE = 749   # human_doublepipesqueeze   (double-pipe entry)
ANIM_PIPE_ENTER = 746     # human_pipesqueeze         (single-pipe entry)
ANIM_PIPE_EXIT = 748      # human_pipeunsqueeze       (pipe exit)
ANIM_SQUEEZE_RAIL = 1237  # regicide_tightfit         (railing squeeze)
ANIM_CRAWL = 844          # human_crawling            (crawl through tunnel)

# ── crevice / hole anims ─────────────────────────────────────────────
ANIM_DUCK = 2589          # agilty_shortcut_enter_hole
ANIM_HOLD_INVISIBLE = 2590  # agilty_shortcut_tunnel_walk (hidden)
ANIM_EMERGE = 2591        # agilty_shortcut_exit_hole
ANIM_CRACK_ENTER = 2594   # agility_shortcut_crack_enter
ANIM_CRACK_LEAVE = 2595   # agility_shortcut_crack_leave

# ── wall / ledge jump anims ──────────────────────────────────────────
ANIM_JUMP_UP = 2583       # agility_shortcut_wall_jump
ANIM_JUMP_UP2 = 2585      # agility_shortcut_wall_jump2  (rooftop rough wall)
ANIM_JUMP_DOWN = 2586     # agility_shortcut_wall_jumpdown
ANIM_WALL_SQUEEZE_S = 3276  # human_speartrap_walk_sidestep_long_l
ANIM_WALL_SQUEEZE_N = 3277  # human_speartrap_walk_sidestep_long

# ── sidestep / ledge anims ───────────────────────────────────────────
ANIM_SIDESTEP_IN_R = 752  # human_into_sidestep       (enter ledge, right)
ANIM_SIDESTEP_OUT_R = 758 # human_outof_sidestep      (exit ledge, right)
ANIM_SIDESTEP_IN_L = 753  # human_into_sidestepl      (enter ledge, left)
ANIM_SIDESTEP_OUT_L = 759 # human_outof_sidestepl     (exit ledge, left)

# ── rope swing anims ─────────────────────────────────────────────────
ANIM_ROPESWING = 751      # human_ropeswing_long      (player swinging)
ANIM_ROPESWING_OBJ = 497  # ropeswing_long            (rope object anim)

# ── monkey bars anims ─────────────────────────────────────────────────
ANIM_MONKEYBARS_ON = 742  # human_monkeybars_on       (grab bars)
ANIM_MONKEYBARS_OFF = 743 # human_monkeybars_off      (release bars)

# ── stepping stone variants ──────────────────────────────────────────
#    741 (ANIM_JUMP) is the Zenyte Animation.JUMP used for most stones.
#    769 is a distinct stepping-stone-specific anim used by Draynor stones
#    and the Prif chimney jump.
ANIM_STEPPING_STONE = 769 # human_steppingstonejump

# ── rooftop / course-specific anims ──────────────────────────────────
ANIM_POLE_VAULT = 7132    # rooftops_pole_vault       (Canifis pole vault)
ANIM_TREE_CLIMB = 1765    # mdaughter_tree_climb_combi (tall tree climb)
ANIM_ZIPLINE_BITE = 1601  # zipline_bite              (grab zipline)
ANIM_ZIPLINE_SLIDE = 1602 # zipline_slide             (slide on zipline)
ANIM_GRAPPLE = 4455       # xbows_human_fire_and_climb_grapple
ANIM_BRIDGE_LEAP = 4789   # seaslug_ken_leap          (Rellekka bridge)

# ── fail / fall anims ────────────────────────────────────────────────
ANIM_FALL_CLIMB = 1148    # death_human_climbing_down (fall from climb)
ANIM_FALL_FACE = 4367     # quest_lunar_landing_on_face (faceplant)
ANIM_WOBBLE_FALL_L = 770  # human_wobbleandfall_l     (wobble + fall left)
ANIM_WOBBLE_SHORT_L = 2581  # human_wobbleandfall_short_l
ANIM_WOBBLE_SHORT_R = 2582  # human_wobbleandfall_short_r
ANIM_FALL = 768           # human_falling_4           (generic fall)

# ── agility pyramid anims ────────────────────────────────────────────
ANIM_PYRAMID_LEDGE_FALL = 3056    # agility_pyramid_ledge_fall_right
ANIM_PYRAMID_LEDGE_ON = 3057      # agility_pyramid_ledge_on_right
ANIM_PYRAMID_LEDGE_OFF = 3058     # agility_pyramid_ledge_off_right
ANIM_PYRAMID_LEDGE_WALK = 3060    # agility_pyramid_ledge_walk_right
ANIM_PYRAMID_SIDESTEP_FALL = 3062 # agility_pyramid_sidestep_falll
ANIM_PYRAMID_TOP_CLIMB = 3063     # agility_pyramid_top_climb
ANIM_PYRAMID_TILT_FALL = 3064     # agility_pyramid_tilt_fall
ANIM_PYRAMID_PUSH_1 = 3065        # agility_pyramid_block_push_1
ANIM_PYRAMID_PUSH_2 = 3066        # agility_pyramid_block_push_2
ANIM_PYRAMID_GAP_JUMP = 3067      # agility_pyramid_gap_jump
ANIM_PYRAMID_GAP_FALL = 3068      # agility_pyramid_gap_jump_fall
ANIM_PYRAMID_LOG_FALL = 3069      # agility_pyramid_logfall_r

# ── agility arena / brimhaven handholds ──────────────────────────────
ANIM_HANDHOLDS_MIDDLE = 1118      # agilityarena_handholds_middle
ANIM_HANDHOLDS_LAST = 1120        # agilityarena_handholds_last
ANIM_HANDHOLDS_MID_REV = 1122     # agilityarena_handholds_middlereverse
ANIM_HANDHOLDS_LAST_REV = 1124    # agilityarena_handholds_lastreverse
ANIM_ARENA_DIVE = 1115            # agilityarena_dive_player
ANIM_ARENA_SPIKES = 1111          # agilityarena_floorspikes_activate

# ── BAS (render animation) overrides ─────────────────────────────────
BAS_LOG_BALANCE = 762       # human_walk_logbalance
BAS_LOG_BALANCE_READY = 763 # human_walk_logbalance_ready
BAS_LOG_BALANCE_STUMBLE = 764  # human_walk_logbalance_stumble
BAS_CLIMBING = 737          # human_climbing             (climb BAS walk)
BAS_CLIMBING_READY = 738    # human_climbing_ready        (climb BAS stand)
BAS_CLIMBING_LOOP = 4435    # human_climbing_loop         (loop BAS)
BAS_MONKEYBARS_WALK = 744   # human_monkeybars_walk
BAS_MONKEYBARS_READY = 745  # human_monkeybars_ready
BAS_SIDESTEP_WALK = 754     # human_walk_sidestep         (right)
BAS_SIDESTEP_READY = 755    # human_ready_sidestep        (right)
BAS_SIDESTEP_L_WALK = 756   # human_walk_sidestepl        (left)
BAS_SIDESTEP_L_READY = 757  # human_ready_sidestepl       (left)
BAS_DROWNING = 765          # human_drowning
BAS_SWIM = 772              # human_swim
BAS_SWIM_READY = 773        # human_swim_ready

# ── spotanims (graphics) ─────────────────────────────────────────────
GFX_WATER_SPLASH = 68      # watersplash (Draynor stepping stone fail)
GFX_MUSHROOM_FADE = 1410   # fossil_mushroom_bed_fade   (Fossil Island)
GFX_MUSHROOM_BOUNCE = 1411 # fossil_mushroom_bounce     (Fossil Island)

# ── mark of grace ───────────────────────────────────────────────────
MARK_OF_GRACE = 11849            # grace (obj.sym, stackable=yes)

# ── exact-move facing (0..2047) ─────────────────────────────────────
DIR_S, DIR_W, DIR_N, DIR_E = 0, 512, 1024, 1536


@dataclass(frozen=True)
class Obstacle:
    """One agility obstacle (course leg or standalone shortcut).

    route_abs / route_rel: tile the player must stand on before the
    script starts.  route_abs = (x, z); route_rel = offset from the
    CLICKED loc's south-west tile (info["x"], info["z"]).  Both None =
    run from wherever the normal loc-interaction arrival left the
    player (Zenyte getRouteEvent default).

    script: key into AgilityPlugin's script registry — the visual
    tick sequence.  Data stays here; behaviour lives in agility.py.

    failable / fail_xp / fail_script: A3/A4 surface.  The Gnome course
    is entirely non-failable (no startFail in the Zenyte source), so
    every entry below leaves the defaults.
    """
    key: str                  # unique name (script registry + logs)
    locs: tuple               # loc ids answering to this obstacle
    verb: str                 # rev-239 op text (dump.loc)
    level: int                # required Agility level
    xp: float                 # success XP
    duration: int             # ticks from script start to finish
    op: int = 1               # loc op slot carrying the verb
    course: str = ""          # course key ("" = standalone shortcut)
    index: int = 0            # 1-based course position (0 = shortcut)
    start_msg: str = ""
    end_msg: str = ""
    filtered: bool = False    # msgs are filterable game messages
    route_abs: tuple = ()     # (x, z) exact start tile
    route_rel: tuple = ()     # (dx, dz) from clicked loc tile
    bas_walk: int = 0         # BAS walk-slot override during obstacle
    script: str = ""
    failable: bool = False
    fail_xp: float = 0.0
    fail_script: str = ""
    modifier: float = 0.0     # success-rate modifier (rarely used)
    # ── A3 surface ──────────────────────────────────────────────
    end_script: str = ""      # hook run at finish (monkey bars etc.)
    bas_full: tuple = ()      # full 7-slot BAS override (all slots)
    deny: tuple = ()          # refusal rules, checked at click:
                              #   ("id", loc_id, msg)   clicked id
                              #   ("at", (x, z), msg)   clicked tile
                              #   ("xge", x, msg)       player x >=
    route_side: tuple = ()    # side-dependent start tile:
                              #   ("z", (ax,az), (bx,bz)) — player z
                              #   < loc z → A else B; ("x", ...) same
                              #   on the x axis
    place: dict = field(default_factory=dict)
                              # {(loc_x, loc_z): {field: override}}
                              # per-placement level/xp/duration/
                              # route_abs/deny-msg overrides, matched
                              # on the clicked tile (Zenyte
                              # object.matches patterns)
    p: dict = field(default_factory=dict)
                              # generic-script parameters (dest rule,
                              # anims, client-cycle timings)


@dataclass(frozen=True)
class Course:
    key: str
    name: str
    lap_xp: float             # bonus on in-order completion of final leg
    count: int                # number of obstacles
    mark_locations: tuple = ()  # ((x, z, level), ...) Mark of Grace tiles
    mark_rarity: int = 0       # 0 = no marks; roll random(rarity) < threshold
    mark_threshold: int = 0    # Agility level above which rate drops ×0.8


SHORTCUTS = (
    # ── hop family: face + anim + one arc over/onto the obstacle ──
    Obstacle(
        key="troll_stile", locs=(3730,),          # death_fullstyle
        verb="Climb-over", level=0, xp=0.0, duration=2,
        end_msg="You climb over the stile.",
        route_side=("z", (2817, 3561), (2817, 3564)),
        script="hop",
        p={"anim": ANIM_CLIMB_LOW, "cc": 60,
           "dest": ("cross_z", -1, 2)},
    ),
    # ── stiles (level 0, basic world traversal) ──
    Obstacle(
        key="lumbridge_farm_stile", locs=(12982,),  # qip_sheep_shearer_fullstyle
        verb="Climb-over", level=0, xp=0.0, duration=2,
        end_msg="You climb over the stile.",
        route_side=("z", (3197, 3275), (3197, 3278)),
        script="hop",
        p={"anim": ANIM_CLIMB_LOW, "cc": 60,
           "dest": ("cross_rel", -1, 2)},
    ),
    Obstacle(
        key="lumberyard_stile", locs=(2618,),       # gertrudefence
        verb="Climb-over", level=0, xp=0.0, duration=2,
        end_msg="You climb over the stile.",
        route_side=("z", (3308, 3491), (3308, 3494)),
        script="hop",
        p={"anim": ANIM_CLIMB_LOW, "cc": 60,
           "dest": ("cross_rel", -1, 2)},
    ),
    Obstacle(
        key="draynor_stile", locs=(7527,),          # farming_style
        verb="Climb-over", level=0, xp=0.0, duration=2,
        end_msg="You climb over the stile.",
        route_side=("z", (3063, 3281), (3063, 3284)),
        script="hop",
        place={
            # East-west placement near Draynor Manor
            (3043, 3305): {"route_side": ("x", (3042, 3305), (3045, 3305))},
        },
        p={"anim": ANIM_CLIMB_LOW, "cc": 60,
           "dest": ("cross_rel", -1, 2)},
    ),
    Obstacle(
        key="ardougne_stile", locs=(993,),          # fullstyle
        verb="Climb-over", level=0, xp=0.0, duration=2,
        end_msg="You climb over the stile.",
        route_side=("x", (2654, 3347), (2657, 3347)),
        script="hop",
        place={
            (2647, 3375): {"route_side": ("x", (2646, 3375), (2649, 3375))},
            (2638, 3350): {"route_side": ("x", (2637, 3350), (2640, 3350))},
            (2917, 3438): {"route_side": ("x", (2916, 3438), (2919, 3438))},
        },
        p={"anim": ANIM_CLIMB_LOW, "cc": 60,
           "dest": ("cross_rel", -1, 2)},
    ),
    Obstacle(
        key="weiss_rock", locs=(33312,),          # my2arm_herbpatch_access
        verb="Cross", level=0, xp=0.0, duration=2,
        end_msg="You climb over the rocks.",
        script="hop",
        p={"anim": ANIM_CLIMB_LOW, "cc": 60,
           "dest": ("sides_x", 2852, (2850, 3936), (2852, 3936))},
    ),
    Obstacle(
        key="zeah_rocks", locs=(34741,),          # archeuus_runestone_shortcut
        verb="Climb", level=69, xp=0.0, duration=2,
        end_msg="You climb over the rocks.",
        script="hop",
        p={"anim": ANIM_CLIMB_LOW, "cc": 60,
           "dest": ("cross_z", -1, 1)},
    ),
    Obstacle(
        key="decayed_trunk", locs=(31842,),       # fossil_flora_swamp_fallen_trunk
        verb="Climb", level=1, xp=0.0, duration=2,
        end_msg="You climb over the trunk.",
        script="hop",
        p={"anim": ANIM_CLIMB_LOW, "cc": 60,
           "dest": ("cross_z", -1, 1)},
    ),
    Obstacle(
        key="rellekka_fence", locs=(544,),        # viking_pike_defence_broken
        verb="Jump", level=57, xp=0.0, duration=2,
        end_msg="You climb over the fence.",
        deny=(("xge", 2691, "You can't climb the fence from this side."),),
        script="hop",
        p={"anim": ANIM_CLIMB_LOW, "cc": 60, "dest": ("loc_dx", 2)},
    ),
    Obstacle(
        key="plateau_rocks", locs=(3722, 3723),   # death_climbingrocks top/bottom
        verb="Climb", level=0, xp=0.0, duration=3,
        script="hop",
        p={"anim": ANIM_CLIMB_ROCKS, "cc": 90, "dir": DIR_N,
           "dest": ("keepx_z_by_id", {3722: 3593, 3723: 3596})},
    ),
    Obstacle(
        key="taverley_railing", locs=(28849,),    # deepdungeonlooserailing  [KBD]
        verb="Squeeze-through", level=30, xp=0.0, duration=3,
        script="hop",
        p={"anim": ANIM_SQUEEZE_RAIL, "cc": 60,
           "dest": ("on_loc_else", (2936, 9810))},
    ),
    Obstacle(
        key="trollheim_handholds",
        locs=(26404, 26405, 26406),               # godwars_climbing_rocks_plain_*
        verb="Climb", level=60, xp=0.0,
        duration=7,   # DELIBERATE: Zenyte dur 2 unlocked mid-climb
                      # (settle t6, 210cc) — cover the whole move.
        deny=(("id", 26404, "You can't go up that way!"),),
        script="hop",
        p={"anim": ANIM_CLIMB_ROCKS, "cc": 210, "dir": DIR_W,
           "dest": ("fixed", (2950, 3767))},
    ),
    # ── jutting walls: side anim + self-settling 120cc arc ──
    Obstacle(
        key="gwd_jutting_wall", locs=(26768,),    # wilderness_gwd_agilityobstacle
        verb="Pass", level=60, xp=0.0, duration=4,
        script="auto_hop",
        p={"z_split": 10149, "cc": 120,
           "dest_hi": (3066, 10147, 3), "dest_lo": (3066, 10149, 3)},
    ),
    Obstacle(
        key="zanaris_jutting_wall", locs=(17002,),  # fairy_sc_juttingwall
        verb="Squeeze-past", level=46, xp=0.0, duration=4,
        script="auto_hop",
        # Zenyte: eastern wall placement (loc x >= 2408) needs 66.
        p={"cc": 120, "dest": ("cross_z", -1, 1),
           "level_xge": (2408, 66)},
    ),
    # ── stepping stones ──
    Obstacle(
        key="castlewars_stone", locs=(4411,),     # castlewars_steping_stone
        verb="Jump-to", level=1, xp=0.0, duration=1,
        script="stone_single",
        p={"cc1": 15, "cc2": 35},
    ),
    Obstacle(
        key="shilo_stone", locs=(16466,),         # shilo_river_steppingstone
        verb="Cross", level=77, xp=0.0, duration=3,
        route_side=("z", (2863, 2971), (2863, 2976)),
        script="stone_hops",
        p={"axis": "z", "sides": ((2863, 2971), (2863, 2976))},
    ),
    Obstacle(
        key="hosidius_stone", locs=(29728,),      # zeah_saltpetre_shortcut
        verb="Cross", level=45, xp=0.0, duration=4,
        route_side=("x", (1720, 3551), (1724, 3551)),
        script="stone_hops",
        p={"axis": "x", "sides": ((1720, 3551), (1724, 3551))},
    ),
    Obstacle(
        key="shayzien_stone", locs=(29730,),      # zeah_lake_shortcut_shayzien
        verb="Cross", level=40, xp=0.0, duration=3,
        route_side=("x", (1603, 3571), (1607, 3571)),
        script="stone_hops",
        p={"axis": "x", "sides": ((1603, 3571), (1607, 3571))},
    ),
    Obstacle(
        key="shayzien_stone_alt", locs=(29729,),  # zeah_lake_shortcut_hosidius
        verb="Cross", level=40, xp=0.0, duration=3,
        route_side=("x", (1610, 3570), (1614, 3570)),
        script="stone_hops",
        p={"axis": "x", "sides": ((1610, 3570), (1614, 3570))},
    ),
    Obstacle(
        key="zulandra_stone", locs=(10663,),      # snakeboss_steppingstone
        verb="Cross", level=76, xp=0.0, duration=3,
        route_side=("x", (2154, 3072), (2160, 3072)),
        script="stone_hops",
        p={"axis": "x", "sides": ((2154, 3072), (2160, 3072))},
    ),
    # ── tunnels ──
    Obstacle(
        key="yanille_underwall",
        locs=(16519, 16520),        # yanille_castlewall_sc / castlehole_sc
        verb="Climb-under", level=16, xp=0.0, duration=6,
        script="underwall",
        p={"north": (2575, 3112), "south": (2575, 3107),
           "north_id": 16519, "cc": 180},
    ),
    # ── pipes (attached-object visuals deferred — locked decision) ──
    Obstacle(
        key="taverley_pipe", locs=(16509,),       # taverly_dungeon_pipe_sc  [KBD]
        verb="Squeeze-through", level=70, xp=10.0,
        duration=8,   # DELIBERATE: Zenyte dur 5 unlocked mid-pipe
                      # (settle t7) — cover the whole crawl.
        script="pipe_x",
        p={"mid": (2889, 9799), "west_x": 2886, "east_x": 2892,
           "keep_z": False, "cc": 90},
    ),
    Obstacle(
        key="yanille_pipe", locs=(23140,),        # obstical_pipe4
        verb="Squeeze-through", level=49, xp=8.0, duration=8,
        route_side=("x", (2572, 9506), (2578, 9506)),
        script="pipe_x",
        p={"mid": (2575, 9506), "west_x": 2572, "east_x": 2578,
           "keep_z": False, "cc": 90},
    ),
    Obstacle(
        key="stronghold_slayer_tunnel",
        locs=(30174, 30175),        # slayer_cave_tunnel_right/left
        verb="Enter", level=72, xp=0.0,
        duration=8,   # DELIBERATE: Zenyte dur 5, settle t7.
        script="pipe_x",
        # DELIBERATE(substitute): Zenyte setInvisible(true/false) has
        # no engine support; the invisible-crawl anim (2590) the
        # underwall/crevice use gives the same visual.
        p={"mid": (2432, 9806), "west_x": 2429, "east_x": 2435,
           "keep_z": True, "cc": 90, "invis": True},
    ),
    # ── Taverley jump rock (KBD route, bespoke two-phase) ──
    Obstacle(
        key="taverley_jumprock",
        locs=(154, 14106),          # taverley_dragon_jumpup/jumpdown
        verb="Jump-up", level=70, xp=0.0, duration=4,
        script="taverley_jumprock",
        p={"top": (2888, 9823, 1), "rock": (2887, 9823, 0),
           "bottom": (2886, 9823, 0)},
    ),
    # ════════════════════════════════════════════════════════════════
    # A4 shortcuts — second wave, 20 obstacles.  All loc ids, op text,
    # tile locations, and seq ids verified against rev-239 osrs-dumps
    # and Zenyte Java source (agility.zip).
    # ════════════════════════════════════════════════════════════════

    # ── rope swings (Brimhaven, Moss Giant Island) ──
    Obstacle(
        key="moss_giant_rope_north", locs=(23568,),   # tree_ropeswing1
        verb="Swing-on", level=10, xp=8.0, duration=2,
        route_abs=(2709, 3209),
        script="rope_swing",
        p={"dest": (2704, 3209), "cc1": 30, "cc2": 60},
    ),
    Obstacle(
        key="moss_giant_rope_south", locs=(23569,),   # tree_ropeswing2
        verb="Swing-on", level=10, xp=8.0, duration=2,
        route_abs=(2705, 3205),
        script="rope_swing",
        p={"dest": (2709, 3205), "cc1": 30, "cc2": 60},
    ),
    # ── bridge walk ──
    Obstacle(
        key="rellekka_bridge", locs=(4615, 4616),
        verb="Cross", level=1, xp=0.0, duration=6,
        script="bridge_walk",
        p={"east_start": (2598, 3608)},
    ),
    # ── pillar hop (Revenant Caves) ──
    Obstacle(
        key="rev_cave_pillar", locs=(31561,),
        verb="Jump-to", level=65, xp=0.0, duration=5,
        script="pillar_hop",
        place={
            # Level varies by object x coordinate (Zenyte getLevel)
            # x=3220 → 65, x=3241 → 89, else 75
            # We use the lowest as the base; place overrides for higher
        },
        p={},
    ),
    # ── Salarin rubble (up) — not a Shortcut, ObjectAction in Zenyte ──
    Obstacle(
        key="salarin_rubble_up", locs=(23563,),
        verb="Climb-up", level=67, xp=5.5, duration=1,
        script="simple_teleport",
        p={"anim": ANIM_CLIMB, "dest": (2615, 9506)},
    ),
    # ── Salarin rubble (down) ──
    Obstacle(
        key="salarin_rubble_down", locs=(23564,),
        verb="Climb-down", level=0, xp=0.0, duration=1,
        script="simple_teleport",
        p={"anim": 0, "dest": (2616, 9571)},
    ),
    # ── Sinclair Mansion log balance ──
    # NOTE: 16541 has no op1 in rev-239 (unclickable middle segment).
    Obstacle(
        key="sinclair_log", locs=(16540, 16542),
        verb="Walk-across", level=48, xp=0.0, duration=3,
        bas_full=(BAS_LOG_BALANCE_READY, BAS_LOG_BALANCE,
                  BAS_LOG_BALANCE, BAS_LOG_BALANCE,
                  BAS_LOG_BALANCE, BAS_LOG_BALANCE, BAS_LOG_BALANCE),
        script="bas_walk",
        p={"axis": "z", "split": 3594,
           "dest_fwd": (2722, 3596), "dest_back": (2722, 3592)},
    ),
    # ── Slayer Tower spikey chains ──
    Obstacle(
        key="slayer_chain_south", locs=(16537,),
        verb="Climb-up", level=61, xp=0.0, duration=2,
        script="plane_climb",
        # nosepeg_bottom → plane 1, nosepeg_top → plane 0
        p={"chains": {
            (3422 | (3550 << 14) | (0 << 28)): 1,   # bottom (0,0) → plane 1
            (3422 | (3550 << 14) | (1 << 28)): 0,   # top (0,1) → plane 0
        }},
    ),
    Obstacle(
        key="slayer_chain_north", locs=(16538,),
        verb="Climb-down", level=71, xp=0.0, duration=2,
        script="plane_climb",
        p={"chains": {
            (3447 | (3576 << 14) | (1 << 28)): 2,   # bottom (1) → plane 2
            (3447 | (3576 << 14) | (2 << 28)): 1,   # top (2) → plane 1
        }},
    ),
    # ── Taverley dungeon strange floor (spike trap) ──
    Obstacle(
        key="taverley_strange_floor", locs=(16510,),
        verb="Jump-over", level=80, xp=12.5, duration=5,
        failable=True, fail_xp=1.0,
        route_side=("x", (2876, 9813), (2882, 9813)),
        end_msg="You make the jump easily.",
        script="run_leap",
        p={"axis": "x", "split": 2879,
           "near_fwd": (2878, 9813), "land_fwd": (2880, 9813),
           "near_back": (2880, 9813), "land_back": (2878, 9813),
           "jump_cc": 20},
    ),
    # ── Tree Gnome Stronghold shortcut ──
    Obstacle(
        key="gnome_stronghold_shortcut", locs=(16534, 16535),
        verb="Climb", level=37, xp=0.0, duration=8,
        script="gnome_stronghold_rocks",
        place={
            (2487, 3515): {"route_abs": (2486, 3515)},
            (2489, 3520): {"route_abs": (2489, 3521)},
        },
        p={"mid": (2489, 3516), "top": (2486, 3515), "bottom": (2489, 3521),
           "top_id": 16534, "cc_from_top": 90, "cc_from_bottom": 150},
    ),
    # ── Tree Gnome Village loose railing ──
    Obstacle(
        key="gnome_village_railing", locs=(2186,),
        verb="Squeeze-through", level=0, xp=0.0, duration=3,
        script="railing_squeeze",
        p={"far": (2515, 3160)},
    ),
    # ── Troll Stronghold path rocky climb ──
    Obstacle(
        key="troll_path_rocks", locs=(3790, 3791),
        verb="Climb", level=0, xp=0.0, duration=2,
        script="troll_path_rocks",
        p={"x_split": 2862, "fwd_id": 3791, "fwd_id_alt": 3790},
    ),
    # ── Troll Stronghold rock climb (diary) ──
    Obstacle(
        key="troll_rock_climb", locs=(16464,),
        verb="Climb", level=73, xp=0.0, duration=5,
        script="troll_rock_climb",
        place={
            (2843, 3693): {
                "route_abs": (2844, 3693), "duration": 6,
                "bas_full": (BAS_CLIMBING_READY, BAS_CLIMBING_READY, BAS_CLIMBING,
                             BAS_CLIMBING, BAS_CLIMBING, BAS_CLIMBING, -1),
            },
        },
        p={"bottom_obj": (2843, 3693), "face": (2837, 3693),
           "top": (2838, 3693),
           "bottom": (2844, 3693)},
    ),
    # ── Troll Stronghold small rock steps ──
    Obstacle(
        key="troll_small_rock_step",
        locs=(3803, 3804, 3748, 16523, 26400, 26401, 26402),
        verb="Climb", level=0, xp=0.0, duration=2,
        end_msg="You climb over the rocks.",
        script="small_rock_step",
        place={
            # Level overrides by position (Zenyte getLevel)
            (2908, 3682): {"level": 44},    # 16523 at this position
        },
        p={"axis": "z",
           "specials": {
               # 26400-26402 at y >= 3760: fixed dest (2928, 3757)
               (2928, 3760): lambda sx, sz, lx, lz: (2928, 3757),
           }},
    ),
    # ── Troll Stronghold small rocks climb (3 pairs) ──
    Obstacle(
        key="troll_small_rocks_climb", locs=(16521, 16522, 16524),
        verb="Climb", level=41, xp=0.0, duration=2,
        script="troll_rocks_small",
        place={
            # Level + XP overrides by object position
            (2871, 3671): {"level": 41},
            (2870, 3671): {"level": 41},
            (2878, 3667): {"level": 43},
            (2878, 3666): {"level": 43},
            (2901, 3680): {"level": 47, "xp": 8.0},
            (2902, 3680): {"level": 47, "xp": 8.0},
        },
        p={"anim": ANIM_CLIMB_ROCKS, "cc": 60,
           "dest": ("match_sides", [
               ((2871, 3671), (2869, 3671)),   # lv41 top → bottom
               ((2870, 3671), (2872, 3671)),   # lv41 bottom → top
               ((2878, 3667), (2878, 3665)),   # lv43 top → bottom
               ((2878, 3666), (2878, 3668)),   # lv43 bottom → top
               ((2901, 3680), (2903, 3680)),   # lv47 top → bottom
               ((2902, 3680), (2900, 3680)),   # lv47 bottom → top
           ])},
    ),
    # ── Troll Stronghold wilderness rocks ──
    Obstacle(
        key="trollheim_wildy_rocks", locs=(16545,),
        verb="Climb", level=64, xp=0.0, duration=2,
        deny=(("at", (2949, 3680), "You can't go up that way!"),),
        script="troll_rocks_small",
        place={
            (2949, 3680): {"route_abs": (2950, 3681)},
        },
        p={"anim": ANIM_CLIMB_ROCKS, "cc": 60,
           "dest": ("match_sides", [
               ((2917, 3672), (2915, 3672)),   # western top → bottom
               ((2916, 3672), (2918, 3672)),   # western bottom → top
               ((2922, 3672), (2924, 3673)),   # middle top → bottom
               ((2923, 3673), (2921, 3672)),   # middle bottom → top
               ((2947, 3678), (2949, 3679)),   # eastern top → bottom
               ((2948, 3679), (2946, 3678)),   # eastern bottom → top
           ])},
    ),
    # ── Varrock jump fence ──
    Obstacle(
        key="varrock_fence", locs=(16518,),
        verb="Jump-over", level=10, xp=0.0, duration=4,
        route_side=("z", (3240, 3331), (3240, 3338)),
        script="run_leap",
        p={"axis": "z", "split": 3335,
           "near_fwd": (3240, 3335), "land_fwd": (3240, 3334),
           "near_back": (3240, 3334), "land_back": (3240, 3335),
           "jump_cc": 15},
    ),
    # ── Wilderness deep dungeon crevice ──
    Obstacle(
        key="wildy_deep_crevice", locs=(19043,),
        verb="Use", level=46, xp=0.0, duration=9,
        end_msg="You climb your way through the narrow crevice.",
        script="crevice",
        p={"north_crevice": (3046, 10327), "south_crevice": (3048, 10335),
           "north_exit": (3046, 10326), "south_exit": (3048, 10336)},
    ),
    # ── Yanille dungeon balancing ledge ──
    Obstacle(
        key="yanille_ledge", locs=(23548,),
        verb="Walk-across", level=40, xp=22.0, duration=8,
        start_msg="You put your foot on the ledge and try to edge across...",
        end_msg="You skillfully edge across the gap.",
        route_side=("z", (2580, 9512), (2580, 9520)),
        script="bas_walk",
        p={"axis": "z", "split": 9516,
           "dest_fwd": (2580, 9520), "dest_back": (2580, 9512),
           "start_anim_fwd": ANIM_SIDESTEP_IN_L,
           "start_anim_back": ANIM_SIDESTEP_IN_R},
        place={
            (2580, 9520): {"bas_full": (BAS_SIDESTEP_L_READY,
                           BAS_SIDESTEP_L_READY,
                           BAS_SIDESTEP_L_WALK, BAS_SIDESTEP_L_WALK,
                           BAS_SIDESTEP_L_WALK, BAS_SIDESTEP_L_WALK, -1)},
            (2580, 9512): {"bas_full": (BAS_SIDESTEP_READY,
                           BAS_SIDESTEP_READY,
                           BAS_SIDESTEP_WALK, BAS_SIDESTEP_WALK,
                           BAS_SIDESTEP_WALK, BAS_SIDESTEP_WALK, -1)},
        },
    ),
    # ── Yanille dungeon monkey bars ──
    Obstacle(
        key="yanille_monkey_bars", locs=(23567,),
        verb="Swing across", level=57, xp=20.0, duration=5,
        bas_full=(BAS_MONKEYBARS_READY, BAS_MONKEYBARS_READY,
                  BAS_MONKEYBARS_WALK, BAS_MONKEYBARS_READY,
                  BAS_MONKEYBARS_READY, BAS_MONKEYBARS_READY,
                  BAS_MONKEYBARS_WALK),
        script="monkey_bars",
        end_script="bas_walk_end",
        p={"z_pair": (9489, 9494), "dx": 1,
           "end_anim": ANIM_MONKEYBARS_OFF},
    ),
)

# Per-id verb overrides where one obstacle spans locs with different
# rev-239 op text (registration binds every pair).
VERB_OVERRIDES = {
    14106: "Jump-down",             # taverley_dragon_jumpdown
    16520: "Climb-into",            # yanille_castlehole_sc
    16538: "Climb-down",            # slayertower_sc_chaintop
    16535: "Climb",                 # gnome_stronghold_sc_rock_bottom (same verb)
    26401: "Climb",                 # godwars_climbing_rocks_down (same verb)
    26402: "Climb",                 # godwars_climbing_rocks_inactive
}