"""
content/skills/sailing/sailing_gangplank.py — Board / Disembark handler.

Data-driven refactor v1: boat type and dock location are resolved at
board time from BoatTypeDef / DockDef structs (sailing_defs.py) and
stashed on session. All downstream functions read from the structs
instead of module-level constants — adding a new boat type or dock
requires only a new struct instance.

Implements the full boarding sequence captured from live OSRS. The server:
  1. Fades to black
  2. Sets ~22 sailing varbits
  3. Teleports the player into the world entity sub-scene
  4. Spawns the boat HP NPC
  5. Places all deck locs via LOC_ADD_CHANGE_V3
  6. Replaces the combat tab with the sailing sidepanel
  7. Preloads sea creature animations
  8. Sets camera zoom for sailing
  9. On the NEXT tick: sets boat stats, plays sail-down anims, fades back

Rendering is the world-entity path ONLY: WORLDENTITY_INFO_V7 (add, root
context) + REBUILD_WORLDENTITY_V2 (entity context), with deck locs sent
in the entity-context section of the embark tick. REBUILD_REGION_V2 is
deliberately NOT sent — the build area processor skips players with
session.worldentity_ride set, keeping the root build area at the dock
(one boat, correct minimap). allocate_zoned still runs for server-side
collision + interaction at the player's instance coords.

Install: content/skills/sailing/sailing_gangplank.py
"""

from content.skills.sailing.sailing_panel import register as register_sailing_panel
from content.skills.sailing.sailing_sidepanel import open_sidepanel
from net import interface_output
from net import script_codecs as script_packets
import logging

from net.protocol import encode_if_open_sub
from engine.events.event_bus import PluginScript
from api.script.script_dsl import (
    on_op_loc_generic, on_player_login, on_player_logout,
)
from api.account.character.persistence_registry import PersistenceSegment
from api.player_output.ui_api import (
    mes, run_client_script, _send_now, _open_sub, SUB_OVERLAY,
)
from api.player_output.output import _send
from net import player_codecs as player_packets
from engine.game.player_queue import queue_action, delay
from engine.game.movement import telejump
from api.sailing.boat_manager import dispose_boat, get_live_boat
from api.sailing.boat_part_definitions import (
    clear_cosmetic_sidepanel, fit_boat_part_models, fitted_part, sync_cosmetic_sidepanel,
)
from api.sailing.hull_keel_definitions import fitted_hull_keel
from api.sailing.facility_definitions import initialize_facilities, sync_facility_sidepanel
from api.sailing.mast_definitions import fit_configured_sails, fitted_mast
from api.sailing.boat_health import current_boat_hp, sync_boat_hp
from api.sailing.boat_definitions import BOAT_TYPE_IDS
from api.sailing.boarding import (
    attach_deck, boat_at_dock, despawn_moored_boat, detach_deck, guest_refusal,
    moor_boat, pose_at_dock, reattach_moored_boat, unmet_dock_level,
)
from api.sailing.sailing_state import (
    BoatLocation, SailingState, boat_type_for_slot, get_sailing_state, owns_slot,
    previous_boat_slot, saved_boat_name, set_saved_boat_name, sync_boarded_boat_name,
)
from api.sailing.boat_scene import (
    next_we_index as _next_we_index,
    alloc_boat_instance as _alloc_boat_instance,
    instance_coord as _instance_coord,
    dock_pose as _dock_pose,
    send_we_zone_block as _send_we_zone_block,
    play_sail_anims as _play_sail_anims,
    prepare_worldentity_embark as _prepare_worldentity_embark,
)

from content.skills.sailing.sailing_defs import (
    # Struct lookups
    resolve_boat_type, DOCK_BY_GANGPLANK_ID,
    # Interfaces / components
    IF_FADE_OVERLAY, IF_HPBAR_HUD,
    COMP_FADE_MESSAGE, COMP_HPBAR_HP, COMP_HPBAR_CONTAINER,
    SLOT_SIDE0, SLOT_OVERLAY_ATMO,
    # Varbits
    VB_BOARDED_BOAT, VB_BOARDED_BOAT_WORLD,
    VB_PLAYER_IS_ON_PLAYER_BOAT, VB_PRELOADED_ANIMS,
    VB_SIDEPANEL_VISIBLE, VB_SIDEPANEL_VISIBLE_FROM_COMBAT_TAB, VB_SIDEPANEL_PLAYER_ROLE,
    VB_SIDEPANEL_MOVE_MODE, VB_SIDEPANEL_PLAYERS_TOTAL,
    VB_SIDEPANEL_PLAYER_AT_HELM, VB_SIDEPANEL_SAIL_BUTTON,
    VB_SIDEPANEL_HP_MAX, VB_SIDEPANEL_HP,
    VB_SIDEPANEL_HELM_STATUS, VB_SIDEPANEL_REPAIRKITS,
    VB_SIDEPANEL_AMMO_UPDATE, VB_SIDEPANEL_STATS_UPDATE,
    VB_SIDEPANEL_BASESPEED, VB_SIDEPANEL_SPEEDCAP,
    VB_SIDEPANEL_BOOST_DURATION, VB_SIDEPANEL_ACCELERATION,
    VB_MINIMAP_STATE,
    VB_BUSY, VB_SIDEPANEL_TABS,
    VP_MUSIC_CURRENT_TRACK, MUSIC_DBROW_SAILING,
    VB_BOAT_SPAWNED, VB_BOAT_SPAWNED_FINEX, VB_BOAT_SPAWNED_FINEZ,
    VB_BOAT_SPAWNED_ANGLE,
    VB_BOAT_1_OWNED,
    VB_BOAT_1_HOTSPOT_0, VB_BOAT_1_FACILITIES_UNALT,
    VB_BOAT_1_BOTTLE_PREV_PORT, VB_LAST_PERSONAL_BOAT,
    VB_PREV_BOAT_DATA_SLOT,
    VP_SIDEPANEL_BOAT_TYPE, VP_SIDEPANEL_BOAT_DEFENCE,
    VP_SIDEPANEL_STAB_DEF, VP_SIDEPANEL_SLASH_DEF,
    VP_SIDEPANEL_CRUSH_DEF, VP_SIDEPANEL_MAGIC_DEF,
    VP_SIDEPANEL_HEAVY_RANGE, VP_SIDEPANEL_STD_RANGE,
    VP_SIDEPANEL_LIGHT_RANGE,
    # Sounds / music
    MIDI_SAILING,
    MUSIC_FADE_OUT_DELAY, MUSIC_FADE_OUT_SPEED,
    MUSIC_FADE_IN_DELAY, MUSIC_FADE_IN_SPEED,
    # Clientscripts
    CS2_FADE_OVERLAY, CS2_CC_DELETEALL,
    CS2_PVP_COMBAT_RANGE, CS2_CAMERA_ZOOM,
    CS2_PRELOAD_ANIM, CS2_MUSIC_TAB_INIT,
    CAMERA_ZOOM_SAILING, CAMERA_ZOOM_DEFAULT,
    IF_COMBAT_INTERFACE, CS2_SCRIPT8778,
    VB_BOAT_FACILITY_LOCKEDIN,
    # Still used by _clear_boat_state (mid-navigate exit cleanup)
    INTERACTION_WORLD_DEFAULT, TILE_MODE_WALK, ENTITY_MODE_ALL,
    # Per-boat data slot system
    boat_slot_varbit,
    _SLOT_OWNED,
    _SLOT_BOTTLE_PREV_PORT,
    # New varbits (skiff capture)
    VB_BOARDED_BOAT_TYPE, VB_PREV_BOAT_TYPE_ID,
    VP_SIDEPANEL_BOAT_ARMOUR, VB_SIDEPANEL_HOTSPOT6,
    # Sidepanel facility clear set (CS2 script9026 null/range guard)
    VB_SIDEPANEL_HOTSPOTS_ALL, VB_SIDEPANEL_FACILITY_SAIL,
    VB_SIDEPANEL_FACILITY_HELM, VB_SIDEPANEL_FACILITY_HULL, VB_SIDEPANEL_FACILITY_KEEL,
    VB_SIDEPANEL_RAPID_RESISTANCE,
    VB_SIDEPANEL_SHIPYARD_MODE,
)

logger = logging.getLogger("rsprox.sailing.gangplank")


def _synth_sound(session, synth_id):
    from api.player_output.output import _synth_sound as _ss
    _ss(session, synth_id)


