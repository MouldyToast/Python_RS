"""Helm controls and sail transitions, following TSPS Helm.Sailing.js (4ced4a7)."""

import logging

from api.player_output.ui_api import run_client_script, mes
from net import effect_codecs, player_codecs as player_packets
from api.sailing.boat_scene import (
    instance_coord as _instance_coord,
    sail_block as _we_sail_block,
    play_sail_anims as _play_sail_anims,
)
from engine.game.player_queue import cancel_action, queue_action
from api.sailing.sailing_ui_helpers import (
    _pkt, _set_varbit, _flush_varps,
)

from content.skills.sailing.sailing_defs import (
    VB_BUSY, VB_KEEP_SAILING_WHEN_LEAVING_HELM, VB_START_BOAT_WHEN_SETTING_HEADING,
    VB_BOAT_FACILITY_LOCKEDIN, FACILITY_LOCKEDIN_NAVIGATING,
    VB_SIDEPANEL_MOVE_MODE, VB_SIDEPANEL_PLAYER_AT_HELM,
    VB_SIDEPANEL_HELM_STATUS, VB_SIDEPANEL_SAIL_BUTTON,
    INTERACTION_WORLD_DEFAULT, TILE_MODE_WALK, TILE_MODE_HEADING,
    ENTITY_MODE_ALL,
    CS2_SIDEBUTTON_SWITCH, CS2_SCRIPT8778,
    # Speed system move modes
    MOVE_MODE_STOPPED, MOVE_MODE_HALF, MOVE_MODE_FULL,
    MOVE_MODE_REVERSE, MOVE_MODE_HELM_IDLE,
    REVERSE_SPEED, HELM_KEEPALIVE_TICKS,
    MSG_ALREADY_MAX_SPEED, MSG_ALREADY_REVERSING,
)

logger = logging.getLogger("rsprox.sailing.helm")
_SAIL_SETTLE = "sail_settle"


def _synth_sound(session, synth_id):
    from api.player_output.output import _synth_sound as _ss
    _ss(session, synth_id)


# ═══════════════════════════════════════════════════════════════════
# INTERACTION MODE helpers
# ═══════════════════════════════════════════════════════════════════

def _send_set_interaction_mode(session, world_id, tile_mode, entity_mode):
    """SET_INTERACTION_MODE: p2(worldId) p1(tile) p1(entity).
    worldId -2 (0xFFFE) = default for all worlds. Tile 0=disabled
    1=walk 2=heading; entity 0=disabled 1=enabled 2=examine-only
    (the transcriber renders 1 as "all")."""
    _pkt(session, *player_packets.interaction_mode(world_id, tile_mode, entity_mode),
         f"SET_INTERACTION_MODE({world_id},{tile_mode},{entity_mode})")


