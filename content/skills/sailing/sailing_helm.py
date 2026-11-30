"""
content/skills/sailing/sailing_helm.py — Helm grab, speed control,
interaction-mode management.

Data-driven refactor v1: all sail tile coords, anim IDs, and helm
anims are read from session.sailing_boat_type.sail / .helm instead
of module-level constants. Adding a new boat type with different
sail geometry or animations requires only a new BoatTypeDef — no
changes to this file.

Scene helpers (_we_sail_block, _instance_coord, _play_sail_anims)
live in api/sailing/boat_scene and are re-exported here under their
old names — sailing_trim and sailing_spyglass import them from this
module. Zone-block sends go through api's send_we_zone_block.

Install: content/skills/sailing/sailing_helm.py
"""

import logging

from api.player_output.ui_api import run_client_script, _send_now, mes
from net.packet_framing import JagBuf
from net.protocol_defs_r239 import ServerProt
from net.worldentity_info import get_live_boat
from api.sailing.boat_scene import (
    instance_coord as _instance_coord,
    sail_block as _we_sail_block,
    play_sail_anims as _play_sail_anims,
)
from engine.game.player_queue import queue_action
from api.sailing.sailing_ui_helpers import (
    _pkt, _set_varbit, _flush_varps,
)

from content.skills.sailing.sailing_defs import (
    ANGLE_FULL,
    VB_BOAT_FACILITY_LOCKEDIN, FACILITY_LOCKEDIN_NAVIGATING,
    VB_SIDEPANEL_MOVE_MODE, VB_SIDEPANEL_PLAYER_AT_HELM,
    VB_SIDEPANEL_HELM_STATUS, VB_SIDEPANEL_SAIL_BUTTON,
    INTERACTION_WORLD_DEFAULT, TILE_MODE_WALK, TILE_MODE_HEADING,
    ENTITY_MODE_ALL,
    CS2_SIDEBUTTON_SWITCH, CS2_SCRIPT8778,
    # Speed system move modes
    MOVE_MODE_STOPPED, MOVE_MODE_HALF, MOVE_MODE_FULL,
    MOVE_MODE_REVERSE, MOVE_MODE_HELM_IDLE,
    HALF_SPEED, REVERSE_SPEED,
    MSG_ALREADY_MAX_SPEED, MSG_ALREADY_REVERSING,
)

logger = logging.getLogger("rsprox.sailing.helm")


def _synth_sound(session, synth_id):
    from api.player_output.output import _synth_sound as _ss
    _ss(session, synth_id)


# ═══════════════════════════════════════════════════════════════════
# INTERACTION MODE helpers
# ═══════════════════════════════════════════════════════════════════

def _send_set_interaction_mode(session, world_id, tile_mode, entity_mode):
    """SET_INTERACTION_MODE (79, len 4) — rsprot osrs-239
    SetInteractionModeEncoder: p2(worldId) p1(tile) p1(entity).
    worldId -2 (0xFFFE) = default for all worlds. Tile 0=disabled
    1=walk 2=heading; entity 0=disabled 1=enabled 2=examine-only
    (the transcriber renders 1 as "all")."""
    buf = JagBuf(capacity=4)
    buf.p2(world_id & 0xFFFF)
    buf.p1(tile_mode & 0xFF)
    buf.p1(entity_mode & 0xFF)
    _pkt(session, ServerProt.SET_INTERACTION_MODE, buf.to_bytes(),
         f"SET_INTERACTION_MODE({world_id},{tile_mode},{entity_mode})")


def _send_reset_interaction_mode(session, world_id):
    """RESET_INTERACTION_MODE (66, len 2) — p2(worldId)."""
    buf = JagBuf(capacity=2)
    buf.p2(world_id & 0xFFFF)
    _pkt(session, ServerProt.RESET_INTERACTION_MODE, buf.to_bytes(),
         f"RESET_INTERACTION_MODE({world_id})")


# ═══════════════════════════════════════════════════════════════════
# HELM LOC ANIM + KEEPALIVE
# ═══════════════════════════════════════════════════════════════════

