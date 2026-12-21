"""Choose a validated step with diagonal, horizontal, then vertical priority."""
from engine.game.step_validator import MoveRestrict, can_travel


def validated_step(collision, level, src_x, src_z, dest_x, dest_z,
                   extra_flag=0, size=1, avoid=None, restrict=MoveRestrict.NORMAL):
    """
    Return the next validated step from (src_x, src_z) toward (dest_x,
    dest_z) for a size x size entity. Returns (new_x, new_z) or None if
    fully blocked.

    Tries diagonal first, then horizontal-only, then vertical-only —
    rsmod StepFactory.validated().

    `avoid` — optional (x, z, width, length) rectangle excluded by combat
    even when the mover ignores general occupancy.
    """
    sign_x = _sign(dest_x - src_x)
    sign_z = _sign(dest_z - src_z)

    def ok(dx, dz):
        if not can_travel(collision, level, src_x, src_z, dx, dz,
                          size=size, extra_flag=extra_flag, restrict=restrict):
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
