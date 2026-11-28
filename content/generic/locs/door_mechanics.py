"""
content/generic/locs/door_mechanics.py — door/gate open-close mechanics.
(move #15, extracted from engine/game/loc_world.py)

rsmod equivalents: DoorScript.kt, DoubleDoorScript.kt, PicketGate.kt,
DoorTranslations.kt, GateTranslations.kt — rsmod keeps this concern in
content, and now so do we.

Handles:
  - Single door open/close (multiloc-aware; pairs merged by doors.py)
  - Double door open/close (71 left+right pairs)
  - Picket gate open/close (32 left+right pairs)
  - Door auto-close after REVERT_TICKS (500 = 5 min, rsmod parity)
  - Gate auto-close (move #15b — rsmod PicketGate durations every gate
    delta at GateConstants.DURATION = 500; a 2-half compound revert)
  - Sound effects (SYNTH_SOUND via loc_world._send_synth_sound)

All world mutation goes through the LocWorld swap primitives
(remove_loc / place_loc / swap_loc — move #19); this module owns door
POLICY, loc_world owns loc STATE and the wire. Gates must keep the
del-del-add-add sequencing — a gate half's opened position can overlap
the other half's current tile, so both dels must land before either
add (see the swap_loc docstring warning).

Partner liveness checks use LocWorld.live_loc_is (the old
_find_partner_loc folded onto it — live_loc_is is that lookup plus the
layer-suppression check; strictly more correct, behaviour-identical
for paired halves).
"""

import logging

from engine.game.loc_world import (
    SHAPE_WALL_STRAIGHT, SHAPE_WALL_DIAGONAL,
    ANGLE_WEST, ANGLE_NORTH, ANGLE_EAST, ANGLE_SOUTH,
    _resolve_shape_angle, _send_synth_sound,
)

logger = logging.getLogger("rsprox.content.door_mechanics")

# ============================================================================
# Sound synth IDs (from rsmod .data/symbols/synth.sym)
# ============================================================================

SYNTH_DOOR_OPEN       = 62
SYNTH_DOOR_CLOSE      = 60
SYNTH_NICEDOOR_OPEN   = 81
SYNTH_NICEDOOR_CLOSE  = 80
SYNTH_PICKETGATE_OPEN = 67
SYNTH_PICKETGATE_CLOSE = 66

# ============================================================================
# Door / gate pair tables
# Auto-generated from osrs-dumps config/dump.loc sym_name pattern matching.
# ============================================================================

# --- Single doors: closed_id → open_id ---
# Bulk of this table is auto-populated at startup by
# PairedTransitionScript (name-suffix + consecutive-ID matching).
# Only pairs with non-standard naming that can't be auto-discovered
# remain hardcoded here.
DOOR_PAIRS = {
    2827: 2828,     # shuttanothchest2 → opentanothchest1 (mismatched suffix number)
    3270: 3271,     # cavewitch_door → witchdoor (different name root)
    9563: 9564,     # prisonbarsdoor_locked → prisonbarsdoor_open (_locked not standard)
    11777: 11778,   # fai_varrock_door_taller → fai_varrock_poor_door_open (name mismatch)
    14752: 14753,   # wild_doubledoor_r → wild_doubledoor_open_l (r→open_l)
    134: 135,       # haunteddoorl → haunteddoorr (left/right, not open/close)
    883: 23918,     # rustic_fencegate_l → rustic_openfencegate_l (infix "open")
    # ── metal gates: closed → open (model_1509 + model_1511) ──
    # Hardcoded because the consecutive-ID matcher cross-wires L/R:
    # e.g. 1569 (metalgateclosedr, RIGHT) +2→ 1571 (metalgateopenl, LEFT)
    # passes the 3-char name-root check ("met"=="met") and poisons
    # DOOR_PAIRS_REVERSE[1571] with a RIGHT closed_id. The close handler
    # then fires closeRightDoor instead of closeLeftDoor → wrong position.
    # All 56 variants share the same open pair (1571 left / 1572 right).
    89: 1571, 94: 1571, 1568: 1571, 1600: 1571, 1727: 1571, 2039: 1571,
    2058: 1571, 2115: 1571, 2154: 1571, 2200: 1571, 2255: 1571, 2259: 1571,
    2391: 1571, 2432: 1571, 2673: 1571, 2814: 1571, 2865: 1571, 3506: 1571,
    6451: 1571, 9717: 1571, 9719: 1571, 11721: 1571, 23552: 1571, 37948: 1571,
    37953: 1571, 39657: 1571, 44050: 1571, 44052: 1571,
    90: 1572, 95: 1572, 1569: 1572, 1601: 1572, 1728: 1572, 2041: 1572,
    2060: 1572, 2116: 1572, 2155: 1572, 2199: 1572, 2256: 1572, 2260: 1572,
    2392: 1572, 2433: 1572, 2674: 1572, 2815: 1572, 2866: 1572, 3507: 1572,
    6452: 1572, 9718: 1572, 9720: 1572, 11722: 1572, 23554: 1572, 37952: 1572,
    37954: 1572, 39658: 1572, 44051: 1572, 44053: 1572,
}