def _helm_loc_anim(session, seq_id):
    """Helm loc anim at the TEMPLATE helm tile (region-translated) —
    explicit coords like the disembark block; never cur."""
    region = getattr(session, "sailing_region", None)
    if region is None:
        return
    boat_type = session.sailing_boat_type
    _we_sail_block(session, region,
                   [("anim", boat_type.helm_tile, seq_id)])


def _helm_keepalive(session):
    """10-tick helm loop resend while navigating (capture cadence
    T427→T437→T447; T603): player loop anim + helm loc loop anim.
    Called by integrate_boats."""
    helm = session.sailing_boat_type.helm
    session.player_info_state.set_sequence(helm.player_loop)
    _helm_loc_anim(session, helm.loc_loop)


# ═══════════════════════════════════════════════════════════════════
# NAVIGATE — helm grab (T0 / T1)
# ═══════════════════════════════════════════════════════════════════

def _navigate(session, info):
    """Helm click → the full T427–T430 departure. One click starts
    everything (masterplan finding 4); T+1/T+2/T+3 ride the player
    queue like the boarding sequence. No game message (wire truth:
    the capture has none). Movement begins on T+2's integration,
    straight along the boat's current facing — steer by clicking
    the world (SET_HEADING → sailing_boat.handle_set_heading)."""
    boat = getattr(session, "sailing_boat", None)
    region = getattr(session, "sailing_region", None)
    if boat is None or region is None:
        return
    if session.varps.get_varbit(VB_BOAT_FACILITY_LOCKEDIN) != 0:
        return  # already navigating

    # T427 order: varbit first, then the two interaction modes.
    _set_varbit(session, VB_BOAT_FACILITY_LOCKEDIN,
                FACILITY_LOCKEDIN_NAVIGATING)
    _flush_varps(session)
    _send_set_interaction_mode(session, INTERACTION_WORLD_DEFAULT,
                               TILE_MODE_HEADING, ENTITY_MODE_ALL)
    _send_set_interaction_mode(session, 0,
                               TILE_MODE_HEADING, ENTITY_MODE_ALL)
    we_ride = getattr(session, "worldentity_ride", None)
    if we_ride is not None:
        _send_set_interaction_mode(session, we_ride[0],
                                   TILE_MODE_WALK, ENTITY_MODE_ALL)

    boat_type = session.sailing_boat_type
    helm = boat_type.helm
    helm_x, helm_z = boat_type.helm_tile
    hx, hz = _instance_coord(boat_type, region, helm_x, helm_z)
    session.player_info_state.set_face_square(session.cur_x, session.cur_z - 3)
    session.player_info_state.set_sequence(helm.player_grab)
    _helm_loc_anim(session, helm.loc_active)
    run_client_script(session, CS2_SIDEBUTTON_SWITCH, 0)
    _synth_sound(session, helm.synth_grab)

    boat.at_helm = True
    boat.helm_ticks = -1   # first keepalive exactly at grab+10
    # Init trim state — use -1 cooldown sentinel so trim_tick's
    # first-gust randomizer kicks in (not _clear_trim_state which
    # sets cooldown=0 and fires a gust immediately).
    session._trim_gust_active = False
    session._trim_gust_ticks = 0
    session._trim_boosting = False
    session._trim_boost_ticks = 0
    session._trim_cooldown = -1

    queue_action(session, 1, _navigate_t1)
    logger.info(f"[{session.username}] HELM: departure T0 "
                f"(lockedin=3, heading mode)")


