"""
content/skills/sailing/sailing_defs.py — Sailing data (capture-confirmed).

All IDs, varbits, coordinates, and sequences confirmed from live OSRS
packet captures (rev-239, August 2026). Nothing is invented.

v1 refactor: BoatTypeDef + DockDef structs added. Existing module-level
constants are preserved (widely imported); the struct instances reference
them — single source of truth, no duplication.

Install: content/skills/sailing/sailing_defs.py
"""

from dataclasses import dataclass
from typing import Dict, List, Tuple

from api.config import refs
from api.sailing.boat_collision import BoatHull

ANGLE_FULL = 2048

# ── kinematics (SL1 — derived from sailing_moving/stop captures) ──
POSE_MIRROR_PERIOD = 5
REBUILD_ZONE_DELTA = 4

# ── stat ──────────────────────────────────────────────────────────
STAT_SAILING = 23

# ═══════════════════════════════════════════════════════════════════
# INTERFACES (from capture if_opensub / component.sym)
# ═══════════════════════════════════════════════════════════════════
IF_SIDEPANEL          = refs.interfaces.sailing_sidepanel
IF_FADE_OVERLAY       = refs.interfaces.fade_overlay
IF_HPBAR_HUD          = refs.interfaces.hpbar_hud
IF_COMBAT_INTERFACE   = refs.interfaces.combat_interface

# Sidepanel components (937:child)
COMP_SIDEPANEL_SWITCH_BUTTON            = refs.components.sailing_sidepanel_switch_button
COMP_SIDEPANEL_FACILITIES_CLICKLAYER    = refs.components.sailing_sidepanel_facilities_content_clicklayer
COMP_SIDEPANEL_FACILITIES_NPC_TARGET    = refs.components.sailing_sidepanel_facilities_content_npc_targetlayer
COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER  = refs.components.sailing_sidepanel_crew_assignation_clicklayer
COMP_SIDEPANEL_CREW_ASSIGN_BACK        = refs.components.sailing_sidepanel_crew_assignation_back_button
COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER = refs.components.sailing_sidepanel_crew_content_clicklayer
COMP_SIDEPANEL_CREW_RADIO_BUTTONS      = refs.components.sailing_sidepanel_crew_radio_buttons

# Fade overlay components (174:child)
COMP_FADE_MESSAGE = refs.components.fade_overlay_message

# HPbar HUD components (303:child)
COMP_HPBAR_HP        = refs.components.hpbar_hud_hp
COMP_HPBAR_CONTAINER = refs.components.hpbar_hud_container

# Toplevel slots
SLOT_SIDE0            = (161, 76)
SLOT_STONE0           = (161, 59)
SLOT_OVERLAY_ATMO     = (161,  1)

# ═══════════════════════════════════════════════════════════════════
# VARBITS — boarding state (from capture, sorted by function)
# ═══════════════════════════════════════════════════════════════════

# — Board / presence state —
VB_BOARDED_BOAT             = refs.varbits.sailing_boarded_boat
VB_BOARDED_BOAT_WORLD       = refs.varbits.sailing_boarded_boat_world
VB_BOARDED_BOAT_NAME_2      = refs.varbits.sailing_boarded_boat_name_2
VB_BOARDED_BOAT_NAME_3      = refs.varbits.sailing_boarded_boat_name_3
VB_PLAYER_IS_ON_PLAYER_BOAT = refs.varbits.sailing_player_is_on_player_boat
VB_PRELOADED_ANIMS          = refs.varbits.sailing_preloaded_anims

# — Sidepanel state —
VB_SIDEPANEL_VISIBLE        = refs.varbits.sailing_sidepanel_visible
VB_SIDEPANEL_PLAYER_ROLE    = refs.varbits.sailing_sidepanel_player_role
VB_SIDEPANEL_MOVE_MODE      = refs.varbits.sailing_sidepanel_boat_move_mode
VB_SIDEPANEL_PLAYERS_TOTAL  = refs.varbits.sailing_sidepanel_players_on_board_total
VB_SIDEPANEL_HOTSPOT0       = refs.varbits.sailing_sidepanel_facility_hotspot0
VB_SIDEPANEL_HP_MAX         = refs.varbits.sailing_sidepanel_boat_hp_max
VB_SIDEPANEL_HP             = refs.varbits.sailing_sidepanel_boat_hp
VB_SIDEPANEL_HELM_STATUS    = refs.varbits.sailing_sidepanel_helm_status
VB_SIDEPANEL_REPAIRKITS     = refs.varbits.sailing_sidepanel_repairkits
VB_SIDEPANEL_AMMO_UPDATE    = refs.varbits.sailing_sidepanel_ammo_needs_update
VB_SIDEPANEL_STATS_UPDATE   = refs.varbits.sailing_sidepanel_boat_stats_needs_update

# Sidepanel boat stats (set tick after board)
VB_SIDEPANEL_BASESPEED      = refs.varbits.sailing_sidepanel_boat_basespeed
VB_SIDEPANEL_SPEEDCAP       = refs.varbits.sailing_sidepanel_boat_speedcap
VB_SIDEPANEL_BOOST_DURATION = refs.varbits.sailing_sidepanel_boat_speedboost_duration
VB_SIDEPANEL_ACCELERATION   = refs.varbits.sailing_sidepanel_boat_acceleration

# — Varps (non-varbit, direct varp) —
VP_SIDEPANEL_BOAT_TYPE      = refs.varps.sailing_sidepanel_boat_type
VP_SIDEPANEL_BOAT_DEFENCE   = refs.varps.sailing_sidepanel_boat_defence
VP_SIDEPANEL_STAB_DEF       = refs.varps.sailing_sidepanel_boatstat_total_stabdef
VP_SIDEPANEL_SLASH_DEF      = refs.varps.sailing_sidepanel_boatstat_total_slashdef
VP_SIDEPANEL_CRUSH_DEF      = refs.varps.sailing_sidepanel_boatstat_total_crushdef
VP_SIDEPANEL_MAGIC_DEF      = refs.varps.sailing_sidepanel_boatstat_total_magicdef
VP_SIDEPANEL_HEAVY_RANGE    = refs.varps.sailing_sidepanel_boatstat_total_heavyrangeddef
VP_SIDEPANEL_STD_RANGE      = refs.varps.sailing_sidepanel_boatstat_total_standardrangeddef
VP_SIDEPANEL_LIGHT_RANGE    = refs.varps.sailing_sidepanel_boatstat_total_lightrangeddef

# — Login-persisted boat ownership (from login capture) —
VB_BOAT_SPAWNED             = refs.varbits.sailing_boat_spawned
VB_BOAT_SPAWNED_ANGLE       = refs.varbits.sailing_boat_spawned_angle
VB_BOAT_SPAWNED_FINEX       = refs.varbits.sailing_boat_spawned_finex
VB_BOAT_SPAWNED_FINEZ       = refs.varbits.sailing_boat_spawned_finez
VB_BOAT_1_OWNED             = refs.varbits.sailing_boat_1_owned
VB_BOAT_1_STORED_HP         = refs.varbits.sailing_boat_1_stored_hp
VB_SAILING_INTRO            = refs.varbits.sailing_intro

# — Helm / facility state —
VB_BOAT_FACILITY_LOCKEDIN   = refs.varbits.sailing_boat_facility_lockedin

# — Boarded boat type (skiff capture) —
VB_BOARDED_BOAT_TYPE        = refs.varbits.sailing_boarded_boat_type   # 0=raft, 1=skiff, 2=sloop
VB_PREV_BOAT_TYPE_ID        = refs.varbits.sailing_previous_boat_type_id   # previous_boat_type_id

# — Sidepanel armour varp (skiff capture) —
VP_SIDEPANEL_BOAT_ARMOUR    = refs.varps.sailing_sidepanel_boat_armour

# — Per-type facility hotspot (skiff uses hotspot6, raft uses hotspot0) —
VB_SIDEPANEL_HOTSPOT6       = refs.varbits.sailing_sidepanel_facility_hotspot6

# — Sidepanel facility clear set (VP 5112–5116 packed) —
# The CS2 facility resolver (script9026 via 8729's vartransmit) indexes
# these values into the CURRENT boat type's dbrow option lists, so any
# value left over from another boat type is a client script error.
# Cleared on board AND on disembark.  Hotspot0–10 are contiguous;
# hotspot11/12 were added later (20185/20186).  Sail/helm/hull are the
# installed-tier indexes into sail_option/steering_option/hull_option.
VB_SIDEPANEL_FACILITY_SAIL  = refs.varbits.sailing_sidepanel_facility_sail
VB_SIDEPANEL_FACILITY_HELM  = refs.varbits.sailing_sidepanel_facility_helm
VB_SIDEPANEL_FACILITY_HULL  = refs.varbits.sailing_sidepanel_facility_hull
VB_SIDEPANEL_HOTSPOTS_ALL   = tuple(range(19156, 19167)) + (20185, 20186)

# — Shipyard mode (sidepanel facility panel branch switch) —
# 1 = shipyard preview branch (move arrows, transparent overlay ccs);
# MUST be 0 while sailing. Lives in VP 5116 bit 15 — persisted with
# the character varps, so a stale 1 replays at every login.
VB_SIDEPANEL_SHIPYARD_MODE  = refs.varbits.sailing_sidepanel_shipyard_mode

# — Minimap —
VB_MINIMAP_STATE            = refs.varbits.minimap_state