# Reverse map (open_id → closed_id)
DOOR_PAIRS_REVERSE = {}
for _c, _o in DOOR_PAIRS.items():
    DOOR_PAIRS_REVERSE.setdefault(_o, _c)

# --- Double doors: left_closed_id → right_closed_id ---
# When you click either half, both halves open/close together.
DOUBLE_DOOR_LEFT_TO_RIGHT = {
    # ── metal gates (model_1509 + model_1511) ──
    # These swing in opposite directions (left +3, right +1) = double door,
    # NOT picket gate (+3 both). 8 moved from GATE table + 21 new.
    89: 90, 94: 95, 1568: 1569, 1600: 1601, 1727: 1728,
    2039: 2041, 2058: 2060, 2115: 2116, 2154: 2155, 2200: 2199,
    2255: 2256, 2259: 2260, 2391: 2392, 2432: 2433, 2673: 2674,
    2814: 2815, 2865: 2866, 3506: 3507, 6451: 6452,
    9717: 9718, 9719: 9720, 11721: 11722, 23552: 23554,
    26081: 26082,  # kr_camelot_metalgate (model_27467)
    37948: 37952, 37953: 37954, 39657: 39658,
    44050: 44051, 44052: 44053,
    # ── double doors ──
    777: 553, 1513: 1511, 1521: 1524, 1522: 1525, 1551: 1549, 1586: 1584, 1732: 1733,
    2011: 2012, 2048: 2049, 2102: 2104, 2416: 5667, 2546: 2548, 2624: 2625,
    3334: 3333, 3782: 3783, 3785: 3786, 4629: 4633, 4631: 4632, 4963: 4964,
    5453: 5454, 6238: 6240, 8738: 8739, 9038: 9039, 10262: 10264, 11621: 11620,
    12349: 12350, 13006: 13007, 13100: 13101, 14751: 14752, 17091: 17093,
    17911: 17912, 18415: 18414, 20698: 20679, 20838: 20837, 21507: 21505,
    22435: 22437, 24059: 24064, 24060: 24062, 24306: 24309, 24565: 24567,
    25526: 25527, 25595: 25594, 25638: 25640, 25708: 25710, 25748: 25750,
    25788: 25790, 25804: 25806, 25814: 25813, 25825: 25827, 26115: 26114,
    30387: 30388, 32404: 32405, 32406: 32407, 33572: 33570, 37937: 37938,
    37963: 37964, 39251: 39253, 42116: 42118, 42124: 42126, 48254: 48255,
    48258: 48259, 48266: 48267, 48724: 48725, 52594: 52597, 52604: 52607,
    53101: 53100, 56158: 56159, 56509: 56507, 56632: 56634, 60222: 60221,
    61336: 61337, 61338: 61339,
}
# Reverse: right → left
DOUBLE_DOOR_RIGHT_TO_LEFT = {r: l for l, r in DOUBLE_DOOR_LEFT_TO_RIGHT.items()}
# Union of both sides for quick "is this a double door?" check
_ALL_DOUBLE_DOOR_IDS = set(DOUBLE_DOOR_LEFT_TO_RIGHT) | set(DOUBLE_DOOR_RIGHT_TO_LEFT)

# --- Picket gates: left_closed_id → right_closed_id ---
# Picket/fence gates swing BOTH halves in the SAME direction (turnAngle ±3
# for both), with dedicated gate coordinate translations.
# Metal gates are in DOUBLE_DOOR_LEFT_TO_RIGHT — they swing in opposite
# directions like doors (left +3, right +1).
GATE_LEFT_TO_RIGHT = {
    # ── fence gates (model_966 + model_967 + model_968) ──
    166: 167, 883: 23917, 1558: 1560, 1730: 1731, 2261: 2262, 2438: 2439,
    3725: 3726, 4311: 4312, 8810: 8811, 9470: 9708, 30165: 30166, 44920: 44921,
    # ── rustic gates (model_7371) ──
    1561: 1562, 12816: 12817, 12986: 12987, 20847: 20848,
    # ── other gate families (non-metal, kept from original table) ──
    12045: 12047, 12723: 12725, 15510: 15512, 15514: 15516,
    20046: 20045, 21403: 21405, 24560: 24561,
    29487: 29486, 29489: 29488, 31954: 31953,
    44036: 44038, 44042: 44043,
}
GATE_RIGHT_TO_LEFT = {r: l for l, r in GATE_LEFT_TO_RIGHT.items()}
_ALL_GATE_IDS = set(GATE_LEFT_TO_RIGHT) | set(GATE_RIGHT_TO_LEFT)

# "Nice" doors (poshdoor) get different sound effects
_NICE_DOOR_IDS = {1540, 1541}  # poshdoor, poshdooropen



# ============================================================================
# Coordinate translations — ported from rsmod
# ============================================================================

def _door_translate_open(x, z, shape, angle):
    """DoorTranslations.translateOpen — coord shift when opening."""
    if shape == SHAPE_WALL_STRAIGHT:
        if angle == ANGLE_WEST:  return (x - 1, z)
        if angle == ANGLE_NORTH: return (x, z + 1)
        if angle == ANGLE_EAST:  return (x + 1, z)
        if angle == ANGLE_SOUTH: return (x, z - 1)
    elif shape == SHAPE_WALL_DIAGONAL:
        if angle == ANGLE_WEST:  return (x, z + 1)
        if angle == ANGLE_NORTH: return (x + 1, z)
        if angle == ANGLE_EAST:  return (x, z - 1)
        if angle == ANGLE_SOUTH: return (x - 1, z)
    return (x, z)