def _send_reset_interaction_mode(session, world_id):
    """RESET_INTERACTION_MODE — p2(worldId)."""
    _pkt(session, *player_packets.reset_interaction_mode(world_id),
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
    T427→T437→T447; T603): player loop anim + helm loc loop anim."""
    if getattr(session, "_trim_boosting", False):
        return
    helm = session.sailing_boat_type.helm
    session.player_info_state.set_sequence(helm.player_loop)
    _helm_loc_anim(session, helm.loc_loop)


def tick_helm(session, boat):
    """Reassert helm animations and update trim after the movement step."""
    if not boat.at_helm:
        return

    boat.helm_ticks += 1
    if boat.helm_ticks >= HELM_KEEPALIVE_TICKS:
        boat.helm_ticks = 0
        _helm_keepalive(session)

    from content.skills.sailing.sailing_trim import trim_tick
    trim_tick(session)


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

    ride = getattr(session, "worldentity_ride", None)
    if ride is None or ride[0] != boat.we_index:
        return

    # Set the steering modes and attach the camera on the grab tick.
    _set_varbit(session, VB_BOAT_FACILITY_LOCKEDIN,
                FACILITY_LOCKEDIN_NAVIGATING)
    _flush_varps(session)
    _send_set_interaction_mode(session, INTERACTION_WORLD_DEFAULT,
                               TILE_MODE_HEADING, ENTITY_MODE_ALL)
    _send_set_interaction_mode(session, 0,
                               TILE_MODE_HEADING, ENTITY_MODE_ALL)
    _send_set_interaction_mode(session, ride[0], TILE_MODE_WALK, ENTITY_MODE_ALL)
    _pkt(session, *effect_codecs.camera_target(ride[0], world_entity=True), "CAM_TARGET(boat)")

    boat_type = session.sailing_boat_type
    helm = boat_type.helm
    session.player_info_state.set_face_square(session.cur_x, session.cur_z - 3)
    session.player_info_state.set_sequence(helm.player_grab)
    _helm_loc_anim(session, helm.loc_active)
    run_client_script(session, CS2_SIDEBUTTON_SWITCH, 0)
    _synth_sound(session, helm.synth_grab)

    boat.at_helm = True
    boat.target_angle = boat.angle
    boat.helm_ticks = -1   # first keepalive exactly at grab+10
    # Init trim state — use -1 cooldown sentinel so trim_tick's
    # first-gust randomizer kicks in instead of firing a gust immediately.
    session._trim_gust_active = False
    session._trim_gust_ticks = 0
    session._trim_boosting = False
    session._trim_boost_ticks = 0
    session._trim_cooldown = -1

    queue_action(session, 1, _navigate_t1)
    logger.info(f"[{session.username}] HELM: departure T0 "
                f"(lockedin=3, heading mode)")


def _navigate_t1(session):
    """Set the navigator display and play the down idle when taking a stopped boat."""
    boat = getattr(session, "sailing_boat", None)
    region = getattr(session, "sailing_region", None)
    if boat is None or not boat.at_helm:
        return
    mode = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)
    if mode == MOVE_MODE_STOPPED:
        _set_varbit(session, VB_SIDEPANEL_MOVE_MODE, MOVE_MODE_HELM_IDLE)
    _set_varbit(session, VB_SIDEPANEL_PLAYER_AT_HELM, 1)
    _set_varbit(session, VB_SIDEPANEL_HELM_STATUS, 2)
    _flush_varps(session)
    # Down-idle anims replay (capture T75: 13875/13367 in entity ctx)
    if region is not None and mode in (MOVE_MODE_STOPPED, MOVE_MODE_HELM_IDLE):
        _play_sail_anims(session, region)
    run_client_script(session, CS2_SCRIPT8778, "", 0,
                      session.username or "", 1)


# Button slots 0 (set/unset), 1 (lower/reverse), 2 (raise).
_BUTTON_TRANSITIONS = {
    MOVE_MODE_STOPPED: (MOVE_MODE_FULL, MOVE_MODE_REVERSE, MOVE_MODE_HALF),
    MOVE_MODE_HELM_IDLE: (MOVE_MODE_FULL, MOVE_MODE_REVERSE, MOVE_MODE_HALF),
    MOVE_MODE_HALF: (MOVE_MODE_STOPPED, MOVE_MODE_STOPPED, MOVE_MODE_FULL),
    MOVE_MODE_FULL: (MOVE_MODE_STOPPED, MOVE_MODE_HALF, None),
    MOVE_MODE_REVERSE: (MOVE_MODE_STOPPED, None, MOVE_MODE_STOPPED),
}
_SAIL_STATES = {MOVE_MODE_HALF: "half", MOVE_MODE_FULL: "full"}
_SAIL_LOOPS = {"down": "anim_down_idle", "half": "anim_half_loop", "full": "anim_full_loop"}
_SAIL_TRANSITIONS = {
    ("down", "half"): ("anim_down_to_half", "synth_half_up"),
    ("down", "full"): ("anim_down_to_full", "synth_sails_up"),
    ("half", "full"): ("anim_half_to_full", "synth_full_up"),
    ("full", "half"): ("anim_full_to_half", "synth_half_down"),
    ("half", "down"): ("anim_half_to_down", "synth_stop"),
    ("full", "down"): ("anim_full_to_down", "synth_sails_down"),
}


def sail_state(move_mode):
    return _SAIL_STATES.get(move_mode, "down")


def sail_loop(sail, mode):
    return getattr(sail, _SAIL_LOOPS[sail_state(mode)])


def _sail_anim_ops(sail, sequences):
    return [("anim", sail.linen_tile, sequences[0]), ("anim", sail.wood_tile, sequences[1])]


def _sail_cloth_op(sail, mode, *, trim=False):
    if mode == MOVE_MODE_STOPPED:
        flags = sail.opflags_down
    elif trim and mode in _SAIL_STATES:
        flags = sail.opflags_trim
    else:
        flags = sail.opflags_up
    return "add", sail.linen_tile, sail.linen_loc_id, flags


def _animate_sail_transition(session, region, previous, mode, *, helm_release=False):
    boat_type = session.sailing_boat_type
    sail = boat_type.sail
    before, after = sail_state(previous), sail_state(mode)
    ops = []
    sound = None
    if not helm_release or previous in (MOVE_MODE_HALF, MOVE_MODE_FULL, MOVE_MODE_REVERSE):
        ops.append(_sail_cloth_op(sail, mode, trim=getattr(session, "_trim_gust_active", False)))
    if before != after:
        animation, synth = _SAIL_TRANSITIONS[before, after]
        ops.extend(_sail_anim_ops(sail, getattr(sail, animation)))
        sound = getattr(sail, synth)
    elif not helm_release:
        ops.extend(_sail_anim_ops(sail, sail_loop(sail, mode)))
    if helm_release:
        ops.append(("anim", boat_type.helm_tile, boat_type.helm.loc_inactive))
    _we_sail_block(session, region, ops)
    if sound is not None:
        _synth_sound(session, sound)


def _apply_sail_mode(session, boat, mode):
    boat.target_speed = {
        MOVE_MODE_STOPPED: 0, MOVE_MODE_FULL: boat.max_speed,
        MOVE_MODE_HALF: boat.max_speed // 2, MOVE_MODE_REVERSE: REVERSE_SPEED,
    }[mode]
    boat.reverse = mode == MOVE_MODE_REVERSE
    _set_varbit(session, VB_SIDEPANEL_MOVE_MODE, mode)
    _set_varbit(session, VB_SIDEPANEL_SAIL_BUTTON, int(mode != MOVE_MODE_STOPPED))


def set_sail_mode(session, boat, mode):
    """Set the throttle and sidepanel, then send the cloth and its transition."""
    region = getattr(session, "sailing_region", None)
    if region is None:
        return
    previous = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)
    if mode == MOVE_MODE_STOPPED:
        from content.skills.sailing.sailing_trim import cancel_trim
        cancel_trim(session)
    _apply_sail_mode(session, boat, mode)
    _flush_varps(session)
    _animate_sail_transition(session, region, previous, mode)
    state = sail_state(mode)

    def settle(rider):
        if (getattr(rider, "sailing_boat", None) is not boat
                or getattr(rider, "sailing_region", None) is not region):
            return
        if state == "down":
            _play_sail_anims(rider, region)
        else:
            sail = rider.sailing_boat_type.sail
            _we_sail_block(rider, region, _sail_anim_ops(sail, sail_loop(sail, mode)))

    queue_action(session, 1, settle, key=_SAIL_SETTLE)


def raise_sail_for_heading(session, boat):
    mode = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)
    option = session.varps.get_varbit(VB_START_BOAT_WHEN_SETTING_HEADING)
    # 0 = first heading after taking the helm, 1 = always, 2 = never.
    if (mode == MOVE_MODE_HELM_IDLE and option != 2
            or mode == MOVE_MODE_STOPPED and option == 1):
        set_sail_mode(session, boat, MOVE_MODE_FULL)


def handle_speed_button(session, sub):
    boat = getattr(session, "sailing_boat", None)
    if boat is None or not boat.at_helm or not 0 <= sub <= 2:
        return
    mode = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)
    buttons = _BUTTON_TRANSITIONS.get(mode)
    if buttons is None:
        return
    target = buttons[sub]
    if target is not None:
        set_sail_mode(session, boat, target)
    elif mode == MOVE_MODE_FULL:
        mes(session, MSG_ALREADY_MAX_SPEED)
    elif mode == MOVE_MODE_REVERSE:
        mes(session, MSG_ALREADY_REVERSING)


def _adjust_sails(session, target):
    boat = getattr(session, "sailing_boat", None)
    if boat is None or not boat.at_helm or getattr(session, "sailing_region", None) is None:
        return
    session.player_info_state.set_face_square(session.cur_x, session.cur_z - 3)
    mode = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)
    is_set = mode not in (MOVE_MODE_STOPPED, MOVE_MODE_HELM_IDLE)
    if is_set == (target == MOVE_MODE_STOPPED):
        set_sail_mode(session, boat, target)


def handle_sail_set(session, dispatcher, info, **_):
    _adjust_sails(session, MOVE_MODE_FULL)


def handle_sail_unset(session, dispatcher, info, **_):
    _adjust_sails(session, MOVE_MODE_STOPPED)


def stow_for_mooring(session):
    """Settle the deck even when the helmsman left the sails up."""
    boat_type = session.sailing_boat_type
    cancel_action(session, _SAIL_SETTLE)
    ops = [("anim", boat_type.helm_tile, boat_type.helm.loc_inactive)]
    sail = boat_type.sail
    ops.append(_sail_cloth_op(sail, MOVE_MODE_STOPPED))
    ops.extend(_sail_anim_ops(sail, sail.anim_down_idle))
    _we_sail_block(session, session.sailing_region, ops)


def restore_player_control(session):
    """Restore both click routing and camera focus before detaching the deck."""
    ride = getattr(session, "worldentity_ride", None)
    if ride is not None:
        _send_reset_interaction_mode(session, ride[0])
    # Keep the captured duplicate default and explicit root override.
    for world in (INTERACTION_WORLD_DEFAULT, INTERACTION_WORLD_DEFAULT, 0):
        _send_set_interaction_mode(session, world, TILE_MODE_WALK, ENTITY_MODE_ALL)
    _pkt(session, *effect_codecs.camera_target(session.player_index), "CAM_TARGET(player)")


def _stop_navigating(session, info, *, transferring=False, charting=False):
    """Release the helm, retaining the normal r243 stop's one-tick delay."""
    boat = getattr(session, "sailing_boat", None)
    region = getattr(session, "sailing_region", None)
    if boat is None or region is None or not session.varps.get_varbit(VB_BOAT_FACILITY_LOCKEDIN):
        return

    mode = session.varps.get_varbit(VB_SIDEPANEL_MOVE_MODE)
    keep_sailing = (not charting and not transferring
                    and mode not in (MOVE_MODE_STOPPED, MOVE_MODE_HELM_IDLE)
                    and session.varps.get_varbit(VB_KEEP_SAILING_WHEN_LEAVING_HELM) == 1)
    had_gust = getattr(session, "_trim_gust_active", False)
    from content.skills.sailing.sailing_trim import cancel_trim
    cancel_trim(session)
    had_transition = cancel_action(session, _SAIL_SETTLE)

    restore_player_control(session)
    _set_varbit(session, VB_BOAT_FACILITY_LOCKEDIN, 0)
    if charting:
        _set_varbit(session, VB_BUSY, 1)
        _apply_sail_mode(session, boat, MOVE_MODE_STOPPED)
        _set_varbit(session, VB_SIDEPANEL_PLAYER_AT_HELM, 0)
        _set_varbit(session, VB_SIDEPANEL_HELM_STATUS, 1)
    _flush_varps(session)

    boat_type = session.sailing_boat_type
    helm = boat_type.helm
    if not charting:
        dest_x, dest_z, _ = boat_type.board_dest
        session.player_info_state.set_face_square(*_instance_coord(boat_type, region, dest_x, dest_z))
    session.player_info_state.set_sequence(-1)
    if keep_sailing:
        ops = [("anim", boat_type.helm_tile, helm.loc_inactive)]
        if had_gust:
            ops.insert(0, _sail_cloth_op(boat_type.sail, mode))
        if had_gust or had_transition:
            ops.extend(_sail_anim_ops(boat_type.sail, sail_loop(boat_type.sail, mode)))
        _we_sail_block(session, region, ops)
    else:
        _animate_sail_transition(session, region, mode, MOVE_MODE_STOPPED, helm_release=True)
        boat.target_angle = boat.angle
    _synth_sound(session, helm.synth_release)
    boat.at_helm = False

    if charting:
        run_client_script(session, CS2_SCRIPT8778, "", 0, "", 1)
        return

    def finish_release(rider):
        if getattr(rider, "sailing_boat", None) is not boat or boat.at_helm:
            return
        if not keep_sailing:
            _apply_sail_mode(rider, boat, MOVE_MODE_STOPPED)
        _set_varbit(rider, VB_SIDEPANEL_PLAYER_AT_HELM, 0)
        _set_varbit(rider, VB_SIDEPANEL_HELM_STATUS, 1)
        _flush_varps(rider)
        if not keep_sailing:
            _play_sail_anims(rider, region)
        run_client_script(rider, CS2_SCRIPT8778, "", 0, "", 1)

    if transferring:
        finish_release(session)
    else:
        queue_action(session, 1, finish_release)