def _hint_arrow_reset(session):
    _pkt(session, *player_packets.reset_hint_arrow(), "HINT_ARROW(reset)")
from api.sailing.sailing_ui_helpers import (
    _fade_to_black, _fade_from_black,
    _pkt, _set_varbit, _set_varp, _flush_varps,
    _if_sethide, _if_settext, _minimap_toggle,
    _play_music, _if_setevents, supplemental_defence_varps,
)


# ═══════════════════════════════════════════════════════════════════
# SIDEPANEL — replace combat tab with sailing sidepanel
# ═══════════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════════
# BOARDING — the main sequence (ticks 32–35)
# ═══════════════════════════════════════════════════════════════════

# Boat type key → type ID for VB_BOARDED_BOAT_TYPE


def _set_aboard_varbits(session, world, boat_type, dock, pose=None,
                        data_slot=1, *, boat_definition, facility_definitions, hull_keel, name_word_limits, sail_tier=0,
                        steering_tier=0, rapid_resistance=0, guest_count=None, source_varps=None):
    """The full aboard varbit/varp set — capture tick 18 plus the boat
    ownership/spawn family from the login-aboard varp sync (set at
    BOTH entry paths; re-setting owned state is idempotent). No flush
    here: _board_tick1 flushes explicitly; the login restore rides the
    player_login post-handler flush.

    data_slot: 1–5, the per-player boat storage slot. Controls which
    per-slot varbit family gets written.

    boat_definition: packed boat identity (type ID for saved state,
    DB row ID for the client sidepanel).

    pose: optional (fine_x, fine_z, angle) for the spawned_* pose
    family (SL5). None = the dock pose."""
    boat_type_id = boat_definition.type_id
    new_boat = guest_count is None and not owns_slot(session, data_slot)
    stats = boat_type.stats
    if guest_count is not None and source_varps is None:
        raise ValueError("guest boarding requires the owner's saved varps")
    name_indices = (boat_type.initial_name if new_boat else
                    saved_boat_name(source_varps if source_varps is not None else session.varps, data_slot))
    if pose is None:
        pose = _dock_pose(dock, boat_type)
    pose_fx, pose_fz, pose_ang = pose
    _set_varbit(session, VB_BOARDED_BOAT, 1)
    _set_varbit(session, VB_BOARDED_BOAT_TYPE, boat_type_id)
    _set_varbit(session, VB_BOARDED_BOAT_WORLD, world)
    sync_boarded_boat_name(session.varps, name_indices, name_word_limits)
    _set_varbit(session, VB_PLAYER_IS_ON_PLAYER_BOAT, 1)
    _set_varbit(session, VB_SIDEPANEL_PLAYER_ROLE, 10 if guest_count is None else 0)
    _set_varbit(session, VB_SIDEPANEL_TABS, 0)           # tick 18: 2→0
    # Force sailing mode — VB 19173 persists in the character save
    # (full-map varp persistence), so a shipyard_mode=1 left by any
    # past session replays at every login and flips the whole facility
    # panel into the shipyard branch (invisible hover-only buttons +
    # move-up arrows). Boarding is authoritative: always 0 here.
    _set_varbit(session, VB_SIDEPANEL_SHIPYARD_MODE, 0)
    _set_varp(session, VP_SIDEPANEL_BOAT_TYPE, boat_definition.row_id)
    _set_varbit(session, VB_SIDEPANEL_MOVE_MODE, 4)       # stopped
    _set_varbit(session, VB_SIDEPANEL_PLAYERS_TOTAL, guest_count or 1)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_SAIL, sail_tier)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HELM, steering_tier)
    _set_varbit(session, VB_SIDEPANEL_RAPID_RESISTANCE, rapid_resistance)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HULL, hull_keel.hull_tier)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_KEEL, hull_keel.keel_tier)
    if new_boat:
        initialize_facilities(session.varps, boat_type_id, data_slot)
    sync_facility_sidepanel(facility_definitions, session.varps, boat_type.key, data_slot,
                            source_varps=source_varps)
    _set_varbit(session, VB_SIDEPANEL_HP_MAX, hull_keel.hitpoints)
    current_hp = (current_boat_hp(source_varps, data_slot, hull_keel.hitpoints)
                  if guest_count is not None else
                  sync_boat_hp(session.varps, data_slot, hull_keel.hitpoints, new_boat=new_boat))
    _set_varbit(session, VB_SIDEPANEL_HP, current_hp)
    _set_varbit(session, VB_SIDEPANEL_HELM_STATUS, 1)
    _set_varbit(session, VB_SIDEPANEL_REPAIRKITS, stats.repairkits)
    _set_varbit(session, VB_SIDEPANEL_VISIBLE, 1)
    _set_varbit(session, VB_SIDEPANEL_VISIBLE_FROM_COMBAT_TAB, 1)
    _set_varbit(session, VB_SIDEPANEL_AMMO_UPDATE, 1)
    _set_varbit(session, VB_SIDEPANEL_STATS_UPDATE, 1)
    _set_varbit(session, VB_PRELOADED_ANIMS, 1)
    _set_varp(session, VP_MUSIC_CURRENT_TRACK, MUSIC_DBROW_SAILING)
    _set_varbit(session, VB_BUSY, 1)
    if guest_count is not None:
        return
    # Boat ownership/spawn family — slot-aware
    _set_varbit(session, VB_BOAT_SPAWNED, data_slot)
    _set_varbit(session, VB_BOAT_SPAWNED_FINEX, pose_fx & 127)
    _set_varbit(session, VB_BOAT_SPAWNED_FINEZ, pose_fz & 127)
    _set_varbit(session, VB_BOAT_SPAWNED_ANGLE, pose_ang)
    _set_varbit(session, boat_slot_varbit(data_slot, _SLOT_OWNED), 1)
    if new_boat:
        set_saved_boat_name(session.varps, data_slot, name_indices)
    _set_varbit(session, boat_slot_varbit(data_slot, _SLOT_BOTTLE_PREV_PORT), 255)
    _set_varbit(session, VB_LAST_PERSONAL_BOAT, data_slot)
    _set_varbit(session, VB_PREV_BOAT_DATA_SLOT, data_slot)
    _set_varbit(session, VB_PREV_BOAT_TYPE_ID, boat_type_id)
    _set_varp(session, VP_SIDEPANEL_BOAT_ARMOUR, hull_keel.armour)


_GUEST_REFUSALS = {
    "aboard": "You're already on a boat.",
    "not-aboard": "The player is not on their own boat, so you cannot join them.",
    "not-here": "That player does not have a boat for you to board right now.",
    "full": "There's no space for you on that boat.",
}


def _clicked_dock(info):
    for loc_id in (info.get("base_id"), info.get("id")):
        if dock := DOCK_BY_GANGPLANK_ID.get(loc_id):
            return dock
    from content.skills.sailing.sailing_defs import DOCK_LIST
    return next((dock for dock in DOCK_LIST
                 if info.get("level", dock.level) == dock.level
                 and max(abs(info["x"] - dock.loc[0]), abs(info["z"] - dock.loc[1])) <= 2), None)


def _near_dock(session, dock):
    return session.cur_level == dock.level and any(
        max(abs(session.cur_x - x), abs(session.cur_z - z)) <= 2
        for x, z in (dock.loc, dock.ret)
    )


def _remember_dock(session, dock):
    boat = session.sailing_boat
    pose = (boat.fine_x, boat.fine_z, boat.angle)
    state = get_sailing_state(session)
    state.record(session.sailing_data_slot, session.sailing_boat_type.key,
                 BoatLocation("docked", dock.name, pose))
    state.return_point = dock.return_coords


def _ask_whose_boat(session, dock, server):
    from api.player_output.dialogs import name_dialog
    name_dialog(session, "Enter name:", lambda name: _board_boat_of(session, dock, server, name.strip()))