def _door_translate_close(x, z, shape, angle):
    """DoorTranslations.translateClose — coord shift when closing.
    Also used to find the right-half offset from left-half position."""
    if shape == SHAPE_WALL_STRAIGHT:
        if angle == ANGLE_WEST:  return (x, z + 1)
        if angle == ANGLE_NORTH: return (x + 1, z)
        if angle == ANGLE_EAST:  return (x, z - 1)
        if angle == ANGLE_SOUTH: return (x - 1, z)
    elif shape == SHAPE_WALL_DIAGONAL:
        if angle == ANGLE_WEST:  return (x + 1, z)
        if angle == ANGLE_NORTH: return (x, z - 1)
        if angle == ANGLE_EAST:  return (x - 1, z)
        if angle == ANGLE_SOUTH: return (x, z + 1)
    return (x, z)


def _door_translate_open_opposite(x, z, shape, angle):
    """DoorTranslations.translateOpenOpposite — used by double doors."""
    if shape == SHAPE_WALL_STRAIGHT:
        if angle == ANGLE_WEST:  return (x + 1, z)
        if angle == ANGLE_NORTH: return (x, z - 1)
        if angle == ANGLE_EAST:  return (x - 1, z)
        if angle == ANGLE_SOUTH: return (x, z + 1)
    elif shape == SHAPE_WALL_DIAGONAL:
        if angle == ANGLE_WEST:  return (x, z - 1)
        if angle == ANGLE_NORTH: return (x - 1, z)
        if angle == ANGLE_EAST:  return (x, z + 1)
        if angle == ANGLE_SOUTH: return (x + 1, z)
    return (x, z)


def _door_translate_close_opposite(x, z, shape, angle):
    """DoorTranslations.translateCloseOpposite — used by double door close."""
    if shape == SHAPE_WALL_STRAIGHT:
        if angle == ANGLE_WEST:  return (x, z - 1)
        if angle == ANGLE_NORTH: return (x - 1, z)
        if angle == ANGLE_EAST:  return (x, z + 1)
        if angle == ANGLE_SOUTH: return (x + 1, z)
    elif shape == SHAPE_WALL_DIAGONAL:
        if angle == ANGLE_WEST:  return (x - 1, z)
        if angle == ANGLE_NORTH: return (x, z + 1)
        if angle == ANGLE_EAST:  return (x + 1, z)
        if angle == ANGLE_SOUTH: return (x, z - 1)
    return (x, z)


def _gate_right_open(x, z, shape, angle):
    """GateTranslations.rightGateOpen — where right gate half lands."""
    if shape == SHAPE_WALL_STRAIGHT:
        if angle == ANGLE_WEST:  return (x - 2, z - 1)
        if angle == ANGLE_NORTH: return (x - 1, z + 2)
        if angle == ANGLE_EAST:  return (x + 2, z + 1)
        if angle == ANGLE_SOUTH: return (x + 1, z - 2)
    return (x, z)

# ============================================================================
# Single door handler
# ============================================================================

def _schedule_door_revert(loc_world, opened, original):
    """Schedule the auto-close revert for one door swap.

    opened   = (loc_id, x, z, level, shape, angle) as placed by the open
    original = (loc_id, x, z, level, shape, angle) as it was before
               (base_id for multiloc doors — restore the physical loc)

    Mirrors rsmod LocRepository.add(loc, duration): keyed dedupe on the
    opened loc, and a validity check at fire time (LocCycleDuration
    validator) — if the opened loc is no longer present in _changes
    (player closed it manually), the revert is a no-op. The revert
    uses swap_loc — the same Pattern 2 queue as a manual close — so
    observer/late-joiner/rebuild consistency is inherited from the
    verified close path.
    """
    o_id, ox, oz, o_level, o_shape, o_angle = opened
    layer = loc_world._shape_to_layer(o_shape)
    key = (ox, oz, o_level, layer, o_id, o_angle)

    def _revert(_all_sessions):
        entry = loc_world._changes.get((ox, oz, o_level, layer))
        if (entry is None or entry.get("deleted")
                or entry.get("id") != o_id
                or entry.get("angle") != o_angle):
            return  # manually closed / changed since — validator no-op
        c_id, cx, cz, c_level, c_shape, c_angle = original
        # o_level == c_level always — door translations never change
        # level; swap_loc takes the single shared level.
        loc_world.swap_loc(ox, oz, o_level, o_id, o_shape, o_angle,
                           c_id, to_x=cx, to_z=cz,
                           to_shape=c_shape, to_angle=c_angle)

    loc_world.schedule_revert(key, _revert)