def _navigate_t1(session):
    """Departure T+1 (capture T75): move_mode → HELM_IDLE (4),
    helm status varbits, down-idle sail anims, navigator name.
    The boat sits still until the player clicks the ocean (→
    _start_from_heading) or uses the speed button (→
    handle_speed_button)."""
    boat = getattr(session, "sailing_boat", None)
    region = getattr(session, "sailing_region", None)
    if boat is None or not boat.at_helm:
        return
    _set_varbit(session, VB_SIDEPANEL_MOVE_MODE, MOVE_MODE_HELM_IDLE)
    _set_varbit(session, VB_SIDEPANEL_PLAYER_AT_HELM, 1)
    _set_varbit(session, VB_SIDEPANEL_HELM_STATUS, 2)
    _flush_varps(session)
    # Down-idle anims replay (capture T75: 13875/13367 in entity ctx)
    if region is not None:
        _play_sail_anims(session, region)
    run_client_script(session, CS2_SCRIPT8778, "", 0,
                      session.username or "", 1)


# ═══════════════════════════════════════════════════════════════════
# OCEAN-CLICK DEPARTURE — from HELM_IDLE to FULL
# ═══════════════════════════════════════════════════════════════════

def _raise_sails(session, boat, region):
    """Shared raise-sails-to-full transition. Used by ocean-click
    departure (_start_from_heading), sub=0 toggle (_speed_stop),
    and oploc2 "Set" (handle_sail_set).

    Wire shape (capture T50/T63/T78): mode→2, sail_button 0→1,
    opflags UP, down_to_full anims, synth. Next tick: full loop."""
    sail = session.sailing_boat_type.sail
    _set_varbit(session, VB_SIDEPANEL_MOVE_MODE, MOVE_MODE_FULL)
    _set_varbit(session, VB_SIDEPANEL_SAIL_BUTTON, 1)
    _flush_varps(session)
    _rec = get_live_boat(boat.we_index)
    if _rec is not None:
        _rec.sails_up = True
    up_offset, up_plain = sail.anim_down_to_full
    _we_sail_block(session, region, [
        ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_up),
        ("anim", sail.linen_tile, up_offset),
        ("anim", sail.wood_tile, up_plain),
    ])
    _synth_sound(session, sail.synth_sails_up)
    boat.target_speed = boat.max_speed
    boat.reverse = False
    queue_action(session, 1, _start_full_loop)


def _lower_sails(session, boat, region):
    """Shared lower-sails transition. Used by sub=0 toggle
    (_speed_stop) and oploc5 "Un-set" (handle_sail_unset).

    Wire shape (capture T58): mode→0, sail_button 1→0,
    opflags DOWN, full_to_down anims, synth.
    Next tick: down-idle. Boat decelerates."""
    from content.skills.sailing.sailing_trim import cancel_trim
    cancel_trim(session)
    sail = session.sailing_boat_type.sail
    _set_varbit(session, VB_SIDEPANEL_MOVE_MODE, MOVE_MODE_STOPPED)
    _set_varbit(session, VB_SIDEPANEL_SAIL_BUTTON, 0)
    _flush_varps(session)
    _rec = get_live_boat(boat.we_index)
    if _rec is not None:
        _rec.sails_up = False
    down_offset, down_plain = sail.anim_full_to_down
    _we_sail_block(session, region, [
        ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_down),
        ("anim", sail.linen_tile, down_offset),
        ("anim", sail.wood_tile, down_plain),
    ])
    _synth_sound(session, sail.synth_sails_down)
    boat.target_speed = 0
    queue_action(session, 1, _sail_follow_down)


def _start_from_heading(session):
    """Ocean click while at HELM_IDLE → full-speed departure.
    Called by handle_set_heading (sailing_boat.py) when the current
    move_mode is 4."""
    boat = getattr(session, "sailing_boat", None)
    region = getattr(session, "sailing_region", None)
    if boat is None or not boat.at_helm or region is None:
        return
    _raise_sails(session, boat, region)
    boat.target_angle = boat.angle    # straight ahead until steered
    logger.info(f"[{session.username}] HELM: ocean-click departure "
                f"(mode 4→2, speed {boat.max_speed})")


