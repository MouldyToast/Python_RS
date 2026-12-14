"""
content/skills/sailing/sailing_boat.py — Boat kinematics (SL1).

Server-side per-tick integration of the ridden boat's pose
(fine_x, fine_z, angle, speed), driving:
  - the per-tick WORLDENTITY_INFO_V7 op-2 blocks
    (net/worldentity_info.build_worldentity_packets)
  - the dynamic ride anchor (session.worldentity_ride is REWRITTEN
    every tick with the boat's live tile, so every existing consumer —
    root SET_ACTIVE_WORLD level, NPC_UPDATE_ORIGIN, the NPC
    selection/add-delta anchor, cross-world gangplank reach, and the
    login initial tick — follows the moving boat with zero changes)
  - the sparse pose-mirror varbits (sailing_boat_spawned_angle/
    finex/finez)
  - the mid-sail root rebuild (SL4): REBUILD_NORMAL_V3 recentred on
    the live boat zone when it drifts REBUILD_ZONE_DELTA (4) zones
    from the last centre — with the nothing-resets discipline:
    NpcInfoState, the WE tracker and zone tracking all survive
    client-side (loading capture ticks 54 & 75)

Hull collision and the movement step live in api/sailing/boat_movement.py.

Pose mirror: every POSE_MIRROR_PERIOD (5) ticks, the LIVE pose is
written to the spawned_* varbits (capture: T433/438/443/448/598/603/
608 — all ≡ 3 (mod 5), values matching the same tick's active line).
set_varbit only dirties on change, so the unconditional call is
wire-sparse exactly like the capture.

Steering (SL3): handle_set_heading — the SET_HEADING client packet
(opcode 13 in revision 243, heading 0-15). The client converts a world click
into the 16-way heading while the default tile mode is `heading`
(_navigate sets the mode, _stop_navigating clears it);
heading × 128 = target_angle (0=S 4=W 8=N 12=E), the turn stepper
does the rest. Speed stays helm-owned. Registered on
server.packet_registry by SailingGangplankScript.startup. The SL1
::sail/::sailstop/::sailtest debug rig is retired — steer from
the helm.

Install: content/skills/sailing/sailing_boat.py
"""

import logging
from functools import partial

from api.player_output.output import _flush_varps
from api.sailing.boat_manager import get_live_boat, is_sailable
from api.sailing.boat_movement import tick_boat

from content.skills.sailing.sailing_defs import (
    ANGLE_FULL, POSE_MIRROR_PERIOD,
    HELM_KEEPALIVE_TICKS,
    REBUILD_ZONE_DELTA,
    VB_BOAT_SPAWNED_ANGLE, VB_BOAT_SPAWNED_FINEX, VB_BOAT_SPAWNED_FINEZ,
    VB_BOAT_FACILITY_LOCKEDIN, FACILITY_LOCKEDIN_NAVIGATING,
    VB_SIDEPANEL_MOVE_MODE, MOVE_MODE_HELM_IDLE,
)

logger = logging.getLogger("rsprox.sailing.boat")

# ── SL4: map loader (wired at plugin startup) ─────────────────────
_map_loader = None


def set_map_loader(loader):
    """Use the live map for coastal collision and sailing area loads."""
    global _map_loader
    _map_loader = loader


# ═══════════════════════════════════════════════════════════════════
# STATE
# ═══════════════════════════════════════════════════════════════════

class BoatState:
    """Live kinematic state of one ridden boat. Created by
    _prepare_worldentity_embark (both entry paths) with the SAME pose
    the WORLDENTITY_INFO ADD declares, so the tracker diff baseline
    and the client's knowledge start identical. Cleared (set to None)
    by _clear_boat_state — the WE INFO builder turns that into the
    count=0 removal packet the same tick."""
    __slots__ = ("we_index", "fine_x", "fine_z", "level", "angle",
                 "speed", "target_speed", "target_angle",
                 "max_speed", "acceleration",
                 "hull",
                 "at_helm", "helm_ticks",
                 "reverse")

    def __init__(self, we_index, fine_x, fine_z, level, angle,
                 max_speed, acceleration, hull):
        self.we_index = we_index
        self.fine_x = fine_x          # world position, fine units
        self.fine_z = fine_z
        self.level = level            # root plane (0 at sea)
        self.angle = angle & (ANGLE_FULL - 1)
        self.speed = 0                # fine units / tick
        self.target_speed = 0
        self.target_angle = self.angle
        self.max_speed = max_speed
        self.acceleration = acceleration
        self.hull = hull
        # SL2 helm toggle state — set by _navigate/_stop_navigating.
        # helm_ticks starts at -1 on the grab tick so the grab tick's
        # own integrate brings it to 0 and the first keepalive lands
        # exactly grab+10 (T427→T437).
        self.at_helm = False
        self.helm_ticks = 0
        self.reverse = False