def _do_single_open_ml(session, loc_world, loc_id, base_id,
                       x, z, level, shape, angle):
    """Open one door — multiloc-aware variant.

    loc_id  = resolved variant (for DOOR_PAIRS lookup → open_id).
    base_id = physical loc placed in the world (for loc_del).
    For non-multiloc callers these are the same value.
    """
    open_id = DOOR_PAIRS.get(loc_id)
    if open_id is None:
        return False
    new_angle = (angle + 1) & 3
    new_x, new_z = _door_translate_open(x, z, shape, angle)
    loc_world.swap_loc(x, z, level, base_id, shape, angle,
                       open_id, to_x=new_x, to_z=new_z,
                       to_angle=new_angle)
    _schedule_door_revert(loc_world,
                          (open_id, new_x, new_z, level, shape, new_angle),
                          (base_id, x, z, level, shape, angle))
    return True


def _do_single_close_ml(session, loc_world, loc_id, base_id,
                        x, z, level, shape, angle):
    """Close one door — multiloc-aware variant.

    loc_id  = resolved variant (for DOOR_PAIRS_REVERSE → closed_id).
    base_id = physical loc placed in the world (for loc_del).
    """
    closed_id = DOOR_PAIRS_REVERSE.get(loc_id)
    if closed_id is None:
        return False
    new_angle = (angle - 1) & 3
    new_x, new_z = _door_translate_close(x, z, shape, angle)
    loc_world.swap_loc(x, z, level, base_id, shape, angle,
                       closed_id, to_x=new_x, to_z=new_z,
                       to_angle=new_angle)
    return True


def _schedule_gate_revert(loc_world, opened_halves, closed_halves):
    """Schedule the auto-close revert for a gate open (move #15b).

    opened_halves / closed_halves: lists of
    (loc_id, x, z, level, shape, angle), 1 or 2 entries each, LEFT
    half FIRST when present (a partner-less lone half is a 1-entry
    list). Keyed on the first opened half's
    (x, z, level, layer, id, angle) — re-opening the same gate
    replaces the pending revert (rsmod removeExisting), matching
    _schedule_door_revert.

    rsmod parity: PicketGate.kt attaches GateConstants.DURATION = 500
    to every gate delta, so opened gates auto-close after 5 minutes
    there. We model it as one explicit compound inverse.

    Validity (fire time): EVERY opened half must still be live in
    _changes — entry present, not deleted, id AND angle match
    (per-half mirror of _schedule_door_revert's validator). A half
    manually closed since means the whole revert no-ops; the manual
    close already restored both halves.

    Ordering: remove BOTH opened halves before placing either closed
    half — the same overlap constraint as the open/close paths.
    """
    o_id, ox, oz, o_level, o_shape, o_angle = opened_halves[0]
    key = (ox, oz, o_level, loc_world._shape_to_layer(o_shape),
           o_id, o_angle)

    def _revert(_all_sessions):
        for (h_id, hx, hz, h_level, h_shape, h_angle) in opened_halves:
            layer = loc_world._shape_to_layer(h_shape)
            entry = loc_world._changes.get((hx, hz, h_level, layer))
            if (entry is None or entry.get("deleted")
                    or entry.get("id") != h_id
                    or entry.get("angle") != h_angle):
                return  # manually closed / changed since — no-op
        for (h_id, hx, hz, h_level, h_shape, h_angle) in opened_halves:
            loc_world.remove_loc(hx, hz, h_level, h_id, h_shape,
                                 h_angle)
        for (h_id, hx, hz, h_level, h_shape, h_angle) in closed_halves:
            loc_world.place_loc(hx, hz, h_level, h_id, h_shape,
                                h_angle)

    loc_world.schedule_revert(key, _revert)


# ============================================================================
# Double door handler  (ported from rsmod DoubleDoorScript.kt)
# ============================================================================