def _start_full_loop(session):
    """T+1 after ocean-click departure: full-speed loop anims
    (capture T79: 13881/13373)."""
    boat = getattr(session, "sailing_boat", None)
    region = getattr(session, "sailing_region", None)
    if boat is None or not boat.at_helm or region is None:
        return
    sail = session.sailing_boat_type.sail
    full_offset, full_plain = sail.anim_full_loop
    _we_sail_block(session, region, [
        ("anim", sail.linen_tile, full_offset),
        ("anim", sail.wood_tile, full_plain),
    ])


# ═══════════════════════════════════════════════════════════════════
# SPEED BUTTON — IF_BUTTON handler for (937:25)
# ═══════════════════════════════════════════════════════════════════

def handle_speed_button(session, op, sub, **_):
    """IF_BUTTON handler for sailing_sidepanel:facilities_content_
    clicklayer (937:25). sub=2 → speed UP, sub=1 → speed DOWN.
    Registered by SailingGangplankScript.startup."""
    boat = getattr(session, "sailing_boat", None)
    if boat is None or not boat.at_helm:
        return
    if sub == 2:
        _speed_up(session, boat)
    elif sub == 1:
        _speed_down(session, boat)
    elif sub == 0:
        _speed_stop(session, boat)


def _speed_up(session, boat):
    """Speed-up transitions."""
    region = getattr(session, "sailing_region", None)
    if region is None:
        return
    sail = session.sailing_boat_type.sail
    mode = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)

    if mode in (MOVE_MODE_STOPPED, MOVE_MODE_HELM_IDLE):
        # → HALF: sails go from down to half
        _set_varbit(session, VB_SIDEPANEL_MOVE_MODE, MOVE_MODE_HALF)
        _set_varbit(session, VB_SIDEPANEL_SAIL_BUTTON, 1)
        _flush_varps(session)
        _rec = get_live_boat(boat.we_index)
        if _rec is not None:
            _rec.sails_up = True
        dth_offset, dth_plain = sail.anim_down_to_half
        _we_sail_block(session, region, [
            ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_up),
            ("anim", sail.linen_tile, dth_offset),
            ("anim", sail.wood_tile, dth_plain),
        ])
        _synth_sound(session, sail.synth_half_up)
        boat.target_speed = HALF_SPEED
        boat.reverse = False
        queue_action(session, 1, _sail_follow_half)
        logger.info(f"[{session.username}] SPEED: {mode}→HALF "
                    f"(target {HALF_SPEED})")

    elif mode == MOVE_MODE_HALF:
        # → FULL: sails go from half to full
        _set_varbit(session, VB_SIDEPANEL_MOVE_MODE, MOVE_MODE_FULL)
        _flush_varps(session)
        htf_offset, htf_plain = sail.anim_half_to_full
        _we_sail_block(session, region, [
            ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_up),
            ("anim", sail.linen_tile, htf_offset),
            ("anim", sail.wood_tile, htf_plain),
        ])
        _synth_sound(session, sail.synth_full_up)
        boat.target_speed = boat.max_speed
        queue_action(session, 1, _sail_follow_full)
        logger.info(f"[{session.username}] SPEED: HALF→FULL "
                    f"(target {boat.max_speed})")

    elif mode == MOVE_MODE_REVERSE:
        _cancel_reverse(session, boat, region)

    elif mode == MOVE_MODE_FULL:
        mes(session, MSG_ALREADY_MAX_SPEED)