def _board_boat_of(session, dock, server, name):
    from api.player_output.dialogs import mesbox
    from content.social.social import _find_session_by_name, is_visible_to

    if not name or not _near_dock(session, dock):
        return
    owner = _find_session_by_name(server._players, name)
    if owner is None or owner is session or not is_visible_to(owner, session):
        mes(session, "That player is offline, or has privacy mode enabled.")
        return
    reason, _ = guest_refusal(session, owner, dock, server.sailing_boat_definitions)
    if reason:
        mesbox(session, _GUEST_REFUSALS[reason], None)
        return

    def board(guest):
        reason, record = guest_refusal(guest, owner, dock, server.sailing_boat_definitions)
        if not getattr(owner, "logged_in", False):
            reason = "not-aboard"
        if not _near_dock(guest, dock):
            reason = "not-here"
        if reason:
            _fade_from_black(guest)
            mesbox(guest, _GUEST_REFUSALS[reason], None)
            return
        _enter_guest_deck(guest, owner, record, dock, server)

    _fade_to_black(session)
    delay(session, 3)
    queue_action(session, 1, board)


def _sync_guest_count(record):
    owner = record.rider_session
    for rider in (owner, *record.guests):
        if rider is not None and getattr(rider, "logged_in", True):
            _set_varbit(rider, VB_SIDEPANEL_PLAYERS_TOTAL, 1 + len(record.guests))
            _flush_varps(rider)


def _enter_guest_deck(session, owner, record, dock, server):
    boat_type = owner.sailing_boat_type
    attach_deck(session, record, guest=True)
    session.sailing_dock = dock
    session.sailing_return_coords = dock.return_coords
    session.we_exit_cleanup = _forced_disembark
    x, z, level = boat_type.board_dest
    x, z = _instance_coord(boat_type, record.region, x, z)
    telejump(session, x, z, level)
    _synth_sound(session, boat_type.synth_board)

    def reveal(guest):
        if getattr(guest, "sailing_guest_boat", None) is not record:
            return
        slot = getattr(owner, "sailing_data_slot", 1)
        sail_tier, mast = fitted_mast(server.sailing_mast_definitions, owner.varps, boat_type.key, slot)
        hull_keel = fitted_hull_keel(server.sailing_hull_keel_definitions, owner.varps, boat_type.key, slot)
        parts = server.sailing_boat_parts[BOAT_TYPE_IDS[boat_type.key]]
        steering_tier, steering = fitted_part(parts, owner.varps, slot, "steering")
        _set_aboard_varbits(guest, getattr(server, "world_id", 387), boat_type, dock,
                            data_slot=slot, source_varps=owner.varps,
                            boat_definition=server.sailing_boat_definitions[BOAT_TYPE_IDS[boat_type.key]],
                            name_word_limits=server.sailing_appearance_tables.name_word_limits,
                            facility_definitions=server.sailing_facility_definitions,
                            hull_keel=hull_keel,
                            sail_tier=sail_tier, steering_tier=steering_tier,
                            rapid_resistance=steering.rapid_resistance, guest_count=1 + len(record.guests))
        sync_cosmetic_sidepanel(guest.varps, parts, slot, source_varps=owner.varps)
        _set_varp(guest, VP_SIDEPANEL_BOAT_ARMOUR, hull_keel.armour)
        _set_boat_speed_stats(guest, mast, hull_keel)
        _set_varbit(guest, VB_BUSY, 0)
        _flush_varps(guest)
        open_sidepanel(guest, owner)
        _sync_guest_count(record)
        _fade_from_black(guest)

    queue_action(session, 1, reveal)


def _leave_guest(session):
    record = session.sailing_guest_boat
    detach_deck(session)
    _clear_boat_state(session)
    _restore_shore_ui(session)
    _sync_guest_count(record)


def _return_guests(record, dock=None):
    for guest in tuple(record.guests):
        destination = dock.return_coords if dock else guest.sailing_return_coords
        _leave_guest(guest)
        telejump(guest, *destination)
        mes(guest, "You find yourself back on shore.")


def _disembark_guest(session, record, dock, server):
    from api.player_output.dialogs import mesbox

    def refusal(guest):
        if (not dock or record.rider_session is None
                or dock != record.rider_session.sailing_dock or not boat_at_dock(record, dock)):
            return "You can't disembark here."
        if dock.is_mooring_point:
            requirement = unmet_dock_level(guest, dock, server.sailing_dock_definitions)
            if requirement is not None:
                return f"You need a Sailing level of {requirement} to disembark here."
        return None

    if message := refusal(session):
        mesbox(session, message, None)
        return

    def leave(guest):
        if getattr(guest, "sailing_guest_boat", None) is not record:
            return
        if message := refusal(guest):
            _set_varbit(guest, VB_MINIMAP_STATE, 0)
            _flush_varps(guest)
            mes(guest, message)
        else:
            _leave_guest(guest)
            telejump(guest, *dock.return_coords)
            _synth_sound(guest, 10754)
            mes(guest, f"You disembark at {dock.name}.")
        queue_action(guest, 1, _fade_from_black)

    _fade_to_black(session)
    queue_action(session, 1, leave)


def _board_tick0(session, info, server):
    """Tick 0: player clicks gangplank. Resolve dock, check how many
    boats the player owns. Single boat → fade + board immediately.
    Multiple boats → open selection interface (934)."""
    dock = _clicked_dock(info)
    if dock is None:
        return
    if getattr(session, "worldentity_ride", None) is not None:
        from api.player_output.dialogs import mesbox
        mesbox(session, "You're already on a boat.", None)
        return
    # Count owned boats (check per-slot "owned" varbits 1–5)
    owned_slots = []
    for slot in range(1, 6):
        vb = boat_slot_varbit(slot, _SLOT_OWNED)
        if session.varps.get_varbit(vb):
            owned_slots.append(slot)

    if len(owned_slots) <= 1:
        # Single boat (or none) — fast path, no selection interface
        data_slot = owned_slots[0] if owned_slots else 1
        _resolve_and_start_board(session, dock, data_slot, server)
    else:
        # Multiple boats — selection modal via the api (IF 934
        # single owner); _resolve_and_start_board continues as the
        # registered "board" purpose callback.
        from api.sailing.boat_lifecycle import open_boat_selection
        open_boat_selection(session, dock, server, purpose="board", on_board_friend=_ask_whose_boat)

    logger.info(f"[{session.username}] BOARD: gangplank at "
                f"({info['x']},{info['z']}), dock={dock.name}, "
                f"owned_slots={owned_slots}")


def _board_previous(session, info, server):
    from api.player_output.dialogs import mesbox
    dock = _clicked_dock(info)
    if dock is None or not _near_dock(session, dock):
        return
    slot = previous_boat_slot(session)
    if slot is None:
        mesbox(session, "There isn't a boat here for you to board.", None)
        return
    _resolve_and_start_board(session, dock, slot, server)


def _resolve_and_start_board(session, dock, data_slot, server):
    """Resolve the boat type for a data slot and begin the fade+board
    sequence. Used by both the single-boat fast path and the selection
    interface callback."""
    from api.player_output.dialogs import mesbox

    def refusal(s):
        if getattr(s, "worldentity_ride", None) is not None:
            return "You're already on a boat."
        if not _near_dock(s, dock):
            return "There isn't a boat here for you to board."
        previous = get_sailing_state(s).boats.get(data_slot)
        if previous is not None:
            location = previous.location
            if location.kind != "docked":
                return "You can't choose that boat at the moment."
            if location.dock != dock.name:
                return f"You cannot board your boat as it is currently docked at {location.dock}."
        if not owns_slot(s, data_slot):
            if data_slot != 1 or any(owns_slot(s, slot) for slot in range(1, 6)):
                return "You can't choose that boat at the moment."
        return None

    message = refusal(session)
    if message:
        mesbox(session, message, None)
        return

    def board(s):
        message = refusal(s)
        if message:
            _set_varbit(s, VB_MINIMAP_STATE, 0)
            _flush_varps(s)
            _fade_from_black(s)
            mesbox(s, message, None)
            return
        s.sailing_dock = dock
        s.sailing_boat_type = boat_type_for_slot(s, data_slot, dock)
        s.sailing_data_slot = data_slot
        if getattr(s, "sailing_moored_slot", None) != data_slot:
            despawn_moored_boat(s)
        _board_tick1(s, server)

    _fade_to_black(session)
    delay(session, 3)
    queue_action(session, 1, board)