def _do_double_open(session, loc_world, clicked_id, x, z, level, shape, angle):
    """Open both halves of a double door.
    Ported exactly from rsmod DoubleDoorScript.kt openLeftDoor / openRightDoor.
    """
    is_left = clicked_id in DOUBLE_DOOR_LEFT_TO_RIGHT
    is_right = clicked_id in DOUBLE_DOOR_RIGHT_TO_LEFT

    if is_left:
        # openLeftDoor(left):
        #   1. del(left), add(left.openCoords(), turnAngle(+3))
        #   2. right = findExact(left.closeCoords(), closed_right)
        #   3. if right: del(right), add(right.openCoords(), turnAngle(+1))
        left_id = clicked_id
        right_id = DOUBLE_DOOR_LEFT_TO_RIGHT[clicked_id]
        left_open_id = DOOR_PAIRS.get(left_id)
        right_open_id = DOOR_PAIRS.get(right_id)
        if left_open_id is None or right_open_id is None:
            return False

        # Open left
        l_new_angle = (angle + 3) & 3
        l_new_x, l_new_z = _door_translate_open(x, z, shape, angle)
        loc_world.swap_loc(x, z, level, left_id, shape, angle,
                           left_open_id, to_x=l_new_x, to_z=l_new_z,
                           to_angle=l_new_angle)
        _schedule_door_revert(loc_world,
                              (left_open_id, l_new_x, l_new_z, level, shape, l_new_angle),
                              (left_id, x, z, level, shape, angle))

        # Find right partner at translateClose(left)
        rx, rz = _door_translate_close(x, z, shape, angle)
        r_shape, r_angle = loc_world.live_loc_is(rx, rz, level, right_id)
        if r_shape is not None:
            r_new_angle = (r_angle + 1) & 3
            r_new_x, r_new_z = _door_translate_open(rx, rz, shape, r_angle)
            loc_world.swap_loc(rx, rz, level, right_id, shape, r_angle,
                               right_open_id, to_x=r_new_x,
                               to_z=r_new_z, to_angle=r_new_angle)
            _schedule_door_revert(loc_world,
                                  (right_open_id, r_new_x, r_new_z, level, shape, r_new_angle),
                                  (right_id, rx, rz, level, shape, r_angle))

    elif is_right:
        # openRightDoor(right):
        #   1. del(right), add(right.openCoords(), turnAngle(+1))
        #   2. left = findExact(right.closeCoordsOpposite(), closed_left)
        #   3. if left: del(left), add(left.openCoords(), turnAngle(+3))
        right_id = clicked_id
        left_id = DOUBLE_DOOR_RIGHT_TO_LEFT[clicked_id]
        right_open_id = DOOR_PAIRS.get(right_id)
        left_open_id = DOOR_PAIRS.get(left_id)
        if right_open_id is None or left_open_id is None:
            return False

        # Open right
        r_new_angle = (angle + 1) & 3
        r_new_x, r_new_z = _door_translate_open(x, z, shape, angle)
        loc_world.swap_loc(x, z, level, right_id, shape, angle,
                           right_open_id, to_x=r_new_x, to_z=r_new_z,
                           to_angle=r_new_angle)
        _schedule_door_revert(loc_world,
                              (right_open_id, r_new_x, r_new_z, level, shape, r_new_angle),
                              (right_id, x, z, level, shape, angle))

        # Find left partner at translateCloseOpposite(right)
        lx, lz = _door_translate_close_opposite(x, z, shape, angle)
        l_shape, l_angle = loc_world.live_loc_is(lx, lz, level, left_id)
        if l_shape is not None:
            l_new_angle = (l_angle + 3) & 3
            l_new_x, l_new_z = _door_translate_open(lx, lz, shape, l_angle)
            loc_world.swap_loc(lx, lz, level, left_id, shape, l_angle,
                               left_open_id, to_x=l_new_x,
                               to_z=l_new_z, to_angle=l_new_angle)
            _schedule_door_revert(loc_world,
                                  (left_open_id, l_new_x, l_new_z, level, shape, l_new_angle),
                                  (left_id, lx, lz, level, shape, l_angle))

    else:
        return False

    logger.info(f"[{session.username}] Double door opened: L {left_id}, R {right_id}")
    return True


def _do_double_close(session, loc_world, clicked_id, x, z, level, shape, angle):
    """Close both halves of a double door.
    Ported exactly from rsmod DoubleDoorScript.kt closeLeftDoor / closeRightDoor.
    """
    closed_id = DOOR_PAIRS_REVERSE.get(clicked_id)
    if closed_id is None:
        return False
    is_left_open = closed_id in DOUBLE_DOOR_LEFT_TO_RIGHT
    is_right_open = closed_id in DOUBLE_DOOR_RIGHT_TO_LEFT

    if is_left_open:
        # closeLeftDoor(openLeft):
        #   1. del(openLeft), add(openLeft.closeCoordsOpposite(), closedLeft, turnAngle(+1))
        #   2. right = findExact(openLeft.openCoordsOpposite(), opened_right)
        #   3. if right: del(right), add(right.closeCoords(), closedRight, turnAngle(+3))
        left_open_id = clicked_id
        left_closed_id = closed_id
        right_closed_id = DOUBLE_DOOR_LEFT_TO_RIGHT[closed_id]
        right_open_id = DOOR_PAIRS.get(right_closed_id)
        if right_open_id is None:
            return False

        # Close left: closeCoordsOpposite + turnAngle(+1)
        l_new_angle = (angle + 1) & 3
        l_new_x, l_new_z = _door_translate_close_opposite(x, z, shape, angle)
        loc_world.swap_loc(x, z, level, left_open_id, shape, angle,
                           left_closed_id, to_x=l_new_x,
                           to_z=l_new_z, to_angle=l_new_angle)

        # Find right partner at openCoordsOpposite(openLeft)
        rx, rz = _door_translate_open_opposite(x, z, shape, angle)
        r_shape, r_angle = loc_world.live_loc_is(rx, rz, level,
                                                 right_open_id)
        if r_shape is not None:
            r_new_angle = (r_angle + 3) & 3
            r_new_x, r_new_z = _door_translate_close(rx, rz, shape, r_angle)
            loc_world.swap_loc(rx, rz, level, right_open_id, shape,
                               r_angle, right_closed_id,
                               to_x=r_new_x, to_z=r_new_z,
                               to_angle=r_new_angle)

    elif is_right_open:
        # closeRightDoor(openRight):
        #   1. del(openRight), add(openRight.closeCoords(), closedRight, turnAngle(+3))
        #   2. left = findExact(openRight.openCoordsOpposite(), opened_left)
        #   3. if left: del(left), add(left.closeCoordsOpposite(), closedLeft, turnAngle(+1))
        right_open_id = clicked_id
        right_closed_id = closed_id
        left_closed_id = DOUBLE_DOOR_RIGHT_TO_LEFT[closed_id]
        left_open_id = DOOR_PAIRS.get(left_closed_id)
        if left_open_id is None:
            return False

        # Close right: closeCoords + turnAngle(+3)
        r_new_angle = (angle + 3) & 3
        r_new_x, r_new_z = _door_translate_close(x, z, shape, angle)
        loc_world.swap_loc(x, z, level, right_open_id, shape, angle,
                           right_closed_id, to_x=r_new_x,
                           to_z=r_new_z, to_angle=r_new_angle)

        # Find left partner at openCoordsOpposite(openRight)
        lx, lz = _door_translate_open_opposite(x, z, shape, angle)
        l_shape, l_angle = loc_world.live_loc_is(lx, lz, level,
                                                 left_open_id)
        if l_shape is not None:
            l_new_angle = (l_angle + 1) & 3
            l_new_x, l_new_z = _door_translate_close_opposite(lx, lz, shape, l_angle)
            loc_world.swap_loc(lx, lz, level, left_open_id, shape,
                               l_angle, left_closed_id,
                               to_x=l_new_x, to_z=l_new_z,
                               to_angle=l_new_angle)

    else:
        return False

    logger.info(f"[{session.username}] Double door closed")
    return True


