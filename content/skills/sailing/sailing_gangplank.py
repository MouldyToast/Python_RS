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
  5. Places all deck locs via LOC_ADD_CHANGE_V2
  6. Replaces the combat tab with the sailing sidepanel
  7. Preloads sea creature animations
  8. Sets camera zoom for sailing
  9. On the NEXT tick: sets boat stats, plays sail-down anims, fades back

Rendering is the world-entity path ONLY: WORLDENTITY_INFO_V7 (add, root
context) + REBUILD_WORLDENTITY_V4 (entity context), with deck locs sent
in the entity-context section of the embark tick. REBUILD_REGION_V2 is
deliberately NOT sent — the build area processor skips players with
session.worldentity_ride set, keeping the root build area at the dock
(one boat, correct minimap). allocate_zoned still runs for server-side
collision + interaction at the player's instance coords.

Install: content/skills/sailing/sailing_gangplank.py
"""

import logging

from engine.events.event_bus import PluginScript
from api.script.script_dsl import (
    on_op_loc_generic, on_player_login, on_player_logout,
)
from api.account.character.persistence_registry import PersistenceSegment
from api.player_output.ui_api import (
    mes, run_client_script, _send_now, _open_sub, SUB_OVERLAY,
)
from api.player_output.interfaces import (
    build_if_set_hide, build_if_set_text,
    build_if_set_events_from_mask, build_if_open_sub, IfEvent,
)
from api.player_output.output import (
    _build_runclientscript, _build_midi_song_v2, _send,
)
from net.packet_framing import JagBuf
from net.protocol_defs_r239 import ServerProt
from engine.game.player_queue import queue_action, delay
from engine.game.movement import telejump
from api.instances.instance_region import get_region_manager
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
    resolve_dock, resolve_boat_type, DOCK_BY_GANGPLANK_ID,
    # Interfaces / components
    IF_SIDEPANEL, IF_FADE_OVERLAY, IF_HPBAR_HUD,
    COMP_FADE_MESSAGE, COMP_HPBAR_HP, COMP_HPBAR_CONTAINER,
    SLOT_SIDE0, SLOT_STONE0, SLOT_OVERLAY_ATMO,
    COMP_SIDEPANEL_SWITCH_BUTTON, COMP_SIDEPANEL_FACILITIES_CLICKLAYER,
    COMP_SIDEPANEL_FACILITIES_NPC_TARGET,
    COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER,
    COMP_SIDEPANEL_CREW_ASSIGN_BACK,
    COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER,
    COMP_SIDEPANEL_CREW_RADIO_BUTTONS,
    # Varbits
    VB_BOARDED_BOAT, VB_BOARDED_BOAT_WORLD,
    VB_BOARDED_BOAT_NAME_2, VB_BOARDED_BOAT_NAME_3,
    VB_PLAYER_IS_ON_PLAYER_BOAT, VB_PRELOADED_ANIMS,
    VB_SIDEPANEL_VISIBLE, VB_SIDEPANEL_PLAYER_ROLE,
    VB_SIDEPANEL_MOVE_MODE, VB_SIDEPANEL_PLAYERS_TOTAL,
    VB_SIDEPANEL_PLAYER_AT_HELM, VB_SIDEPANEL_SAIL_BUTTON,
    VB_SIDEPANEL_HOTSPOT0, VB_SIDEPANEL_HP_MAX, VB_SIDEPANEL_HP,
    VB_SIDEPANEL_HELM_STATUS, VB_SIDEPANEL_REPAIRKITS,
    VB_SIDEPANEL_AMMO_UPDATE, VB_SIDEPANEL_STATS_UPDATE,
    VB_SIDEPANEL_BASESPEED, VB_SIDEPANEL_SPEEDCAP,
    VB_SIDEPANEL_BOOST_DURATION, VB_SIDEPANEL_ACCELERATION,
    VB_MINIMAP_STATE,
    VB_BUSY, VB_SIDEPANEL_TABS,
    VP_MUSIC_CURRENT_TRACK, MUSIC_DBROW_SAILING,
    VB_BOAT_SPAWNED, VB_BOAT_SPAWNED_FINEX, VB_BOAT_SPAWNED_FINEZ,
    VB_BOAT_SPAWNED_ANGLE,
    VB_BOAT_1_OWNED, VB_BOAT_1_NAME_2, VB_BOAT_1_NAME_3,
    VB_BOAT_1_HOTSPOT_0, VB_BOAT_1_FACILITIES_UNALT,
    VB_BOAT_1_BOTTLE_PREV_PORT, VB_LAST_PERSONAL_BOAT,
    VB_PREV_BOAT_DATA_SLOT,
    VP_SIDEPANEL_BOAT_TYPE, VP_SIDEPANEL_BOAT_DEFENCE,
    VP_SIDEPANEL_STAB_DEF, VP_SIDEPANEL_SLASH_DEF,
    VP_SIDEPANEL_CRUSH_DEF, VP_SIDEPANEL_MAGIC_DEF,
    VP_SIDEPANEL_HEAVY_RANGE, VP_SIDEPANEL_STD_RANGE,
    VP_SIDEPANEL_LIGHT_RANGE,
    ANGLE_FULL,
    # Sounds / music
    MIDI_SAILING,
    MUSIC_FADE_OUT_DELAY, MUSIC_FADE_OUT_SPEED,
    MUSIC_FADE_IN_DELAY, MUSIC_FADE_IN_SPEED,
    # Clientscripts
    CS2_FADE_OVERLAY, CS2_CC_DELETEALL, CS2_SCRIPT8776,
    CS2_SIDEBUTTON_SWITCH, CS2_PVP_COMBAT_RANGE, CS2_CAMERA_ZOOM,
    CS2_PRELOAD_ANIM, CS2_MUSIC_TAB_INIT,
    CAMERA_ZOOM_SAILING, CAMERA_ZOOM_DEFAULT,
    IF_COMBAT_INTERFACE, CS2_SCRIPT8778,
    VB_BOAT_FACILITY_LOCKEDIN,
    # Still used by _clear_boat_state (mid-navigate exit cleanup)
    INTERACTION_WORLD_DEFAULT, TILE_MODE_WALK, ENTITY_MODE_ALL,
    # Per-boat data slot system
    boat_slot_varbit,
    _SLOT_OWNED, _SLOT_NAME_2, _SLOT_NAME_3,
    _SLOT_HOTSPOT_0, _SLOT_FACILITIES_UNALT,
    _SLOT_BOTTLE_PREV_PORT,
    # New varbits (skiff capture)
    VB_BOARDED_BOAT_TYPE, VB_PREV_BOAT_TYPE_ID,
    VP_SIDEPANEL_BOAT_ARMOUR, VB_SIDEPANEL_HOTSPOT6,
    # Sidepanel facility clear set (CS2 script9026 null/range guard)
    VB_SIDEPANEL_HOTSPOTS_ALL, VB_SIDEPANEL_FACILITY_SAIL,
    VB_SIDEPANEL_FACILITY_HELM, VB_SIDEPANEL_FACILITY_HULL,
    VB_SIDEPANEL_SHIPYARD_MODE,
)

logger = logging.getLogger("rsprox.sailing.gangplank")


def _synth_sound(session, synth_id):
    from api.player_output.output import _synth_sound as _ss
    _ss(session, synth_id)


def _hint_arrow_reset(session):
    _pkt(session, ServerProt.HINT_ARROW,
         b'\x00\x00\x00\x00\x00\x00', "HINT_ARROW(reset)")
from api.sailing.sailing_ui_helpers import (
    _fade_to_black, _fade_from_black,
    _pkt, _set_varbit, _set_varp, _flush_varps,
    _if_sethide, _if_settext, _minimap_toggle,
    _play_music, _if_setevents,
)


# ═══════════════════════════════════════════════════════════════════
# SIDEPANEL — replace combat tab with sailing sidepanel
# ═══════════════════════════════════════════════════════════════════

def _open_sidepanel(session, emit=None):
    """Open sailing_sidepanel (937) in the side0 slot, replacing
    combat_interface (593). Set all interactive event ranges.

    emit: optional (prot, payload, ctx) sink. The login-aboard restore
    runs inside send_login_packets — its bytes must land in the login
    buffer IN ISAAC ORDER via the event's `send` callable (the login
    write-ordering rule: an immediate flush here desyncs the cipher).
    Default (None) = immediate send, the embark path. Byte-identical
    to the pre-S2 body: ui_api's _runclientscript/_open_sub used the
    same builders + translate_target."""
    from api.player_output.ui_api import translate_target
    if emit is None:
        def emit(prot, payload, ctx):
            _pkt(session, prot, payload, ctx)

    def _events(iface, child, start, end, *ops):
        mask = 0
        for op in ops:
            mask |= op
        emit(ServerProt.IF_SETEVENTS_V2,
             build_if_set_events_from_mask(iface, child, start=start,
                                           end=end, mask=mask),
             f"IF_SETEVENTS({iface}:{child})")

    # Switch the side tab UI indicator to tab 0
    emit(ServerProt.RUNCLIENTSCRIPT,
         _build_runclientscript(CS2_SIDEBUTTON_SWITCH, 0),
         f"CS2_{CS2_SIDEBUTTON_SWITCH}")

    # Open sidepanel at side0 (translate_target = the gameframe slot
    # resolution ui_api._open_sub performs)
    dest_if, dest_child = translate_target(session, *SLOT_SIDE0)
    emit(ServerProt.IF_OPENSUB,
         build_if_open_sub(IF_SIDEPANEL, dest_if, dest_child,
                           SUB_OVERLAY),
         f"IF_OPENSUB(sailing_sidepanel -> {dest_if}:{dest_child})")

    # Tab button event on stone0
    _events(*SLOT_STONE0, -1, -1, IfEvent.Op1)

    # Sidepanel interactive events — the clicklayer ranges are
    # boat-type-driven (capture: raft end=16, skiff end=40; scales
    # with the facility hotspot count).
    bt = getattr(session, "sailing_boat_type", None)
    ev_end = bt.stats.get("sidepanel_events_end", 16) if bt else 16
    _events(*COMP_SIDEPANEL_SWITCH_BUTTON, 0, 12, IfEvent.Op1)
    _events(*COMP_SIDEPANEL_FACILITIES_CLICKLAYER,
            0, ev_end, IfEvent.Op1, IfEvent.Op2, IfEvent.Op3, IfEvent.Op4)
    _events(*COMP_SIDEPANEL_FACILITIES_NPC_TARGET,
            0, ev_end, IfEvent.TgtNpc)
    _events(*COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER, 0, ev_end, IfEvent.Op1)
    _events(*COMP_SIDEPANEL_CREW_ASSIGN_BACK, 0, 11, IfEvent.Op1)
    _events(*COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER,
            0, 1, IfEvent.TgtPlayer)
    _events(*COMP_SIDEPANEL_CREW_RADIO_BUTTONS, 0, 3, IfEvent.Op1)


# ═══════════════════════════════════════════════════════════════════
# BOARDING — the main sequence (ticks 32–35)
# ═══════════════════════════════════════════════════════════════════

# Boat type key → type ID for VB_BOARDED_BOAT_TYPE
_TYPE_KEY_TO_ID = {"raft": 0, "skiff": 1, "sloop": 2}


def _set_aboard_varbits(session, world, boat_type, dock, pose=None,
                        data_slot=1, boat_type_id=None):
    """The full aboard varbit/varp set — capture tick 18 plus the boat
    ownership/spawn family from the login-aboard varp sync (set at
    BOTH entry paths; re-setting owned state is idempotent). No flush
    here: _board_tick1 flushes explicitly; the login restore rides the
    player_login post-handler flush.

    data_slot: 1–5, the per-player boat storage slot. Controls which
    per-slot varbit family gets written.

    boat_type_id: 0=raft, 1=skiff, 2=sloop. Derived from boat_type.key
    when None.

    pose: optional (fine_x, fine_z, angle) for the spawned_* pose
    family (SL5). None = the dock pose."""
    if boat_type_id is None:
        boat_type_id = _TYPE_KEY_TO_ID.get(boat_type.key, 0)
    stats = boat_type.stats
    name_2, name_3 = boat_type.boat_name
    if pose is None:
        pose = _dock_pose(dock, boat_type)
    pose_fx, pose_fz, pose_ang = pose
    _set_varbit(session, VB_BOARDED_BOAT, 1)
    _set_varbit(session, VB_BOARDED_BOAT_TYPE, boat_type_id)
    _set_varbit(session, VB_BOARDED_BOAT_WORLD, world)
    _set_varbit(session, VB_BOARDED_BOAT_NAME_2, name_2)
    _set_varbit(session, VB_BOARDED_BOAT_NAME_3, name_3)
    _set_varbit(session, VB_PLAYER_IS_ON_PLAYER_BOAT, 1)
    _set_varbit(session, VB_SIDEPANEL_PLAYER_ROLE, 10)   # captain
    _set_varbit(session, VB_SIDEPANEL_TABS, 0)           # tick 18: 2→0
    # Force sailing mode — VB 19173 persists in the character save
    # (full-map varp persistence), so a shipyard_mode=1 left by any
    # past session replays at every login and flips the whole facility
    # panel into the shipyard branch (invisible hover-only buttons +
    # move-up arrows). Boarding is authoritative: always 0 here.
    _set_varbit(session, VB_SIDEPANEL_SHIPYARD_MODE, 0)
    _set_varp(session, VP_SIDEPANEL_BOAT_TYPE, stats["boat_type"])
    _set_varbit(session, VB_SIDEPANEL_MOVE_MODE, 4)       # stopped
    _set_varbit(session, VB_SIDEPANEL_PLAYERS_TOTAL, 1)
    # Facility varbits are indexes into THIS boat type's dbrow option
    # lists (script9026) — zero the whole family first so nothing from
    # a previously boarded type dangles (raft hotspot0=15 against the
    # skiff's 9-option hotspot_0 is an out-of-range client lookup).
    # Change-detected: already-zero varbits cost nothing on the wire.
    for _vb in VB_SIDEPANEL_HOTSPOTS_ALL:
        _set_varbit(session, _vb, 0)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_SAIL, 0)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HELM, 0)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HULL, 0)
    # Hotspot — raft uses hotspot0=15; skiff uses hotspot6=1
    _set_varbit(session, stats["hotspot_vb"], stats["hotspot_val"])
    _set_varbit(session, VB_SIDEPANEL_HP_MAX, stats["hp_max"])
    _set_varbit(session, VB_SIDEPANEL_HP, stats["hp"])
    _set_varbit(session, VB_SIDEPANEL_HELM_STATUS, 1)
    _set_varbit(session, VB_SIDEPANEL_REPAIRKITS, stats.get("repairkits", 0))
    _set_varbit(session, VB_SIDEPANEL_VISIBLE, 1)
    _set_varbit(session, VB_SIDEPANEL_AMMO_UPDATE, 1)
    _set_varbit(session, VB_SIDEPANEL_STATS_UPDATE, 1)
    _set_varbit(session, VB_PRELOADED_ANIMS, 1)
    _set_varp(session, VP_MUSIC_CURRENT_TRACK, MUSIC_DBROW_SAILING)
    _set_varbit(session, VB_BUSY, 1)
    # Boat ownership/spawn family — slot-aware
    _set_varbit(session, VB_BOAT_SPAWNED, data_slot)
    _set_varbit(session, VB_BOAT_SPAWNED_FINEX, pose_fx & 127)
    _set_varbit(session, VB_BOAT_SPAWNED_FINEZ, pose_fz & 127)
    _set_varbit(session, VB_BOAT_SPAWNED_ANGLE, pose_ang)
    _set_varbit(session, boat_slot_varbit(data_slot, _SLOT_OWNED), 1)
    _set_varbit(session, boat_slot_varbit(data_slot, _SLOT_NAME_2), name_2)
    _set_varbit(session, boat_slot_varbit(data_slot, _SLOT_NAME_3), name_3)
    _set_varbit(session, boat_slot_varbit(data_slot, _SLOT_HOTSPOT_0),
                stats.get("slot_hotspot0", 15))
    _set_varbit(session, boat_slot_varbit(data_slot, _SLOT_FACILITIES_UNALT), 1)
    _set_varbit(session, boat_slot_varbit(data_slot, _SLOT_BOTTLE_PREV_PORT), 255)
    _set_varbit(session, VB_LAST_PERSONAL_BOAT, data_slot)
    _set_varbit(session, VB_PREV_BOAT_DATA_SLOT, data_slot)
    _set_varbit(session, VB_PREV_BOAT_TYPE_ID, boat_type_id)
    # Armour varp (skiff+ only; raft doesn't send it)
    if "armour" in stats:
        _set_varp(session, VP_SIDEPANEL_BOAT_ARMOUR, stats["armour"])


def _board_tick0(session, info, server):
    """Tick 0: player clicks gangplank. Resolve dock, check how many
    boats the player owns. Single boat → fade + board immediately.
    Multiple boats → open selection interface (934)."""
    dock = DOCK_BY_GANGPLANK_ID.get(info["id"]) or resolve_dock(info["x"], info["z"])
    session.sailing_dock = dock
    # Default mast tier — shipyard will override with the installed tier
    from content.skills.sailing.sailing_defs import MAST_TIERS
    session.sailing_mast_tier = MAST_TIERS[0]  # wooden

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
        open_boat_selection(session, dock, server, purpose="board")

    logger.info(f"[{session.username}] BOARD: gangplank at "
                f"({info['x']},{info['z']}), dock={dock.name}, "
                f"owned_slots={owned_slots}")


def _resolve_boat_type_for_slot(dock, data_slot, session):
    """Determine which BoatTypeDef to use for a given data slot.
    Reads the per-slot type varbit to pick raft vs skiff vs sloop.
    Falls back to the dock's default boat_type_key."""
    from content.skills.sailing.sailing_defs import (
        BOAT_TYPES, _SLOT_TYPE,
    )
    slot_type = session.varps.get_varbit(
        boat_slot_varbit(data_slot, _SLOT_TYPE))
    TYPE_ID_TO_KEY = {0: "raft", 1: "skiff", 2: "sloop"}
    key = TYPE_ID_TO_KEY.get(slot_type, dock.boat_type_key)
    return BOAT_TYPES.get(key) or resolve_boat_type(dock.boat_type_key)