def _speed_down(session, boat):
    """Speed-down transitions."""
    region = getattr(session, "sailing_region", None)
    if region is None:
        return
    sail = session.sailing_boat_type.sail
    mode = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)

    if mode == MOVE_MODE_FULL:
        # → HALF: sails go from full to half
        _set_varbit(session, VB_SIDEPANEL_MOVE_MODE, MOVE_MODE_HALF)
        _flush_varps(session)
        fth_offset, fth_plain = sail.anim_full_to_half
        _we_sail_block(session, region, [
            ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_up),
            ("anim", sail.linen_tile, fth_offset),
            ("anim", sail.wood_tile, fth_plain),
        ])
        _synth_sound(session, sail.synth_half_down)
        boat.target_speed = HALF_SPEED
        queue_action(session, 1, _sail_follow_half)
        logger.info(f"[{session.username}] SPEED: FULL→HALF "
                    f"(target {HALF_SPEED})")

    elif mode == MOVE_MODE_HALF:
        # → STOPPED: sails go from half to down
        _set_varbit(session, VB_SIDEPANEL_MOVE_MODE, MOVE_MODE_STOPPED)
        _set_varbit(session, VB_SIDEPANEL_SAIL_BUTTON, 0)
        _flush_varps(session)
        _rec = get_live_boat(boat.we_index)
        if _rec is not None:
            _rec.sails_up = False
        htd_offset, htd_plain = sail.anim_half_to_down
        _we_sail_block(session, region, [
            ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_down),
            ("anim", sail.linen_tile, htd_offset),
            ("anim", sail.wood_tile, htd_plain),
        ])
        _synth_sound(session, sail.synth_stop)
        boat.target_speed = 0
        queue_action(session, 1, _sail_follow_down)
        logger.info(f"[{session.username}] SPEED: HALF→STOPPED")

    elif mode in (MOVE_MODE_STOPPED, MOVE_MODE_HELM_IDLE):
        # → REVERSE: sails stay down, boat moves backward
        sail_di_offset, sail_di_plain = sail.anim_down_idle
        _set_varbit(session, VB_SIDEPANEL_MOVE_MODE, MOVE_MODE_REVERSE)
        _set_varbit(session, VB_SIDEPANEL_SAIL_BUTTON, 1)
        _flush_varps(session)
        _we_sail_block(session, region, [
            ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_up),
            ("anim", sail.linen_tile, sail_di_offset),
            ("anim", sail.wood_tile, sail_di_plain),
        ])
        boat.target_speed = REVERSE_SPEED
        boat.reverse = True
        logger.info(f"[{session.username}] SPEED: STOPPED→REVERSE "
                    f"(target {REVERSE_SPEED}, reversed)")

    elif mode == MOVE_MODE_REVERSE:
        mes(session, MSG_ALREADY_REVERSING)


def _cancel_reverse(session, boat, region):
    """Shared reverse→stopped transition."""
    sail = session.sailing_boat_type.sail
    sail_di_offset, sail_di_plain = sail.anim_down_idle
    _set_varbit(session, VB_SIDEPANEL_MOVE_MODE, MOVE_MODE_STOPPED)
    _set_varbit(session, VB_SIDEPANEL_SAIL_BUTTON, 0)
    _flush_varps(session)
    _we_sail_block(session, region, [
        ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_down),
        ("anim", sail.linen_tile, sail_di_offset),
        ("anim", sail.wood_tile, sail_di_plain),
    ])
    boat.target_speed = 0
    boat.reverse = False
    queue_action(session, 1, _sail_follow_down)
    logger.info(f"[{session.username}] SPEED: REVERSE→STOPPED "
                f"(reverse cancelled)")


def _speed_stop(session, boat):
    """sub=0 set/lower sail toggle. Raises sails from stopped
    states, lowers from sailing states.

    Capture-verified: T50 (stopped→full), T30 (reverse→stopped).
    T58 (full→stopped via oploc5, same wire shape as lower)."""
    region = getattr(session, "sailing_region", None)
    if region is None:
        return
    mode = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)

    if mode in (MOVE_MODE_STOPPED, MOVE_MODE_HELM_IDLE):
        # Raise sails → FULL (capture T50: mode 0→2)
        _raise_sails(session, boat, region)
        logger.info(f"[{session.username}] SPEED: sub=0 {mode}→FULL")

    elif mode == MOVE_MODE_REVERSE:
        _cancel_reverse(session, boat, region)

    elif mode in (MOVE_MODE_FULL, MOVE_MODE_HALF):
        # Lower sails → STOPPED (capture T58: mode 2→0)
        _lower_sails(session, boat, region)
        logger.info(f"[{session.username}] SPEED: sub=0 {mode}→STOPPED")


# ═══════════════════════════════════════════════════════════════════
# SAIL LOC OPS — click the sails to Set / Un-set
# ═══════════════════════════════════════════════════════════════════

