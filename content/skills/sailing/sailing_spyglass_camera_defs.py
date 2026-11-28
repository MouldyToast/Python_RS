"""
content/skills/sailing/spyglass_camera_defs.py — Spyglass camera data.

57 spyglass tasks with camera positions derived from rev-239 cache data.

Data source: hint text extracted from sailing_charting_core dbrow entries
via the sailing_charting_spyglass table's column 0 (DBROW ref to core).
The camera_control binary column is SERVER-SIDE ONLY and not present in
the client cache — heights, distances, and pan rates must be calibrated
from packet captures.

Camera model:
  - cam_moveto: camera position (placed OFFSET from the task loc in the
    viewing direction — "from the north" means camera is north of landmark)
  - cam_lookat: target position (the landmark itself — at the task coord)
  - The camera looks BACK at the landmark from the offset direction

Capture-confirmed calibration (2 tasks):
  uid=2  Wizards' Tower: cam=(3105,3178,h=2000) look=(3102,3161,h=100)
    → cam offset: +1x, -3z from task (3104,3181), distance=17 tiles, height=2000
  uid=19 Lumbridge Mine: cam=(3145,3138,h=750) look=(3145,3145,h=100)
    → cam offset: 0x, +4z from task (3145,3134), distance=7 tiles, height=750

Key observation: height and distance vary per task. Without the full binary
data, all tasks use the default (17 tiles, height 2000). Tasks can be
individually tuned after additional captures.

Install: content/skills/sailing/spyglass_camera_defs.py
"""

from typing import Dict, Tuple

# ═══════════════════════════════════════════════════════════════════
# DIRECTION → CAMERA OFFSET
#
# The camera is placed this many tiles away from the landmark in the
# named direction. "from the north" → camera is +17z from the loc.
# ═══════════════════════════════════════════════════════════════════

DIR_OFFSETS = {
    "north":      (0, 17),
    "south":      (0, -17),
    "east":       (17, 0),
    "west":       (-17, 0),
    "north_east": (12, 12),
    "north_west": (-12, 12),
    "south_east": (12, -12),
    "south_west": (-12, -12),
}

# Default camera height for moveto (lookat is always 100)
DEFAULT_CAM_HEIGHT = 2000
DEFAULT_LOOK_HEIGHT = 100

# Pan rates (capture evidence: initial snap rate=232/100, then slow pan)
SNAP_RATE   = 232
SNAP_RATE2  = 100
PAN_RATE    = 10
PAN_RATE2   = 20


# ═══════════════════════════════════════════════════════════════════
# PER-TASK CAMERA DATA
#
# Extracted from cache dbrow hint text + derived positions.
# Format: task_id → (unique_id, direction, cam_height,
#                    cam_offset_x, cam_offset_z,
#                    look_height)
#
# cam_offset is relative to the task coord (from SEA_CHART_TASKS[4]).
# If cam_height is None, use DEFAULT_CAM_HEIGHT.
# ═══════════════════════════════════════════════════════════════════

# Capture-confirmed overrides (exact cam positions from packet captures).
# Each entry stores the full 4-keyframe sequence:
#   snap:  initial camera position (rate=232/100, near-instant)
#   pan1:  first slow pan (T+7 from telescope anim)
#   pan2:  mid pan — height rise + lookat shift (T+11)
#   pan3:  final pan — settle back (T+17)
#
# Cam position stays fixed in both captures; only lookat pans.
# Height rises in pan2 for Wizards' Tower, stays flat for Lumbridge.
_CONFIRMED = {
    # uid=2 Wizards' Tower (task coord 3104,3181, "from the north")
    # Capture: looking_glass_2.txt ticks 1986–2009
    2: {
        "snap": {
            "cam": (3105, 3178, 2000), "look": (3102, 3161, 100),
            "cam_rate": (232, 100), "look_rate": (232, 100),
        },
        "pan1": {
            "cam": (3105, 3178, 2000), "look": (3102, 3161, 100),
            "cam_rate": (10, 20), "look_rate": (1, 20),
        },
        "pan2": {
            "cam": (3105, 3178, 2500), "look": (3107, 3161, 500),
            "cam_rate": (10, 20), "look_rate": (1, 20),
        },
        "pan3": {
            "cam": (3105, 3178, 2000), "look": (3112, 3161, 100),
            "cam_rate": (10, 20), "look_rate": (1, 20),
        },
    },
    # uid=19 Lumbridge Mine (task coord 3145,3134, "from the south")
    # Capture: looking_glass.txt ticks 1604–1627
    19: {
        "snap": {
            "cam": (3145, 3138, 750), "look": (3145, 3145, 100),
            "cam_rate": (232, 100), "look_rate": (232, 100),
        },
        "pan1": {
            "cam": (3145, 3138, 750), "look": (3145, 3145, 100),
            "cam_rate": (50, 30), "look_rate": (1, 20),
        },
        "pan2": {
            "cam": (3145, 3138, 750), "look": (3145, 3149, 100),
            "cam_rate": (50, 30), "look_rate": (1, 20),
        },
        "pan3": {
            "cam": (3145, 3138, 750), "look": (3145, 3153, 100),
            "cam_rate": (50, 30), "look_rate": (1, 20),
        },
    },
}


