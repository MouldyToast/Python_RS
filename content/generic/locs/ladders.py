"""
content/generic/locs/ladders.py — generic ladder + staircase transitions.

Mirrors OpenRune:
  content/generic/generic-locs/ladders/LadderScript.kt
  content/generic/generic-locs/staircase/SpiralStaircaseScript.kt

Bulk-registers handlers for every loc in the target categories at
startup.  Handlers fire via the unified interaction pipeline (the
processor walks the player into reach, then runs the op handler).

Ladders: same X/Z, level ± 1.
Staircases: loc-angle-dependent offset (from SpiralStaircaseScript),
  then level ± 1.  The offset accounts for the loc's placed rotation
  and its cache-defined width/length, matching OpenRune's
  BoundLocInfo.adjustedWidth / adjustedLength.
"""

import logging
from engine.events.event_bus import PluginScript
from engine.game.movement import telejump
from content.generic.locs import transport_connections as tc
from content.skills.agility.agility import ALL_OBSTACLES

# Loc ids explicitly claimed by the Agility skill.  Pass 2's climb-op
# heuristic must not shadow them: the dispatcher checks id-keyed
# handlers BEFORE the text-generic slot the skill registry routes
# through, so a generic ladder claim on an agility obstacle silently
# replaces the obstacle (the Gnome tree branches were the first
# casualties — op1 'Climb'/'Climb-down' are both in the heuristic op
# sets).  A heuristic scanner defers to explicit content claims;
# agility_defs is data-only, so the import is cycle-free.
_AGILITY_LOCS = frozenset(
    loc for _ob in ALL_OBSTACLES for loc in _ob.locs)

logger = logging.getLogger("rsprox.content.ladders")

# ── Categories (verified against OpenRune + osrs-dumps) ─────────
# Ladders: straight level change, no XZ offset.
CAT_LADDER_UP = "category_664"
CAT_LADDER_DOWN = "category_553"
# Spiral staircases: level change + angle-dependent XZ offset.
CAT_STAIRS_UP = "category_638"
CAT_STAIRS_DOWN = "category_639"
# 3-way ladders: op1=Climb (choice), op2=Climb-up, op3=Climb-down.
CAT_LADDER_OPTION = "category_1191"

# Ops that indicate climb direction on op2/op3 (from transition_scanner)
_UP_OPS = {"Climb-up", "Go-up", "Crawl-up", "Climb"}
_DOWN_OPS = {"Climb-down", "Go-down", "Descend", "Jump-down", "Crawl-down"}
# Multi-floor skip ops: jump ±2 levels (OpenRune: translation.copy(level = ±2))
_UP2_OPS = {"Top-floor", "Top-Floor"}
_DOWN2_OPS = {"Bottom-floor", "Bottom-Floor"}

# LocAngle constants (rsmod LocAngleConstants.kt)
WEST  = 0
NORTH = 1
EAST  = 2
SOUTH = 3


# ── Staircase offset math (SpiralStaircaseScript.kt) ────────────

def _adjusted_dims(width, length, angle):
    """Rotations.rotate: odd angles swap width↔length."""
    if angle & 1:
        return length, width
    return width, length


def _stairs_up_offset(angle, width, length):
    """BoundLocInfo.climbUpTranslation(), applied to the loc's coords."""
    aw, al = _adjusted_dims(width, length, angle)
    if angle == WEST:
        return (aw, 0)
    if angle == NORTH:
        return (0, -(al - 1))
    if angle == EAST:
        return (-(aw - 1), al - 1)
    # SOUTH
    return (aw - 1, al)


def _stairs_down_offset(angle, width, length):
    """BoundLocInfo.climbDownTranslation(), applied to the loc's coords."""
    aw, al = _adjusted_dims(width, length, angle)
    if angle == WEST:
        return (aw - 1, -1)
    if angle == NORTH:
        return (-aw, 0)
    if angle == EAST:
        return (0, al)
    # SOUTH
    return (aw, al - 1)


# ── Plugin ───────────────────────────────────────────────────────