def handle_sail_set(session, dispatcher, info, **_):
    """oploc2 "Set" on the sail linen loc (29506) — raise sails.
    Capture T63: identical wire shape to sub=0 from stopped."""
    boat = getattr(session, "sailing_boat", None)
    region = getattr(session, "sailing_region", None)
    if boat is None or not boat.at_helm or region is None:
        return
    mode = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)
    if mode not in (MOVE_MODE_STOPPED, MOVE_MODE_HELM_IDLE):
        return   # sails already up
    _raise_sails(session, boat, region)
    # Restore helm face — the OPLOC dispatcher set face_square toward
    # the sail loc before this handler fired; snap back to helm facing.
    boat_type = session.sailing_boat_type
    helm_x, helm_z = boat_type.helm_tile
    hx, hz = _instance_coord(boat_type, region, helm_x, helm_z)
    session.player_info_state.set_face_square(session.cur_x, session.cur_z - 3)
    logger.info(f"[{session.username}] SAIL LOC: Set (→FULL)")


def handle_sail_unset(session, dispatcher, info, **_):
    """oploc5 "Un-set" on the sail linen loc (29506) — lower sails.
    Capture T58: mode 2→0, full_to_down anims, synth 10833."""
    boat = getattr(session, "sailing_boat", None)
    region = getattr(session, "sailing_region", None)
    if boat is None or not boat.at_helm or region is None:
        return
    mode = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)
    if mode not in (MOVE_MODE_FULL, MOVE_MODE_HALF):
        return   # sails already down
    _lower_sails(session, boat, region)
    # Restore helm face — same fix as handle_sail_set.
    boat_type = session.sailing_boat_type
    helm_x, helm_z = boat_type.helm_tile
    hx, hz = _instance_coord(boat_type, region, helm_x, helm_z)
    session.player_info_state.set_face_square(session.cur_x, session.cur_z - 3)
    logger.info(f"[{session.username}] SAIL LOC: Un-set (→STOPPED)")


# ── follow-up loop anims (queued 1 tick after transition) ─────────

def _sail_follow_half(session):
    """Half-speed steady-state loop."""
    region = getattr(session, "sailing_region", None)
    if region is None:
        return
    sail = session.sailing_boat_type.sail
    half_offset, half_plain = sail.anim_half_loop
    _we_sail_block(session, region, [
        ("anim", sail.linen_tile, half_offset),
        ("anim", sail.wood_tile, half_plain),
    ])


def _sail_follow_full(session):
    """Full-speed steady-state loop."""
    region = getattr(session, "sailing_region", None)
    if region is None:
        return
    sail = session.sailing_boat_type.sail
    full_offset, full_plain = sail.anim_full_loop
    _we_sail_block(session, region, [
        ("anim", sail.linen_tile, full_offset),
        ("anim", sail.wood_tile, full_plain),
    ])


def _sail_follow_down(session):
    """Down-idle after stopping (capture: T390 13875/13367)."""
    region = getattr(session, "sailing_region", None)
    if region is None:
        return
    _play_sail_anims(session, region)


# ═══════════════════════════════════════════════════════════════════
# STOP-NAVIGATING — helm release
# ═══════════════════════════════════════════════════════════════════