def _board_tick1(session, server):
    """Tick 1: the main boarding tick. Teleport, spawn, locs, UI."""
    boat_type = session.sailing_boat_type
    dock = session.sailing_dock
    dest_x, dest_z, dest_level = boat_type.board_dest

    data_slot = getattr(session, "sailing_data_slot", 1)
    sail_tier, mast = fitted_mast(server.sailing_mast_definitions, session.varps, boat_type.key, data_slot)
    parts = server.sailing_boat_parts[BOAT_TYPE_IDS[boat_type.key]]
    steering_tier, steering = fitted_part(parts, session.varps, data_slot, "steering")
    boat_type = fit_configured_sails(boat_type, mast, parts, session.varps, data_slot)
    boat_type = fit_boat_part_models(boat_type, parts, session.varps, data_slot)
    session.sailing_boat_type = boat_type
    saved = get_sailing_state(session).boats.get(data_slot)
    pose = None
    if saved is not None and saved.location.docked_at(dock):
        saved_pose = saved.location.pose
        if saved_pose is not None and pose_at_dock(dock, saved_pose[0], saved_pose[1], dock.level):
            pose = saved_pose

    # 3. Instance + world entity. Same-slot moored boat → reuse (the
    #    skiff capture's board tick has NO WE packets: the client
    #    already tracks the moored boat with a built scene). Anything
    #    else → allocate + spawn fresh. A moored record that cannot
    #    be reattached (client no longer tracks it) is despawned and
    #    the fresh spawn takes over (boat-switch wire shape).
    reused = reattach_moored_boat(session, dock)
    if reused is not None:
        region = reused.region
    else:
        despawn_moored_boat(session)
        try:
            region = _alloc_boat_instance(boat_type)
        except RuntimeError as error:
            if str(error) != "Instance working area exhausted":
                raise
            from api.player_output.dialogs import mesbox
            _fade_from_black(session)
            mesbox(session, "There's no room at sea right now.", None)
            return
        session.sailing_region = region
        pose_fx, pose_fz, _pa = pose or _dock_pose(dock, boat_type)
        session.worldentity_ride = (_next_we_index(),
                                    pose_fx >> 7,
                                    pose_fz >> 7,
                                    dock.level)
        session.build_center_x = pose_fx >> 7
        session.build_center_z = pose_fz >> 7
        session.pending_root_rebuild = (pose_fx >> 7, pose_fz >> 7)
    mes(session, "You board your boat.")
    hull_keel = fitted_hull_keel(server.sailing_hull_keel_definitions, session.varps, boat_type.key, data_slot)
    _set_aboard_varbits(session, getattr(server, "world_id", 387), boat_type, dock,
                        pose=pose, data_slot=data_slot,
                        boat_definition=server.sailing_boat_definitions[BOAT_TYPE_IDS[boat_type.key]],
                        name_word_limits=server.sailing_appearance_tables.name_word_limits,
                        facility_definitions=server.sailing_facility_definitions,
                        hull_keel=hull_keel, sail_tier=sail_tier,
                        steering_tier=steering_tier, rapid_resistance=steering.rapid_resistance)
    sync_cosmetic_sidepanel(session.varps, parts, data_slot)
    if reused is None:
        _prepare_worldentity_embark(session, region, boat_type, dock, server.sailing_facility_definitions,
                                    acceleration=mast.acceleration, base_speed=hull_keel.base_speed, pose=pose,
                                    world_entity_types=server.world_entity_types)
    else:
        reused.state.acceleration = mast.acceleration
        reused.state.max_speed = hull_keel.base_speed
    _flush_varps(session)
    _remember_dock(session, dock)
    session.sailing_return_coords = dock.return_coords
    helm_x, helm_z = _instance_coord(boat_type, region, dest_x, dest_z)
    telejump(session, helm_x, helm_z, dest_level)
    # Teleport-off guard — registered AFTER the jump in (the callback
    # no-ops for in-instance destinations, but the ordering keeps even
    # the theoretical case out of the entry write path).
    session.we_exit_cleanup = _forced_disembark

    # 4. Deck locs are placed on tick 2 — AFTER the rebuild.
    #    Placing them here would fail: zone headers overflow (build center
    #    still at dock) and the rebuild wipes all zone modifications.

    # 5. Boat HP NPC — client-only add riding the embark tick's entity
    #    NPC_INFO_LARGE slot (prepared in _prepare_worldentity_embark).

    # 6. Board sound
    _synth_sound(session, boat_type.synth_board)

    # 7-8. Initialise and mount the sailing sidepanel.
    open_sidepanel(session)

    # 9. PvP icons + combat text
    combat_level = getattr(session, "combat_level", 3)
    run_client_script(session, CS2_PVP_COMBAT_RANGE, combat_level)

    # 10. Music
    _play_music(session, MIDI_SAILING)
    run_client_script(session, CS2_MUSIC_TAB_INIT)

    # 11. Camera zoom for sailing
    run_client_script(session, CS2_CAMERA_ZOOM, *CAMERA_ZOOM_SAILING)

    # 12. Preload sea creature animations
    for seq_id in boat_type.preload_anims:
        run_client_script(session, CS2_PRELOAD_ANIM, seq_id)

    # Schedule post-board for next tick
    queue_action(session, 1, lambda s: _board_tick2(s, mast, hull_keel))

    logger.info(f"[{session.username}] BOARD: instance base=("
                f"{region.base_x},{region.base_z}), teleported to "
                f"({helm_x},{helm_z},{dest_level}), "
                f"sidepanel opened, deck locs deferred to tick 2")


def _set_boat_speed_stats(session, mast, hull_keel):
    _set_varbit(session, VB_SIDEPANEL_BASESPEED, hull_keel.base_speed)
    _set_varbit(session, VB_SIDEPANEL_SPEEDCAP, hull_keel.speed_cap)
    _set_varbit(session, VB_SIDEPANEL_BOOST_DURATION, mast.boost_ticks)
    _set_varbit(session, VB_SIDEPANEL_ACCELERATION, mast.acceleration)


def _board_stats_block(session, mast, hull_keel):
    """Boat stat varps + busy-close + sail-down anims — the
    tick-after-entry work shared by _board_tick2 and the login-aboard
    restore's tick+1 (capture: boarding tick 19 == login-aboard
    Tick 1; busy 1→0 on the tick after entry). No fade, no minimap —
    those belong to the boarding path."""
    # Clear update flags
    _set_varbit(session, VB_SIDEPANEL_AMMO_UPDATE, 0)
    _set_varbit(session, VB_SIDEPANEL_STATS_UPDATE, 0)
    # busy bracket closes
    _set_varbit(session, VB_BUSY, 0)

    # Boat defence stats
    stats = session.sailing_boat_type.stats
    _set_varp(session, VP_SIDEPANEL_BOAT_DEFENCE, 1)
    for varp, value in supplemental_defence_varps(stats):
        _set_varp(session, varp, value)
    _set_varp(session, VP_SIDEPANEL_BOAT_ARMOUR, hull_keel.armour)
    if stats.defence is not None:
        _set_varp(session, VP_SIDEPANEL_BOAT_DEFENCE, stats.defence)

    _set_boat_speed_stats(session, mast, hull_keel)

    _flush_varps(session)

    # Sail-down animations (entity context — deck locs exist since the
    # entry tick's entity section)
    region = getattr(session, "sailing_region", None)
    if region is not None:
        _play_sail_anims(session, region, session.sailing_boat_type)


def _board_tick2(session, mast, hull_keel):
    """Tick 2: post-board cleanup. Restore minimap, set boat stats,
    play sail-down anims, fade back from black."""
    # 1. Restore minimap
    _set_varbit(session, VB_MINIMAP_STATE, 0)

    # 2. Stats + busy-close + sail anims (shared with login restore;
    #    minimap varbit rides the same flush)
    _board_stats_block(session, mast, hull_keel)

    # 3. Fade back from black
    _fade_from_black(session)

    # 4. Music (sent again after fade)
    _play_music(session, MIDI_SAILING)
    run_client_script(session, CS2_MUSIC_TAB_INIT)

    logger.info(f"[{session.username}] BOARD: post-board complete, "
                f"fade reversed")


# ═══════════════════════════════════════════════════════════════════
# DISEMBARK — reverse the boarding
# ═══════════════════════════════════════════════════════════════════