# ═══════════════════════════════════════════════════════════════════
# LOCS — deck pieces (from capture LOC_ADD_CHANGE_V2)
# ═══════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class DeckLoc:
    """A loc placed on the boat deck during boarding."""
    loc_id: int
    x: int           # absolute tile coord in sub-scene
    z: int
    level: int
    shape: int       # 10 = centrepiece, 22 = grounddecor
    rotation: int
    op_flags: int    # bitmask, 0 = no right-click ops

@dataclass(frozen=True)
class HotspotDef:
    """A facility hotspot on the boat deck (shipyard placeholder).
    Positions from sailing_boat DB table (dump.dbrow), rev-239.

    rotation — placeholder loc rendering rotation. Always 1 — each
               placeholder loc is a distinct model built to render
               correctly at rotation=1.
    facing   — outboard facing direction (int1 from dump.dbrow).
               Used only by _facility_rotation to compute the built
               facility's loc rotation:
                 outboard subtypes → facing
                 inboard  subtypes → (4 - facing) % 4
    """
    index: int          # hotspot number (0-based)
    loc_id: int         # placeholder loc ID
    x: int              # template tile x
    z: int              # template tile z
    level: int          # always 1
    rotation: int       # placeholder loc rotation (always 1)
    facing: int         # outboard direction (int1 from dump.dbrow)