def _despawn_moored_boat(session, rec):
    """Kill a moored boat (boat switch / owner logout). Observers —
    the ex-rider's client included — op-0 it on their next scan tick
    (raft capture: the moored skiff's del lands during the boarding
    fade, one tick before the new boat's add)."""
    from net.worldentity_info import unregister_live_boat
    unregister_live_boat(rec.we_index)
    mgr = get_region_manager()
    if mgr is not None and rec.region is not None:
        mgr.free(rec.region)
        logger.info(f"[{session.username}] Moored boat despawned: "
                    f"index={rec.we_index}, instance freed at "
                    f"base=({rec.region.base_x},{rec.region.base_z})")
    session.sailing_moored_index = None
    session.sailing_moored_slot = None


def _try_reattach_moored_boat(session, moored_idx, boat_type, dock):
    """Re-board the player's own moored boat. The skiff capture's
    board tick carries NO worldentity packets — the client already
    tracks the moored boat with a built scene, so re-boarding is:
    promote the tracked entry to own_index, re-attach the record's
    region/state/ride, teleport in. Returns False when the boat is
    no longer client-tracked or the record died — callers despawn
    and fall through to a fresh spawn (the boat-switch shape)."""
    from net.worldentity_info import get_live_boat, adopt_tracked_boat
    rec = get_live_boat(moored_idx)
    if rec is None:
        return False
    if not adopt_tracked_boat(session, moored_idx):
        return False
    st = rec.state
    rec.rider_session = session
    session.sailing_region = rec.region
    session.sailing_boat = st
    session.worldentity_ride = (rec.we_index, st.fine_x >> 7,
                                st.fine_z >> 7, st.level)
    session.sailing_moored_index = None
    session.sailing_moored_slot = None
    logger.info(f"[{session.username}] Re-boarded moored boat "
                f"index={rec.we_index} (no WE respawn)")
    return True