class LadderScript(PluginScript):
    def startup(self, bus, server):
        loc_defs = server.entity_defs.locs
        loc_angles = server.map_loader.loc_angles

        # Preload so the data file logs at boot alongside the
        # transitions files — a missing/misnamed file shows up as a
        # missing "transport data:" line here, not as a silent math
        # fallback on the first climb.
        tc.load("climb_connections.json")

        registered = 0

        # ── Pass 1: category-based op1 (same as before + 1191) ───
        for loc_id, defn in loc_defs.items():
            if loc_id in _AGILITY_LOCS:
                continue
            cat = defn.category
            if cat is None:
                continue

            if cat == CAT_LADDER_UP:
                bus.subscribe_if_absent(
                    "loc_op1", loc_id,
                    _make_ladder(1, defn.ops.get(1, "")))
            elif cat == CAT_LADDER_DOWN:
                bus.subscribe_if_absent(
                    "loc_op1", loc_id,
                    _make_ladder(-1, defn.ops.get(1, "")))
            elif cat == CAT_STAIRS_UP:
                bus.subscribe_if_absent(
                    "loc_op1", loc_id,
                    _make_stairs(+1, defn, loc_angles,
                                 defn.ops.get(1, "")))
            elif cat == CAT_STAIRS_DOWN:
                bus.subscribe_if_absent(
                    "loc_op1", loc_id,
                    _make_stairs(-1, defn, loc_angles,
                                 defn.ops.get(1, "")))
            elif cat == CAT_LADDER_OPTION:
                # 3-way: op1 defaults to climb-up (no dialog system yet),
                # op2 = climb-up, op3 = climb-down.
                bus.subscribe_if_absent(
                    "loc_op1", loc_id,
                    _make_ladder(1, defn.ops.get(1, "")))
                bus.subscribe_if_absent(
                    "loc_op2", loc_id,
                    _make_ladder(1, defn.ops.get(2, "")))
                bus.subscribe_if_absent(
                    "loc_op3", loc_id,
                    _make_ladder(-1, defn.ops.get(3, "")))
            else:
                continue
            registered += 1

        # ── Pass 2: climb ops on ANY loc, ops 1-3 ────────────────
        # Catches every loc with a Climb-up/Climb-down op that
        # wasn't already claimed by a category in Pass 1.  Covers
        # uncategorized ladders/staircases (1,037 locs) and
        # middle-floor op2/op3 (35+35 locs).  subscribe_if_absent
        # means Pass 1 handlers keep priority.
        op_count = 0
        for loc_id, defn in loc_defs.items():
            if loc_id in _AGILITY_LOCS:
                continue
            ops = defn.ops
            for op_num, op_set, dlevel in ((1, _UP_OPS, 1),
                                           (1, _DOWN_OPS, -1),
                                           (2, _UP_OPS, 1),
                                           (2, _DOWN_OPS, -1),
                                           (2, _UP2_OPS, 2),
                                           (2, _DOWN2_OPS, -2),
                                           (3, _DOWN_OPS, -1),
                                           (3, _UP_OPS, 1),
                                           (4, _UP2_OPS, 2),
                                           (4, _DOWN2_OPS, -2)):
                op_text = ops.get(op_num, "")
                if op_text not in op_set:
                    continue
                ev = f"loc_op{op_num}"
                w = defn.get_int("width", 1)
                l = defn.get_int("length", 1)
                if w > 1 or l > 1:
                    handler = _make_stairs(dlevel, defn, loc_angles,
                                           op_text)
                else:
                    handler = _make_ladder(dlevel, op_text)
                if bus.subscribe_if_absent(ev, loc_id, handler):
                    op_count += 1

        logger.info(
            f"LadderScript: {registered} category locs "
            f"(cats 664/553/638/639/1191), "
            f"{op_count} op-scanned handlers")


# ── Handler factories ────────────────────────────────────────────

# Dungeon surface↔underground offset (DungeonLadderScript.kt)
_DUNGEON_Z_OFFSET = 6400