def _disembark(session, info, server):
    """Disembark tick 0: start fade, schedule the actual disembark."""
    # Resolve dock from the gangplank that was clicked — the base_id
    # (pre-multiloc) is the dock-specific gangplank (59835–59866),
    # which DOCK_BY_GANGPLANK_ID maps to the correct DockDef.
    # This overrides the boarding dock so the player teleports to
    # wherever they actually are, not where they boarded from.
    base_id = info.get("base_id", info.get("id", 0))
    clicked_dock = DOCK_BY_GANGPLANK_ID.get(base_id) or _clicked_dock(info)
    if record := getattr(session, "sailing_guest_boat", None):
        _disembark_guest(session, record, clicked_dock, server)
        return
    from api.player_output.dialogs import mesbox

    boat = getattr(session, "sailing_boat", None)
    record = get_live_boat(boat.we_index) if boat is not None else None

    def refusal(s):
        if (not clicked_dock or not record or record.rider_session is not s
                or getattr(s, "sailing_boat", None) is not boat
                or not boat_at_dock(record, clicked_dock)):
            return "The boat isn't close enough for you to be able to disembark here."
        # Returning to the boat's existing dock does not require unlocking it again.
        if getattr(s, "sailing_dock", None) != clicked_dock:
            requirement = unmet_dock_level(s, clicked_dock, server.sailing_dock_definitions)
            if requirement is not None:
                return f"You need a Sailing level of {requirement} to disembark here."
        return None

    if message := refusal(session):
        mesbox(session, message, None)
        return

    # busy opens the transition bracket (capture tick 32: 0→1 on the
    # fade tick; cleared with the fade-back on tick+2). Rides the
    # fade's own varp flush.
    _set_varbit(session, VB_BUSY, 1)
    _fade_to_black(session)
    delay(session, 3)

    def _do_disembark(s):
        if message := refusal(s):
            _set_varbit(s, VB_BUSY, 0)
            _set_varbit(s, VB_MINIMAP_STATE, 0)
            _flush_varps(s)
            _fade_from_black(s)
            mesbox(s, message, None)
            return
        s.sailing_dock = clicked_dock
        _remember_dock(s, clicked_dock)
        _disembark_tick1(s)
    queue_action(session, 1, _do_disembark)

    logger.info(f"[{session.username}] DISEMBARK: fade started")


def _clear_boat_state(session):
    """Aboard-state teardown shared by disembark and the teleport-off
    guard. Logout does NOT call this — logout is a save-transform (the
    persistence segment stores the aboard state; the region is freed
    by the session_logout subscriber).

    Varbit subset per disembark.txt tick 33: the real game LEAVES
    name_2/3, preloaded_anims, move_mode, player_role and boat_hp
    (19181) set — exactly the varbits the login-aboard sync restores.
    FACILITY_LOCKEDIN is ours (not in the capture window — the player
    wasn't navigating); cleared so a mid-Navigate exit drops the
    wheel."""
    if getattr(session, "sailing_guest_boat", None) is not None:
        _leave_guest(session)
        return
    # SL2: a mid-Navigate exit must also unwind the interaction modes
    # — a lingering default `heading` mode on shore turns ground
    # clicks into SET_HEADING packets and walking breaks. Wire shape
    # = the T604 stop restore. Read the varbit BEFORE clearing it.
    if session.varps.get_varbit(VB_BOAT_FACILITY_LOCKEDIN) != 0:
        from content.skills.sailing.sailing_helm import (
            _send_set_interaction_mode, _send_reset_interaction_mode,
        )
        # Interaction mode reset — match _stop_navigating's wire shape:
        # RESET(entity), SET(default,walk), SET(default,walk) ×2,
        # SET(world 0, walk).
        _ride = getattr(session, "worldentity_ride", None)
        if _ride is not None:
            _send_reset_interaction_mode(session, _ride[0])
        _send_set_interaction_mode(session, INTERACTION_WORLD_DEFAULT,
                                   TILE_MODE_WALK, ENTITY_MODE_ALL)
        _send_set_interaction_mode(session, INTERACTION_WORLD_DEFAULT,
                                   TILE_MODE_WALK, ENTITY_MODE_ALL)
        _send_set_interaction_mode(session, 0,
                                   TILE_MODE_WALK, ENTITY_MODE_ALL)
        # Navigation-specific cleanup also performed when leaving the helm.
        # cancel_trim must run before sailing_boat is set to None.
        from content.skills.sailing.sailing_trim import cancel_trim
        cancel_trim(session)
        _set_varbit(session, VB_SIDEPANEL_MOVE_MODE, 0)
        _set_varbit(session, VB_SIDEPANEL_PLAYER_AT_HELM, 0)
        _set_varbit(session, VB_SIDEPANEL_SAIL_BUTTON, 0)
    _set_varbit(session, VB_BOAT_FACILITY_LOCKEDIN, 0)
    _set_varbit(session, VB_BOARDED_BOAT, 0)
    # Capture: 19137 is already 0 by the next board (the raft-board
    # block shows no change after a skiff disembark) — cleared here.
    _set_varbit(session, VB_BOARDED_BOAT_TYPE, 0)
    _set_varbit(session, VB_BOARDED_BOAT_WORLD, 0)
    _set_varbit(session, VB_PLAYER_IS_ON_PLAYER_BOAT, 0)
    _set_varbit(session, VB_SIDEPANEL_VISIBLE, 0)
    _set_varbit(session, VB_SIDEPANEL_VISIBLE_FROM_COMBAT_TAB, 0)
    _set_varbit(session, VB_SIDEPANEL_PLAYERS_TOTAL, 0)
    # ALL facility varbits, not just hotspot0 — the skiff parks its
    # cargo hold in hotspot6 and a dangling value crashes the next
    # board's sidepanel resolution (script9026 range lookup).
    for _vb in VB_SIDEPANEL_HOTSPOTS_ALL:
        _set_varbit(session, _vb, 0)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_SAIL, 0)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HELM, 0)
    _set_varbit(session, VB_SIDEPANEL_RAPID_RESISTANCE, 0)
    clear_cosmetic_sidepanel(session.varps)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HULL, 0)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_KEEL, 0)
    _set_varbit(session, VB_SIDEPANEL_HP_MAX, 0)
    _set_varbit(session, VB_SIDEPANEL_HELM_STATUS, 0)
    _set_varbit(session, VB_SIDEPANEL_REPAIRKITS, 0)
    _set_varbit(session, VB_SIDEPANEL_BASESPEED, 0)
    _set_varbit(session, VB_SIDEPANEL_SPEEDCAP, 0)
    _set_varbit(session, VB_SIDEPANEL_BOOST_DURATION, 0)
    _set_varbit(session, VB_SIDEPANEL_ACCELERATION, 0)
    # VP 5117 (boat_type) is NOT invalidated here — the sidepanel is
    # still open and its vartransmit hooks fire on every varp in this
    # flush; script9026 derefs %sailing_sidepanel_boat_type without a
    # null check.  _restore_shore_ui sets it to -1 AFTER the combat
    # tab replaces the sidepanel (hooks dead → the -1 is inert).
    _set_varp(session, VP_SIDEPANEL_BOAT_DEFENCE, 0)
    _set_varp(session, VP_SIDEPANEL_STAB_DEF, 0)
    _set_varp(session, VP_SIDEPANEL_SLASH_DEF, 0)
    _set_varp(session, VP_SIDEPANEL_CRUSH_DEF, 0)
    _set_varp(session, VP_SIDEPANEL_MAGIC_DEF, 0)
    _set_varp(session, VP_SIDEPANEL_HEAVY_RANGE, 0)
    _set_varp(session, VP_SIDEPANEL_STD_RANGE, 0)
    _set_varp(session, VP_SIDEPANEL_LIGHT_RANGE, 0)
    _flush_varps(session)

    # Helm pose clears with the exit (capture: the disembark teleport
    # carries appearance + sequence=-1)
    session.player_info_state.set_sequence(-1)

    # Moored lifecycle (raft capture — the SL6a "revisit if evidence
    # lands" note is resolved): the real game KEEPS the boat as a
    # live moored WE after disembark; the previously ridden skiff
    # (id=2, idx 3912) was alive before the raft board and deleted
    # only when the raft spawned. Keep the record registered with no
    # rider: this tick's count-trim (proven shape) drops it from the
    # ex-rider's client, and their next scan re-adds it as an
    # observed boat behind the fade. Other observers never see a del.
    _we_ride = getattr(session, "worldentity_ride", None)
    if _we_ride is not None:
        _rec = get_live_boat(_we_ride[0])
        if _rec is not None:
            _return_guests(_rec, session.sailing_dock)
            moor_boat(session, _rec)

    # The tracker sees the missing sailing_boat and emits the captured
    # count-trim. The registered moored deck keeps its allocated region.
    detach_deck(session)