# ============================================================================
# Gate handler  (ported from rsmod PicketGate.kt)
# ============================================================================

def _do_gate_open(session, loc_world, clicked_id, x, z, level, shape, angle):
    """Open both halves of a gate.
    Ported exactly from rsmod PicketGate.kt openLeftGate / openRightGate.
    Both halves use turnAngle(+3). Gates use leftGateOpen / rightGateOpen translations.
    """
    is_left = clicked_id in GATE_LEFT_TO_RIGHT
    is_right = clicked_id in GATE_RIGHT_TO_LEFT

    if is_left:
        # openLeftGate(left):
        #   1. right = findExact(left.coords + leftGateRightPair(left), closed_right)
        #   2. del(left), del(right) if found
        #   3. add opened_left at left.coords + leftGateOpen(left), turnAngle(+3)
        #   4. if right: add opened_right at right.coords + rightGateOpen(right), turnAngle(+3)
        left_id = clicked_id
        right_id = GATE_LEFT_TO_RIGHT[clicked_id]
        left_open_id = DOOR_PAIRS.get(left_id)
        right_open_id = DOOR_PAIRS.get(right_id)
        if left_open_id is None or right_open_id is None:
            return False

        # Find right partner at leftGateRightPair(left) = translateClose(left)
        rx, rz = _door_translate_close(x, z, shape, angle)
        r_shape, r_angle = loc_world.live_loc_is(rx, rz, level, right_id)

        # Del both — both dels before either add (a half's opened
        # position can overlap the other half's current tile)
        loc_world.remove_loc(x, z, level, left_id, shape, angle)
        if r_shape is not None:
            loc_world.remove_loc(rx, rz, level, right_id, shape, r_angle)

        # Add opened left: leftGateOpen + turnAngle(+3)
        l_new_angle = (angle + 3) & 3
        l_new_x, l_new_z = _door_translate_open(x, z, shape, angle)
        loc_world.place_loc(l_new_x, l_new_z, level, left_open_id,
                            shape, l_new_angle)
        # Auto-close (move #15b) — LEFT half first, keys the revert
        opened = [(left_open_id, l_new_x, l_new_z, level, shape,
                   l_new_angle)]
        closed = [(left_id, x, z, level, shape, angle)]

        # Add opened right: rightGateOpen + turnAngle(+3)
        if r_shape is not None:
            r_new_angle = (r_angle + 3) & 3
            r_new_x, r_new_z = _gate_right_open(rx, rz, shape, r_angle)
            loc_world.place_loc(r_new_x, r_new_z, level, right_open_id,
                                shape, r_new_angle)
            opened.append((right_open_id, r_new_x, r_new_z, level,
                           shape, r_new_angle))
            closed.append((right_id, rx, rz, level, shape, r_angle))
        _schedule_gate_revert(loc_world, opened, closed)

    elif is_right:
        # openRightGate(right):
        #   1. left = findExact(right.coords - leftGateRightPair(right), closed_left)
        #   2. del(left) if found, del(right)
        #   3. if left: add opened_left at left.coords + leftGateOpen(left), turnAngle(+3)
        #   4. add opened_right at right.coords + rightGateOpen(right), turnAngle(+3)
        right_id = clicked_id
        left_id = GATE_RIGHT_TO_LEFT[clicked_id]
        right_open_id = DOOR_PAIRS.get(right_id)
        left_open_id = DOOR_PAIRS.get(left_id)
        if right_open_id is None or left_open_id is None:
            return False

        # Find left partner at -leftGateRightPair(right) = translateCloseOpposite(right)
        lx, lz = _door_translate_close_opposite(x, z, shape, angle)
        l_shape, l_angle = loc_world.live_loc_is(lx, lz, level, left_id)

        # Del both — both dels before either add (a half's opened
        # position can overlap the other half's current tile)
        if l_shape is not None:
            loc_world.remove_loc(lx, lz, level, left_id, shape, l_angle)
        loc_world.remove_loc(x, z, level, right_id, shape, angle)

        # Add opened left: leftGateOpen + turnAngle(+3)
        # Auto-close (move #15b) — LEFT half first (keys the revert)
        # when present; a partner-less lone half keys on itself.
        opened = []
        closed = []
        if l_shape is not None:
            l_new_angle = (l_angle + 3) & 3
            l_new_x, l_new_z = _door_translate_open(lx, lz, shape, l_angle)
            loc_world.place_loc(l_new_x, l_new_z, level, left_open_id,
                                shape, l_new_angle)
            opened.append((left_open_id, l_new_x, l_new_z, level,
                           shape, l_new_angle))
            closed.append((left_id, lx, lz, level, shape, l_angle))

        # Add opened right: rightGateOpen + turnAngle(+3)
        r_new_angle = (angle + 3) & 3
        r_new_x, r_new_z = _gate_right_open(x, z, shape, angle)
        loc_world.place_loc(r_new_x, r_new_z, level, right_open_id,
                            shape, r_new_angle)
        opened.append((right_open_id, r_new_x, r_new_z, level, shape,
                       r_new_angle))
        closed.append((right_id, x, z, level, shape, angle))
        _schedule_gate_revert(loc_world, opened, closed)

    else:
        return False

    logger.info(f"[{session.username}] Gate opened: L {left_id}, R {right_id}")
    return True