def _make_ladder(dlevel, action=""):
    """Factory for a simple ladder handler (same XZ, level ± 1).
    Falls back to Z±6400 for dungeon transitions at level boundaries.
    climb_connections.json is consulted first — it holds the ~22% of
    real climbs (offset entrances, off-band dungeons, cross-area
    ladders) that positional math cannot produce."""
    def handler(session, info, **_):
        dest = tc.climb_dest(info, action, session)
        if dest is not None:
            telejump(session, dest[0], dest[1], dest[2])
            logger.info(
                f"[{session.username}] Climb data: loc {info['id']} "
                f"'{action}' → ({dest[0]},{dest[1]}) level {dest[2]}")
            return
        # Dungeon exit: climb-up from underground level 0 → surface
        if dlevel > 0 and session.cur_level == 0 and session.cur_z >= _DUNGEON_Z_OFFSET:
            dest_z = session.cur_z - _DUNGEON_Z_OFFSET
            telejump(session, session.cur_x, dest_z, 0)
            logger.info(
                f"[{session.username}] Dungeon exit → "
                f"({session.cur_x},{dest_z}) (loc {info['id']})")
            return
        dest_level = session.cur_level + dlevel
        if 0 <= dest_level <= 3:
            # Normal level change
            telejump(session, session.cur_x, session.cur_z, dest_level)
            logger.info(
                f"[{session.username}] Ladder → level {dest_level} "
                f"(loc {info['id']})")
        else:
            # Dungeon entrance: climb-down from surface level 0 → underground
            dz = _DUNGEON_Z_OFFSET if dlevel < 0 else -_DUNGEON_Z_OFFSET
            dest_z = session.cur_z + dz
            telejump(session, session.cur_x, dest_z, session.cur_level)
            logger.info(
                f"[{session.username}] Dungeon ladder → Z{dz:+d} "
                f"({session.cur_x},{dest_z}) (loc {info['id']})")
    return handler


def _make_stairs(dlevel, defn, loc_angles, action=""):
    """Factory for a staircase handler (angle-dependent XZ offset).
    climb_connections.json is consulted first (see _make_ladder)."""
    width = defn.get_int("width", 1)
    length = defn.get_int("length", 1)
    loc_id = defn.id

    if dlevel > 0:
        offset_fn = _stairs_up_offset
    else:
        offset_fn = _stairs_down_offset

    def handler(session, info, **_):
        dest = tc.climb_dest(info, action, session)
        if dest is not None:
            telejump(session, dest[0], dest[1], dest[2])
            logger.info(
                f"[{session.username}] Climb data: loc {loc_id} "
                f"'{action}' → ({dest[0]},{dest[1]}) level {dest[2]}")
            return
        dest_level = session.cur_level + dlevel
        # Dungeon exit: climb-up from underground level 0 → surface
        if dlevel > 0 and session.cur_level == 0 and session.cur_z >= _DUNGEON_Z_OFFSET:
            dest_z = session.cur_z - _DUNGEON_Z_OFFSET
            telejump(session, session.cur_x, dest_z, 0)
            logger.info(
                f"[{session.username}] Dungeon stairs exit → "
                f"({session.cur_x},{dest_z}) (loc {info['id']})")
            return
        if not 0 <= dest_level <= 3:
            # Dungeon entrance: climb-down from surface level 0
            dz = _DUNGEON_Z_OFFSET if dlevel < 0 else -_DUNGEON_Z_OFFSET
            dest_z = session.cur_z + dz
            telejump(session, session.cur_x, dest_z, session.cur_level)
            logger.info(
                f"[{session.username}] Dungeon stairs → Z{dz:+d} "
                f"({session.cur_x},{dest_z}) (loc {info['id']})")
            return
        # Look up the placed angle from the map data index.
        entry = loc_angles.get(
            (info["x"], info["z"], session.cur_level, loc_id))
        angle = entry[1] if entry is not None else None
        if angle is None:
            # Fallback: treat as angle 0 (west).  This covers locs on
            # map squares that aren't loaded yet (shouldn't happen —
            # the player is standing next to the loc).
            logger.warning(
                f"[{session.username}] No placed angle for "
                f"loc {loc_id} at ({info['x']},{info['z']}) "
                f"level {session.cur_level} — defaulting to 0")
            angle = WEST
        dx, dz = offset_fn(angle, width, length)
        dest_x = info["x"] + dx
        dest_z = info["z"] + dz
        telejump(session, dest_x, dest_z, dest_level)
        logger.info(
            f"[{session.username}] Stairs → ({dest_x},{dest_z}) "
            f"level {dest_level} (loc {loc_id}, angle={angle}, "
            f"w={width} l={length})")
    return handler