# Raft deck layout — coords from capture (boarding at Port Sarim)
RAFT_DECK_LOCS = [
    # Functional locs (shape=10 centrepiece, with ops)
    DeckLoc(59554, 3843, 6460, 1, 10, 0, 0b1111),   # steering (helm)
    DeckLoc(59530, 3843, 6459, 1, 10, 0, 0b0010),   # sail_wood
    DeckLoc(29506, 3843, 6461, 1, 10, 0, 0b0010),   # sail_linen
    DeckLoc(60245, 3843, 6458, 1, 10, 0, 0b1111),   # cargo_hold
    # Invisible/sound locs (shape=22 grounddecor, no ops)
    DeckLoc(32545, 3842, 6459, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(58569, 3844, 6459, 1, 22, 0, 0),         # randomsound_gulls
    DeckLoc(58526, 3842, 6460, 1, 22, 0, 0),         # bgsound_ocean_water
    DeckLoc(58568, 3844, 6460, 1, 22, 0, 0),         # randomsound_waves
    DeckLoc(32545, 3842, 6458, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(32545, 3844, 6458, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(32545, 3842, 6461, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(32545, 3844, 6461, 1, 22, 0, 0),         # invisible_nonblocking
]

# ═══════════════════════════════════════════════════════════════════
# BOARDING COORDINATES
# ═══════════════════════════════════════════════════════════════════
SUBSCENE_BASE_X   = 3840
SUBSCENE_BASE_Z   = 6456
SUBSCENE_SIZE_X   = 1
SUBSCENE_SIZE_Z   = 1

BOARD_DEST_X      = SUBSCENE_BASE_X + 3     # 3843
BOARD_DEST_Z      = SUBSCENE_BASE_Z + 4     # 6460
BOARD_DEST_LEVEL  = 1

BOAT_WE_TYPE_ID   = 1
BOAT_WE_INDEX     = 1024

SOURCE_ZONE_X         = 480
SOURCE_ZONE_Z         = 807
SEQ_HELM_LOC_INACTIVE = 13334
SEQ_HELM_LOC_ACTIVE   = 13335

SEQ_PLAYER_HELM       = 13340

SEQ_PLAYER_HELM_LOOP  = 13341
SEQ_HELM_LOC_LOOP     = 13336
HELM_KEEPALIVE_TICKS  = 10

ANIM_SAIL_UP_OFFSET   = 13882
ANIM_SAIL_UP          = 13374
ANIM_SAIL_FULL_OFFSET = 13881
ANIM_SAIL_FULL        = 13373
ANIM_SAIL_STOP_OFFSET = 13877
ANIM_SAIL_STOP        = 13369

SYNTH_HELM_GRAB       = 10792
SYNTH_SAILS_UP        = 10831
SYNTH_SAILS_DOWN      = 10833
SYNTH_HELM_RELEASE    = 10793

VB_SIDEPANEL_PLAYER_AT_HELM = refs.varbits.sailing_sidepanel_player_at_helm
VB_KEEP_SAILING_WHEN_LEAVING_HELM = refs.varbits.keep_sailing_boat_when_leaving_helm
VB_START_BOAT_WHEN_SETTING_HEADING = refs.varbits.sailing_start_boat_when_setting_heading
VB_SIDEPANEL_SAIL_BUTTON    = refs.varbits.sailing_sidepanel_sail_button_toggled

LOC_SAIL_LINEN        = 29506
TILE_SAIL_LINEN       = (3843, 6461)
TILE_SAIL_WOOD        = (3843, 6459)
SAIL_OPFLAGS_DOWN     = 0b10
SAIL_OPFLAGS_UP       = 0b10000
SAIL_OPFLAGS_TRIM     = 0b10001     # op1="Trim" + op5="Un-set"

TILE_HELM             = (3843, 6460)  # helm loc tile (template coords)

# ── Trim sail constants ──────────────────────────────────────────
TRIM_COOLDOWN_TICKS   = 50           # ~30 seconds between gusts
TRIM_GUST_WINDOW      = 15           # ticks the Trim op stays available

# Mast tier table — all 7 tiers from the wiki.
# boost_ticks varies by boat size (mahogany raft=26, skiff/sloop=27).
MAST_TIERS: List['MastTierDef'] = []  # populated after MastTierDef defined

FACILITY_LOCKEDIN_NAVIGATING = 3

# SET/RESET_INTERACTION_MODE fields
INTERACTION_WORLD_DEFAULT = -2
TILE_MODE_WALK        = 1
TILE_MODE_HEADING     = 2
ENTITY_MODE_ALL       = 1

# Boat HP NPC
BOAT_HP_NPC_ID   = 15186
BOAT_HP_NPC_INDEX = 42480
BOAT_HP_NPC_X    = 3
BOAT_HP_NPC_Z    = 3
BOAT_HP_NPC_LVL  = 1

# ── S2: engine/status varbits + music ────────────────────────────
VB_BUSY                = refs.varbits.busy
VB_SIDEPANEL_TABS      = refs.varbits.sailing_sidepanel_tabs
VB_SIDEPANEL_VISIBLE_FROM_COMBAT_TAB = refs.varbits.sailing_sidepanel_visible_from_combat_tab
VP_MUSIC_CURRENT_TRACK = refs.varps.music_current_track
MUSIC_DBROW_SAILING    = 7073

# ── S2: boat ownership/spawn family ─────────────────────────────
# (duplicated from the ownership block above for import convenience;
#  identical values — kept so existing imports don't break)
VB_BOAT_1_NAME_2             = refs.varbits.sailing_boat_1_name_2
VB_BOAT_1_NAME_3             = refs.varbits.sailing_boat_1_name_3
VB_BOAT_1_HOTSPOT_0          = refs.varbits.sailing_boat_1_hotspot_0
VB_BOAT_1_FACILITIES_UNALT   = refs.varbits.sailing_boat_1_facilities_unaltered
VB_BOAT_1_BOTTLE_PREV_PORT   = refs.varbits.sailing_boat_1_bottle_previous_port
VB_LAST_PERSONAL_BOAT        = refs.varbits.sailing_last_personal_boat_boarded
VB_PREV_BOAT_DATA_SLOT       = refs.varbits.sailing_previous_boat_data_slot

# ═══════════════════════════════════════════════════════════════════
# SOUNDS / MUSIC / ANIMATIONS (from capture)
# ═══════════════════════════════════════════════════════════════════
SYNTH_BOARD          = 10754

MIDI_SAILING         = 833
MUSIC_FADE_OUT_DELAY = 0
MUSIC_FADE_OUT_SPEED = 60
MUSIC_FADE_IN_DELAY  = 60
MUSIC_FADE_IN_SPEED  = 0

# Sail-down animations (played tick after boarding)
ANIM_SAIL_DOWN_OFFSET = 13875
ANIM_SAIL_DOWN        = 13367

# ═══════════════════════════════════════════════════════════════════
# CLIENTSCRIPTS (from capture runclientscript calls)
# ═══════════════════════════════════════════════════════════════════
CS2_FADE_OVERLAY       = refs.client_scripts.fade_overlay
CS2_CC_DELETEALL       = refs.client_scripts.cc_deleteall
CS2_SCRIPT8776         = refs.client_scripts.sailing_sidepanel_store_captain_and_navigator_names
CS2_SIDEBUTTON_SWITCH  = refs.client_scripts.toplevel_sidebutton_switch
CS2_PVP_COMBAT_RANGE   = refs.client_scripts.pvp_icons_comlevelrange
CS2_CAMERA_ZOOM        = refs.client_scripts.camera_set_zoom_limits
CS2_PRELOAD_ANIM       = refs.client_scripts.preload_keyframeset
CS2_MUSIC_TAB_INIT     = refs.client_scripts.music_now_playing_text

CAMERA_ZOOM_SAILING = (-100, 896, -100, 896)
CAMERA_ZOOM_DEFAULT = (128, 896, 128, 896)

CS2_SCRIPT8778         = refs.client_scripts.sailing_sidepanel_update_and_redraw_captain_and_navigator

# ═══════════════════════════════════════════════════════════════════
# BOAT SELECTION INTERFACE (934) — shown when player owns 2+ boats
# ═══════════════════════════════════════════════════════════════════
IF_BOAT_SELECTION           = refs.interfaces.sailing_boat_selection
COMP_BOAT_SEL_CLICK_LAYER   = refs.components.sailing_boat_selection_boats_click_layer
VB_BOAT_SELECTION_TYPE      = refs.varbits.sailing_boat_selection_type   # 3 = player boats
VP_BOAT_SELECTION_DOCK      = refs.varps.sailing_boat_selection_current_dock    # dbrow of the dock
CS2_MAINMODAL_OPEN          = refs.client_scripts.toplevel_mainmodal_open    # toplevel_mainmodal_open
CS2_BOAT_SELECTION_INIT     = refs.client_scripts.sailing_boat_selection_init    # sailing_boat_selection_init
CS2_CHAT_RESTORE_INPUT      = refs.client_scripts.chatdefault_restoreinput    # chatdefault_restoreinput
SLOT_MAINMODAL              = (161, 16)

# Cargo hold inventory IDs (per data slot)
INV_CARGO_HOLD = {
    1: 963,   # sailing_boat_1_cargohold
    2: 964,   # sailing_boat_2_cargohold
    3: 965,   # sailing_boat_3_cargohold
    4: 966,   # sailing_boat_4_cargohold
    5: 967,   # sailing_boat_5_cargohold
}
INV_BANK_ID = 95

# ═══════════════════════════════════════════════════════════════════
# PER-BOAT DATA SLOT VARBITS (slots 1–5, stride 38)
#
# Each boat data slot has 19 named varbits at a fixed stride of 38.
# Slot 1 base = 19258, slot 2 = 19296, slot 3 = 19334, etc.
# ═══════════════════════════════════════════════════════════════════
BOAT_SLOT_BASE   = 19258
BOAT_SLOT_STRIDE = 38

# Offsets within a slot (add to base + (slot-1)*stride)
_SLOT_OWNED              = 0
_SLOT_TYPE               = 1
_SLOT_PORT               = 2
_SLOT_BOTTLE_PREV_PORT   = 3
_SLOT_FACILITIES_UNALT   = 4
_SLOT_NAME_1             = 5
_SLOT_NAME_2             = 6
_SLOT_NAME_3             = 7
_SLOT_HOTSPOT_0          = 15


def boat_slot_varbit(slot: int, offset: int) -> int:
    """Return the varbit ID for a given boat data slot (1–5) and offset."""
    assert 1 <= slot <= 5, f"boat slot {slot} out of range"
    return BOAT_SLOT_BASE + (slot - 1) * BOAT_SLOT_STRIDE + offset


_SLOT_HOTSPOT_11_BASE    = 20207
_SLOT_HOTSPOT_11_STRIDE  = 4


def hotspot_varbit(slot: int, hotspot: int) -> int:
    """Return the varbit ID for a facility hotspot (0–12) in a boat slot (1–5).
    Hotspots 0–10 sit at offset 15–25 within the slot stride.
    Hotspots 11–12 use a separate block (base 20207, stride 4)."""
    assert 1 <= slot <= 5
    assert 0 <= hotspot <= 12
    if hotspot <= 10:
        return boat_slot_varbit(slot, _SLOT_HOTSPOT_0 + hotspot)
    return _SLOT_HOTSPOT_11_BASE + (slot - 1) * _SLOT_HOTSPOT_11_STRIDE + (hotspot - 11)


RAFT_HOTSPOTS = (
    HotspotDef(0, 59663, 3843, 6458, 1,  1,  0),
)

SKIFF_HOTSPOTS = (
    #                                      rot  facing
    HotspotDef(0, 59664, 3843, 6453, 1,  1,  1),  # PORT   int1=1 int2=2
    HotspotDef(1, 59665, 3843, 6452, 1,  1,  1),  # PORT   int1=1 int2=2
    HotspotDef(2, 59666, 3843, 6451, 1,  1,  1),  # PORT   int1=1 int2=2
    HotspotDef(3, 59667, 3844, 6451, 1,  1,  3),  # STAR   int1=3 int2=1
    HotspotDef(4, 59668, 3843, 6450, 1,  1,  1),  # PORT   int1=1 int2=2
    HotspotDef(5, 59669, 3843, 6449, 1,  1,  0),  # BOW-P  int1=0 int2=2
    HotspotDef(6, 59670, 3844, 6449, 1,  1,  0),  # BOW-S  int1=0 int2=1
)

SLOOP_HOTSPOTS = (
    #                                       rot  facing
    HotspotDef( 0, 59671, 3842, 6442, 1,  1,  1),  # PORT   int1=1 int2=2
    HotspotDef( 1, 59672, 3842, 6441, 1,  1,  1),  # PORT   int1=1 int2=2
    HotspotDef( 2, 59673, 3844, 6441, 1,  1,  3),  # STAR   int1=3 int2=1  ← pair hs1
    HotspotDef( 3, 59674, 3842, 6439, 1,  1,  1),  # PORT   int1=1 int2=2
    HotspotDef( 4, 59675, 3844, 6439, 1,  1,  3),  # STAR   int1=3 int2=1  ← pair hs3
    HotspotDef( 5, 59676, 3842, 6438, 1,  1,  1),  # PORT   int1=1 int2=2
    HotspotDef( 6, 59677, 3844, 6438, 1,  1,  3),  # STAR   int1=3 int2=1  ← pair hs5
    HotspotDef( 7, 59678, 3842, 6437, 1,  1,  1),  # PORT   int1=1 int2=2
    HotspotDef( 8, 59679, 3844, 6437, 1,  1,  3),  # STAR   int1=3 int2=1  ← pair hs7
    HotspotDef( 9, 59680, 3842, 6436, 1,  1,  0),  # BOW-P  int1=0 int2=2
    HotspotDef(10, 59681, 3844, 6436, 1,  1,  0),  # BOW-S  int1=0 int2=1
    HotspotDef(11, 60720, 3842, 6440, 1,  1,  1),  # PORT   int1=1 int2=2
    HotspotDef(12, 60721, 3844, 6440, 1,  1,  3),  # STAR   int1=3 int2=1  ← pair hs11
)

# Animations to preload (from capture — 20 sea creature anims)
PRELOAD_ANIMS = [
    13199, 13200,
    13202, 13203, 13205,
    13217, 13219,
    13221, 13222, 13223,
    13225,
    13255, 13256,
    13260, 13261,
    13265, 13266,
    13270, 13271,
]

# ═══════════════════════════════════════════════════════════════════
# RAFT STATS
# ═══════════════════════════════════════════════════════════════════
RAFT_STATS = {
    "boat_type": 8110,
    "hp": 20,
    "hp_max": 20,
    "basespeed": 192,
    "speedcap": 320,
    "boost_duration": 20,
    "acceleration": 64,
    "stab_def": 24,
    "slash_def": 11,
    "crush_def": 6,
    "magic_def": 9,
    "heavy_ranged_def": 4,
    "std_ranged_def": 13,
    "light_ranged_def": 26,
    "repairkits": 10,
    "hotspot_vb": 19156,       # VB_SIDEPANEL_HOTSPOT0
    "hotspot_val": 15,
    "slot_hotspot0": 15,       # per-slot hotspot_0 value
    "sidepanel_events_end": 16,  # capture: 937:25/26/20 end=16
    "shipyard_fine_dz": 0,       # capture-confirmed baseline (handoff 2d)
}

# ═══════════════════════════════════════════════════════════════════
# SPEED SYSTEM
# ═══════════════════════════════════════════════════════════════════
MOVE_MODE_STOPPED   = 0
MOVE_MODE_HALF      = 1
MOVE_MODE_FULL      = 2
MOVE_MODE_REVERSE   = 3
MOVE_MODE_HELM_IDLE = 4

REVERSE_SPEED = 64

ANIM_DOWN_TO_HALF_OFFSET = 13879
ANIM_DOWN_TO_HALF        = 13371
ANIM_HALF_OFFSET         = 13878
ANIM_HALF                = 13370
ANIM_HALF_TO_FULL_OFFSET = 13883
ANIM_HALF_TO_FULL        = 13375
ANIM_FULL_TO_HALF_OFFSET = 13880
ANIM_FULL_TO_HALF        = 13372
ANIM_HALF_TO_DOWN_OFFSET = 13876
ANIM_HALF_TO_DOWN        = 13368

SYNTH_HALF_UP    = 10832
SYNTH_FULL_UP    = 10836
SYNTH_HALF_DOWN  = 10834
SYNTH_STOP       = 10835

MSG_ALREADY_MAX_SPEED = "The boat is already going as fast as it can."
MSG_ALREADY_REVERSING = "The boat is already reversing."


# ═══════════════════════════════════════════════════════════════════
# BOAT TYPE + DOCK DEFINITIONS (refactor v1)
#
# Data-driven structs so adding a new boat type or dock location
# requires only a new instance — no new functions, no if/else forks.
# The boarding/disembark choreography reads from these via
# session.sailing_boat_type / session.sailing_dock.
# ═══════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class SailConfig:
    """Sail animation and loc config for one boat type. Each anim
    field is a (offset_seq, plain_seq) pair — the offset sail (linen)
    and plain sail (wood) always animate as a pair."""
    linen_tile: Tuple[int, int]         # template coords of offset sail
    wood_tile: Tuple[int, int]          # template coords of plain sail
    linen_loc_id: int                   # loc re-added with changing opflags
    opflags_down: int                   # docked / sails-down bitmask
    opflags_up: int                     # sailing / sails-up bitmask
    # (offset_seq, plain_seq) for every transition
    anim_down_idle: Tuple[int, int]     # resting at dock
    anim_down_to_half: Tuple[int, int]
    anim_half_loop: Tuple[int, int]     # half-speed steady state
    anim_half_to_full: Tuple[int, int]
    anim_full_to_half: Tuple[int, int]
    anim_half_to_down: Tuple[int, int]
    anim_down_to_full: Tuple[int, int]  # direct raise (raise sails)
    anim_full_loop: Tuple[int, int]     # full-speed steady state
    anim_full_to_down: Tuple[int, int]  # direct lower (lower sails)
    # Speed transition synths
    synth_half_up: int                  # stopped → half
    synth_full_up: int                  # half → full
    synth_half_down: int                # full → half
    synth_stop: int                     # half → stopped
    synth_sails_up: int                 # raise (click departure)
    synth_sails_down: int               # lower (stop-navigating)
    # ── Trim sail anims/sounds (per boat type — model-specific) ──
    opflags_trim: int                   # opflags with Trim enabled (op1+op5)
    trim_start_player: int              # player seq on trim click
    trim_start_loc: int                 # helm loc anim on trim click
    trim_loop_player: int               # player loop during boost
    trim_loop_loc: int                  # helm loc loop during boost
    trim_end_player: int                # player seq when boost ends
    trim_end_loc: int                   # helm loc anim when boost ends
    vfx_wind: int                       # spotanim: wind VFX during gust
    vfx_speedboost: int                 # spotanim: speed boost VFX
    synth_gust: int                     # gust announce sound
    synth_trim_1: int                   # trim click sound 1
    synth_trim_2: int                   # trim click sound 2


@dataclass(frozen=True)
class MastTierDef:
    """Per-mast-tier stats (XP, boost duration, acceleration, storm).

    boost_ticks is a dict keyed by boat type key because mahogany
    raft=26 while skiff/sloop=27 — the only cross-axis difference.
    All other values are shared across boat sizes.

    The active MastTierDef is stored on session.sailing_mast_tier
    at board time.  When the shipyard system lands, it writes the
    correct tier based on what's built — zero behavior code changes.

    Wiki source: https://oldschool.runescape.wiki/w/Mast_and_sails
    """
    key: str                            # "wooden", "oak", "teak", ...
    sailing_level: int                  # min sailing level to install
    construction_level: int             # min construction level
    boost_ticks: Dict[str, int]         # {"raft": 20, "skiff": 20, "sloop": 20}
    acceleration: float                 # 0.5 or 1.0
    trim_xp: float                      # sailing XP per trim
    storm_resistance: int               # 0=none, 1=partial, 2=full


@dataclass(frozen=True)
class HelmConfig:
    """Helm animation config for one boat type."""
    loc_inactive: int                   # helm loc at rest
    loc_active: int                     # helm loc on grab
    loc_loop: int                       # helm loc keepalive
    player_grab: int                    # player anim on grab
    player_loop: int                    # player anim keepalive
    synth_grab: int
    synth_release: int
    keepalive_ticks: int                # resend cadence


@dataclass(frozen=True)
class BoatTypeDef:
    """Everything that varies per boat type. The boarding/disembark
    choreography, helm, and kinematics read from this instead of
    module-level constants.

    Stored on session as session.sailing_boat_type after boarding.
    Persisted by key so the login-aboard restore can reconstruct."""
    key: str                            # lookup key ("raft", "sloop", …)
    stats: dict                         # hp, speed, defences
    hull: BoatHull                      # cache worldentity bounds in fine units
    deck_locs: list                     # List[DeckLoc]
    template_zone: Tuple[int, int]      # (zone_x, zone_z) for instance copy
    subscene_base: Tuple[int, int]      # (base_x, base_z) template origin
    subscene_size: Tuple[int, int]      # (zones_x, zones_z)
    board_dest: Tuple[int, int, int]    # (x, z, level) in template coords
    hp_npc_id: int                      # npc type ID for the HP bar
    hp_npc_pos: Tuple[int, int, int]    # (x, z, level) entity-local
    hp_npc_index: int                   # client npc slot
    we_type_id: int                     # cache worldentity type
    boat_name: Tuple[int, int]          # (name_2, name_3) varbit values
    preload_anims: list                 # List[int] — sea creature seqs
    synth_board: int                    # boarding / disembarking synth
    sail: SailConfig
    helm: HelmConfig
    # Template tile of the helm LOC. The raft boards ON its helm tile
    # (board_dest == helm) and the helm code inherited that
    # coincidence; the skiff boards at (3844,6452) while its helm loc
    # sits at (3844,6454) — animating board_dest there hits the MAST
    # loc and restarts its sail anim on every helm keepalive,
    # desyncing the rigged sail pair.
    helm_tile: Tuple[int, int] = None
    hotspots: tuple = ()            # Tuple[HotspotDef, ...] — per-type hotspot positions


@dataclass(frozen=True)
class DockDef:
    """One dock location.  Core fields (name, ret, loc, boat) are
    capture-confirmed.  Plugin fields (dbrow, gangplank_loc_id,
    noticeboard_loc_id, ledger_loc_id, sailing_level, nav) are from
    the RuneLite port-tasks plugin and verified against osrs-dumps."""
    name: str                           # "Port Sarim" — disembark message
    ret: Tuple[int, int]                # (x, z) disembark tile
    loc: Tuple[int, int]                # (x, z) gangplank loc tile
    boat: Tuple[int, int]               # (x, z) boat world tile
    # — plugin-extracted fields —
    dbrow: int = 0                      # DB table row ID (task system key)
    gangplank_loc_id: int = 0           # loc ID of the gangplank object
    noticeboard_loc_id: int = -1        # loc ID of notice board (-1 = none)
    ledger_loc_id: int = 0              # loc ID of the ledger object
    sailing_level: int = 1              # sailing level required
    nav: Tuple[int, int] = (0, 0)      # navigation reference point (world)
    # — existing optional fields —
    angle: int = 0                      # boat spawn angle 0..2047
    level: int = 0                      # plane (0 for all ocean docks)
    boat_type_key: str = "raft"         # key into BOAT_TYPES
    confirmed: bool = False             # True = capture-verified coords

    @property
    def is_mooring_point(self) -> bool:
        return 59867 <= self.gangplank_loc_id <= 59893

    @property
    def return_coords(self) -> Tuple[int, int, int]:
        return (*self.ret, self.level)

    @property
    def boat_fine_x(self) -> int:
        return self.boat[0] * 128 + 64

    @property
    def boat_fine_z(self) -> int:
        return self.boat[1] * 128 + 64

    @property
    def disembark_message(self) -> str:
        return f"You disembark at {self.name}."


# ═══════════════════════════════════════════════════════════════════
# RAFT BOAT TYPE
# ═══════════════════════════════════════════════════════════════════

RAFT_SAIL = SailConfig(
    linen_tile=TILE_SAIL_LINEN,                                # (3843, 6461)
    wood_tile=TILE_SAIL_WOOD,                                  # (3843, 6459)
    linen_loc_id=LOC_SAIL_LINEN,                               # 29506
    opflags_down=SAIL_OPFLAGS_DOWN,                            # 0b10
    opflags_up=SAIL_OPFLAGS_UP,                                # 0b10000
    anim_down_idle=(ANIM_SAIL_DOWN_OFFSET, ANIM_SAIL_DOWN),   # (13875, 13367)
    anim_down_to_half=(ANIM_DOWN_TO_HALF_OFFSET,
                       ANIM_DOWN_TO_HALF),                     # (13879, 13371)
    anim_half_loop=(ANIM_HALF_OFFSET, ANIM_HALF),             # (13878, 13370)
    anim_half_to_full=(ANIM_HALF_TO_FULL_OFFSET,
                       ANIM_HALF_TO_FULL),                     # (13883, 13375)
    anim_full_to_half=(ANIM_FULL_TO_HALF_OFFSET,
                       ANIM_FULL_TO_HALF),                     # (13880, 13372)
    anim_half_to_down=(ANIM_HALF_TO_DOWN_OFFSET,
                       ANIM_HALF_TO_DOWN),                     # (13876, 13368)
    anim_down_to_full=(ANIM_SAIL_UP_OFFSET, ANIM_SAIL_UP),   # (13882, 13374)
    anim_full_loop=(ANIM_SAIL_FULL_OFFSET, ANIM_SAIL_FULL),  # (13881, 13373)
    anim_full_to_down=(ANIM_SAIL_STOP_OFFSET,
                       ANIM_SAIL_STOP),                        # (13877, 13369)
    synth_half_up=SYNTH_HALF_UP,                               # 10832
    synth_full_up=SYNTH_FULL_UP,                               # 10836
    synth_half_down=SYNTH_HALF_DOWN,                           # 10834
    synth_stop=SYNTH_STOP,                                     # 10835
    synth_sails_up=SYNTH_SAILS_UP,                             # 10831
    synth_sails_down=SYNTH_SAILS_DOWN,                         # 10833
    # Trim sail (raft model set: raft01)
    opflags_trim=SAIL_OPFLAGS_TRIM,                            # 0b10001
    trim_start_player=13342,    # human_sailing_alpha_helm_raft01_trim_sails01
    trim_start_loc=13337,       # sailing_alpha_helm_raft01_trim_sails01
    trim_loop_player=13343,     # human_sailing_alpha_helm_raft01_trim_sails01_loop
    trim_loop_loc=13338,        # sailing_alpha_helm_raft01_trim_sails01_loop
    trim_end_player=13344,      # human_sailing_alpha_helm_raft01_trim_sails02
    trim_end_loc=13339,         # sailing_alpha_helm_raft01_trim_sails02
    vfx_wind=3529,              # vfx_wind_sail_raft01_full01 (spotanim)
    vfx_speedboost=3530,        # vfx_wind_sail_raft01_speedboost01 (spotanim)
    synth_gust=10839,
    synth_trim_1=10842,
    synth_trim_2=10841,
)

RAFT_HELM = HelmConfig(
    loc_inactive=SEQ_HELM_LOC_INACTIVE,    # 13334
    loc_active=SEQ_HELM_LOC_ACTIVE,        # 13335
    loc_loop=SEQ_HELM_LOC_LOOP,            # 13336
    player_grab=SEQ_PLAYER_HELM,           # 13340
    player_loop=SEQ_PLAYER_HELM_LOOP,      # 13341
    synth_grab=SYNTH_HELM_GRAB,            # 10792
    synth_release=SYNTH_HELM_RELEASE,      # 10793
    keepalive_ticks=HELM_KEEPALIVE_TICKS,  # 10
)

# ── Mast tier table (wiki-sourced, all 7 tiers) ─────────────────
MAST_TIERS.clear()
MAST_TIERS.extend([
    MastTierDef("wooden",    1,  1, {"raft": 20, "skiff": 20, "sloop": 20}, 0.5,  10.5, 0),
    MastTierDef("oak",      24, 11, {"raft": 22, "skiff": 22, "sloop": 22}, 0.5,  19.5, 1),
    MastTierDef("teak",     36, 26, {"raft": 24, "skiff": 24, "sloop": 24}, 0.5,  30.0, 1),
    MastTierDef("mahogany", 52, 45, {"raft": 26, "skiff": 27, "sloop": 27}, 0.5,  48.0, 1),
    MastTierDef("camphor",  68, 60, {"raft": 30, "skiff": 30, "sloop": 30}, 1.0,  64.0, 2),
    MastTierDef("ironwood", 83, 77, {"raft": 33, "skiff": 33, "sloop": 33}, 1.0,  80.0, 2),
    MastTierDef("rosewood", 94, 85, {"raft": 36, "skiff": 36, "sloop": 36}, 1.0, 125.0, 2),
])

MAST_TIER_BY_KEY: Dict[str, 'MastTierDef'] = {t.key: t for t in MAST_TIERS}

RAFT_TYPE = BoatTypeDef(
    key="raft",
    stats=RAFT_STATS,
    hull=BoatHull(128, 384),
    deck_locs=RAFT_DECK_LOCS,
    template_zone=(SOURCE_ZONE_X, SOURCE_ZONE_Z),       # (480, 807)
    subscene_base=(SUBSCENE_BASE_X, SUBSCENE_BASE_Z),    # (3840, 6456)
    subscene_size=(SUBSCENE_SIZE_X, SUBSCENE_SIZE_Z),    # (1, 1)
    board_dest=(BOARD_DEST_X, BOARD_DEST_Z,
                BOARD_DEST_LEVEL),                       # (3843, 6460, 1)
    hp_npc_id=BOAT_HP_NPC_ID,                            # 15186
    hp_npc_pos=(BOAT_HP_NPC_X, BOAT_HP_NPC_Z,
                BOAT_HP_NPC_LVL),                        # (3, 3, 1)
    hp_npc_index=BOAT_HP_NPC_INDEX,                      # 42480
    we_type_id=BOAT_WE_TYPE_ID,                          # 1
    boat_name=(55, 6),
    preload_anims=PRELOAD_ANIMS,
    synth_board=SYNTH_BOARD,                              # 10754
    sail=RAFT_SAIL,
    helm=RAFT_HELM,
    helm_tile=(3843, 6460),     # == board_dest (raft boards on the helm)
    hotspots=RAFT_HOTSPOTS,
)


# ═══════════════════════════════════════════════════════════════════
# SKIFF BOAT TYPE (kandarin_2x5) — capture-confirmed board_boat.txt
# ═══════════════════════════════════════════════════════════════════

SKIFF_DECK_LOCS = [
    # Level 0 — keel + trim (shape=10 centrepiece)
    DeckLoc(59516, 3842, 6449, 0, 10, 0, 0b1111),   # keel_kandarin_2x5_bronze
    DeckLoc(59624, 3841, 6449, 0, 10, 0, 0b1111),   # skiff_trim_wooden
    # Level 1 — functional locs
    DeckLoc(59576, 3844, 6454, 1, 10, 0, 0b1111),   # steering (helm)
    DeckLoc(59537, 3844, 6452, 1, 10, 0, 0b0010),   # sail_wood
    DeckLoc(29516, 3844, 6453, 1, 10, 0, 0b0010),   # sail_linen
    DeckLoc(60259, 3844, 6449, 1, 10, 0, 0b1111),   # cargo_hold_regular_2x5
    # Level 1 — invisible/sound locs (shape=22 grounddecor)
    DeckLoc(32545, 3842, 6451, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(58569, 3845, 6451, 1, 22, 0, 0),         # randomsound_gulls
    DeckLoc(58526, 3842, 6452, 1, 22, 0, 0),         # bgsound_ocean_water
    DeckLoc(58568, 3845, 6452, 1, 22, 0, 0),         # randomsound_waves
    DeckLoc(32545, 3842, 6450, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(32545, 3845, 6450, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(32545, 3842, 6453, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(32545, 3845, 6453, 1, 22, 0, 0),         # invisible_nonblocking
]

SKIFF_STATS = {
    "boat_type": 8111,          # dbrow sailing_boat_skiff
    "hp": 80,
    "hp_max": 80,
    "basespeed": 192,
    "speedcap": 384,
    "boost_duration": 20,
    "acceleration": 64,
    "defence": 10,
    "armour": 100,
    "stab_def": 26,
    "slash_def": 19,
    "crush_def": 13,
    "magic_def": 16,
    "heavy_ranged_def": 8,
    "std_ranged_def": 17,
    "light_ranged_def": 28,
    "repairkits": 10,
    "hotspot_vb": 19162,       # VB_SIDEPANEL_HOTSPOT6
    "hotspot_val": 1,
    "slot_hotspot0": 0,
    "sidepanel_events_end": 40,  # capture: 937:25/26/20 end=40
    "dock_fine_dx": 128,         # capture: skiff moors +1 tile out
    "shipyard_fine_dx": 128,       # east/west fine offset — tune in-game (128 = 1 tile)
    "shipyard_fine_dz": 0,    # estimate, handoff 2d range -256..-384 — tune in-game
}

SKIFF_SAIL = SailConfig(
    linen_tile=(3844, 6453),
    wood_tile=(3844, 6452),
    linen_loc_id=29516,                                  # sail_kandarin_2x5_linen
    opflags_down=0b10,
    opflags_up=0b10000,
    anim_down_idle=(13884, 13376),                       # down_offset, down
    anim_down_to_half=(13888, 13380),                    # down_to_half_offset, down_to_half
    anim_half_loop=(13887, 13379),                       # half_offset, half
    anim_half_to_full=(13892, 13384),                    # half_to_full_offset, half_to_full
    anim_full_to_half=(13889, 13381),                    # full_to_half_offset, full_to_half
    anim_half_to_down=(13885, 13377),                    # half_to_down_offset, half_to_down
    anim_down_to_full=(13891, 13383),                    # down_to_full_offset, down_to_full
    anim_full_loop=(13890, 13382),                       # full_offset, full
    anim_full_to_down=(13886, 13378),                    # full_to_down_offset, full_to_down
    synth_half_up=10832,
    synth_full_up=10836,
    synth_half_down=10834,
    synth_stop=10835,
    synth_sails_up=11089,
    synth_sails_down=10833,
    opflags_trim=0b10001,
    trim_start_player=13353,    # human_sailing_alpha_helm_small01_trim_sails01
    trim_start_loc=13348,       # sailing_alpha_helm_small01_trim_sails01
    trim_loop_player=13354,     # human_sailing_alpha_helm_small01_trim_sails01_loop
    trim_loop_loc=13349,        # sailing_alpha_helm_small01_trim_sails01_loop
    trim_end_player=13355,      # human_sailing_alpha_helm_small01_trim_sails02
    trim_end_loc=13350,         # sailing_alpha_helm_small01_trim_sails02
    vfx_wind=3533,              # vfx_wind_sail_small01_full01 (spotanim)
    vfx_speedboost=3534,        # vfx_wind_sail_small01_speedboost01 (spotanim)
    synth_gust=10839,
    synth_trim_1=10842,
    synth_trim_2=10841,
)

SKIFF_HELM = HelmConfig(
    loc_inactive=13345,         # sailing_alpha_helm_small01_inactive01
    loc_active=13346,           # sailing_alpha_helm_small01_active01
    loc_loop=13347,             # sailing_alpha_helm_small01_active01_loop
    player_grab=13351,          # human_sailing_alpha_helm_small01_active01
    player_loop=13352,          # human_sailing_alpha_helm_small01_active01_loop
    synth_grab=10807,
    synth_release=10808,
    keepalive_ticks=10,
)

SKIFF_TYPE = BoatTypeDef(
    key="skiff",
    stats=SKIFF_STATS,
    hull=BoatHull(256, 640),
    deck_locs=SKIFF_DECK_LOCS,
    template_zone=(480, 806),                            # zone (3840, 6448)
    subscene_base=(3840, 6448),
    subscene_size=(1, 1),
    board_dest=(3844, 6452, 1),
    hp_npc_id=15187,                                     # boat_hp_npc_small
    hp_npc_pos=(3, 3, 1),
    hp_npc_index=35302,
    we_type_id=2,                                        # worldentity_2
    boat_name=(122, 19),
    preload_anims=PRELOAD_ANIMS,
    synth_board=10754,
    sail=SKIFF_SAIL,
    helm=SKIFF_HELM,
    helm_tile=(3844, 6454),     # helm loc — board_dest is the MAST tile
    hotspots=SKIFF_HOTSPOTS,
)


# ═══════════════════════════════════════════════════════════════════
# SLOOP BOAT TYPE (kandarin_3x8) — osrs-dumps rev-239 verified
#
# Template spans TWO zones: 804 (z=6432-6439) and 805 (z=6440-6447).
# Hotspot coordinates from dbrow 8112 confirmed the zone crossing.
# Stats from cache DB: hull_large (8175) + bronze_keel_large (8231).
# Animations from seq.sym: sailing_helm_3x8_* and
#   sailing_boat_sail_kandarin_3x8_* (offset + non-offset pairs).
# ═══════════════════════════════════════════════════════════════════

SLOOP_DECK_LOCS = [
    # Hull 59508 at (3842, 6435, L0) comes from zone copy — NOT listed here.
    # X, Z
    # Level 0 — keel + trim (shape=10 centrepiece, same z as hull)
    DeckLoc(59523, 3841, 6435, 0, 10, 0, 0b1111),   # keel_kandarin_3x8_bronze
    DeckLoc(59642, 3841, 6434, 0, 10, 0, 0b1111),   # sloop_trim_wooden

    # Level 1 — functional locs (center column x=3843)
    DeckLoc(59598, 3843, 6443, 1, 10, 0, 0b1111),   # steering_3x8_wood (helm)
    DeckLoc(59544, 3844, 6442, 1, 10, 0, 0b0010),   # sail_3x8_wood (mast)
    DeckLoc(29526, 3844, 6443, 1, 10, 0, 0b0010),   # sail_3x8_linen (sails)
    DeckLoc(60273, 3844, 6436, 1, 10, 0, 0b1111),   # cargo_hold_regular_large

    # Level 1 — invisible/sound locs (shape=22 grounddecor)
    DeckLoc(32545, 3842, 6437, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(32545, 3844, 6437, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(32545, 3842, 6438, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(32545, 3844, 6438, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(32545, 3842, 6439, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(32545, 3844, 6439, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(32545, 3842, 6440, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(32545, 3844, 6440, 1, 22, 0, 0),         # invisible_nonblocking
    DeckLoc(58569, 3844, 6442, 1, 22, 0, 0),         # randomsound_gulls
    DeckLoc(58526, 3842, 6441, 1, 22, 0, 0),         # bgsound_ocean_water
    DeckLoc(58568, 3844, 6441, 1, 22, 0, 0),         # randomsound_waves
]

SLOOP_STATS = {
    "boat_type": 8112,          # dbrow sailing_boat_sloop
    "hp": 110,                  # hull_large(40) + bronze_keel_large(70)
    "hp_max": 110,
    "basespeed": 192,           # hull_large dbrow 8175
    "speedcap": 448,            # hull_large dbrow 8175
    "boost_duration": 20,       # mast_large dbrow 8196
    "acceleration": 64,
    "defence": 15,
    "armour": 100,              # keel_large dbrow 8231
    "stab_def": 28,
    "slash_def": 27,
    "crush_def": 20,
    "magic_def": 23,
    "heavy_ranged_def": 12,
    "std_ranged_def": 21,
    "light_ranged_def": 30,
    "repairkits": 10,
    "hotspot_vb": 19166,        # VB_SIDEPANEL_HOTSPOT10 (cargo hold)
    "hotspot_val": 1,           # option 0 = regular cargo hold
    "slot_hotspot0": 0,
    "sidepanel_events_end": 52,
    "dock_fine_dx": 192,
    "shipyard_fine_dx": 256,       # east/west fine offset — tune in-game (128 = 1 tile)
    "shipyard_fine_dz": 0,    # was -640 (dock terrain); matches skiff — tune in-game
}

SLOOP_SAIL = SailConfig(
    linen_tile=(3844, 6443),
    wood_tile=(3844, 6442),
    linen_loc_id=29526,                                  # sail_kandarin_3x8_linen
    opflags_down=SAIL_OPFLAGS_DOWN,                      # 0b10
    opflags_up=SAIL_OPFLAGS_UP,                          # 0b10000
    # (offset_seq, plain_seq) — seq.sym: sailing_boat_sail_kandarin_3x8_*
    anim_down_idle=(13893, 13385),                       # down_offset, down
    anim_down_to_half=(13897, 13389),                    # down_to_half_offset, down_to_half
    anim_half_loop=(13896, 13388),                       # half_offset, half
    anim_half_to_full=(13901, 13393),                    # half_to_full_offset, half_to_full
    anim_full_to_half=(13898, 13390),                    # full_to_half_offset, full_to_half
    anim_half_to_down=(13894, 13386),                    # half_to_down_offset, half_to_down
    anim_down_to_full=(13900, 13392),                    # down_to_full_offset, down_to_full
    anim_full_loop=(13899, 13391),                       # full_offset, full
    anim_full_to_down=(13895, 13387),                    # full_to_down_offset, full_to_down
    # Speed transition synths (shared across boat types)
    synth_half_up=SYNTH_HALF_UP,                         # 10832
    synth_full_up=SYNTH_FULL_UP,                         # 10836
    synth_half_down=SYNTH_HALF_DOWN,                     # 10834
    synth_stop=SYNTH_STOP,                               # 10835
    synth_sails_up=SYNTH_SAILS_UP,                       # 10831
    synth_sails_down=SYNTH_SAILS_DOWN,                   # 10833
    # Trim sail (3x8 model set)
    opflags_trim=SAIL_OPFLAGS_TRIM,                      # 0b10001
    trim_start_player=13364,    # human_sailing_helm_3x8_trim_sails01
    trim_start_loc=13359,       # sailing_helm_3x8_trim_sails01
    trim_loop_player=13365,     # human_sailing_helm_3x8_trim_sails01_loop
    trim_loop_loc=13360,        # sailing_helm_3x8_trim_sails01_loop
    trim_end_player=13366,      # human_sailing_helm_3x8_trim_sails02
    trim_end_loc=13361,         # sailing_helm_3x8_trim_sails02
    vfx_wind=3533,              # shared with skiff (spotanim)
    vfx_speedboost=3534,        # shared with skiff (spotanim)
    synth_gust=10839,
    synth_trim_1=10842,
    synth_trim_2=10841,
)

SLOOP_HELM = HelmConfig(
    loc_inactive=13356,         # sailing_helm_3x8_inactive01
    loc_active=13357,           # sailing_helm_3x8_active01
    loc_loop=13358,             # sailing_helm_3x8_active01_loop
    player_grab=13362,          # human_sailing_helm_3x8_active01
    player_loop=13363,          # human_sailing_helm_3x8_active01_loop
    synth_grab=10807,           # shared with skiff
    synth_release=10808,        # shared with skiff
    keepalive_ticks=10,
)

SLOOP_TYPE = BoatTypeDef(
    key="sloop",
    stats=SLOOP_STATS,
    hull=BoatHull(384, 1280, offset_z=-256),
    deck_locs=SLOOP_DECK_LOCS,
    template_zone=(480, 804),                            # zone (3840, 6432)
    subscene_base=(3840, 6432),
    subscene_size=(1, 2),                                # TWO zones tall
    board_dest=(3844, 6442, 1),
    hp_npc_id=15188,                                     # boat_hp_npc_medium
    hp_npc_pos=(3, 3, 1),
    hp_npc_index=28124,
    we_type_id=3,                                        # worldentity_3
    boat_name=(55, 6),                                   # placeholder (CS2 uses displayname)
    preload_anims=PRELOAD_ANIMS,
    synth_board=10754,
    sail=SLOOP_SAIL,
    helm=SLOOP_HELM,
    helm_tile=(3843, 6443),     # capture-confirmed: 59610 at (3883,6443,1)
    hotspots=SLOOP_HOTSPOTS,
)


# ═══════════════════════════════════════════════════════════════════
# DOCK LIST — 32 gangplank ports + 27 mooring points (59 total)
#
# Capture-confirmed docks have confirmed=True and exact ret/loc/boat.
# Plugin-sourced docks have confirmed=False; ret/loc/boat are
# approximations from nav coords — each needs a capture pass.
#
# Sorted by sailing level, then alphabetically.
# ═══════════════════════════════════════════════════════════════════

# ── Boat facing directions ───────────────────────────────────
#   angle=0     South
#   angle=256   South-West
#   angle=512   West
#   angle=768   North-West
#   angle=1024  North
#   angle=1280  North-East
#   angle=1536  East
#   angle=1792  South-East

DOCK_LIST: List[DockDef] = [
    # ── Level 1 ──────────────────────────────────────────────────
    DockDef("Port Sarim",       (3050, 3193), (3051, 3194), (3053, 3193),
            dbrow=8587, gangplank_loc_id=59835, noticeboard_loc_id=60287,
            ledger_loc_id=60322, sailing_level=1, nav=(3056, 3194),
            confirmed=True),
    DockDef("The Pandemonium",  (3069, 2987), (3070, 2987), (3072, 2987),
            dbrow=8588, gangplank_loc_id=59836, noticeboard_loc_id=60288,
            ledger_loc_id=60324, sailing_level=1, nav=(3078, 2987),
            confirmed=True),
    # ── Level 5 ──────────────────────────────────────────────────
    DockDef("Land's End",       (1506, 3403), (1507, 3403), (1509, 3403),
            dbrow=8589, gangplank_loc_id=59837, noticeboard_loc_id=60295,
            ledger_loc_id=60335, sailing_level=5, nav=(1509, 3403)),
    DockDef("Hosidius",         (1726, 3453), (1726, 3452), (1726, 3450),
            dbrow=8591, gangplank_loc_id=59839, noticeboard_loc_id=-1,
            ledger_loc_id=60336, sailing_level=5, nav=(1726, 3450),
            angle=512),
    # ── Level 10 ─────────────────────────────────────────────────
    DockDef("Musa Point",       (2960, 3146), (2961, 3146), (2963, 3146),
            dbrow=8590, gangplank_loc_id=59838, noticeboard_loc_id=60296,
            ledger_loc_id=60323, sailing_level=10, nav=(2963, 3146),
            angle=1024),
    # ── Level 15 ─────────────────────────────────────────────────
    DockDef("Port Piscarilius", (1845, 3688), (1845, 3687), (1845, 3684),
            dbrow=8594, gangplank_loc_id=59842, noticeboard_loc_id=60293,
            ledger_loc_id=60332, sailing_level=15, nav=(1845, 3684)),
    # ── Level 18 ─────────────────────────────────────────────────
    DockDef("Rimmington",       (2924, 3175), (2925, 3175), (2927, 3175),
            dbrow=8592, gangplank_loc_id=59840,
            sailing_level=18),
    # ── Level 20 ─────────────────────────────────────────────────
    DockDef("Catherby",         (2793, 3408), (2794, 3408), (2796, 3408),
            dbrow=8593, gangplank_loc_id=59841, noticeboard_loc_id=60289,
            ledger_loc_id=60325, sailing_level=20, nav=(2796, 3408)),
    # ── Level 25 ─────────────────────────────────────────────────
    DockDef("Brimhaven",        (2751, 3231), (2752, 3231), (2754, 3231),
            dbrow=8595, gangplank_loc_id=59843, noticeboard_loc_id=60298,
            ledger_loc_id=60328, sailing_level=25, nav=(2754, 3231)),
    # ── Level 28 ─────────────────────────────────────────────────
    DockDef("Ardougne",         (2667, 3259), (2668, 3259), (2670, 3259),
            dbrow=8596, gangplank_loc_id=59844, noticeboard_loc_id=60297,
            ledger_loc_id=60327, sailing_level=28, nav=(2670, 3259)),
    # ── Level 30 ─────────────────────────────────────────────────
    DockDef("Port Khazard",     (2685, 3162), (2686, 3162), (2688, 3162),
            dbrow=8597, gangplank_loc_id=59845, noticeboard_loc_id=60290,
            ledger_loc_id=60329, sailing_level=30, nav=(2688, 3162)),
    # ── Level 34 ─────────────────────────────────────────────────
    DockDef("Witchaven",        (2726, 3286), (2727, 3286), (2729, 3286),
            dbrow=8598, gangplank_loc_id=59846,
            sailing_level=34),
    # ── Level 36 ─────────────────────────────────────────────────
    DockDef("Entrana",          (2880, 3336), (2881, 3336), (2883, 3336),
            dbrow=8599, gangplank_loc_id=59847, noticeboard_loc_id=-1,
            ledger_loc_id=60326, sailing_level=36, nav=(2883, 3336)),
    # ── Level 38 ─────────────────────────────────────────────────
    DockDef("Civitas illa Fortis", (1766, 3144), (1767, 3144), (1769, 3144),
            dbrow=8600, gangplank_loc_id=59848, noticeboard_loc_id=60294,
            ledger_loc_id=60333, sailing_level=38, nav=(1769, 3144)),
    # ── Level 40 ─────────────────────────────────────────────────
    DockDef("Corsair Cove",     (2583, 2844), (2584, 2844), (2586, 2844),
            dbrow=8601, gangplank_loc_id=59849, noticeboard_loc_id=60299,
            ledger_loc_id=60330, sailing_level=40, nav=(2586, 2844)),
    # ── Level 42 ─────────────────────────────────────────────────
    DockDef("Cairn Isle",       (2742, 2952), (2743, 2952), (2745, 2952),
            dbrow=8602, gangplank_loc_id=59850, noticeboard_loc_id=-1,
            ledger_loc_id=60337, sailing_level=42, nav=(2745, 2952)),
    # ── Level 44 ─────────────────────────────────────────────────
    DockDef("Sunset Coast",     (1513, 2974), (1512, 2974), (1510, 2974),
            dbrow=8603, gangplank_loc_id=59851, noticeboard_loc_id=-1,
            ledger_loc_id=60338, sailing_level=44, nav=(1510, 2974)),
    # ── Level 45 ─────────────────────────────────────────────────
    DockDef("The Summer Shore", (3174, 2368), (3172, 2367), (3174, 2364),
            dbrow=8604, gangplank_loc_id=59852, noticeboard_loc_id=60300,
            ledger_loc_id=60339, sailing_level=45, nav=(3174, 2364)),
    # ── Level 46 ─────────────────────────────────────────────────
    DockDef("Aldarin",          (1452, 2969), (1452, 2970), (1452, 2973),
            dbrow=8605, gangplank_loc_id=59853, noticeboard_loc_id=60301,
            ledger_loc_id=60340, sailing_level=46, nav=(1452, 2973),
            angle=1024),
    # ── Level 48 ─────────────────────────────────────────────────
    DockDef("Ruins of Unkah",   (3145, 2825), (3141, 2824), (3143, 2824),
            dbrow=8606, gangplank_loc_id=59854, noticeboard_loc_id=60291,
            ledger_loc_id=60331, sailing_level=48, nav=(3143, 2824)),
    # ── Level 50 ─────────────────────────────────────────────────
    DockDef("Void Knights' Outpost", (2648, 2683), (2649, 2683), (2651, 2683),
            dbrow=8607, gangplank_loc_id=59855, noticeboard_loc_id=60302,
            ledger_loc_id=60341, sailing_level=50, nav=(2651, 2683)),
    DockDef("Port Roberts",     (1855, 3307), (1856, 3307), (1858, 3307),
            dbrow=8608, gangplank_loc_id=59856, noticeboard_loc_id=60303,
            ledger_loc_id=60342, sailing_level=50, nav=(1858, 3307)),
    # ── Level ?? (Red Rock — level not confirmed) ────────────────
    DockDef("Red Rock",         (2811, 2510), (2812, 2510), (2814, 2510),
            dbrow=8609, gangplank_loc_id=59857, noticeboard_loc_id=60304,
            ledger_loc_id=60343, sailing_level=50, nav=(2814, 2510)),
    # ── Level 62 ─────────────────────────────────────────────────
    DockDef("Rellekka",         (2627, 3709), (2628, 3709), (2630, 3709),
            dbrow=8610, gangplank_loc_id=59858, noticeboard_loc_id=60292,
            ledger_loc_id=60334, sailing_level=62, nav=(2630, 3709)),
    # ── Level 65 ─────────────────────────────────────────────────
    DockDef("Etceteria",        (2609, 3836), (2610, 3836), (2612, 3836),
            dbrow=8611, gangplank_loc_id=59859, noticeboard_loc_id=60305,
            ledger_loc_id=60344, sailing_level=65, nav=(2612, 3836)),
    # ── Level 66 ─────────────────────────────────────────────────
    DockDef("Port Tyras",       (2138, 3115), (2139, 3115), (2141, 3115),
            dbrow=8612, gangplank_loc_id=59860, noticeboard_loc_id=60306,
            ledger_loc_id=60347, sailing_level=66, nav=(2141, 3115)),
    # ── Level 67 ─────────────────────────────────────────────────
    DockDef("Deepfin Point",    (1920, 2752), (1921, 2752), (1923, 2752),
            dbrow=8613, gangplank_loc_id=59861, noticeboard_loc_id=60307,
            ledger_loc_id=60348, sailing_level=67, nav=(1923, 2752)),
    # ── Level 68 ─────────────────────────────────────────────────
    DockDef("Jatizso",          (2409, 3776), (2410, 3776), (2412, 3776),
            dbrow=8614, gangplank_loc_id=59862, noticeboard_loc_id=-1,
            ledger_loc_id=60346, sailing_level=68, nav=(2412, 3776)),
    DockDef("Neitiznot",        (2299, 3782), (2300, 3782), (2302, 3782),
            dbrow=8615, gangplank_loc_id=59863, noticeboard_loc_id=-1,
            ledger_loc_id=60345, sailing_level=68, nav=(2302, 3782)),
    # ── Level 70 ─────────────────────────────────────────────────
    DockDef("Prifddinas",       (2155, 3319), (2156, 3319), (2158, 3319),
            dbrow=8616, gangplank_loc_id=59864, noticeboard_loc_id=60308,
            ledger_loc_id=60349, sailing_level=70, nav=(2158, 3319)),
    # ── Level 75 ─────────────────────────────────────────────────
    DockDef("Piscatoris",       (2297, 3689), (2298, 3689), (2300, 3689),
            dbrow=8617, gangplank_loc_id=59865, noticeboard_loc_id=-1,
            ledger_loc_id=60350, sailing_level=75, nav=(2300, 3689)),
    # ── Level 76 ─────────────────────────────────────────────────
    DockDef("Lunar Isle",       (2154, 3881), (2155, 3881), (2157, 3881),
            dbrow=8618, gangplank_loc_id=59866, noticeboard_loc_id=60309,
            ledger_loc_id=60351, sailing_level=76, nav=(2157, 3881)),
    # ── Mooring points (islands — loc 59867–59893) ────────────────
    # Coords approximated from charting task positions on each island.
    # confirmed=False — needs rsprox capture verification.
    # Sorted by sailing level, then alphabetically.
    # ── Level 40 ─────────────────────────────────────────────────
    DockDef("Dognose Island",   (3049, 2656), (3050, 2656), (3052, 2656),
            dbrow=8622, gangplank_loc_id=59870,
            sailing_level=40),
    # ── Level 42 ─────────────────────────────────────────────────
    DockDef("Chinchompa Island",(1886, 3424), (1887, 3424), (1889, 3424),
            dbrow=8639, gangplank_loc_id=59887,
            sailing_level=42),
    # ── Level 45 ─────────────────────────────────────────────────
    DockDef("Remote Island",    (2946, 2584), (2947, 2584), (2949, 2584),
            dbrow=8623, gangplank_loc_id=59871,
            sailing_level=45),
    DockDef("The Little Pearl", (3336, 2179), (3337, 2179), (3339, 2179),
            dbrow=8624, gangplank_loc_id=59872,
            sailing_level=45),
    # ── Level 46 ─────────────────────────────────────────────────
    DockDef("Vatrachos Island", (1895, 2994), (1896, 2994), (1898, 2994),
            dbrow=8628, gangplank_loc_id=59876,
            sailing_level=46),
    # ── Level 47 ─────────────────────────────────────────────────
    DockDef("The Onyx Crest",   (2962, 2264), (2963, 2264), (2965, 2264),
            dbrow=8625, gangplank_loc_id=59873,
            sailing_level=47),
    # ── Level 49 ─────────────────────────────────────────────────
    DockDef("Shimmering Atoll", (1592, 2755), (1593, 2755), (1595, 2755),
            dbrow=8637, gangplank_loc_id=59885,
            sailing_level=49),
    # ── Level 51 ─────────────────────────────────────────────────
    DockDef("Anglers' Retreat", (2475, 2707), (2476, 2707), (2478, 2707),
            dbrow=8629, gangplank_loc_id=59877,
            sailing_level=51),
    # ── Level 52 ─────────────────────────────────────────────────
    DockDef("Last Light",       (2839, 2300), (2840, 2300), (2842, 2300),
            dbrow=8626, gangplank_loc_id=59874,
            sailing_level=52),
    # ── Level 54 ─────────────────────────────────────────────────
    DockDef("Minotaurs' Rest",  (1977, 3106), (1978, 3106), (1980, 3106),
            dbrow=8630, gangplank_loc_id=59878,
            sailing_level=54),
    # ── Level 55 ─────────────────────────────────────────────────
    DockDef("Isle of Souls",    (2127, 2983), (2128, 2983), (2130, 2983),
            dbrow=8619, gangplank_loc_id=59867,
            sailing_level=55),
    # ── Level 56 ─────────────────────────────────────────────────
    DockDef("Isle of Bones",    (2487, 2530), (2488, 2530), (2490, 2530),
            dbrow=8631, gangplank_loc_id=59879,
            sailing_level=56),
    # ── Level 58 ─────────────────────────────────────────────────
    DockDef("Laguna Aurorae",   (1769, 2588), (1770, 2588), (1772, 2588),
            dbrow=8638, gangplank_loc_id=59886,
            sailing_level=58),
    # ── Level 60 ─────────────────────────────────────────────────
    DockDef("Charred Island",   (2633, 2392), (2634, 2392), (2636, 2392),
            dbrow=8627, gangplank_loc_id=59875,
            sailing_level=60),
    # ── Level 61 ─────────────────────────────────────────────────
    DockDef("Tear of the Soul", (2341, 2768), (2342, 2768), (2344, 2768),
            dbrow=8632, gangplank_loc_id=59880,
            sailing_level=61),
    # ── Level 63 ─────────────────────────────────────────────────
    DockDef("Wintumber Island", (2065, 2608), (2066, 2608), (2068, 2608),
            dbrow=8633, gangplank_loc_id=59881,
            sailing_level=63),
    # ── Level 64 ─────────────────────────────────────────────────
    DockDef("The Crown Jewel",  (1769, 2663), (1770, 2663), (1772, 2663),
            dbrow=8634, gangplank_loc_id=59882,
            sailing_level=64),
    # ── Level 66 ─────────────────────────────────────────────────
    DockDef("Lledrith Island",  (2093, 3172), (2094, 3172), (2096, 3172),
            dbrow=8640, gangplank_loc_id=59888,
            sailing_level=66),
    # ── Level 69 ─────────────────────────────────────────────────
    DockDef("Rainbow's End",    (2335, 2267), (2336, 2267), (2338, 2267),
            dbrow=8635, gangplank_loc_id=59883,
            sailing_level=69),
    # ── Level 72 ─────────────────────────────────────────────────
    DockDef("Sunbleak Island",  (2204, 2303), (2205, 2303), (2207, 2303),
            dbrow=8636, gangplank_loc_id=59884,
            sailing_level=72),
    # ── Level 73 ─────────────────────────────────────────────────
    DockDef("Ynysdail",         (2205, 3484), (2206, 3484), (2208, 3484),
            dbrow=8641, gangplank_loc_id=59889,
            sailing_level=73),
    # ── Level 74 ─────────────────────────────────────────────────
    DockDef("Waterbirth Island",(2544, 3759), (2545, 3759), (2547, 3759),
            dbrow=8620, gangplank_loc_id=59868,
            sailing_level=74),
    # ── Level 76 ─────────────────────────────────────────────────
    DockDef("Buccaneers' Haven",(2068, 3675), (2069, 3675), (2071, 3675),
            dbrow=8642, gangplank_loc_id=59890,
            sailing_level=76),
    # ── Level 79 ─────────────────────────────────────────────────
    DockDef("Drumstick Isle",   (2132, 3589), (2133, 3589), (2135, 3589),
            dbrow=8643, gangplank_loc_id=59891,
            sailing_level=79),
    # ── Level 80 ─────────────────────────────────────────────────
    DockDef("Weiss",            (2844, 3940), (2845, 3940), (2847, 3940),
            dbrow=8621, gangplank_loc_id=59869,
            sailing_level=80),
    # ── Level 81 ─────────────────────────────────────────────────
    DockDef("Brittle Isle",     (1897, 4069), (1898, 4069), (1900, 4069),
            dbrow=8644, gangplank_loc_id=59892,
            sailing_level=81),
    # ── Level 87 ─────────────────────────────────────────────────
    DockDef("Grimstone",        (2878, 4078), (2879, 4078), (2881, 4078),
            dbrow=8645, gangplank_loc_id=59893,
            sailing_level=87),
]


# ═══════════════════════════════════════════════════════════════════
# REGISTRIES — auto-built from DOCK_LIST + BOAT_TYPES
# ═══════════════════════════════════════════════════════════════════

BOAT_TYPES: Dict[str, BoatTypeDef] = {
    RAFT_TYPE.key: RAFT_TYPE,
    SKIFF_TYPE.key: SKIFF_TYPE,
    SLOOP_TYPE.key: SLOOP_TYPE,
}

# Gangplank loc tile → DockDef (fast Board handler lookup).
DOCK_BY_LOC: Dict[Tuple[int, int], DockDef] = {
    d.loc: d for d in DOCK_LIST
}

# Name → DockDef (persistence restore lookup).
DOCK_BY_NAME: Dict[str, DockDef] = {
    d.name: d for d in DOCK_LIST
}

# dbrow → DockDef (task system port resolution).
DOCK_BY_DBROW: Dict[int, DockDef] = {
    d.dbrow: d for d in DOCK_LIST if d.dbrow
}

# Gangplank loc ID → DockDef (alternative to tile-based lookup).
DOCK_BY_GANGPLANK_ID: Dict[int, DockDef] = {
    d.gangplank_loc_id: d for d in DOCK_LIST if d.gangplank_loc_id
}


def resolve_dock(loc_x: int, loc_z: int) -> DockDef:
    """Look up the dock nearest to a gangplank click at (loc_x, loc_z).

    Gangplanks are multi-tile objects, so the click coordinate varies.
    The client also sends the resolved multiloc variant (not the
    dock-specific base), so we can't use loc ID for boarding.
    Instead, find the closest dock by Manhattan distance across all
    three coordinate tuples (ret, loc, boat).  Threshold=10 tiles.
    Falls back to DOCK_LIST[0] if nothing is close enough.
    """
    best, best_dist = DOCK_LIST[0], 999
    for d in DOCK_LIST:
        for cx, cz in (d.ret, d.loc, d.boat):
            dist = abs(cx - loc_x) + abs(cz - loc_z)
            if dist < best_dist:
                best, best_dist = d, dist
    if best_dist > 10:
        import logging
        logging.getLogger("rsprox.sailing").warning(
            f"resolve_dock({loc_x},{loc_z}): nearest dock "
            f"'{best.name}' is {best_dist} tiles away — using fallback")
    return best


def resolve_boat_type(key: str) -> BoatTypeDef:
    """Look up a boat type by key. Raises KeyError on unknown —
    persistence restore must reject corrupt save data."""
    return BOAT_TYPES[key]