def _restore_shore_ui(session):
    """Combat tab back at side0, camera + hint + UI-cleanup script —
    the shore UI block shared by disembark and the teleport-off guard
    (disembark.txt tick 33 tail)."""
    _open_sub(session, IF_COMBAT_INTERFACE, *SLOT_SIDE0, SUB_OVERLAY,
              "combat_interface")
    run_client_script(session, CS2_CAMERA_ZOOM, *CAMERA_ZOOM_DEFAULT)
    _hint_arrow_reset(session)
    run_client_script(session, CS2_SCRIPT8778, "", 0, "", 1)
    # Boat type invalidated only now — the combat tab open above
    # unloaded the sidepanel, so no vartransmit hook can evaluate
    # script9026 against a null dbrow (the disembark CS2 error burst:
    # 9026 ← 9025 ← 8729 ← 8728 on the 5118/5119 teardown sends).
    _set_varp(session, VP_SIDEPANEL_BOAT_TYPE, -1)
    _flush_varps(session)


def _disembark_tick1(session):
    """Disembark tick 1: helm anim, clear state, teleport back,
    restore UI. Wire shape per disembark.txt tick 33."""
    boat_type = getattr(session, "sailing_boat_type", None)
    dock = getattr(session, "sailing_dock", None)
    msg = dock.disembark_message if dock else "You disembark."
    mes(session, msg)

    # 1. Helm inactive anim in the entity context — BEFORE the state
    #    clear (the zone block reads worldentity_ride for its index +
    #    restore level). Explicit helm coords: the player can be
    #    anywhere on deck (gangplank disembark fires from reach), so
    #    cur coords are NOT the helm.
    region = getattr(session, "sailing_region", None)
    if region is not None and boat_type is not None:
        from net.zone_codecs import partial_header, loc_anim
        helm_x, helm_z = boat_type.helm_tile
        helm_inactive = boat_type.helm.loc_inactive
        hx, hz = _instance_coord(boat_type, region, helm_x, helm_z)
        _send_we_zone_block(session, [
            (*partial_header(region.base_x, region.base_z,
                                   hx, hz, 1),
             "WE_ZONE_HDR(helm)"),
            (*loc_anim(hx, hz, 10, 0, helm_inactive),
             f"WE_LOC_ANIM(helm,{helm_inactive})"),
        ])

    # 2. Clear all boarding state (reduced varbit subset — see
    #    _clear_boat_state), sequence -1, ride flag, instance free.
    _clear_boat_state(session)

    # 3. Teleport back to dock
    ret = dock.return_coords if dock else (3050, 3193, 0)
    telejump(session, ret[0], ret[1], ret[2])

    # 4. Disembark sound (capture tick 33: synth 10754)
    _synth_sound(session, boat_type.synth_board if boat_type else 10754)

    # 5. Combat tab / camera / hint / UI cleanup
    _restore_shore_ui(session)

    # Schedule post-disembark for next tick
    queue_action(session, 1, _disembark_tick2)

    logger.info(f"[{session.username}] DISEMBARK: teleported to dock, "
                f"combat tab restored")


def _disembark_tick2(session):
    """Disembark tick 2: fade back, minimap, busy-close.
    Capture tick 34: busy 1→0, boat_stats_needs_update 0→1
    (re-fires for the next board). Dock area music is the music
    plugin's job — it fires when the player lands at the return
    tile (no dock-specific hardcoding here)."""
    _set_varbit(session, VB_MINIMAP_STATE, 0)
    _set_varbit(session, VB_BUSY, 0)
    _set_varbit(session, VB_SIDEPANEL_STATS_UPDATE, 1)
    _flush_varps(session)

    _fade_from_black(session)

    # Music plugin handles area music at the return tile.
    run_client_script(session, CS2_MUSIC_TAB_INIT)

    logger.info(f"[{session.username}] DISEMBARK: complete")


# ═══════════════════════════════════════════════════════════════════
# PERSISTENCE + LOGIN-ABOARD RESTORE + EXIT GUARD (S2)
# ═══════════════════════════════════════════════════════════════════

class SailingPersistence(PersistenceSegment):
    """Save owned boat locations and capture the live hull pose on logout."""

    key = "sailing"

    def save(self, session):
        from api.sailing.static_ships import leave
        from content.skills.sailing.sailing_charting import cancel_charting_for_save
        from content.skills.sailing.sailing_spyglass import cancel_spyglass_for_save

        cancel_charting_for_save(session)
        cancel_spyglass_for_save(session)
        leave(session, saving=True)
        if getattr(session, "sailing_guest_boat", None) is not None:
            destination = session.sailing_return_coords
            _leave_guest(session)
            session.cur_x, session.cur_z, session.cur_level = destination

        if getattr(session, "_shipyard_return_coords", None) is not None:
            from content.skills.sailing.sailing_shipyard import normalize_shipyard_save
            normalize_shipyard_save(session)

        state = get_sailing_state(session)
        ride = getattr(session, "worldentity_ride", None)
        recovery_dock = getattr(session, "_login_recovery_dock", None)
        if recovery_dock is not None and ride is None:
            # A disconnect before the recovery tick must not save a shore
            # character at the rejected hull's ocean coordinates.
            from content.skills.sailing.sailing_defs import DOCK_BY_NAME
            session.cur_x, session.cur_z, session.cur_level = DOCK_BY_NAME[recovery_dock].return_coords
            for varbit in (VB_BOARDED_BOAT, VB_BOARDED_BOAT_TYPE, VB_BOARDED_BOAT_WORLD,
                           VB_PLAYER_IS_ON_PLAYER_BOAT, VB_SIDEPANEL_VISIBLE,
                           VB_SIDEPANEL_VISIBLE_FROM_COMBAT_TAB, VB_BOAT_FACILITY_LOCKEDIN,
                           VB_MINIMAP_STATE, VB_BUSY):
                session.varps.set_varbit(varbit, 0)
        if getattr(session, "sailing_region", None) is not None and ride is not None:
            boat = session.sailing_boat
            dock = session.sailing_dock
            state.record(
                session.sailing_data_slot, session.sailing_boat_type.key,
                BoatLocation("at_sea", dock.name, (boat.fine_x, boat.fine_z, boat.angle)),
            )
            state.return_point = session.sailing_return_coords
            # The login build area must include the hull's current world tile.
            session.cur_x = boat.fine_x >> 7
            session.cur_z = boat.fine_z >> 7
            session.cur_level = ride[3]

        return state.to_save()

    def load(self, session, data):
        # The initial packet sequence needs the at-sea record for its fade.
        # Ownership-dependent migration must wait for persisted varps.
        session.sailing_state = SailingState.from_save(session, data)

    def after_varps(self, session, data):
        state = SailingState.from_save(session, data)
        rejected = state.reconcile_owned_slots(session)
        session.sailing_state = state
        session._login_recovery_dock = (rejected.location.dock
            if rejected is not None and rejected.location.kind == "at_sea" else None)


def _saved_sea_boat(session):
    boat = get_sailing_state(session).active_boat
    if boat is not None and boat.location.kind == "at_sea":
        return boat
    return None


def _recover_login_boat(session, dock):
    """Return to the known shore anchor instead of restoring an invalid ride."""
    session._login_fade_active = False
    session._login_recovery_dock = None
    telejump(session, *dock.return_coords)
    _clear_boat_state(session)
    _restore_shore_ui(session)
    _set_varbit(session, VB_MINIMAP_STATE, 0)
    _set_varbit(session, VB_BUSY, 0)
    _flush_varps(session)
    _fade_from_black(session)


def _validated_login_boat(session):
    from content.skills.sailing.sailing_defs import DOCK_BY_NAME

    saved = _saved_sea_boat(session)
    if saved is not None and owns_slot(session, saved.slot):
        return saved
    if saved is not None:
        get_sailing_state(session).reconcile_owned_slots(session)
    dock_name = (saved.location.dock if saved is not None else
                 getattr(session, "_login_recovery_dock", None))
    if dock_name in DOCK_BY_NAME:
        _recover_login_boat(session, DOCK_BY_NAME[dock_name])
        mes(session, "Your saved boat is no longer available.")
    return None


LOGIN_EMBARK_DELAY_TICKS = 3   # client is loaded and rendering by then