# task_id → (unique_id, direction_key)
# Direction key uses underscore form matching DIR_OFFSETS keys.
SPYGLASS_DIRECTIONS: Dict[int, Tuple[int, str]] = {
    2:   (2,   "north"),
    10:  (10,  "east"),
    14:  (14,  "south"),
    19:  (19,  "south"),
    23:  (23,  "north"),
    27:  (27,  "east"),
    31:  (31,  "south"),
    36:  (36,  "east"),
    76:  (76,  "north"),
    77:  (77,  "east"),
    78:  (78,  "south"),
    79:  (79,  "north"),       # "from Dognose Island" — overview
    80:  (80,  "north"),       # "from north of the docks"
    81:  (81,  "south"),       # "from the cliffs above" — south
    82:  (82,  "north_east"),
    83:  (83,  "east"),
    108: (108, "east"),
    109: (109, "east"),
    110: (110, "west"),
    111: (111, "north"),       # "from the surrounding sea" — overview
    112: (112, "south"),
    113: (113, "south"),
    114: (114, "south"),
    150: (150, "west"),
    151: (151, "south_west"),
    177: (177, "north_west"),
    178: (178, "north_east"),
    179: (179, "north"),       # "from north of the Foodhall"
    180: (180, "east"),
    191: (191, "west"),
    228: (228, "north"),
    229: (229, "south"),
    230: (230, "west"),
    231: (231, "south"),
    232: (232, "east"),
    233: (233, "east"),
    234: (234, "west"),
    235: (235, "west"),
    236: (236, "north"),
    237: (237, "north"),       # "from their centre" — default north
    238: (238, "west"),
    239: (239, "west"),
    240: (240, "north"),
    270: (270, "north_east"),
    285: (285, "south"),
    286: (286, "south"),
    287: (287, "south"),
    288: (288, "south"),
    289: (289, "east"),
    316: (316, "north"),
    317: (317, "west"),
    318: (318, "south_west"),
    319: (319, "south"),
    320: (320, "north"),
    343: (343, "west"),
    344: (344, "south"),
    357: (357, "north"),       # "admire Chartin' Charles McAtless"
}


def get_spyglass_camera(task_id: int, task_coord: Tuple[int, int]):
    """Return the initial snap keyframe:
    (cam_x, cam_z, cam_h, look_x, look_z, look_h)

    Uses capture-confirmed positions for tasks in _CONFIRMED, otherwise
    derives from direction + default offsets.
    """
    tx, tz = task_coord

    if task_id in _CONFIRMED:
        s = _CONFIRMED[task_id]["snap"]
        return (*s["cam"], *s["look"])

    entry = SPYGLASS_DIRECTIONS.get(task_id)
    if entry is None:
        return (tx, tz + 17, DEFAULT_CAM_HEIGHT, tx, tz, DEFAULT_LOOK_HEIGHT)

    _, direction = entry
    dx, dz = DIR_OFFSETS.get(direction, (0, 17))
    return (tx + dx, tz + dz, DEFAULT_CAM_HEIGHT,
            tx, tz, DEFAULT_LOOK_HEIGHT)