def _resolve_and_start_board(session, dock, data_slot, server):
    """Resolve the boat type for a data slot and begin the fade+board
    sequence. Used by both the single-boat fast path and the selection
    interface callback."""
    boat_type = _resolve_boat_type_for_slot(dock, data_slot, session)
    session.sailing_boat_type = boat_type
    session.sailing_data_slot = data_slot

    # Moored lifecycle (raft capture): selecting a DIFFERENT boat
    # despawns the moored one — capture: del skiff WE 3912 during the
    # boarding fade, add raft WE 3915 on the board tick. Same slot is
    # reused at _board_tick1.
    moored_idx = getattr(session, "sailing_moored_index", None)
    if moored_idx is not None and \
            getattr(session, "sailing_moored_slot", None) != data_slot:
        from net.worldentity_info import get_live_boat
        _rec = get_live_boat(moored_idx)
        if _rec is not None:
            _despawn_moored_boat(session, _rec)
        else:
            session.sailing_moored_index = None
            session.sailing_moored_slot = None

    _fade_to_black(session)
    delay(session, 3)

    def _do_board(s):
        _board_tick1(s, server)
    queue_action(session, 1, _do_board)

    logger.info(f"[{session.username}] BOARD: fade started, "
                f"dock={dock.name}, type={boat_type.key}, "
                f"slot={data_slot}")