def _stop_navigating(session, info):
    """Stop click → helm release. Adapts sail teardown to the current
    speed level:
      FULL(2): full→down anim (13877/13369), synth 10833
      HALF(1): half→down anim (13876/13368), synth 10835
      REVERSE(3): loc_add DOWN (reset opflags), no sail anim
      STOPPED(0)/HELM_IDLE(4): no sail anim

    Helm release synth (10793) plays in all cases. The boat still
    cruises THIS tick (target untouched); _stop_t1 owns the throttle
    and sidepanel resets."""
    boat = getattr(session, "sailing_boat", None)
    region = getattr(session, "sailing_region", None)
    if boat is None or region is None:
        return
    if session.varps.get_varbit(VB_BOAT_FACILITY_LOCKEDIN) == 0:
        return  # not navigating

    from content.skills.sailing.sailing_trim import cancel_trim
    cancel_trim(session)

    mode = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)

    # T604 order: modes first, then the varbit (mirror of T427).
    we_ride = getattr(session, "worldentity_ride", None)
    if we_ride is not None:
        _send_reset_interaction_mode(session, we_ride[0])
    _send_set_interaction_mode(session, INTERACTION_WORLD_DEFAULT,
                               TILE_MODE_WALK, ENTITY_MODE_ALL)
    _send_set_interaction_mode(session, INTERACTION_WORLD_DEFAULT,
                               TILE_MODE_WALK, ENTITY_MODE_ALL)  # wire: ×2
    _send_set_interaction_mode(session, 0,
                               TILE_MODE_WALK, ENTITY_MODE_ALL)
    _set_varbit(session, VB_BOAT_FACILITY_LOCKEDIN, 0)
    _flush_varps(session)

    boat_type = session.sailing_boat_type
    sail = boat_type.sail
    helm = boat_type.helm
    dest_x, dest_z, _dl = boat_type.board_dest
    hx, hz = _instance_coord(boat_type, region, dest_x, dest_z)
    session.player_info_state.set_face_square(hx, hz)  # own tile
    session.player_info_state.set_sequence(-1)
    # SL6a: sails down in the registry (late-observer snapshots).
    _rec = get_live_boat(boat.we_index)
    if _rec is not None:
        _rec.sails_up = False

    # Sail teardown adapted to current speed level
    if mode == MOVE_MODE_FULL:
        ftd_offset, ftd_plain = sail.anim_full_to_down
        _we_sail_block(session, region, [
            ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_down),
            ("anim", sail.linen_tile, ftd_offset),
            ("anim", sail.wood_tile, ftd_plain),
            ("anim", boat_type.helm_tile, helm.loc_inactive),
        ])
        _synth_sound(session, sail.synth_sails_down)
    elif mode == MOVE_MODE_HALF:
        htd_offset, htd_plain = sail.anim_half_to_down
        _we_sail_block(session, region, [
            ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_down),
            ("anim", sail.linen_tile, htd_offset),
            ("anim", sail.wood_tile, htd_plain),
            ("anim", boat_type.helm_tile, helm.loc_inactive),
        ])
        _synth_sound(session, sail.synth_stop)
    elif mode == MOVE_MODE_REVERSE:
        _we_sail_block(session, region, [
            ("add", sail.linen_tile, sail.linen_loc_id, sail.opflags_down),
            ("anim", boat_type.helm_tile, helm.loc_inactive),
        ])
    else:
        _we_sail_block(session, region, [
            ("anim", boat_type.helm_tile, helm.loc_inactive),
        ])
    _synth_sound(session, helm.synth_release)

    boat.at_helm = False   # keepalive off
    queue_action(session, 1, _stop_t1)
    logger.info(f"[{session.username}] HELM: stop T0 from mode {mode}")


def _stop_t1(session):
    """Stop T+1 (capture T605): throttle to 0 (decel begins this
    tick's integration), sidepanel varbit resets, sail down-idles,
    sidepanel name clear. Clears reverse flag."""
    boat = getattr(session, "sailing_boat", None)
    if boat is None:
        return   # disembarked in between — teardown already ran
    boat.target_speed = 0
    boat.reverse = False
    _set_varbit(session, VB_SIDEPANEL_MOVE_MODE, 0)
    _set_varbit(session, VB_SIDEPANEL_PLAYER_AT_HELM, 0)
    _set_varbit(session, VB_SIDEPANEL_HELM_STATUS, 1)
    _set_varbit(session, VB_SIDEPANEL_SAIL_BUTTON, 0)
    _flush_varps(session)
    region = getattr(session, "sailing_region", None)
    if region is not None:
        _play_sail_anims(session, region)   # 13875/13367 down-idles
    run_client_script(session, CS2_SCRIPT8778, "", 0, "", 1)