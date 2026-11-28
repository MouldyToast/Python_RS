"""
Step factory — ported from rsmod StepFactory.kt (+ api/route
StepFactory.kt: Session C adds the size parameter and the `avoid`
rectangle).

Provides validated_step(): given a source and destination, returns the next
collision-checked single-tile step with diagonal→horizontal→vertical fallback.
"""
from engine.game.step_validator import can_travel


def validated_step(collision, level, src_x, src_z, dest_x, dest_z,
                   extra_flag=0, size=1, avoid=None):
    """
    Return the next validated step from (src_x, src_z) toward (dest_x,
    dest_z) for a size x size entity. Returns (new_x, new_z) or None if
    fully blocked.

    Tries diagonal first, then horizontal-only, then vertical-only —
    rsmod StepFactory.validated().

    `avoid` — optional (x, z, width, length) rectangle no candidate
    footprint may intersect. This stands in for rsmod's dynamic entity
    occupancy collision: players write BLOCK_NPCS onto their tiles
    (engine Player.kt:68 blockWalkCollisionFlag) and NPC steps validate
    with extraFlag=BLOCK_NPCS (api/route StepFactory.kt:165
    validatedCollisionFlag), so an NPC can never step onto a player.
    This server doesn't maintain per-tick occupancy flags; rejecting
    steps whose footprint would overlap the (single) player is the
    behavioral equivalent.
    """
    # sign of direction
    sign_x = _sign(dest_x - src_x)
    sign_z = _sign(dest_z - src_z)

    def ok(dx, dz):
        if not can_travel(collision, level, src_x, src_z, dx, dz,
                          size=size, extra_flag=extra_flag):
            return False
        if avoid is not None:
            ax, az, aw, al = avoid
            nx, nz = src_x + dx, src_z + dz
            if nx < ax + aw and ax < nx + size \
                    and nz < az + al and az < nz + size:
                return False        # footprint would overlap `avoid`
        return True

    # Try diagonal (both axes)
    if sign_x != 0 and sign_z != 0:
        if ok(sign_x, sign_z):
            return (src_x + sign_x, src_z + sign_z)

    # Fall back to horizontal only
    if sign_x != 0:
        if ok(sign_x, 0):
            return (src_x + sign_x, src_z)

    # Fall back to vertical only
    if sign_z != 0:
        if ok(0, sign_z):
            return (src_x, src_z + sign_z)

    return None  # fully blocked


def _sign(val):
    if val > 0:
        return 1
    elif val < 0:
        return -1
    return 0