def _board_tick1(session, server):
    """Tick 1: the main boarding tick. Teleport, spawn, locs, UI."""
    boat_type = session.sailing_boat_type
    dock = session.sailing_dock
    dest_x, dest_z, dest_level = boat_type.board_dest

    # 1. Game message
    mes(session, "You board your boat.")

    # 2. Set all boarding varbits (shared with the login-aboard
    #    restore — includes S2's busy/tabs/music + ownership family)
    world = getattr(server, "world_id", 387)
    data_slot = getattr(session, "sailing_data_slot", 1)
    _set_aboard_varbits(session, world, boat_type, dock,
                        data_slot=data_slot)
    _flush_varps(session)

    # 3. Instance + world entity. Same-slot moored boat → reuse (the
    #    skiff capture's board tick has NO WE packets: the client
    #    already tracks the moored boat with a built scene). Anything
    #    else → allocate + spawn fresh. A moored record that cannot
    #    be reattached (client no longer tracks it) is despawned and
    #    the fresh spawn takes over (boat-switch wire shape).
    reused = False
    moored_idx = getattr(session, "sailing_moored_index", None)
    if moored_idx is not None:
        reused = _try_reattach_moored_boat(session, moored_idx,
                                           boat_type, dock)
        if not reused:
            from net.worldentity_info import get_live_boat
            _rec = get_live_boat(moored_idx)
            if _rec is not None:
                _despawn_moored_boat(session, _rec)
            else:
                session.sailing_moored_index = None
                session.sailing_moored_slot = None
    if reused:
        region = session.sailing_region
    else:
        region = _alloc_boat_instance(boat_type)
        session.sailing_region = region
        pose_fx, pose_fz, _pa = _dock_pose(dock, boat_type)
        session.worldentity_ride = (_next_we_index(),
                                    pose_fx >> 7,
                                    pose_fz >> 7,
                                    dock.level)
        session.build_center_x = pose_fx >> 7
        session.build_center_z = pose_fz >> 7
        session.pending_root_rebuild = (pose_fx >> 7, pose_fz >> 7)
        _prepare_worldentity_embark(session, region, boat_type, dock)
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

    # 7. Board UI init script
    run_client_script(session, CS2_SCRIPT8776,
                      session.username or "", 1, "", 1)

    # 8. Open sailing sidepanel (replaces combat tab)
    _open_sidepanel(session)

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
    queue_action(session, 1, _board_tick2)

    logger.info(f"[{session.username}] BOARD: instance base=("
                f"{region.base_x},{region.base_z}), teleported to "
                f"({helm_x},{helm_z},{dest_level}), "
                f"sidepanel opened, deck locs deferred to tick 2")