def get_spyglass_keyframes(task_id: int, task_coord: Tuple[int, int]):
    """Return the full 4-keyframe sequence for a spyglass cutscene.

    Returns: dict with keys 'snap', 'pan1', 'pan2', 'pan3'.
    Each value: {cam: (x,z,h), look: (x,z,h),
                 cam_rate: (rate,rate2), look_rate: (rate,rate2)}

    For capture-confirmed tasks, returns exact captured data.
    For others, derives snap from direction and uses generic pan
    (lookat shifts along the viewing axis, heights stay flat).
    """
    if task_id in _CONFIRMED:
        return _CONFIRMED[task_id]

    # Derive from direction
    cam_x, cam_z, cam_h, look_x, look_z, look_h = \
        get_spyglass_camera(task_id, task_coord)

    entry = SPYGLASS_DIRECTIONS.get(task_id)
    direction = entry[1] if entry else "north"
    dx, dz = DIR_OFFSETS.get(direction, (0, 17))

    # Pan shifts the lookat along the viewing axis (toward the cam).
    # Normalize direction to get the pan delta per step.
    # "from the south" means cam is south, looking north → lookat shifts +z
    # "from the east" means cam is east, looking west → lookat shifts -x
    pan_dx = 0 if dx == 0 else (-4 if dx > 0 else 4)
    pan_dz = 0 if dz == 0 else (-4 if dz > 0 else 4)
    # Diagonal: split the shift
    if dx != 0 and dz != 0:
        pan_dx = -3 if dx > 0 else 3
        pan_dz = -3 if dz > 0 else 3

    return {
        "snap": {
            "cam": (cam_x, cam_z, cam_h), "look": (look_x, look_z, look_h),
            "cam_rate": (SNAP_RATE, SNAP_RATE2),
            "look_rate": (SNAP_RATE, SNAP_RATE2),
        },
        "pan1": {
            "cam": (cam_x, cam_z, cam_h), "look": (look_x, look_z, look_h),
            "cam_rate": (PAN_RATE, PAN_RATE2),
            "look_rate": (1, PAN_RATE2),
        },
        "pan2": {
            "cam": (cam_x, cam_z, cam_h),
            "look": (look_x + pan_dx, look_z + pan_dz, look_h),
            "cam_rate": (PAN_RATE, PAN_RATE2),
            "look_rate": (1, PAN_RATE2),
        },
        "pan3": {
            "cam": (cam_x, cam_z, cam_h),
            "look": (look_x + pan_dx * 2, look_z + pan_dz * 2, look_h),
            "cam_rate": (PAN_RATE, PAN_RATE2),
            "look_rate": (1, PAN_RATE2),
        },
    }


# ═══════════════════════════════════════════════════════════════════
# TICK STRUCTURE (capture-confirmed from both captures)
#
# Offsets from telescope animation (T+0):
#   T+0:  telescope seq (13301)
#   T+1:  fade to black (fade_overlay 948)
#   T+3:  cutscene mode + cam snap (varbits, hide ops, tabs, minimap)
#   T+5:  spyglass border open + fade_component in
#   T+7:  pan 1 (slow approach)
#   T+11: pan 2 (mid — height rise + lookat shift)
#   T+17: pan 3 (final — settle)
#   T+23: border fade out (fade_component out)
#   T+26: exit cutscene (restore varbits, tabs, cam_unlock, cam_reset)
#   T+28: charting completion (varbit + messages + XP + busy=0)
#
# When the player was navigating, helm release fires on T-1 (the
# op=2 click tick), and telescope starts on T+0 (next tick).
# When idle, telescope fires on the op=2 click tick itself.
# ═══════════════════════════════════════════════════════════════════

TICK_TELESCOPE       = 0
TICK_FADE_BLACK      = 1
TICK_CUTSCENE_ENTER  = 3
TICK_BORDER_OPEN     = 5
TICK_PAN1            = 7
TICK_PAN2            = 11
TICK_PAN3            = 17
TICK_BORDER_FADEOUT  = 23
TICK_CUTSCENE_EXIT   = 26
TICK_COMPLETION      = 28