def _update_rider_root(session, boat):
    ride = getattr(session, "worldentity_ride", None)
    if ride is None:
        return
    x, z = boat.fine_x >> 7, boat.fine_z >> 7
    session.worldentity_ride = (ride[0], x, z, ride[3])
    if (abs((x >> 3) - (session.build_center_x >> 3)) >= REBUILD_ZONE_DELTA
            or abs((z >> 3) - (session.build_center_z >> 3)) >= REBUILD_ZONE_DELTA):
        session.build_center_x = x
        session.build_center_z = z
        session.pending_root_rebuild = (x, z)
        if _map_loader is not None:
            _map_loader.load_area(x, z, radius=80)


def integrate_boats(active, tick):
    """Game-cycle hook (engine/game_cycle.py): AFTER playerMain (helm
    clicks / debug commands set the targets this tick — first movement
    step lands the same tick, matching capture T429) and BEFORE the
    playerPostTick encode (WE INFO, NPC origin and every ride-anchor
    consumer read the post-step pose)."""
    tile_check = partial(is_sailable, _map_loader) if _map_loader is not None else None
    for session in active:
        boat = getattr(session, "sailing_boat", None)
        if boat is None:
            continue
        try:
            # SL6a: swap the boat's choreography buffers — everything
            # game logic appended since the last swap (THIS tick's
            # playerMain queue actions included) becomes visible to
            # this tick's post-tick observer selection; last tick's
            # consumed events drop. Keepalive appends (below, after
            # the swap) reach observers next tick — a one-tick lag
            # on a loop-anim reassert, invisible.
            rec = get_live_boat(boat.we_index)
            if rec is not None:
                rec.events_ready = rec.events_pending
                rec.events_pending = []
            tick_boat(boat, tile_check)

            _update_rider_root(session, boat)
            if rec is not None:
                for guest in rec.guests:
                    _update_rider_root(guest, boat)

            # Sparse pose mirror — live pose every 5th tick; varps
            # layer only dirties real changes, so a resting boat is
            # wire-silent (capture T608 wrote the final pose on the
            # first period boundary after rest, then nothing).
            if tick % POSE_MIRROR_PERIOD == 0:
                v = session.varps
                v.set_varbit(VB_BOAT_SPAWNED_ANGLE, boat.angle)
                v.set_varbit(VB_BOAT_SPAWNED_FINEX, boat.fine_x & 127)
                v.set_varbit(VB_BOAT_SPAWNED_FINEZ, boat.fine_z & 127)
                _flush_varps(session)

            # Helm keepalive (SL2): the live game re-triggers the
            # player helm loop + helm loc loop every 10 ticks while
            # navigating (grab T427 → T437/T447; stop capture T603 on
            # the same cadence). helm_ticks is -1 on the grab tick
            # (its own integrate brings it to 0), so the first resend
            # lands exactly grab+10. Lazy import: the gangplank owns
            # the send helpers; module-load order stays acyclic.
            if boat.at_helm:
                boat.helm_ticks += 1
                if boat.helm_ticks >= HELM_KEEPALIVE_TICKS:
                    boat.helm_ticks = 0
                    from content.skills.sailing.sailing_helm import (
                        _helm_keepalive,
                    )
                    _helm_keepalive(session)
                # Trim sail gust/boost state machine
                from content.skills.sailing.sailing_trim import trim_tick
                trim_tick(session)

        except Exception as e:
            # Same containment the cycle's playerMain loop gives each
            # session — one bad boat must not stall the world tick.
            logger.error(f"[{session.username}] boat integrate error: "
                         f"{type(e).__name__}: {e}", exc_info=True)


# ═══════════════════════════════════════════════════════════════════
# STEERING — SET_HEADING (SL3)
# ═══════════════════════════════════════════════════════════════════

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
    ONLY; speed stays helm-owned (_navigate_t2 / _stop_t1).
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
    boat.target_angle = heading * (ANGLE_FULL // 16)
    logger.debug(f"[{session.username}] SET_HEADING {heading} → "
                 f"target_angle {boat.target_angle}")

    # Ocean click from HELM_IDLE → full-speed departure (capture T78)
    mode = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)
    if mode == MOVE_MODE_HELM_IDLE:
        from content.skills.sailing.sailing_helm import _start_from_heading
        _start_from_heading(session)
