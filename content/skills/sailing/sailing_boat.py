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
  - the mid-sail root rebuild (SL4): REBUILD_NORMAL_V2 recentred on
    the live boat zone when it drifts REBUILD_ZONE_DELTA (4) zones
    from the last centre — with the nothing-resets discipline:
    NpcInfoState, the WE tracker and zone tracking all survive
    client-side (loading capture ticks 54 & 75)

Model (derived from sailing_moving.txt / sailing_stop.txt, rev 239 —
every steady-state (angle, delta) pair in both captures fits):

  dir(θ)  = (-sin θ, -cos θ),  θ = angle × 2π / 2048
            (0=S, 512=W, 1024=N, 1536=E — same convention
             engine/game/movement.py documents for exact_move)
  velocity = (q32(speed · dir.x), q32(speed · dir.z))
            q32 = round to the nearest multiple of 32 fine units,
            ties away from zero. Examples from the captures at
            cruise speed 192: angle 1664 → (+192, −64);
            1792 → (+128, −128); 896 → (−64, +192); 0 → (0, −192).
  speed    ramps ±acceleration (RAFT: 64) per tick toward
            target_speed (0 or basespeed 192). Decel is the SAME
            64/tick: 192→128→64→0 (stop capture T604-606 and the
            second boat T443-445). The masterplan v3's
            "1.5→1.0→0.5→0.25→0" decel was a misread: the 0.25 was
            a single axis component of the 64-speed tick, not a
            speed step — corrected here.
  angle    steps ±128/tick (TURN_RATE_PER_TICK) toward target_angle
            via the shortest path; movement uses the POST-turn angle
            (capture T440: turn lands on 1792 and the same tick's
            delta is already the 1792 vector; T442 same at 1664).

Known real-game divergence (accepted): on the capture's launch tick
T429 the rendered angle (1920, converging from the docked 0) and the
movement direction (east, converging from 1536) step from DIFFERENT
initial values toward the same target — two state variables where we
keep one. Our launch turns and moves along the single stepped angle.
One tick of trajectory difference during departure, unobservable in
play; steady state is identical.

Pose mirror: every POSE_MIRROR_PERIOD (5) ticks, the LIVE pose is
written to the spawned_* varbits (capture: T433/438/443/448/598/603/
608 — all ≡ 3 (mod 5), values matching the same tick's active line).
set_varbit only dirties on change, so the unconditional call is
wire-sparse exactly like the capture.

Steering (SL3): handle_set_heading — the SET_HEADING client packet
(opcode 44, fixed len 1, g1 heading 0-15, rsprot osrs-239
SetHeading/SetHeadingDecoder). The client converts a world click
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
import math

from api.player_output.output import _flush_varps
from net.worldentity_info import get_live_boat

from content.skills.sailing.sailing_defs import (
    ANGLE_FULL, TURN_RATE_PER_TICK, VELOCITY_QUANTUM, POSE_MIRROR_PERIOD,
    HELM_KEEPALIVE_TICKS,
    REBUILD_ZONE_DELTA, BOAT_BLOCK_MASK,
    VB_BOAT_SPAWNED_ANGLE, VB_BOAT_SPAWNED_FINEX, VB_BOAT_SPAWNED_FINEZ,
    VB_BOAT_FACILITY_LOCKEDIN, FACILITY_LOCKEDIN_NAVIGATING,
    VB_SIDEPANEL_MOVE_MODE, MOVE_MODE_HELM_IDLE,
)

logger = logging.getLogger("rsprox.sailing.boat")

# ── SL4: map loader (wired at plugin startup) ─────────────────────
_map_loader = None
# ── SL7: collision map ref (set alongside the map loader) ─────────
_collision = None


def set_map_loader(loader):
    """GameMapLoader handle for mid-sail static loads (collision +
    terrain around the new build centre) AND collision lookups
    (SL7 water collision). Wired once by
    SailingGangplankScript.startup; None (offline harnesses) skips
    the load and disables collision checks."""
    global _map_loader, _collision
    _map_loader = loader
    _collision = loader.collision if loader is not None else None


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
                 "coll_fore", "coll_beam",
                 "at_helm", "helm_ticks",
                 "reverse")

    def __init__(self, we_index, fine_x, fine_z, level, angle,
                 max_speed, acceleration, coll_fore, coll_beam):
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
        self.coll_fore = coll_fore
        self.coll_beam = coll_beam
        # SL2 helm toggle state — set by _navigate/_stop_navigating.
        # helm_ticks starts at -1 on the grab tick so the grab tick's
        # own integrate brings it to 0 and the first keepalive lands
        # exactly grab+10 (T427→T437).
        self.at_helm = False
        self.helm_ticks = 0
        self.reverse = False


# ═══════════════════════════════════════════════════════════════════
# INTEGRATOR
# ═══════════════════════════════════════════════════════════════════