def _do_gate_close(session, loc_world, clicked_id, x, z, level, shape, angle):
    """Close both halves of a gate.
    Ported exactly from rsmod PicketGate.kt closeLeftGate / closeRightGate.
    Both halves use turnAngle(-3) = turnAngle(+1).
    leftGateClose(s,a) = leftGateOpen(s, a.turn(3)) = _door_translate_open(x,z,s,(a+3)&3)
    rightGateClose(s,a) = rightGateOpen(s, a.turn(3)) = _gate_right_open(x,z,s,(a+3)&3)
    """
    closed_id = DOOR_PAIRS_REVERSE.get(clicked_id)
    if closed_id is None:
        return False

    is_left_open = closed_id in GATE_LEFT_TO_RIGHT
    is_right_open = closed_id in GATE_RIGHT_TO_LEFT

    if is_left_open:
        # closeLeftGate(left):
        #   1. right = findExact(left.coords + leftGateRightPair(left), opened_right)
        #   2. del(left), del(right) if found
        #   3. add closed_left at left.coords + leftGateClose(left), turnAngle(-3)
        #   4. if right: add closed_right at right.coords + rightGateClose(right), turnAngle(-3)
        left_open_id = clicked_id
        left_closed_id = closed_id
        right_closed_id = GATE_LEFT_TO_RIGHT[closed_id]
        right_open_id = DOOR_PAIRS.get(right_closed_id)
        logger.info(f"[DD_CLOSE_LEFT] left_closed={left_closed_id} right_closed={right_closed_id} right_open={right_open_id}")
        if right_open_id is None:
            logger.info(f"[DD_CLOSE_LEFT] BAIL: DOOR_PAIRS[{right_closed_id}] is None — falling through to single close!")
            return False

        # Find right partner at leftGateRightPair(openLeft) = translateClose(openLeft)
        rx, rz = _door_translate_close(x, z, shape, angle)
        r_shape, r_angle = loc_world.live_loc_is(rx, rz, level,
                                                 right_open_id)

        # Del both — both dels before either add (a half's opened
        # position can overlap the other half's current tile)
        loc_world.remove_loc(x, z, level, left_open_id, shape, angle)
        if r_shape is not None:
            loc_world.remove_loc(rx, rz, level, right_open_id, shape,
                                 r_angle)

        # Add closed left: leftGateClose + turnAngle(-3) = turnAngle(+1)
        l_new_angle = (angle + 1) & 3
        l_new_x, l_new_z = _door_translate_open(x, z, shape, (angle + 3) & 3)
        loc_world.place_loc(l_new_x, l_new_z, level, left_closed_id,
                            shape, l_new_angle)

        # Add closed right: rightGateClose + turnAngle(-3) = turnAngle(+1)
        if r_shape is not None:
            r_new_angle = (r_angle + 1) & 3
            r_new_x, r_new_z = _gate_right_open(rx, rz, shape, (r_angle + 3) & 3)
            loc_world.place_loc(r_new_x, r_new_z, level,
                                right_closed_id, shape, r_new_angle)

    elif is_right_open:
        # closeRightGate(right):
        #   1. left = findExact(right.coords - leftGateRightPair(right), opened_left)
        #   2. del(left) if found, del(right)
        #   3. if left: add closed_left at left.coords + leftGateClose(left), turnAngle(-3)
        #   4. add closed_right at right.coords + rightGateClose(right), turnAngle(-3)
        right_open_id = clicked_id
        right_closed_id = closed_id
        left_closed_id = GATE_RIGHT_TO_LEFT[closed_id]
        left_open_id = DOOR_PAIRS.get(left_closed_id)
        if left_open_id is None:
            return False

        # Find left partner at -leftGateRightPair(openRight) = translateCloseOpposite(openRight)
        lx, lz = _door_translate_close_opposite(x, z, shape, angle)
        l_shape, l_angle = loc_world.live_loc_is(lx, lz, level,
                                                 left_open_id)

        # Del both — both dels before either add (a half's opened
        # position can overlap the other half's current tile)
        if l_shape is not None:
            loc_world.remove_loc(lx, lz, level, left_open_id, shape,
                                 l_angle)
        loc_world.remove_loc(x, z, level, right_open_id, shape, angle)

        # Add closed left: leftGateClose + turnAngle(-3) = turnAngle(+1)
        if l_shape is not None:
            l_new_angle = (l_angle + 1) & 3
            l_new_x, l_new_z = _door_translate_open(lx, lz, shape, (l_angle + 3) & 3)
            loc_world.place_loc(l_new_x, l_new_z, level,
                                left_closed_id, shape, l_new_angle)

        # Add closed right: rightGateClose + turnAngle(-3) = turnAngle(+1)
        r_new_angle = (angle + 1) & 3
        r_new_x, r_new_z = _gate_right_open(x, z, shape, (angle + 3) & 3)
        loc_world.place_loc(r_new_x, r_new_z, level, right_closed_id,
                            shape, r_new_angle)

    else:
        return False

    logger.info(f"[{session.username}] Gate closed")
    return True


