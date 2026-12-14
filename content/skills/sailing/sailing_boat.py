"""Handle the revision-243 SET_HEADING packet while navigating."""

import logging

from api.sailing.boat_movement import ANGLE_UNITS
from content.skills.sailing.sailing_defs import (
    FACILITY_LOCKEDIN_NAVIGATING, VB_BOAT_FACILITY_LOCKEDIN,
)

logger = logging.getLogger("rsprox.sailing.boat")


def handle_set_heading(session, heading, players):
    """SET_HEADING (revision 243): heading 0-15 — the
    0-2048 angle / 128. The client computes the 16-way direction
    from the world click while the default tile mode is `heading`,
    which is why every captured angle is a multiple of 128; the
    click→direction math lives entirely client-side (masterplan
    finding 4).

    Gates (handover SL3 spec): aboard + at the helm + facility
    lockedin == 3 (the helm machine's navigating state). A
    well-behaved client only sends the packet in exactly that
    state — the helm machine owns the tile mode — so anything
    else is stale or forged: dropped silently. Sets target_angle
    and lets the helm apply the heading-start setting.
    Decoded handler signature (session, heading, players),
    players unused."""
    boat = getattr(session, "sailing_boat", None)
    if boat is None or not boat.at_helm:
        return
    if session.varps.get_varbit(VB_BOAT_FACILITY_LOCKEDIN) \
            != FACILITY_LOCKEDIN_NAVIGATING:
        return
    if heading is None or not 0 <= heading <= 15:
        return
    boat.target_angle = heading * (ANGLE_UNITS // 16)
    logger.debug(f"[{session.username}] SET_HEADING {heading} → "
                 f"target_angle {boat.target_angle}")

    from content.skills.sailing.sailing_helm import raise_sail_for_heading
    raise_sail_for_heading(session, boat)