def _board_stats_block(session):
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
    _set_varp(session, VP_SIDEPANEL_STAB_DEF, stats["stab_def"])
    _set_varp(session, VP_SIDEPANEL_SLASH_DEF, stats["slash_def"])
    _set_varp(session, VP_SIDEPANEL_CRUSH_DEF, stats["crush_def"])
    _set_varp(session, VP_SIDEPANEL_HEAVY_RANGE, stats["heavy_ranged_def"])
    _set_varp(session, VP_SIDEPANEL_STD_RANGE, stats["std_ranged_def"])
    _set_varp(session, VP_SIDEPANEL_LIGHT_RANGE, stats["light_ranged_def"])
    _set_varp(session, VP_SIDEPANEL_MAGIC_DEF, stats["magic_def"])
    if "armour" in stats:
        _set_varp(session, VP_SIDEPANEL_BOAT_ARMOUR, stats["armour"])
    if "defence" in stats:
        _set_varp(session, VP_SIDEPANEL_BOAT_DEFENCE, stats["defence"])

    # Boat speed stats
    _set_varbit(session, VB_SIDEPANEL_BASESPEED, stats["basespeed"])
    _set_varbit(session, VB_SIDEPANEL_SPEEDCAP, stats["speedcap"])
    _set_varbit(session, VB_SIDEPANEL_BOOST_DURATION, stats["boost_duration"])
    _set_varbit(session, VB_SIDEPANEL_ACCELERATION, stats["acceleration"])

    _flush_varps(session)

    # Sail-down animations (entity context — deck locs exist since the
    # entry tick's entity section)
    region = getattr(session, "sailing_region", None)
    if region is not None:
        _play_sail_anims(session, region, session.sailing_boat_type)


def _board_tick2(session):
    """Tick 2: post-board cleanup. Restore minimap, set boat stats,
    play sail-down anims, fade back from black."""
    # 1. Restore minimap
    _set_varbit(session, VB_MINIMAP_STATE, 0)

    # 2. Stats + busy-close + sail anims (shared with login restore;
    #    minimap varbit rides the same flush)
    _board_stats_block(session)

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

def _disembark(session, info):
    """Disembark tick 0: start fade, schedule the actual disembark."""
    # Resolve dock from the gangplank that was clicked — the base_id
    # (pre-multiloc) is the dock-specific gangplank (59835–59866),
    # which DOCK_BY_GANGPLANK_ID maps to the correct DockDef.
    # This overrides the boarding dock so the player teleports to
    # wherever they actually are, not where they boarded from.
    base_id = info.get("base_id", info.get("id", 0))
    clicked_dock = DOCK_BY_GANGPLANK_ID.get(base_id)
    if clicked_dock is not None:
        session.sailing_dock = clicked_dock

    # busy opens the transition bracket (capture tick 32: 0→1 on the
    # fade tick; cleared with the fade-back on tick+2). Rides the
    # fade's own varp flush.
    _set_varbit(session, VB_BUSY, 1)
    _fade_to_black(session)
    delay(session, 3)

    def _do_disembark(s):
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
        # Navigation-specific cleanup that _stop_t1 normally handles.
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
    _set_varbit(session, VB_SIDEPANEL_PLAYERS_TOTAL, 0)
    # ALL facility varbits, not just hotspot0 — the skiff parks its
    # cargo hold in hotspot6 and a dangling value crashes the next
    # board's sidepanel resolution (script9026 range lookup).
    for _vb in VB_SIDEPANEL_HOTSPOTS_ALL:
        _set_varbit(session, _vb, 0)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_SAIL, 0)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HELM, 0)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HULL, 0)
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
        from net.worldentity_info import get_live_boat
        _rec = get_live_boat(_we_ride[0])
        if _rec is not None:
            _rec.rider_session = None
            _st = _rec.state
            _st.speed = 0
            _st.target_speed = 0
            _st.target_angle = _st.angle
            _st.at_helm = False
            _st.helm_ticks = 0
            _st.reverse = False
            # Moored boats never integrate — stale choreography must
            # not replay to observers every scan tick.
            _rec.events_ready = []
            _rec.events_pending = []
            session.sailing_moored_index = _we_ride[0]
            session.sailing_moored_slot = getattr(
                session, "sailing_data_slot", 1)

    # SL1: kill the live boat FIRST — this tick's WE INFO builder
    # sees (tracker non-empty, boat None) and emits the count=0
    # removal packet (rsprot count-trim drops all tracked entities).
    session.sailing_boat = None

    # Ride/guard flags off BEFORE any telejump the caller does next —
    # the build area processor resumes normal transitions and the
    # movement guard cannot re-enter.
    session.worldentity_ride = None
    session.we_exit_cleanup = None

    # The instance region is NOT freed here — it belongs to the
    # moored boat's record now (server-side collision for the moored
    # deck stays valid; freed at boat switch or owner logout by
    # _despawn_moored_boat).
    session.sailing_region = None