def _q32(v):
    """Round to the nearest multiple of VELOCITY_QUANTUM (32 fine
    units), ties away from zero — symmetric for ± components. Every
    capture delta is a multiple of 32; e.g. 192·sin(67.5°)=177.4→192,
    192·cos(67.5°)=73.5→64, 192·0.7071=135.8→128."""
    if v >= 0:
        return int(v / VELOCITY_QUANTUM + 0.5) * VELOCITY_QUANTUM
    return -int(-v / VELOCITY_QUANTUM + 0.5) * VELOCITY_QUANTUM


def _footprint_offsets(angle, fore, beam):
    """SL7: compute the set of (dx, dz) tile offsets the boat occupies
    at the given heading. The footprint is a rectangle of (2·fore + 1)
    tiles along the heading axis and (2·beam + 1) tiles perpendicular,
    rotated by the boat's angle.

    Uses the same (-sin θ, -cos θ) convention as the velocity vector:
    heading 0 = south, 512 = west, 1024 = north, 1536 = east.

    Examples for raft (fore=1, beam=0):
      heading 0   (S):   {(0,-1), (0,0), (0,1)}   — 3 tiles N-S
      heading 384 (WSW): {(-1,0), (0,0), (1,0)}    — 3 tiles E-W
      heading 256 (SW):  {(-1,-1), (0,0), (1,1)}   — diagonal
    """
    theta = angle * (2.0 * math.pi) / ANGLE_FULL
    sin_t, cos_t = math.sin(theta), math.cos(theta)
    offsets = set()
    for i in range(-fore, fore + 1):        # along heading axis
        for j in range(-beam, beam + 1):    # perpendicular
            ox = round(i * (-sin_t) + j * cos_t)
            oz = round(i * (-cos_t) + j * (-sin_t))
            offsets.add((ox, oz))
    return offsets


def _clamp_axis(fine_pos, delta, other_tile, level, offsets, is_x):
    """SL7: check collision along one axis, return clamped delta.

    At each tile boundary the anchor crosses, tests every tile in the
    heading-rotated footprint at that position. First boundary where
    ANY footprint tile is blocked clamps the displacement.

    Per-axis clamping confirmed from sailing_into_land capture: X stops
    while Z continues, speed/heading/sails unchanged throughout.

    Unallocated zones return DEFAULT_COLLISION_FLAG (−1, all bits set)
    → treated as blocked → boats can't sail off the loaded map."""
    if delta == 0:
        return 0
    cur_t = fine_pos >> 7
    new_t = (fine_pos + delta) >> 7
    if cur_t == new_t:
        return delta                 # staying in the same tile — no check

    step = 1 if delta > 0 else -1
    for t in range(cur_t + step, new_t + step, step):
        blocked = False
        for ox, oz in offsets:
            if is_x:
                fx = _collision.get(t + ox, other_tile + oz, level)
            else:
                fx = _collision.get(other_tile + ox, t + oz, level)
            if fx & BOAT_BLOCK_MASK:
                blocked = True
                break
        if blocked:
            # Can't place the anchor at tile t — clamp to near boundary.
            if step < 0:
                boundary = (t + 1) << 7      # east/north edge of t+1
            else:
                boundary = (t << 7) - 1       # west/south edge of t
            return boundary - fine_pos
    return delta


def _step(boat):
    """One tick of kinematics: speed ramp, shortest-path turn, then
    movement along the NEW angle with per-axis collision clamping
    (SL7 — capture-confirmed, per-boat footprint)."""
    # 1. speed ramp — ±acceleration/tick toward target
    if boat.speed < boat.target_speed:
        boat.speed = min(boat.speed + boat.acceleration, boat.target_speed)
    elif boat.speed > boat.target_speed:
        boat.speed = max(boat.speed - boat.acceleration, boat.target_speed)

    # 2. turn — shortest path, clamped to TURN_RATE_PER_TICK.
    #    ((t - a + 1024) & 2047) - 1024 maps the difference into
    #    [-1024, 1023]; an exact 180° flip turns down consistently.
    diff = (((boat.target_angle - boat.angle + (ANGLE_FULL >> 1))
             & (ANGLE_FULL - 1)) - (ANGLE_FULL >> 1))
    if diff:
        step = max(-TURN_RATE_PER_TICK, min(TURN_RATE_PER_TICK, diff))
        boat.angle = (boat.angle + step) & (ANGLE_FULL - 1)

    # 3. movement — along the post-turn angle, with SL7 collision
    if boat.speed:
        theta = boat.angle * (2.0 * math.pi) / ANGLE_FULL
        dx = _q32(boat.speed * -math.sin(theta))
        dz = _q32(boat.speed * -math.cos(theta))

        # Reverse: negate velocity — boat moves backward along its
        # current facing. Angle stays the same, speed ramps normally.
        # Capture-verified (angle 1664, speed 64, reverse):
        #   forward dx=+64, dz=-32 → reversed dx=-64, dz=+32 ✓
        if boat.reverse:
            dx = -dx
            dz = -dz

        if _collision is not None:
            # Heading-rotated footprint: all tiles the boat occupies.
            offsets = _footprint_offsets(
                boat.angle, boat.coll_fore, boat.coll_beam,
            )
            # Per-axis clamping: X first, then Z using the post-X tile.
            cur_tz = boat.fine_z >> 7
            dx = _clamp_axis(
                boat.fine_x, dx, cur_tz, boat.level, offsets, True,
            )
            post_tx = (boat.fine_x + dx) >> 7
            dz = _clamp_axis(
                boat.fine_z, dz, post_tx, boat.level, offsets, False,
            )

        boat.fine_x += dx
        boat.fine_z += dz