# ============================================================================
# Top-level handlers — registered as generic "open"/"close" on kind="loc"
# ============================================================================

def _pick_sound(loc_id, opening):
    """Choose a sound synth for this loc."""
    if loc_id in _ALL_GATE_IDS:
        return SYNTH_PICKETGATE_OPEN if opening else SYNTH_PICKETGATE_CLOSE
    if loc_id in _NICE_DOOR_IDS:
        return SYNTH_NICEDOOR_OPEN if opening else SYNTH_NICEDOOR_CLOSE
    return SYNTH_DOOR_OPEN if opening else SYNTH_DOOR_CLOSE


def handle_door_open(session, dispatcher, target):
    """Generic handler for op_text='Open' on locs."""
    # base_id = the physical loc placed in the world (multiloc base).
    # loc_id  = the resolved variant (has the DOOR_PAIRS entry).
    # For non-multiloc locs these are the same value.
    base_id = target.get("base_id", target["id"])
    loc_id = target["id"]
    x, z = target["x"], target["z"]
    loc_world = getattr(dispatcher, 'loc_world', None)
    if loc_world is None:
        dispatcher.send_message(session, "Nothing interesting happens.")
        return

    level = session.cur_level
    # Shape lookup uses base_id — that's what's placed in the world.
    shape, angle = _resolve_shape_angle(loc_world, x, z, level, base_id)

    # Try gates first, then double doors, then single.
    # DOOR_PAIRS / gate / double-door lookups use loc_id (resolved).
    # Physical del/add inside _do_single_open_ml uses base_id.
    ok = False
    if loc_id in _ALL_GATE_IDS:
        ok = _do_gate_open(session, loc_world, loc_id, x, z, level, shape, angle)
    elif loc_id in _ALL_DOUBLE_DOOR_IDS:
        ok = _do_double_open(session, loc_world, loc_id, x, z, level, shape, angle)

    if not ok:
        ok = _do_single_open_ml(session, loc_world, loc_id, base_id,
                                x, z, level, shape, angle)

    if ok:
        _send_synth_sound(session, _pick_sound(loc_id, True))
        logger.info(f"[{session.username}] Opened loc {loc_id} "
                     f"(base {base_id}) at ({x},{z})")
    else:
        logger.info(f"[{session.username}] Door open: no pair for loc {loc_id}")
        dispatcher.send_message(session, "The door doesn't budge.")


def handle_door_close(session, dispatcher, target):
    """Generic handler for op_text='Close' on locs."""
    base_id = target.get("base_id", target["id"])
    loc_id = target["id"]
    x, z = target["x"], target["z"]
    loc_world = getattr(dispatcher, 'loc_world', None)
    if loc_world is None:
        dispatcher.send_message(session, "Nothing interesting happens.")
        return

    level = session.cur_level
    shape, angle = _resolve_shape_angle(loc_world, x, z, level, base_id)

    closed_id = DOOR_PAIRS_REVERSE.get(loc_id)
    if closed_id is None:
        dispatcher.send_message(session, "The door doesn't budge.")
        return

    ok = False
    if closed_id in _ALL_GATE_IDS:
        ok = _do_gate_close(session, loc_world, loc_id, x, z, level, shape, angle)
    elif closed_id in _ALL_DOUBLE_DOOR_IDS:
        ok = _do_double_close(session, loc_world, loc_id, x, z, level, shape, angle)

    if not ok:
        ok = _do_single_close_ml(session, loc_world, loc_id, base_id,
                                 x, z, level, shape, angle)

    if ok:
        _send_synth_sound(session, _pick_sound(loc_id, False))
        logger.info(f"[{session.username}] Closed loc {loc_id} "
                     f"(base {base_id}) at ({x},{z})")
    else:
        dispatcher.send_message(session, "The door doesn't budge.")