def _restore_shore_ui(session):
    """Combat tab back at side0, camera + hint + UI-cleanup script —
    the shore UI block shared by disembark and the teleport-off guard
    (disembark.txt tick 33 tail)."""
    _open_sub(session, IF_COMBAT_INTERFACE, *SLOT_SIDE0, SUB_OVERLAY,
              "combat_interface")
    run_client_script(session, CS2_CAMERA_ZOOM, *CAMERA_ZOOM_DEFAULT)
    _hint_arrow_reset(session)
    run_client_script(session, CS2_SCRIPT8778)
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
        from engine.game.loc_world import (
            _build_zone_header_at, _build_loc_anim,
        )
        helm_x, helm_z = boat_type.helm_tile
        helm_inactive = boat_type.helm.loc_inactive
        hx, hz = _instance_coord(boat_type, region, helm_x, helm_z)
        _send_we_zone_block(session, [
            (ServerProt.UPDATE_ZONE_PARTIAL_FOLLOWS,
             _build_zone_header_at(region.base_x, region.base_z,
                                   hx, hz, 1),
             "WE_ZONE_HDR(helm)"),
            (ServerProt.LOC_ANIM,
             _build_loc_anim(hx, hz, 10, 0, helm_inactive),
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
    """Save-file segment "sailing": the LOGICAL aboard state only.
    Instance coords are never persisted — they are allocation
    artifacts; the deck position is stored template-relative
    (cur - region.base, 0..7 within the raft zone).

    save() also performs the logout save-transform: the session's cur
    coords become the root anchor — since SL5 that is the BOAT's live
    root tile (zone-equal to the old dock anchor for a moored-at-dock
    boat, so the proven login-aboard wire shape is unchanged there;
    login-aboard capture: localplayercoord=(3050,3193,0), rebuild
    dock-centered), so REBUILD_LOGIN centres the restore build area
    wherever the boat actually is. Runs BEFORE player.to_save_dict()
    (saving-service reorder, this sitting) and ONLY at logout/
    soft-kill — no autosave exists — so mutating the dying session is
    safe. A non-sailing-aware reader of the save still lands somewhere
    real."""
    key = "sailing"

    def save(self, session):
        region = getattr(session, "sailing_region", None)
        ride = getattr(session, "worldentity_ride", None)
        if region is None or ride is None:
            # v3 deferred-embark window: the player logged out in the
            # few dock ticks before the embark fired. The restore data
            # is still stashed and cur is still the dock anchor — pass
            # the aboard save through unchanged so the state survives.
            pending = getattr(session, "_sailing_restore", None)
            if pending is not None:
                logger.info(f"[{session.username}] sailing save: "
                            f"aboard (deferred embark pending — "
                            f"passthrough)")
                return pending
            return None
        dock = getattr(session, "sailing_dock", None)
        bt = getattr(session, "sailing_boat_type", None)
        ret = tuple(getattr(session, "sailing_return_coords",
                            dock.return_coords if dock else (3050, 3193, 0)))
        boat = session.sailing_boat
        data = {
            "aboard": True,
            "boat_type_key": bt.key if bt else "raft",
            "data_slot": getattr(session, "sailing_data_slot", 1),
            "dock_name": dock.name if dock else "Port Sarim",
            "deck_dx": session.cur_x - region.base_x,
            "deck_dz": session.cur_z - region.base_z,
            "deck_level": session.cur_level,
            "return_coords": list(ret),
            # SL5: the live root pose, restored verbatim by
            # _login_embark_tick1. BoatState is the truth — the
            # spawned_* varbit mirror is up to POSE_MIRROR_PERIOD-1
            # ticks stale.
            "boat_fine_x": boat.fine_x,
            "boat_fine_z": boat.fine_z,
            "boat_angle": boat.angle,
        }
        # SL5 save-transform: the root anchor is the boat's live
        # root tile — after SL4 the boat can be anywhere, and the
        # ADD prepared at restore must be born inside the login
        # build area. ride is non-None here (checked above); its
        # root level rides through.
        session.cur_x = boat.fine_x >> 7
        session.cur_z = boat.fine_z >> 7
        session.cur_level = ride[3]
        logger.info(f"[{session.username}] sailing save: aboard, deck "
                    f"offset ({data['deck_dx']},{data['deck_dz']},"
                    f"{data['deck_level']}), pose ({boat.fine_x},"
                    f"{boat.fine_z},a={boat.angle}), root anchor -> "
                    f"({session.cur_x},{session.cur_z})")
        return data

    def load(self, session, data):
        if data.get("aboard"):
            # Restore struct refs from saved keys (pre-refactor saves
            # without these keys fall back to raft / Port Sarim).
            from content.skills.sailing.sailing_defs import (
                DOCK_BY_NAME, DOCK_LIST,
            )
            bt_key = data.get("boat_type_key", "raft")
            dock_name = data.get("dock_name", "Port Sarim")
            session.sailing_boat_type = resolve_boat_type(bt_key)
            session.sailing_data_slot = int(data.get("data_slot", 1))
            session.sailing_dock = DOCK_BY_NAME.get(
                dock_name, DOCK_LIST[0])
            # Consumed by _login_restore (player_login handler).
            session._sailing_restore = data


LOGIN_EMBARK_DELAY_TICKS = 3   # client is loaded and rendering by then


def _login_embark_tick0(session, server):
    """Deferred-embark tick 0 — mirror of _board_tick0 minus the
    gangplank click: fade + input delay, then the board tick.

    When _login_fade_active is set (the login buffer already emitted
    an instant-black overlay), skip _fade_to_black and delay — the
    screen is already black and the delay was set in _login_restore.
    Re-running _fade_to_black (from_alpha=0 gradual) over the existing
    instant-black overlay would flash the dock."""
    if getattr(session, "_sailing_restore", None) is None:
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
    """Deferred-embark tick 1 — mirror of _board_tick1 (keep the two
    in sync). Intentional differences from the original: destination
    is the SAVED deck tile (not the helm) and return_coords come from
    the save. Cosmetics (mes / board synth) are kept for maximum
    fidelity to the proven sequence; trim only once this flow is
    confirmed stable."""
    data = getattr(session, "_sailing_restore", None)
    if data is None:
        return
    session._sailing_restore = None

    mes(session, "You board your boat.")

    # Struct refs restored by SailingPersistence.load
    boat_type = session.sailing_boat_type
    dock = session.sailing_dock
    dest_x, dest_z, dest_level = boat_type.board_dest
    # Mast tier — mirrors _board_tick0; shipyard will override later
    if not hasattr(session, "sailing_mast_tier") or session.sailing_mast_tier is None:
        from content.skills.sailing.sailing_defs import MAST_TIERS
        session.sailing_mast_tier = MAST_TIERS[0]  # wooden
    base_x, base_z = boat_type.subscene_base

    # SL5: the saved live pose (dock defaults for pre-SL5 saves).
    pose_fx = int(data.get("boat_fine_x", dock.boat_fine_x))
    pose_fz = int(data.get("boat_fine_z", dock.boat_fine_z))
    pose_ang = int(data.get("boat_angle", dock.angle)) \
        & (ANGLE_FULL - 1)

    world = getattr(server, "world_id", 387)
    # Mirror of _board_tick1: the slot decides which per-slot varbit
    # family the aboard set stamps (owned/name/hotspot_0) plus
    # VB_BOAT_SPAWNED / prev-slot — without it a slot-2 skiff restore
    # corrupted slot 1's bookkeeping.
    data_slot = getattr(session, "sailing_data_slot", 1)
    _set_aboard_varbits(session, world, boat_type, dock,
                        pose=(pose_fx, pose_fz, pose_ang),
                        data_slot=data_slot)
    _flush_varps(session)

    region = _alloc_boat_instance(boat_type)
    session.sailing_region = region
    session.sailing_return_coords = tuple(
        data.get("return_coords", dock.return_coords))
    session.worldentity_ride = (_next_we_index(),
                                pose_fx >> 7,
                                pose_fz >> 7,
                                dock.level)
    _prepare_worldentity_embark(session, region, boat_type, dock,
                                pose=(pose_fx, pose_fz, pose_ang))
    # Real game always restores to board_dest, not the saved deck
    # position — same tile as a fresh gangplank board.
    bx, bz = _instance_coord(boat_type, region, dest_x, dest_z)
    telejump(session, bx, bz, dest_level)
    session.we_exit_cleanup = _forced_disembark

    _synth_sound(session, boat_type.synth_board)
    run_client_script(session, CS2_SCRIPT8776,
                      session.username or "", 1, "", 1)
    _open_sidepanel(session)
    combat_level = getattr(session, "combat_level", 3)
    run_client_script(session, CS2_PVP_COMBAT_RANGE, combat_level)
    _play_music(session, MIDI_SAILING)
    run_client_script(session, CS2_MUSIC_TAB_INIT)
    run_client_script(session, CS2_CAMERA_ZOOM, *CAMERA_ZOOM_SAILING)
    for seq_id in boat_type.preload_anims:
        run_client_script(session, CS2_PRELOAD_ANIM, seq_id)

    queue_action(session, 1, _board_tick2)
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
    if getattr(session, "_sailing_restore", None) is None:
        return

    # ── Fade masking: instant-black overlay via the login buffer ──
    # Mirror _fade_to_black's payloads through `send` (ISAAC-safe).
    # Key difference: from_alpha=255 (instant full black, no gradual
    # fade) so the very first rendered frame is opaque.
    from api.player_output.ui_api import translate_target

    # 1. IF_SETTEXT — clear the fade overlay message label
    send(ServerProt.IF_SETTEXT,
         build_if_set_text(*COMP_FADE_MESSAGE, ""),
         "IF_SETTEXT(fade_msg)")

    # 2. IF_OPENSUB — open the fade overlay at the atmosphere slot
    atmo_if, atmo_child = translate_target(session, *SLOT_OVERLAY_ATMO)
    send(ServerProt.IF_OPENSUB,
         build_if_open_sub(IF_FADE_OVERLAY, atmo_if, atmo_child,
                           SUB_OVERLAY),
         f"IF_OPENSUB(fade_overlay -> {atmo_if}:{atmo_child})")

    # 3. RUNCLIENTSCRIPT — fade_overlay with from_alpha=255 (instant
    #    black; the normal boarding fade uses 0->255 over 15 ticks)
    send(ServerProt.RUNCLIENTSCRIPT,
         _build_runclientscript(CS2_FADE_OVERLAY, 255, 255, 0, 0, 0),
         "CS2_948_FADE_OVERLAY(instant_black)")

    # 4. IF_SETHIDE — hide the HP bar
    send(ServerProt.IF_SETHIDE,
         build_if_set_hide(*COMP_HPBAR_HP, True),
         "IF_SETHIDE(hpbar)")

    # 5. RUNCLIENTSCRIPT — clear hpbar container children
    send(ServerProt.RUNCLIENTSCRIPT,
         _build_runclientscript(CS2_CC_DELETEALL,
                                (COMP_HPBAR_CONTAINER[0] << 16)
                                | COMP_HPBAR_CONTAINER[1]),
         "CS2_2249_CC_DELETEALL(hpbar)")

    # 6. MINIMAP_TOGGLE — disable minimap (matches _fade_to_black)
    mm = JagBuf(capacity=1)
    mm.p1(2)
    send(ServerProt.MINIMAP_TOGGLE, mm.to_bytes(), "MINIMAP(2)")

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
    _clear_boat_state(session)
    _restore_shore_ui(session)


def _logout_free_region(session):
    """session_logout subscriber — fires AFTER the save (the segment
    already computed the deck offset from the region), session state
    intact. Frees the raft instance; the logical aboard state lives in
    the save file."""
    # Moored-boat cleanup (v1: a moored WE is session-scoped and dies
    # with its owner — cross-session mooring is api/ migration work).
    moored_idx = getattr(session, "sailing_moored_index", None)
    if moored_idx is not None:
        from net.worldentity_info import get_live_boat
        _rec = get_live_boat(moored_idx)
        if _rec is not None:
            _despawn_moored_boat(session, _rec)
    region = getattr(session, "sailing_region", None)
    if region is None:
        return
    # SL6a: the boat dies with the rider's session — observers get
    # the op-0 del from their next selection pass.
    _we_ride = getattr(session, "worldentity_ride", None)
    if _we_ride is not None:
        from net.worldentity_info import unregister_live_boat
        unregister_live_boat(_we_ride[0])
    mgr = get_region_manager()
    if mgr is not None:
        mgr.free(region)
        logger.info(f"[{session.username}] Instance freed at logout: "
                    f"base=({region.base_x},{region.base_z})")
    session.sailing_region = None


# ═══════════════════════════════════════════════════════════════════
# PLUGIN — auto-discovered by load_plugins
# ═══════════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════════
# SIDEPANEL ↔ COMBAT TAB SWITCH (capture: Swap_sailing_interface.txt)
# ═══════════════════════════════════════════════════════════════════

def _switch_to_combat(session, op, sub, **_):
    """IF_BUTTON (937:1, sub=11): swap sailing sidepanel → combat tab.
    Capture T63: visible 1→0, open 593 on side0, stone0 events."""
    if sub != 11:
        return
    if getattr(session, "sailing_boat", None) is None:
        return
    _set_varbit(session, VB_SIDEPANEL_VISIBLE, 0)
    _flush_varps(session)
    _open_sub(session, IF_COMBAT_INTERFACE, *SLOT_SIDE0, SUB_OVERLAY,
              "combat_interface")
    _pkt(session, ServerProt.IF_SETEVENTS_V2,
         build_if_set_events_from_mask(*SLOT_STONE0, start=-1, end=-1,
                                       mask=IfEvent.Op1),
         "IF_SETEVENTS(stone0)")


def _switch_to_sailing(session, op, sub=None, **_):
    """IF_BUTTON (593:46): swap combat tab → sailing sidepanel.
    Capture T65: visible 0→1, open 937 on side0 with all events."""
    if getattr(session, "sailing_boat", None) is None:
        return
    _set_varbit(session, VB_SIDEPANEL_VISIBLE, 1)
    _flush_varps(session)
    _open_sidepanel(session)


class SailingGangplankScript(PluginScript):
    """Board/Disembark on dock gangplanks. Registers op1 handlers
    keyed on the multiloc-resolved op text (same pattern as doors.py).
    Boats register with the live-boat registry at embark (SL6a) —
    no startup world entity; the boat exists only while ridden."""

    def startup(self, bus, server):
        self.server = server

        # SL6a: the vestigial startup raft is retired — the boat
        # exists only while ridden (the locked model). Live boats
        # register via _prepare_worldentity_embark.

        on_op_loc_generic(bus, 1, "Board",
            lambda session, dispatcher, info, **_:
                _board_tick0(session, info, self.server))
        on_op_loc_generic(bus, 1, "Disembark",
            lambda session, dispatcher, info, **_:
                _disembark(session, info))

        # Boat selection (IF 934) — single owner is
        # api.sailing.boat_lifecycle; register the boarding purpose
        # (_resolve_and_start_board already has the callback shape).
        from api.sailing.boat_lifecycle import register_selection_purpose
        register_selection_purpose("board", _resolve_and_start_board)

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

        # SL3: steering — the client sends SET_HEADING (opcode 44,
        # fixed len 1, g1 heading 0-15) for world clicks while the
        # default tile mode is `heading` (the helm machine sets and
        # clears that mode). Dispatched via the registry fallback in
        # PlayerInputProcess._handle_client_packet.
        from net.protocol_defs_r239 import ClientProt
        from content.skills.sailing.sailing_boat import handle_set_heading
        server.packet_registry.register(ClientProt.SET_HEADING[0],
                                        handle_set_heading)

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

        # Sidepanel ↔ combat tab switch buttons
        on_if_button_id(bus, 937, 1, _switch_to_combat)
        on_if_button_id(bus, 593, 46, _switch_to_sailing)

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
        # includes them in UPDATE_ZONE_FULL_FOLLOWS on every
        # zone rebuild.
        from content.skills.sailing.sailing_charting import (
            register_ocean_charting_locs,
        )
        register_ocean_charting_locs(server.loc_world,
                                     xtea_store=server.xtea_store)

        # SL4: hand the map loader to the boat integrator — mid-sail
        # rebuilds load the ocean mapsquares around the new centre
        # (already-loaded squares are skipped by the loader's dedupe).
        from content.skills.sailing import sailing_boat as _sailing_boat
        _sailing_boat.set_map_loader(server.map_loader)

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