def _login_embark_tick0(session, server):
    """Deferred-embark tick 0 — mirror of _board_tick0 minus the
    gangplank click: fade + input delay, then the board tick.

    When _login_fade_active is set (the login buffer already emitted
    an instant-black overlay), skip _fade_to_black and delay — the
    screen is already black and the delay was set in _login_restore.
    Re-running _fade_to_black (from_alpha=0 gradual) over the existing
    instant-black overlay would flash the dock."""
    if _validated_login_boat(session) is None:
        return

    login_fade = getattr(session, "_login_fade_active", False)
    if login_fade:
        # Login buffer already has the black overlay + delay.
        session._login_fade_active = False
    else:
        # Normal path (not reached from login-aboard; kept for safety).
        _fade_to_black(session)
        delay(session, 3)

    def _do_board(s):
        _login_embark_tick1(s, server)
    queue_action(session, 1, _do_board)
    logger.info(f"[{session.username}] LOGIN-ABOARD v3: "
                f"{'overlay active, fade skipped' if login_fade else 'fade started'}")


def _login_embark_tick1(session, server):
    """Restore the saved hull pose using the normal boarding deck tile."""
    saved = _validated_login_boat(session)
    if saved is None:
        return

    from content.skills.sailing.sailing_defs import DOCK_BY_NAME

    boat_type = resolve_boat_type(saved.type)
    sail_tier, mast = fitted_mast(server.sailing_mast_definitions, session.varps, boat_type.key, saved.slot)
    parts = server.sailing_boat_parts[BOAT_TYPE_IDS[boat_type.key]]
    steering_tier, steering = fitted_part(parts, session.varps, saved.slot, "steering")
    boat_type = fit_configured_sails(boat_type, mast, parts, session.varps, saved.slot)
    boat_type = fit_boat_part_models(boat_type, parts, session.varps, saved.slot)
    dock = DOCK_BY_NAME[saved.location.dock]
    dest_x, dest_z, dest_level = boat_type.board_dest
    pose_fx, pose_fz, pose_ang = saved.location.pose

    try:
        region = _alloc_boat_instance(boat_type)
    except RuntimeError as error:
        if str(error) != "Instance working area exhausted":
            raise
        get_sailing_state(session).record(saved.slot, saved.type, BoatLocation("docked", dock.name))
        _recover_login_boat(session, dock)
        mes(session, "There's no room at sea right now.")
        return

    mes(session, "You board your boat.")
    session.sailing_boat_type = boat_type
    session.sailing_dock = dock
    session.sailing_data_slot = saved.slot
    hull_keel = fitted_hull_keel(server.sailing_hull_keel_definitions, session.varps, boat_type.key, saved.slot)

    world = getattr(server, "world_id", 387)
    _set_aboard_varbits(session, world, boat_type, dock,
                        pose=(pose_fx, pose_fz, pose_ang), data_slot=saved.slot,
                        boat_definition=server.sailing_boat_definitions[BOAT_TYPE_IDS[boat_type.key]],
                        name_word_limits=server.sailing_appearance_tables.name_word_limits,
                        facility_definitions=server.sailing_facility_definitions,
                        hull_keel=hull_keel, sail_tier=sail_tier,
                        steering_tier=steering_tier, rapid_resistance=steering.rapid_resistance)
    sync_cosmetic_sidepanel(session.varps, parts, saved.slot)
    _flush_varps(session)

    session.sailing_region = region
    state = get_sailing_state(session)
    session.sailing_return_coords = state.return_point or dock.return_coords
    # A successful restore consumes the saved at-sea placement. Keep the
    # last mooring as the fallback until another disembark or logout.
    state.record(saved.slot, saved.type, BoatLocation("docked", dock.name))
    session.worldentity_ride = (_next_we_index(),
                                pose_fx >> 7,
                                pose_fz >> 7,
                                dock.level)
    _prepare_worldentity_embark(session, region, boat_type, dock, server.sailing_facility_definitions,
                                acceleration=mast.acceleration, base_speed=hull_keel.base_speed, pose=(pose_fx, pose_fz, pose_ang),
                                world_entity_types=server.world_entity_types)
    # Real game always restores to board_dest, not the saved deck
    # position — same tile as a fresh gangplank board.
    bx, bz = _instance_coord(boat_type, region, dest_x, dest_z)
    telejump(session, bx, bz, dest_level)
    session.we_exit_cleanup = _forced_disembark

    _synth_sound(session, boat_type.synth_board)
    open_sidepanel(session)
    combat_level = getattr(session, "combat_level", 3)
    run_client_script(session, CS2_PVP_COMBAT_RANGE, combat_level)
    _play_music(session, MIDI_SAILING)
    run_client_script(session, CS2_MUSIC_TAB_INIT)
    run_client_script(session, CS2_CAMERA_ZOOM, *CAMERA_ZOOM_SAILING)
    for seq_id in boat_type.preload_anims:
        run_client_script(session, CS2_PRELOAD_ANIM, seq_id)

    queue_action(session, 1, lambda s: _board_tick2(s, mast, hull_keel))
    logger.info(f"[{session.username}] LOGIN-ABOARD v3: boarded at "
                f"({bx},{bz},{dest_level}), instance base=("
                f"{region.base_x},{region.base_z})")


def _login_restore(session, send, server):
    """Login-aboard v3 + fade masking.

    The v3 deferred-embark flow (normal dock login, then the proven
    board sequence via queue_action after LOGIN_EMBARK_DELAY_TICKS) is
    unchanged.  The addition: an instant-black fade overlay emitted via
    the `send` callback into the login buffer, so the first rendered
    frame is fully black — the player never sees the dock.

    _fade_to_black cannot be called directly here (it flushes
    immediately, desyncing ISAAC inside the login sequence), so this
    mirrors its payloads via the login buffer's `send` sink.

    VB_MINIMAP_STATE is set on session.varps and rides the post-handler
    varp flush (player_login_process).  delay() locks input for the full
    sequence.  _login_embark_tick0 skips its own _fade_to_black (the
    screen is already black).  _board_tick2's _fade_from_black reveals."""
    if _saved_sea_boat(session) is None:
        return

    # ── Fade masking: instant-black overlay via the login buffer ──
    # Mirror _fade_to_black's payloads through `send` (ISAAC-safe).
    # Key difference: from_alpha=255 (instant full black, no gradual
    # fade) so the very first rendered frame is opaque.
    from api.player_output.ui_api import translate_target

    # 1. IF_SETTEXT — clear the fade overlay message label
    send(*interface_output.set_text(*COMP_FADE_MESSAGE, ""),
         "IF_SETTEXT(fade_msg)")

    # 2. IF_OPENSUB — open the fade overlay at the atmosphere slot
    atmo_if, atmo_child = translate_target(session, *SLOT_OVERLAY_ATMO)
    send(*encode_if_open_sub(IF_FADE_OVERLAY, atmo_if, atmo_child, SUB_OVERLAY),
         f"IF_OPENSUB(fade_overlay -> {atmo_if}:{atmo_child})")

    # 3. RUNCLIENTSCRIPT — fade_overlay with from_alpha=255 (instant
    #    black; the normal boarding fade uses 0->255 over 15 ticks)
    send(*script_packets.run_client_script(CS2_FADE_OVERLAY, 255, 255, 0, 0, 0),
         "CS2_948_FADE_OVERLAY(instant_black)")

    # 4. IF_SETHIDE — hide the HP bar
    send(*interface_output.set_hide(*COMP_HPBAR_HP, True),
         "IF_SETHIDE(hpbar)")

    # 5. RUNCLIENTSCRIPT — clear hpbar container children
    send(*script_packets.run_client_script(CS2_CC_DELETEALL,
                                (COMP_HPBAR_CONTAINER[0] << 16)
                                | COMP_HPBAR_CONTAINER[1]),
         "CS2_2249_CC_DELETEALL(hpbar)")

    # 6. MINIMAP_TOGGLE — disable minimap (matches _fade_to_black)
    send(*player_packets.minimap(2), "MINIMAP(2)")

    # 7. VB_MINIMAP_STATE — rides the post-handler varp flush
    _set_varbit(session, VB_MINIMAP_STATE, 2)

    # ── Input lock for the full deferred-embark + reveal window ──
    delay(session, LOGIN_EMBARK_DELAY_TICKS + 4)

    # ── Flag: _login_embark_tick0 skips its own _fade_to_black ──
    session._login_fade_active = True

    # ── Deferred embark (unchanged v3 schedule) ──
    _srv = server

    def _kickoff(s):
        _login_embark_tick0(s, _srv)

    queue_action(session, LOGIN_EMBARK_DELAY_TICKS, _kickoff)
    logger.info(f"[{session.username}] LOGIN-ABOARD v3+fade: instant "
                f"black overlay in login buffer; embark queued in "
                f"{LOGIN_EMBARK_DELAY_TICKS} ticks")