def integrate_boats(active, tick):
    """Game-cycle hook (engine/game_cycle.py): AFTER playerMain (helm
    clicks / debug commands set the targets this tick — first movement
    step lands the same tick, matching capture T429) and BEFORE the
    playerPostTick encode (WE INFO, NPC origin and every ride-anchor
    consumer read the post-step pose)."""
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
            _step(boat)

            # Dynamic ride anchor — rewriting the tuple IS the
            # plumbing: post-tick root anchor, NPC selection,
            # cross-world gangplank reach and the build-area freeze
            # all read worldentity_ride and now follow the live boat
            # with zero changes to those files. ride[0] (entity
            # index) and ride[3] (root level) are preserved.
            ride = getattr(session, "worldentity_ride", None)
            if ride is not None:
                session.worldentity_ride = (ride[0],
                                            boat.fine_x >> 7,
                                            boat.fine_z >> 7,
                                            ride[3])

            # Mid-sail root rebuild (SL4) — fires the tick the
            # POST-step boat tile's zone drifts REBUILD_ZONE_DELTA
            # (4) zones from the last rebuild centre on either axis
            # (loading capture: centre zone 399 → fire at 395, T54;
            # 395 → 391, T75; PlayerBuildAreaProcessor stays frozen
            # while riding). Roll the centre NOW so this same tick's
            # NPC_UPDATE_ORIGIN and the post-tick zone clipping
            # already encode against the new build area; the packet
            # itself is queued for build_tick_packets' capture slot
            # (after root SET_ACTIVE_WORLD, before ORIGIN).
            # Nothing-resets discipline: NpcInfoState, the WE
            # tracker and visible_zone_keys are all left alone —
            # the capture proves each survives client-side.
            bx, bz = boat.fine_x >> 7, boat.fine_z >> 7
            if (abs((bx >> 3) - (session.build_center_x >> 3))
                    >= REBUILD_ZONE_DELTA
                    or abs((bz >> 3) - (session.build_center_z >> 3))
                    >= REBUILD_ZONE_DELTA):
                session.build_center_x = bx
                session.build_center_z = bz
                session.pending_root_rebuild = (bx, bz)
                if _map_loader is not None:
                    _map_loader.load_area(bx, bz, radius=80)
                logger.info(f"[{session.username}] mid-sail rebuild "
                            f"→ new centre ({bx},{bz})")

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

def handle_set_heading(session, payload, players):
    """SET_HEADING (opcode 44, fixed len 1): g1 heading 0-15 — the
    0-2048 angle / 128. The client computes the 16-way direction
    from the world click while the default tile mode is `heading`,
    which is why every captured angle is a multiple of 128; the
    click→direction math lives entirely client-side (masterplan
    finding 4; rsprot osrs-239 SetHeading/SetHeadingDecoder).

    Gates (handover SL3 spec): aboard + at the helm + facility
    lockedin == 3 (the helm machine's navigating state). A
    well-behaved client only sends the packet in exactly that
    state — the helm machine owns the tile mode — so anything
    else is stale or forged: dropped silently. Sets target_angle
    ONLY; speed stays helm-owned (_navigate_t2 / _stop_t1).
    PacketHandlerRegistry signature (session, payload, players);
    players unused."""
    boat = getattr(session, "sailing_boat", None)
    if boat is None or not boat.at_helm:
        return
    if session.varps.get_varbit(VB_BOAT_FACILITY_LOCKEDIN) \
            != FACILITY_LOCKEDIN_NAVIGATING:
        return
    if len(payload) != 1:
        return
    heading = payload[0]
    if heading > 15:
        return
    boat.target_angle = heading * (ANGLE_FULL // 16)
    logger.debug(f"[{session.username}] SET_HEADING {heading} → "
                 f"target_angle {boat.target_angle}")

    # Ocean click from HELM_IDLE → full-speed departure (capture T78)
    mode = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)
    if mode == MOVE_MODE_HELM_IDLE:
        from content.skills.sailing.sailing_helm import _start_from_heading
        _start_from_heading(session)