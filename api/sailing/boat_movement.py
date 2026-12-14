"""Coastal movement from TSPS BoatMovement.ts and HeadingUtils.ts (4ced4a7)."""

from math import ceil, cos, floor, hypot, pi, sin

from api.sailing.boat_collision import FINE_UNITS_PER_TILE, can_occupy

ANGLE_UNITS = 2048
HALF_TURN = ANGLE_UNITS // 2
TURN_RATE = 128
MOVE_STEP = FINE_UNITS_PER_TILE // 2


def angle_to_fine_delta(angle, distance):
    radians = (angle % ANGLE_UNITS) * pi / HALF_TURN
    return floor(-sin(radians) * distance + 0.5), floor(-cos(radians) * distance + 0.5)


def _path_clear(boat, dx, dz, is_sailable):
    """Check the whole path in steps no larger than half a tile."""
    steps = max(1, ceil(hypot(dx, dz) / MOVE_STEP))
    previous = boat.fine_x, boat.fine_z
    for step in range(1, steps + 1):
        x = boat.fine_x + floor(dx * step / steps + 0.5)
        z = boat.fine_z + floor(dz * step / steps + 0.5)
        if not can_occupy(boat, x, z, boat.angle, is_sailable, previous):
            return False
        previous = x, z
    return True


def tick_boat(boat, is_sailable=None):
    """Apply the helm's speed and heading targets, then advance the hull."""
    target = -boat.target_speed if boat.reverse else boat.target_speed
    change = target - boat.speed
    boat.speed += max(-boat.acceleration, min(boat.acceleration, change))

    clockwise = (boat.target_angle - boat.angle) % ANGLE_UNITS
    delta = clockwise if clockwise <= HALF_TURN else clockwise - ANGLE_UNITS
    if delta:
        turn = max(-TURN_RATE, min(TURN_RATE, delta))
        angle = (boat.angle + turn) % ANGLE_UNITS
        if is_sailable is None or can_occupy(boat, boat.fine_x, boat.fine_z, angle, is_sailable):
            boat.angle = angle

    distance = abs(boat.speed)
    if distance == 0:
        return
    travel = boat.angle + HALF_TURN if boat.speed < 0 else boat.angle
    dx, dz = angle_to_fine_delta(travel, distance)
    if is_sailable is None or _path_clear(boat, dx, dz, is_sailable):
        boat.fine_x += dx
        boat.fine_z += dz
        return

    # TSPS tries the complete north/south component before east/west.
    for slide_x, slide_z in ((0, dz), (dx, 0)):
        if (slide_x or slide_z) and _path_clear(boat, slide_x, slide_z, is_sailable):
            boat.fine_x += slide_x
            boat.fine_z += slide_z
            return

    start_x, start_z = boat.fine_x, boat.fine_z
    for sampled in range(MOVE_STEP, distance + MOVE_STEP, MOVE_STEP):
        dx, dz = angle_to_fine_delta(travel, min(sampled, distance))
        x, z = start_x + dx, start_z + dz
        if not can_occupy(boat, x, z, boat.angle, is_sailable):
            boat.speed = 0
            break
        boat.fine_x, boat.fine_z = x, z