def _forced_disembark(session, dest_x, dest_z):
    """Teleport-off guard callback (movement.telejump invokes it on
    every jump while riding — debug/dev exits only; the real game has
    no teleport-off-boat path). In-instance jumps no-op; leaving the
    instance tears the aboard state down and restores the shore UI.
    Area music is the music plugin's job — no track hardcoded here."""
    region = getattr(session, "sailing_region", None)
    if region is not None and region.contains(dest_x, dest_z):
        return
    logger.info(f"[{session.username}] FORCED DISEMBARK: telejump to "
                f"({dest_x},{dest_z}) leaves the ride instance")
    if getattr(session, "sailing_guest_boat", None) is not None:
        _leave_guest(session)
    else:
        _clear_boat_state(session)
        _restore_shore_ui(session)


def _logout_free_region(session):
    """session_logout subscriber — fires AFTER the save (the segment
    already computed the deck offset from the region), session state
    intact. Frees the raft instance; the logical aboard state lives in
    the save file."""
    if getattr(session, "sailing_guest_boat", None) is not None:
        _leave_guest(session)
        return
    despawn_moored_boat(session)
    ride = getattr(session, "worldentity_ride", None)
    if ride is not None and (record := get_live_boat(ride[0])) is not None:
        if record.rider_session is session:
            _return_guests(record)
            dispose_boat(record)
            detach_deck(session)


# ═══════════════════════════════════════════════════════════════════
# PLUGIN — auto-discovered by load_plugins
# ═══════════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════════
class SailingGangplankScript(PluginScript):
    """Board/Disembark on dock gangplanks. Registers op1 handlers
    keyed on the multiloc-resolved op text (same pattern as doors.py).
    Boats register with the live-boat registry at embark (SL6a) —
    no startup world entity; the boat exists only while ridden."""

    def startup(self, bus, server):
        self.server = server
        from content.skills.sailing.sailing_static_ship_hooks import register
        register(bus, server)

        # SL6a: the vestigial startup raft is retired — the boat
        # exists only while ridden (the locked model). Live boats
        # register via _prepare_worldentity_embark.

        on_op_loc_generic(bus, 1, "Board",
            lambda session, dispatcher, info, **_:
                _board_tick0(session, info, self.server))
        def board_friend(session, dispatcher, info, **_):
            if dock := _clicked_dock(info):
                _ask_whose_boat(session, dock, self.server)

        on_op_loc_generic(bus, 2, "Board-previous",
            lambda session, info, **_: _board_previous(session, info, self.server))
        on_op_loc_generic(bus, 3, "Board-friend", board_friend)
        on_op_loc_generic(bus, 1, "Disembark",
            lambda session, dispatcher, info, **_:
                _disembark(session, info, self.server))

        # Boat selection (IF 934) — single owner is
        # api.sailing.boat_lifecycle; register the boarding purpose
        # (_resolve_and_start_board already has the callback shape).
        from api.sailing.boat_lifecycle import register_boarding_buttons, register_selection_purpose
        register_selection_purpose("board", _resolve_and_start_board)
        register_boarding_buttons(bus)

        from content.skills.sailing.sailing_helm import (
            _navigate, _stop_navigating,
        )
        on_op_loc_generic(bus, 1, "Navigate",
            lambda session, dispatcher, info, **_:
                _navigate(session, info))

        # Raft helm approach fix: the raft is small enough that
        # every walkable tile is within centrepiece reach of the
        # helm, so the handler fires without the player walking
        # to the helm first. Route goal sends the player to the
        # helm tile itself (board_dest == helm_tile on the raft).
        # Raft helm loc IDs: 59554-59574 (7 tiers × 3 variants).
        from engine.interact.loc_route_goals import register_loc_route_goal
        for _loc_id in range(59554, 59575):
            register_loc_route_goal(_loc_id,
                lambda session, loc_x, loc_z, loc_id:
                    (loc_x, loc_z))

        # Sloop helm approach fix: the sloop helm locs have
        # force_approach_flags=0b1011 (only east open), but
        # board_dest places the player diagonally SE of the helm.
        # The centrepiece reach strategy rejects diagonals and
        # walks the player west to a blocked tile. Route goal
        # sends the player to the board_dest tile (one east, one
        # south of the helm) — if they're already there it fires
        # immediately; if they walked away they path back first.
        # Sloop helm loc IDs: 59598-59618 (7 tiers × 3 variants).
        for _loc_id in range(59598, 59619):
            register_loc_route_goal(_loc_id,
                lambda session, loc_x, loc_z, loc_id:
                    (loc_x + 1, loc_z - 1))

        on_op_loc_generic(bus, 1, "Stop-navigating",
            lambda session, dispatcher, info, **_:
                _stop_navigating(session, info))

        # The client sends SET_HEADING for world clicks in heading mode.
        from net.protocol import register_heading_handler
        from content.skills.sailing.sailing_boat import handle_set_heading
        register_heading_handler(server.packet_registry, handle_set_heading)

        # Speed button — IF_BUTTON for sailing_sidepanel:
        # facilities_content_clicklayer (937:25). sub=2 speed up,
        # sub=1 speed down (capture: if_buttonx com=937:25).
        from content.skills.sailing.sailing_helm import handle_speed_button
        from api.script.script_dsl import on_if_button_id
        on_if_button_id(bus, 937, 25, handle_speed_button)

        # Sail loc ops — click the sails to Set / Un-set
        # (osrs-dumps loc 29506: op2="Set", op5="Un-set")
        from content.skills.sailing.sailing_helm import (
            handle_sail_set, handle_sail_unset,
        )
        on_op_loc_generic(bus, 2, "Set",
            lambda session, dispatcher, info, **_:
                handle_sail_set(session, dispatcher, info))
        on_op_loc_generic(bus, 5, "Un-set",
            lambda session, dispatcher, info, **_:
                handle_sail_unset(session, dispatcher, info))

        # Sail trim (oploc1 "Trim" — enabled by wind gust)
        from content.skills.sailing.sailing_trim import (
            handle_trim, register_trim_timer,
        )
        on_op_loc_generic(bus, 1, "Trim",
            lambda session, dispatcher, info, **_:
                handle_trim(session, info, self.server))
        register_trim_timer(bus, server)

        register_sailing_panel(bus)

        # Cargo hold interface (open / deposit / withdraw / tools)
        from content.skills.sailing.sailing_cargo_hold import (
            register_cargo_hold,
        )
        register_cargo_hold(bus, server)

        # ── Task system ──────────────────────────────────────────────
        from content.skills.sailing.sailing_tasks import register_tasks
        register_tasks(bus, server)

        # ── Captain's log + sea chart charting ────────────────────
        from content.skills.sailing.sailing_charting import register_charting
        register_charting(bus, server)

        # ── Spyglass charting cutscene ────────────────────────────
        from content.skills.sailing.sailing_spyglass import register_spyglass
        register_spyglass(bus, server)

        # ── Ocean loc registration ────────────────────────────────
        # Charting marker locs are static cache locs in ocean
        # mapsquares that the client can't decrypt. Register them
        # in LocWorld._changes so the zone replay processor
        # includes them in UPDATE_ZONE_FULL_FOLLOWS_V2 on every
        # zone rebuild.
        from content.skills.sailing.sailing_charting import (
            register_ocean_charting_locs,
        )
        register_ocean_charting_locs(server.loc_world,
                                     xtea_store=server.xtea_store)

        # S2: persistence + login-aboard restore + logout region free
        server.persistence_registry.register(SailingPersistence())
        on_player_login(
            bus,
            lambda session, send, **_:
                _login_restore(session, send, self.server))
        on_player_logout(
            bus,
            lambda session, **_: _logout_free_region(session))

        logger.info("Sailing gangplank: Board / Disembark / Navigate / "
                     "SET_HEADING / speed button / sail Set·Un-set / "
                     "cargo hold / task board registered, live-boat "
                     "registry (SL6a) wired, persistence + login-aboard "
                     "restore registered")
