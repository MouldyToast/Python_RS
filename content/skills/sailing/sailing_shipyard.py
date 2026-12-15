"""
content/skills/sailing/sailing_shipyard.py — Shipyard (boat customise) handler.

Entry: OPNPC4 on a shipwright NPC → boat selection modal (IF 934) →
teleport to the shipyard area where the boat is displayed as a static
world entity for inspection/upgrades.

This is a separate path from gangplank boarding.  Key differences:
  - No boarding varbits (19136, 19104) — the player is NOT "aboard"
  - No BoatState / kinematics — the boat is a static display
  - Sidepanel opens in shipyard mode (varbit 19173=1)
  - Deck locs use reduced opflags (helm/cargo = op5 only, sails = none)
  - Ambient sound locs differ (dock environment, not open ocean)

Capture source: boat_customise_teleport.txt (rev-239, Port Sarim)

Install: content/skills/sailing/sailing_shipyard.py

Set these varbits to 1 to unlock everything:

Varbit	Unlocks
19544	Salvaging station
19545	Gale catcher
19546	Eternal brazier
19547	Dragon salvaging hook
19548	Rosewood cargo hold
19549	Dragon cannon
19550	Rosewood hull
19551	Rosewood sail
19552	Dragon tiller
19553	Dragon keel
20227	Ballistic attractor
13318	Bosun's workbench
"""

import logging

from net.protocol import encode_if_open_sub
from api.config import refs
from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_op_npc, on_op_held, on_if_button_id, on_if_close_id
from api.player_output.ui_api import (
    run_client_script, _send_now, if_open_main_modal,
    if_open_main_side_pair, mes,
)
from api.player_output.interfaces import IfEvent
from engine.game.player_queue import queue_action, delay
from engine.game.movement import telejump
from engine.game.inv import get_inv, inv_send, inv_count, inv_remove, INV_INVENTORY
from api.instances.instance_region import get_region_manager
from api.instances.placement_edit import PlacementEdit
from api.mechanics.owned_slots import SlotRefusal, plan_owned_slot
from api.skills.build_requirements import BuildRefusal
from api.skills.recipe_unlocks import LearnResult, learn_from_item
from api.sailing.boat_shop import BOAT_SHOP_ROW
from api.sailing.sailing_state import boat_type_for_slot, get_sailing_state, owns_slot

from content.skills.sailing.sailing_defs import (
    # Struct lookups
    resolve_dock, resolve_boat_type, DOCK_LIST,
    # Boat type
    RAFT_TYPE,
    # Interfaces / components (shared with gangplank)
    IF_SIDEPANEL, IF_FADE_OVERLAY,
    COMP_FADE_MESSAGE, COMP_HPBAR_HP, COMP_HPBAR_CONTAINER,
    SLOT_SIDE0, SLOT_STONE0, SLOT_OVERLAY_ATMO,
    COMP_SIDEPANEL_SWITCH_BUTTON, COMP_SIDEPANEL_FACILITIES_CLICKLAYER,
    COMP_SIDEPANEL_FACILITIES_NPC_TARGET,
    COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER,
    COMP_SIDEPANEL_CREW_ASSIGN_BACK,
    COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER,
    COMP_SIDEPANEL_CREW_RADIO_BUTTONS,
    # Varbits — sidepanel stats (shared)
    VB_SIDEPANEL_VISIBLE, VB_SIDEPANEL_TABS,
    VB_SIDEPANEL_HOTSPOT0, VB_SIDEPANEL_HP_MAX, VB_SIDEPANEL_HP,
    VB_SIDEPANEL_HOTSPOT6,
    VB_SIDEPANEL_HELM_STATUS, VB_SIDEPANEL_REPAIRKITS,
    VB_SIDEPANEL_STATS_UPDATE, VB_SIDEPANEL_AMMO_UPDATE,
    VB_SIDEPANEL_PLAYERS_TOTAL,
    VB_BOARDED_BOAT, VB_BOARDED_BOAT_TYPE, VB_BOARDED_BOAT_WORLD,
    VB_PLAYER_IS_ON_PLAYER_BOAT,
    VP_SIDEPANEL_BOAT_ARMOUR,
    VB_SIDEPANEL_BASESPEED, VB_SIDEPANEL_SPEEDCAP,
    VB_SIDEPANEL_BOOST_DURATION, VB_SIDEPANEL_ACCELERATION, VB_SIDEPANEL_FACILITY_SAIL,
    VB_SIDEPANEL_FACILITY_HULL, VB_SIDEPANEL_FACILITY_KEEL, stored_boat_hp_varbit,
    VB_SIDEPANEL_FACILITY_HELM, VB_SIDEPANEL_RAPID_RESISTANCE, sail_pattern_varbit,
    _SLOT_BRAZIER, _SLOT_FLAG, _SLOT_HULL, _SLOT_KEEL, _SLOT_SAIL, _SLOT_STEERING, _SLOT_TRIM, boat_slot_varbit,
    VB_MINIMAP_STATE, VB_BUSY,
    VB_BOARDED_BOAT_NAME_2, VB_BOARDED_BOAT_NAME_3,
    VP_SIDEPANEL_BOAT_TYPE, VP_SIDEPANEL_BOAT_DEFENCE,
    VP_SIDEPANEL_STAB_DEF, VP_SIDEPANEL_SLASH_DEF,
    VP_SIDEPANEL_CRUSH_DEF, VP_SIDEPANEL_MAGIC_DEF,
    VP_SIDEPANEL_HEAVY_RANGE, VP_SIDEPANEL_STD_RANGE,
    VP_SIDEPANEL_LIGHT_RANGE,
    # Sounds / music
    MUSIC_FADE_OUT_DELAY, MUSIC_FADE_OUT_SPEED,
    MUSIC_FADE_IN_DELAY, MUSIC_FADE_IN_SPEED,
    # Clientscripts
    CS2_FADE_OVERLAY, CS2_CC_DELETEALL, CS2_SCRIPT8776,
    CS2_SIDEBUTTON_SWITCH, CS2_PVP_COMBAT_RANGE,
    CS2_MUSIC_TAB_INIT, CS2_CAMERA_ZOOM,
    CAMERA_ZOOM_SAILING, CAMERA_ZOOM_DEFAULT,
    IF_COMBAT_INTERFACE,
    # Deck loc struct
    DeckLoc,
)

from api.player_output.output import _flush_varps
from api.sailing.cargo import INV_CARGO_HOLD, cargo_capacity_of, fit_cargo_into
from api.sailing.hull_keel_definitions import fitted_hull_keel
from api.sailing.boat_definitions import BOAT_TYPE_IDS
from api.sailing.boat_part_definitions import (
    clear_cosmetic_sidepanel, fit_boat_part_models, fitted_part, sync_cosmetic_sidepanel,
)
from api.sailing.mast_definitions import fit_configured_sails, fitted_mast
from api.sailing.sailing_ui_helpers import (
    _pkt, _set_varbit, _set_varp, _if_sethide, _if_settext,
    _minimap_toggle, _play_music, _if_setevents,
)

logger = logging.getLogger("rsprox.sailing.shipyard")

# ═══════════════════════════════════════════════════════════════════
# CONSTANTS — from capture (boat_customise_teleport.txt)
# ═══════════════════════════════════════════════════════════════════

# -- Shipyard-specific varbits --
VB_SIDEPANEL_SHIPYARD_MODE  = refs.varbits.sailing_sidepanel_shipyard_mode        # 0=sailing, 1=shipyard
VB_SHIPYARD_BOAT_ANGLE      = refs.varbits.sailing_shipyard_boat_angle        # display angle (0-2047)
VB_SHIPYARD_BOAT_OFFSET_FX  = refs.varbits.sailing_shipyard_boat_offset_finex        # fine-x offset

# -- Gangplank (board/disembark the display boat) --
# 59719 is a MULTILOC (dump.loc: multivar=sailing_player_is_on_player_boat,
# VB 19104): the client displays and CLICKS the variant, never the base.
#   VB=0 -> 59721 sailing_gangplank_shipyard_board      (op1 "Board")
#   VB=1 -> 59720 sailing_gangplank_shipyard_disembark  (op1 "Disembark")
LOC_GANGPLANK_SHIPYARD           = 59719   # base (map placement)
LOC_GANGPLANK_SHIPYARD_BOARD     = 59721   # variant clicked when not aboard
LOC_GANGPLANK_SHIPYARD_DISEMBARK = 59720   # variant clicked when aboard
# Disembark destination on the shipyard dock (capture leave_boat.txt
# tick 590: teleport lands at (2086, 2724, 0))
SHIPYARD_DISEMBARK_X        = 2086
SHIPYARD_DISEMBARK_Z        = 2724
SHIPYARD_DISEMBARK_LEVEL    = 0
# Combat tab category line (same local constant as sailing_tasks)
COMP_COMBAT_CATEGORY        = refs.components.combat_interface_category

# -- Exit portal (leave shipyard) --
LOC_SHIPYARD_PORTAL_EXIT    = 59722        # sailing_shipyard_portal_exit
# Teleport destination: the shipwright tile at Port Sarim (capture-verified)
SHIPYARD_EXIT_X             = 3023
SHIPYARD_EXIT_Z             = 3206
SHIPYARD_EXIT_LEVEL         = 0

# -- Shipyard music --
MIDI_SHIPYARD               = 844
MUSIC_DBROW_SHIPYARD        = 7089

# -- Shipyard deck loc overrides --
LOC_SHIPYARD_WATER_DROPS    = 60544
LOC_SHIPYARD_WATER_WIND     = 60532

# Sound locs replaced in shipyard mode (from boarding deck locs)
LOC_OCEAN_GULLS             = 58569
LOC_OCEAN_BG                = 58526

# -- Shipyard deck opflags --
OPFLAGS_SHIPYARD_HELM       = 0b10000      # op5 only
OPFLAGS_SHIPYARD_CARGO      = 0b10000      # op5 only
OPFLAGS_SHIPYARD_SAIL       = 0b0          # no ops

SYNTH_PART_SWAP = 2104
SYNTH_PART_SWAP_AFTER = 2103
SYNTH_PART_SWAP_AFTER_DELAY = 15

# -- Shipyard area (root world, from capture) --
SHIPYARD_PLAYER_X           = 2084
SHIPYARD_PLAYER_Z           = 2730
SHIPYARD_PLAYER_LEVEL       = 0
SHIPYARD_BOAT_FINE_X        = 2090 * 128 + 64   # 267584
SHIPYARD_BOAT_FINE_Z        = 2724 * 128         # 348672
SHIPYARD_BOAT_LEVEL         = 0
SHIPYARD_BOAT_ANGLE         = 1536               # East

# -- Shipwright NPC IDs --
NPC_SHIPWRIGHT_PORT_SARIM   = 15363

# Loc IDs for helm/sail/cargo — used to identify which opflag override
# to apply.  These are the functional deck locs (shape=10).
LOC_CARGO_HOLD              = 60245

# -- Schematics table (customisation interface trigger) --
LOC_SHIPYARD_SCHEMATICS     = 59718

# -- Customisation interface (IF 939) --
IF_CUSTOMISATION            = refs.interfaces.sailing_customisation
COMP_CUST_FACILITY_CLICKS   = refs.components.sailing_customisation_facility_click_layer    # facility_click_layer
CS2_CUSTOMISATION_INIT      = refs.client_scripts.sailing_customisation_init

# -- Customisation varps --
VP_CUST_BOAT                = refs.varps.sailing_boat_customisation_boat         # boat type dbrow or -1
VB_CUST_BOAT_SLOT           = refs.varbits.sailing_boat_customisation_boat_slot        # boat slot (1-5) or 0
VB_CUST_TYPE                = refs.varbits.sailing_boat_customisation_type        # 0=schematics, 1=hotspot
VB_CUST_HOTSPOT_ID          = refs.varbits.sailing_boat_customisation_hotspot_id        # hotspot index (0-12) or 0

# -- Shipyard manager (shop + repair) --
NPC_SHIPYARD_MANAGER        = 15351
NPC_SHIPYARD_MANAGER_VIS    = 15352        # multinpc variant

# Shop
INV_SHIPYARD_SHOP           = 969          # shipyard_shop
IF_SHOPMAIN                 = refs.interfaces.shopmain
IF_SHOPSIDE                 = refs.interfaces.shopside
COMP_SHOP_ITEMS             = refs.components.shopmain_items    # shopmain:items
COMP_SHOPSIDE_ITEMS         = refs.components.shopside_items     # shopside:items
CS2_MAINMODAL_BG            = refs.client_scripts.toplevel_mainmodal_background          # toplevel_mainmodal_background
CS2_SHOP_MAIN_INIT          = refs.client_scripts.shop_main_init         # shop_main_init
CS2_INV_INIT                = refs.client_scripts.interface_inv_init          # interface_inv_init
SHOP_NAME                   = "Seb's Shipyard Supplies"
SHOP_STOCK = [
    (4819,  1000),   # nails_bronze
    (4820,  1000),   # nails_iron
    (1941,  2500),   # swamppaste
    (31964,  500),   # boat_repair_kit
    (33074,  100),   # sailing_facility_bottle_empty
]

# Repair
REPAIR_COST                 = 500
VP_TRACKING_COINS_LOST      = refs.varps.tracking_coins_lost
SYNTH_REPAIR_1              = 2104
SYNTH_REPAIR_2              = 2103
SYNTH_REPAIR_2_DELAY        = 15

# -- Omnishop (boat purchase — OPNPC3 on shipwright) --
IF_OMNISHOP_MAIN            = refs.interfaces.omnishop_main           # omnishop_main
IF_OMNISHOP_SIDE            = refs.interfaces.omnishop_side           # omnishop_side
DBROW_SAILING_BOAT_SHOP     = BOAT_SHOP_ROW          # sailing_boat_shop

# Rev-239 component IDs (osrs-dumps/symbols/component.sym)
COMP_OMNISHOP_LIST          = 34            # omnishop_main:list
COMP_OMNISHOP_BUTTON_1      = 22            # omnishop_main:button_1
COMP_OMNISHOP_BUTTON_2      = 23            # omnishop_main:button_2
COMP_OMNISHOP_BUTTON_3      = 24            # omnishop_main:button_3
COMP_OMNISHOP_BUTTON_4      = 25            # omnishop_main:button_4
COMP_OMNISHOP_DROPDOWN      = 37            # omnishop_main:dropdown_content
COMP_SIDE_ITEMS             = refs.components.omnishop_side_items.child             # omnishop_side:items
COMP_SIDE_INFO_LAYER        = refs.components.omnishop_side_info_layer.child             # omnishop_side:info_layer

# Omnishop clientscripts (rev-239)
CS2_OMNISHOP_MAIN_INIT      = refs.client_scripts.omnishop_main_init          # omnishop_main_init(dbrow, inv, dbrow)
CS2_OMNISHOP_SIDE_INIT      = refs.client_scripts.omnishop_side_init          # omnishop_side_init(dbrow)
CS2_OMNISHOP_INFO_SETUP     = refs.client_scripts.omnishop_main_info_setup          # omnishop_main_info_setup
                                            # (dbrow, inv, stock, 0, 0, -1, desc, bool)

# Omnishop varps
VP_OMNISHOP_SELECTED_ID     = refs.varps.omnishop_selected_id          # omnishop_selected_id
VP_OMNISHOP_SELECTED_SIDE   = refs.varps.omnishop_selected_side_id          # omnishop_selected_side_id
VP_OMNISHOP_FILTER          = refs.varps.omnishop_filter          # omnishop_filter
VP_OMNISHOP_LASTSHOP        = refs.varps.omnishop_lastshop          # omnishop_lastshop

# Boat ownership varbits (slots 1-5)
_BOAT_OWNED_VBS  = [19258, 19296, 19334, 19372, 19410]
_BOAT_TYPE_VBS   = [19259, 19297, 19335, 19373, 19411]

# Descriptive notes are authored separately from the packed stock values.
_BOAT_SHOP_NOTES = {
    0: "A basic raft. It's not much, but it floats.",
    1: "Comes with a pre-built basic cargo hold.",
    2: "A sturdy vessel with plenty of room for crew and cargo.",
}


def _boat_stock_description(entry):
    fields = [
        f"Sailing level: {entry.level_required}",
        f"Size: {entry.size_description}",
        f"Player capacity: {entry.player_capacity}",
        f"Crew capacity: {entry.crew_capacity}",
        f"Facility slots: {entry.facility_count}",
    ]
    note = _BOAT_SHOP_NOTES.get(entry.type_id)
    if note:
        fields.extend(("", note))
    return "<br>".join(fields)


def _boat_stock(session):
    return getattr(session, "_boat_shop_stock", ())


OBJ_COINS                   = 995
OBJ_ETERNAL_BRAZIER_SCHEMATIC = 32403
SYNTH_READ_SCHEMATIC         = 2655
STAT_SAILING                = 23

SYNTH_BUILD                 = 938
SEQ_BUILD                   = 3676         # human_poh_build
SEQ_REMOVE                  = 3685         # human_throw_away
SYNTH_REMOVE                = 10753

_PLACEHOLDER_TO_HOTSPOT = {}
def _build_placeholder_lookup():
    from content.skills.sailing.sailing_defs import (
        RAFT_HOTSPOTS, SKIFF_HOTSPOTS, SLOOP_HOTSPOTS,
    )
    for table in (RAFT_HOTSPOTS, SKIFF_HOTSPOTS, SLOOP_HOTSPOTS):
        for hs in table:
            _PLACEHOLDER_TO_HOTSPOT[hs.loc_id] = hs.index
_build_placeholder_lookup()

# Max boats per sailing level bracket
def _max_boats(level):
    if level >= 30:
        return 3
    if level >= 15:
        return 2
    return 1


# ═══════════════════════════════════════════════════════════════════
# DOCK → SHIPWRIGHT NPC MAPPING
#
# Each dock with a shipwright gets its NPC ID mapped here.
# For now only Port Sarim is capture-confirmed.
# ═══════════════════════════════════════════════════════════════════

# Map shipwright NPC ID → dock dbrow
_SHIPWRIGHT_DOCK = {
    NPC_SHIPWRIGHT_PORT_SARIM: 8587,   # Port Sarim
}


def _dock_for_shipwright(npc_id):
    """Resolve a DockDef from a shipwright NPC ID."""
    dbrow = _SHIPWRIGHT_DOCK.get(npc_id)
    if dbrow is None:
        return None
    for d in DOCK_LIST:
        if d.dbrow == dbrow:
            return d
    return None


# ═══════════════════════════════════════════════════════════════════
# PHASE 1: OPNPC4 — open boat selection
# ═══════════════════════════════════════════════════════════════════

def _handle_shipwright_customise(session, info, server, npc=None):
    """OPNPC4 on a shipwright NPC.  Opens the boat selection modal via
    api.sailing.boat_lifecycle (IF 934 single owner);
    _shipyard_boat_selected continues when the player picks a slot."""
    npc_id = getattr(npc, "type_id", 0) if npc else 0
    dock = _dock_for_shipwright(npc_id)
    if dock is None:
        logger.warning(f"[{session.username}] Shipwright customise: "
                       f"unknown NPC {npc_id}")
        return

    # Already in shipyard? Ignore.
    if getattr(session, "_shipyard_active", False):
        return

    from api.sailing.boat_lifecycle import open_boat_selection
    open_boat_selection(session, dock, server, purpose="shipyard")

    logger.info(f"[{session.username}] SHIPYARD: boat selection opened, "
                f"dock={dock.name}")


# ═══════════════════════════════════════════════════════════════════
# PHASE 2: boat selected — purpose callback from api.sailing.boat_lifecycle
# ═══════════════════════════════════════════════════════════════════

def _shipyard_boat_selected(session, dock, data_slot, server):
    """Shipyard purpose callback (the IF 934 single owner is
    api.sailing.boat_lifecycle). The api has already done the common
    selection teardown — inv stops, selection varbits zeroed, minimap
    2, input restored, modal closed — so continue with the shipyard
    part: fade out and queue the teleport tick.

    Shipyard session state is set HERE, on an actual selection — never
    at OPNPC4 time — so an abandoned modal leaves nothing behind (the
    old `_shipyard_selection_pending` gate and its stale-attr hijack
    of gangplank selections are gone)."""
    boat = get_sailing_state(session).boats.get(data_slot)
    if (getattr(session, "worldentity_ride", None) is not None
            or not owns_slot(session, data_slot)
            or (boat is not None and not boat.location.docked_at(dock))):
        mes(session, "You can't choose that boat at the moment.")
        return

    logger.info(f"[{session.username}] SHIPYARD: boat {data_slot} "
                f"selected")

    session._shipyard_dock = dock
    session._shipyard_boat_slot = data_slot
    session._shipyard_boat_type = boat_type_for_slot(session, data_slot, dock)

    # Fade to black — shared sailing UI helper (api layer)
    from api.sailing.sailing_ui_helpers import _fade_to_black
    _fade_to_black(session)

    # Busy
    _set_varbit(session, VB_BUSY, 1)
    _flush_varps(session)

    # Block input and schedule teleport
    delay(session, 3)

    def _do_teleport(s):
        _shipyard_teleport(s, server)
    queue_action(session, 1, _do_teleport)


# ═══════════════════════════════════════════════════════════════════
# PHASE 3: SHIPYARD TELEPORT — the main tick
# ═══════════════════════════════════════════════════════════════════

def _shipyard_teleport(session, server):
    """Main shipyard tick: set varbits, teleport, spawn WE, open UI."""
    boat_type = getattr(session, "_shipyard_boat_type", None)
    dock = getattr(session, "_shipyard_dock", None)
    if boat_type is None or dock is None:
        return

    stats = boat_type.stats
    name_2, name_3 = boat_type.boat_name

    # ── A. Shipyard varbits ──────────────────────────────────────
    _set_varbit(session, VB_SIDEPANEL_TABS, 1)
    _set_varbit(session, VB_SIDEPANEL_STATS_UPDATE, 1)
    _set_varp(session, VP_SIDEPANEL_BOAT_TYPE, stats["boat_type"])
    _set_varbit(session, VB_SIDEPANEL_SHIPYARD_MODE, 1)

    # Pre-built facility (e.g. cargo hold): set the correct sidepanel
    # varbit from stats, not hardcoded hotspot0=15 (raft-only).
    if stats.get("hotspot_val", 0) > 0:
        _set_varbit(session, stats["hotspot_vb"], stats["hotspot_val"])

    # Restore ALL per-slot hotspot varbits → sidepanel varbits.
    # After a relog, per-slot varbits persist but sidepanel varbits
    # don't — the sidepanel (and deck builder) need them.
    boat_slot = getattr(session, "_shipyard_boat_slot", 1)
    from content.skills.sailing.sailing_defs import hotspot_varbit
    for hs in boat_type.hotspots:
        vb_slot = hotspot_varbit(boat_slot, hs.index)
        fv = session.varps.get_varbit(vb_slot)
        if fv > 0:
            sp_vb = _sidepanel_hotspot_varbit(hs.index)
            if sp_vb is not None:
                _set_varbit(session, sp_vb, fv)

    _set_varbit(session, VB_BOARDED_BOAT_NAME_2, name_2)
    _set_varbit(session, VB_BOARDED_BOAT_NAME_3, name_3)
    hull_keel = fitted_hull_keel(server.sailing_hull_keel_definitions, session.varps, boat_type.key, boat_slot)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HULL, hull_keel.hull_tier)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_KEEL, hull_keel.keel_tier)
    _set_varbit(session, VB_SIDEPANEL_HP_MAX, hull_keel.hitpoints)
    _set_varbit(session, VB_SIDEPANEL_HP, hull_keel.hitpoints)
    _set_varp(session, VP_SIDEPANEL_BOAT_ARMOUR, hull_keel.armour)
    _set_varbit(session, VB_SIDEPANEL_HELM_STATUS, 1)
    _set_varbit(session, VB_SIDEPANEL_REPAIRKITS, stats["repairkits"])
    _set_varbit(session, VB_SIDEPANEL_STATS_UPDATE, 0)

    # Defence stats
    _set_varp(session, VP_SIDEPANEL_BOAT_DEFENCE, 1)
    _set_varp(session, VP_SIDEPANEL_STAB_DEF, stats["stab_def"])
    _set_varp(session, VP_SIDEPANEL_SLASH_DEF, stats["slash_def"])
    _set_varp(session, VP_SIDEPANEL_CRUSH_DEF, stats["crush_def"])
    _set_varp(session, VP_SIDEPANEL_HEAVY_RANGE, stats["heavy_ranged_def"])
    _set_varp(session, VP_SIDEPANEL_STD_RANGE, stats["std_ranged_def"])
    _set_varp(session, VP_SIDEPANEL_LIGHT_RANGE, stats["light_ranged_def"])
    _set_varp(session, VP_SIDEPANEL_MAGIC_DEF, stats["magic_def"])

    # Speed stats
    _set_varbit(session, VB_SIDEPANEL_BASESPEED, hull_keel.base_speed)
    _set_varbit(session, VB_SIDEPANEL_SPEEDCAP, hull_keel.speed_cap)
    sail_tier, mast = fitted_mast(server.sailing_mast_definitions, session.varps, boat_type.key, boat_slot)
    parts = server.sailing_boat_parts[BOAT_TYPE_IDS[boat_type.key]]
    boat_type = fit_configured_sails(boat_type, mast, parts, session.varps, boat_slot)
    boat_type = fit_boat_part_models(boat_type, parts, session.varps, boat_slot)
    steering_tier, steering = fitted_part(parts, session.varps, boat_slot, "steering")
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HELM, steering_tier)
    _set_varbit(session, VB_SIDEPANEL_RAPID_RESISTANCE, steering.rapid_resistance)
    session._shipyard_boat_type = boat_type
    sync_cosmetic_sidepanel(session.varps, parts, boat_slot)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_SAIL, sail_tier)
    _set_varbit(session, VB_SIDEPANEL_BOOST_DURATION, mast.boost_ticks)
    _set_varbit(session, VB_SIDEPANEL_ACCELERATION, mast.acceleration)

    # Shipyard-specific display state
    _set_varbit(session, VB_SIDEPANEL_VISIBLE, 1)
    _set_varbit(session, VB_SHIPYARD_BOAT_OFFSET_FX, 1)
    _set_varbit(session, VB_SHIPYARD_BOAT_ANGLE, SHIPYARD_BOAT_ANGLE)

    _flush_varps(session)

    # ── B. Teleport to shipyard ──────────────────────────────────
    telejump(session, SHIPYARD_PLAYER_X, SHIPYARD_PLAYER_Z,
             SHIPYARD_PLAYER_LEVEL)

    # ── B2. Root rebuild — worldentity_ride blocks the build area
    #    processor, so queue it explicitly (same pattern as SL4
    #    mid-sail rebuild in sailing_boat.py).
    session.build_center_x = SHIPYARD_PLAYER_X
    session.build_center_z = SHIPYARD_PLAYER_Z
    session.pending_root_rebuild = (SHIPYARD_PLAYER_X, SHIPYARD_PLAYER_Z)
    # The bypass also skips the SERVER-side map/collision load the
    # processor would have done (load_area in
    # player_build_area_processor). Without it the shipyard area's
    # collision zones stay unallocated (-1 = fully blocked) on a
    # fresh server boot and every loc here is unreachable — masked
    # until now by zones left loaded from logins inside the area.
    # Idempotent: already-loaded mapsquares are skipped.
    _ml = getattr(server, "map_loader", None)
    if _ml is not None:
        _ml.load_area(SHIPYARD_PLAYER_X, SHIPYARD_PLAYER_Z, radius=80)

    # ── C. Schedule arrival FIRST — must fire even if WE prep fails
    session._shipyard_active = True
    queue_action(session, 1, _shipyard_arrive)

    # ── D1. Despawn moored boat + reset tracker ──
    # The moored boat from a previous sailing session must be fully
    # cleaned up: unregistered from the live-boat registry AND removed
    # from the player's we_tracker. Without the tracker reset, the
    # stale index stays in tracker.order; next tick's select_boats
    # queues a pending_removal whose count-trim kills the shipyard
    # entity along with the stale entry.
    from api.sailing.boarding import despawn_moored_boat
    despawn_moored_boat(session)
    from net.worldentity_info import reset_tracker
    reset_tracker(session)

    # ── D2. World entity (non-fatal — fade still clears if this fails)
    try:
        _prepare_shipyard_entity(session, boat_type, server.sailing_facility_definitions,
                                 world_entity_types=getattr(server, "world_entity_types", None))
    except Exception:
        logger.exception(f"[{session.username}] SHIPYARD: WE prep failed")

    # ── E. Script8776 + sidepanel ────────────────────────────────
    combat_level = getattr(session, "combat_level", 3)
    run_client_script(session, CS2_PVP_COMBAT_RANGE, combat_level)
    run_client_script(session, CS2_SCRIPT8776,
                      session.username or "", 1, "", 1)
    _open_sidepanel(session)
    logger.info(f"[{session.username}] SHIPYARD: teleported to "
                f"({SHIPYARD_PLAYER_X},{SHIPYARD_PLAYER_Z}), "
                f"WE prepared")


# ═══════════════════════════════════════════════════════════════════
# WORLD ENTITY — static display boat at shipyard
# ═══════════════════════════════════════════════════════════════════

def _prepare_shipyard_entity(session, boat_type, facility_definitions, *, world_entity_types=None):
    """Prepare the world entity for the shipyard display.
    Same template zone as boarding but NO BoatState / kinematics."""
    from api.sailing.boat_scene import (
        next_we_index as _next_we_index,
        alloc_boat_instance as _alloc_boat_instance,
    )
    from api.sailing.boat_scene import make_zone_lookup
    from api.instances.world_entity_scene import WorldEntityScene
    from net.npc_codecs import encode_npc_info_we_add

    scene = WorldEntityScene.resolve(boat_type.we_type_id, boat_type.subscene_size, world_entity_types)
    region = _alloc_boat_instance(boat_type)
    session._shipyard_region = region
    session._shipyard_scene = scene
    we_index = _next_we_index()
    session._shipyard_we_index = we_index

    # Per-boat-type fine position: the boat faces East (angle 1536)
    # so its length axis runs along Z; bigger boats take a southward
    # offset so the bow doesn't clip dock structures (handoff 2d).
    fine_x = (SHIPYARD_BOAT_FINE_X
              + boat_type.stats.get("shipyard_fine_dx", 0))
    fine_z = (SHIPYARD_BOAT_FINE_Z
              + boat_type.stats.get("shipyard_fine_dz", 0))

    # Set worldentity_ride so the tick builder emits the entity
    session.worldentity_ride = (we_index,
                                fine_x >> 7,
                                fine_z >> 7,
                                SHIPYARD_BOAT_LEVEL)

    # WE INFO ADD payload
    we_info = scene.local_add(
        we_index,
        fine_x, fine_z, SHIPYARD_BOAT_LEVEL, SHIPYARD_BOAT_ANGLE,
        session.build_center_x, session.build_center_z)

    # REBUILD_WORLDENTITY payload
    we_rebuild = scene.rebuild(region, make_zone_lookup(boat_type, region))

    # Boat HP NPC
    hp_x, hp_z, _hp_lvl = boat_type.hp_npc_pos
    we_npc = encode_npc_info_we_add(boat_type.hp_npc_index,
                                    boat_type.hp_npc_id, hp_x, hp_z)

    # Deck locs with SHIPYARD opflags + sound replacements
    boat_slot = getattr(session, "_shipyard_boat_slot", 1)
    we_zone_packets = _build_shipyard_deck_locs(region, boat_type, session, boat_slot, facility_definitions)

    # Store on player_info_state for the tick builder
    session.player_info_state._we_pending = (we_info, we_rebuild,
                                             we_index, we_npc,
                                             we_zone_packets)

    # Fire-and-forget WE (capture-proven, boat_customise_teleport.txt):
    # the one-shot _we_pending places the entity and the client keeps
    # it alive with no per-tick WE INFO. No seed_tracker / BoatState /
    # register_live_boat — the shipyard display never enters the live
    # sailing lifecycle.

    logger.info(f"[{session.username}] SHIPYARD: WE index={we_index}, "
                f"region base=({region.base_x},{region.base_z})")


def _build_shipyard_deck_locs(region, boat_type, session, boat_slot, facility_definitions):
    """Project the authored layout and preview appearance before zone encoding."""
    from api.instances.zone_snapshot import encode_zone_snapshot
    from api.sailing.boat_scene import instance_coord as _instance_coord, toggle_facility_collision
    from content.skills.sailing.sailing_defs import hotspot_varbit

    # Assemble in template space. Preview-specific operation flags and model
    # substitutions are resolved before converting to the instance origin.
    placements = list(boat_type.deck_locs)
    for hs in boat_type.hotspots:
        facility_value = session.varps.get_varbit(hotspot_varbit(boat_slot, hs.index))
        fac = (facility_definitions.get_facility(boat_type.key, hs.index, facility_value - 1)
               if facility_value > 0 else None)
        if fac is not None:
            fac_rot = _facility_rotation(hs, fac)
            placements.append(DeckLoc(fac.loc_id, hs.x, hs.z, hs.level, 10, fac_rot, 0b10000))
            lx, lz = _instance_coord(boat_type, region, hs.x, hs.z)
            toggle_facility_collision(session, fac.loc_id, lx, lz, hs.level, fac_rot, add=True)
        else:
            # Empty or out-of-range saved option: show the existing placeholder.
            placements.append(DeckLoc(hs.loc_id, hs.x, hs.z, hs.level, 10, hs.rotation, 0b1))

    locations = []
    for dl in placements:
        loc_id, flags = dl.loc_id, dl.op_flags
        if (dl.x, dl.z) == boat_type.helm_tile and dl.level == 1 and dl.shape == 10:
            flags = OPFLAGS_SHIPYARD_HELM
        elif (dl.x, dl.z) in (boat_type.sail.wood_tile, boat_type.sail.linen_tile) and dl.shape == 10:
            flags = OPFLAGS_SHIPYARD_SAIL
        elif loc_id == LOC_CARGO_HOLD:
            flags = OPFLAGS_SHIPYARD_CARGO
        if loc_id == LOC_OCEAN_GULLS:
            loc_id = LOC_SHIPYARD_WATER_DROPS
        elif loc_id == LOC_OCEAN_BG:
            loc_id = LOC_SHIPYARD_WATER_WIND
        lx, lz = _instance_coord(boat_type, region, dl.x, dl.z)
        locations.append(DeckLoc(loc_id, lx, lz, dl.level, dl.shape, dl.rotation, flags))
    return encode_zone_snapshot(region, locations, include_level_in_context=False)


# ═══════════════════════════════════════════════════════════════════
# SIDEPANEL (identical to gangplank — reuses the same shape)
# ═══════════════════════════════════════════════════════════════════

def _open_sidepanel(session):
    """Open sailing_sidepanel (937) at side0 with all events."""
    from api.player_output.ui_api import translate_target, _open_sub, SUB_OVERLAY

    # Switch side tab indicator to tab 0
    run_client_script(session, CS2_SIDEBUTTON_SWITCH, 0)

    # Open sidepanel
    dest_if, dest_child = translate_target(session, *SLOT_SIDE0)
    _pkt(session, *encode_if_open_sub(IF_SIDEPANEL, dest_if, dest_child, SUB_OVERLAY),
         f"IF_OPENSUB(sailing_sidepanel -> {dest_if}:{dest_child})")

    # Tab button event on stone0
    _if_setevents(session, *SLOT_STONE0, -1, -1, IfEvent.Op1)

    # Sidepanel interactive events (same set as boarding capture)
    _if_setevents(session, *COMP_SIDEPANEL_SWITCH_BUTTON,
                  0, 12, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_FACILITIES_CLICKLAYER,
                  0, 16, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_FACILITIES_NPC_TARGET,
                  0, 16, IfEvent.TgtNpc)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER,
                  0, 16, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_ASSIGN_BACK,
                  0, 11, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER,
                  0, 1, IfEvent.TgtPlayer)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_RADIO_BUTTONS,
                  0, 3, IfEvent.Op1)


# ═══════════════════════════════════════════════════════════════════
# PHASE 4: ARRIVAL — fade back, music, minimap
# ═══════════════════════════════════════════════════════════════════

def _shipyard_arrive(session):
    """Tick after teleport: minimap restore, busy clear, fade from
    black, shipyard music."""
    # Minimap + busy
    _set_varbit(session, VB_MINIMAP_STATE, 0)
    _set_varbit(session, VB_BUSY, 0)
    _flush_varps(session)

    # Fade from black — shared sailing UI helper (api layer)
    from api.sailing.sailing_ui_helpers import _fade_from_black
    _fade_from_black(session)

    # Shipyard music
    _play_music(session, MIDI_SHIPYARD)
    run_client_script(session, CS2_MUSIC_TAB_INIT)

    _minimap_toggle(session, 0)

    logger.info(f"[{session.username}] SHIPYARD: arrived, fade cleared")


# ═══════════════════════════════════════════════════════════════════
# CUSTOMISATION INTERFACE — schematics table (loc 59718)
# ═══════════════════════════════════════════════════════════════════

def _open_customisation(session, boat_type, boat_slot, hotspot, cust_type, facility_definitions):
    """Open IF 939 with context varbits, events, and double CS2 init.

    cust_type: 0 = schematics (full boat), 1 = hotspot (single slot).
    All three open paths (placeholder click, schematics, replace)
    route through here.
    """
    from api.player_output.interfaces import IfEvent

    stats = boat_type.stats
    _set_varbit(session, VB_CUST_HOTSPOT_ID, hotspot)
    _set_varp(session, VP_CUST_BOAT, stats["boat_type"])
    _set_varbit(session, VB_CUST_TYPE, cust_type)
    _set_varbit(session, VB_CUST_BOAT_SLOT, boat_slot)
    _flush_varps(session)

    if_open_main_modal(session, IF_CUSTOMISATION)
    run_client_script(session, CS2_CUSTOMISATION_INIT)

    trigger = getattr(IfEvent, "IfScriptTrigger", 1 << 23)
    options = facility_definitions.options_for(boat_type.key)
    if cust_type == 1 and hotspot < len(options):
        end = len(options[hotspot]) - 1
    elif options:
        end = max(len(hs) for hs in options) - 1
    else:
        end = 25
    _if_setevents(session, *COMP_CUST_FACILITY_CLICKS, 0, end,
                  IfEvent.Op1, trigger)

    run_client_script(session, CS2_CUSTOMISATION_INIT)


def _handle_placeholder_click(session, info, server):
    """OPLOC1 on a facility placeholder loc (59663–59670, 59671–59681,
    60720–60721). Opens IF 939 focused on the clicked hotspot.

    Capture: build_hook_location.txt ticks 486–488.
    T+0 click → T+1 context varbits + modal → T+2 busy."""
    if not getattr(session, "_shipyard_active", False):
        return

    boat_type = getattr(session, "_shipyard_boat_type", None)
    boat_slot = getattr(session, "_shipyard_boat_slot", 1)
    if boat_type is None:
        return

    loc_id = info.get("id") if isinstance(info, dict) else getattr(info, "id", None)
    hotspot = _PLACEHOLDER_TO_HOTSPOT.get(loc_id)
    if hotspot is None:
        logger.warning(f"[{session.username}] SHIPYARD: placeholder "
                       f"click on unknown loc {loc_id}")
        return

    _open_customisation(session, boat_type, boat_slot, hotspot, 1, server.sailing_facility_definitions)

    def _set_busy(s):
        _set_varbit(s, VB_BUSY, 1)
        _flush_varps(s)
    queue_action(session, 1, _set_busy)

    logger.info(f"[{session.username}] SHIPYARD: placeholder click "
                f"hotspot={hotspot} loc={loc_id} (boat slot {boat_slot})")


def _handle_schematics_open(session, info, server):
    """OPLOC1 on sailing_shipyard_schematics (59718).
    Opens the customisation interface (IF 939) as a modal."""
    if not getattr(session, "_shipyard_active", False):
        return

    boat_type = getattr(session, "_shipyard_boat_type", None)
    boat_slot = getattr(session, "_shipyard_boat_slot", 1)
    if boat_type is None:
        return

    _open_customisation(session, boat_type, boat_slot, 0, 0, server.sailing_facility_definitions)

    def _set_busy(s):
        _set_varbit(s, VB_BUSY, 1)
        _flush_varps(s)
    queue_action(session, 1, _set_busy)

    logger.info(f"[{session.username}] SHIPYARD: customisation "
                f"interface opened (boat slot {boat_slot})")


def _read_brazier_schematic(session, slot, **_):
    from api.player_output.dialogs import item_statement
    from api.player_output.output import _synth_sound

    if session.varps.get_varbit(VB_BUSY):
        return
    backpack = get_inv(session, INV_INVENTORY)
    learned = refs.varbits.lost_schematic_eternal_brazier
    result = learn_from_item(backpack, slot, OBJ_ETERNAL_BRAZIER_SCHEMATIC, learned,
                             session.varps.get_varbit, session.varps.set_varbit)
    if result is LearnResult.INVALID_ITEM:
        return
    if result is LearnResult.ALREADY_LEARNED:
        mes(session, "You already know everything this schematic can teach you.")
        return

    _flush_varps(session)
    inv_send(session, backpack)
    _synth_sound(session, SYNTH_READ_SCHEMATIC)
    item_statement(session, OBJ_ETERNAL_BRAZIER_SCHEMATIC, "You read the schematic. It details how to build "
                   "<col=000080>eternal braziers<col=000000> on boats. You take in everything "
                   "the schematic covers and then discard it.", announce=False)


def _handle_customisation_close(session):
    """IF_CLOSE handler for sailing_customisation (939).
    Clears all four context varbits + busy.
    Capture: open_hook_customising.txt tick 260."""
    _set_varbit(session, VB_CUST_TYPE, 0)
    _set_varbit(session, VB_CUST_HOTSPOT_ID, 0)
    _set_varbit(session, VB_CUST_BOAT_SLOT, 0)
    _set_varp(session, VP_CUST_BOAT, -1)
    _set_varbit(session, VB_BUSY, 0)
    _flush_varps(session)

    logger.info(f"[{session.username}] SHIPYARD: customisation "
                f"interface closed")


# ═══════════════════════════════════════════════════════════════════
# FACILITY BUILD — IF_SCRIPT_TRIGGER from 939:17
# ═══════════════════════════════════════════════════════════════════

def _capture_facility_edit(session, boat_type, boat_slot, hotspot):
    from content.skills.sailing.sailing_defs import hotspot_varbit

    region = getattr(session, "_shipyard_region", None)
    if (not getattr(session, "_shipyard_active", False) or region is None
            or getattr(session, "_shipyard_boat_type", None) is not boat_type
            or getattr(session, "_shipyard_boat_slot", None) != boat_slot
            or not owns_slot(session, boat_slot) or not 0 <= hotspot <= 12
            or not any(h.index == hotspot for h in boat_type.hotspots)):
        return None
    return PlacementEdit(region, boat_type, boat_slot, hotspot,
                         session.varps.get_varbit(hotspot_varbit(boat_slot, hotspot)))


def _facility_edit_current(session, edit):
    current = _capture_facility_edit(session, edit.model, edit.slot, edit.index)
    return current is not None and edit.matches(current.region, current.model, current.slot,
                                                current.original_value)


def _build_requirement_refusal(session, requirements, inventory, material_message):
    # Follow the existing current-level convention while checking explicit
    # unlock keys and aggregated material requirements in one place.
    stats = getattr(session, "stats", {})
    refusal = requirements.refusal(lambda skill: stats.get(skill, (0,))[0],
                                  session.varps.get_varbit,
                                  lambda item_id: inv_count(inventory, item_id))
    if refusal is BuildRefusal.LOCKED:
        return "You need to find and read the relevant schematic before you can build that."
    if refusal is BuildRefusal.LEVEL:
        sailing, construction = (minimum for _, minimum in requirements.levels)
        return f"You need a Sailing level of {sailing} and a Construction level of {construction} to build that."
    if refusal is BuildRefusal.MATERIALS:
        return material_message
    return None


def _handle_facility_build_trigger(session, info, server):
    """Revision 243 IF_SCRIPT_TRIGGER packet handler.
    Routes 939:17 triggers to the facility build flow.
    Trigger args are (dbrow_id, flag) encoded as gVarInt2s."""
    iface, comp = info["interface_id"], info["component_id"]

    if iface != 939 or comp != 17:
        return

    if not getattr(session, "_shipyard_active", False):
        return

    boat_type = getattr(session, "_shipyard_boat_type", None)
    boat_slot = getattr(session, "_shipyard_boat_slot", 1)
    if boat_type is None:
        return

    hotspot = session.varps.get_varbit(VB_CUST_HOTSPOT_ID)
    if hotspot < 0 or hotspot > 12:
        return

    trigger_args = info.get("trigger_args", [])
    if not trigger_args:
        logger.warning(f"[{session.username}] SHIPYARD: build trigger "
                       f"with no trigger args")
        return
    dbrow_id = trigger_args[0]
    if (session.varps.get_varbit(VB_CUST_TYPE) == 0
            and IF_CUSTOMISATION in getattr(session, "open_modal_ifaces", ())
            and _try_build_part(session, boat_type, boat_slot, dbrow_id, server)):
        return

    edit = _capture_facility_edit(session, boat_type, boat_slot, hotspot)
    if edit is None:
        return

    facility, option_index = server.sailing_facility_definitions.get_facility_by_dbrow(
        boat_type.key, hotspot, dbrow_id)
    if facility is None:
        logger.warning(f"[{session.username}] SHIPYARD: build trigger "
                       f"unknown dbrow={dbrow_id} boat={boat_type.key} "
                       f"hotspot={hotspot}")
        _facility_build_close(session)
        return

    inv = get_inv(session, INV_INVENTORY)
    refusal = ("That facility is already fitted." if edit.original_value == option_index + 1
               else _build_requirement_refusal(session, facility.build_requirements, inv,
                                               "You don't have the required materials."))
    if refusal:
        mes(session, refusal)
        _facility_build_close(session)
        return

    logger.debug(f"[{session.username}] SHIPYARD: building "
                 f"{facility.name} at hotspot {hotspot} "
                 f"(dbrow={dbrow_id}, loc={facility.loc_id}, "
                 f"option={option_index}, slot={boat_slot})")

    _facility_build_close(session)

    queue_action(session, 1,
                 lambda s: _facility_build_commit(
                     s, edit, option_index, facility, server))


_PART_SLOTS = {
    "sails": _SLOT_SAIL, "hull": _SLOT_HULL, "keel": _SLOT_KEEL, "steering": _SLOT_STEERING,
    "flag": _SLOT_FLAG, "brazier": _SLOT_BRAZIER, "trim": _SLOT_TRIM,
}
_PART_NAMES = {
    "sails": "mast and sails on", "sail_pattern": "sail pattern on",
    "hull": "hull of", "keel": "keel of", "steering": "helm on",
    "flag": "flag on", "brazier": "brazier on", "trim": "trim on",
}


def _try_build_part(session, boat_type, boat_slot, row_id, server):
    type_id = BOAT_TYPE_IDS[boat_type.key]
    parts = server.sailing_boat_parts[type_id]
    options = {"sails": server.sailing_mast_definitions[type_id], **parts.upgrades}
    for part, tiers in options.items():
        for tier, option in enumerate(tiers):
            if option.row_id == row_id:
                if part in ("flag", "brazier"):
                    tier = option.value
                elif part == "trim" and tier < len(parts.unpainted_trim_locs):
                    tier, _ = fitted_part(parts, session.varps, boat_slot, "hull")
                _build_part(session, boat_type, boat_slot, part, tier, option, parts, server)
                return True
    return False


def _build_part(session, boat_type, boat_slot, part, tier, option, parts, server):
    from api.player_output.dialogs import mesbox
    from api.player_output.output import _synth_sound
    from api.player_output.ui_api import close_modals
    from api.sailing.sailing_ui_helpers import _fade_from_black, _fade_to_black
    from api.skills.skill_xp import stat_advance
    from api.stats.stats import STAT_CONSTRUCTION

    region = getattr(session, "_shipyard_region", None)
    if region is None or not owns_slot(session, boat_slot):
        return

    tier_varbit = (sail_pattern_varbit(boat_slot) if part == "sail_pattern"
                   else boat_slot_varbit(boat_slot, _PART_SLOTS[part]))
    backpack = get_inv(session, INV_INVENTORY)
    current = (fitted_part(parts, session.varps, boat_slot, "trim")[0]
               if part == "trim" else session.varps.get_varbit(tier_varbit))
    requirements = option.build_requirements
    refusal = ("Your boat already has that." if current == tier else
               _build_requirement_refusal(session, requirements, backpack,
                                          "You don't have the materials needed to build that."))
    if refusal:
        mes(session, refusal)
        run_client_script(session, CS2_CUSTOMISATION_INIT)
        return

    if part in ("sails", "sail_pattern"):
        mast_tier, mast = fitted_mast(server.sailing_mast_definitions, session.varps, boat_type.key, boat_slot)
        if part == "sails":
            mast_tier, mast = tier, option
        fitted = fit_configured_sails(boat_type, mast, parts, session.varps, boat_slot,
                                      pattern_tier=tier if part == "sail_pattern" else None)
    else:
        fitted = fit_boat_part_models(boat_type, parts, session.varps, boat_slot, (part, tier))

    hull_preview = None
    if part == "hull":
        hull_preview = _stage_hull_preview(session, fitted, boat_slot, server.sailing_facility_definitions)
        if hull_preview is None:
            run_client_script(session, CS2_CUSTOMISATION_INIT)
            return

    for obj_id, count in requirements.material_totals():
        if obj_id not in getattr(option, "kept_materials", ()):
            inv_remove(backpack, obj_id, count)
    _set_varbit(session, tier_varbit, tier)
    if part == "hull" and parts.unpainted_trim_locs:
        trim_varbit = boat_slot_varbit(boat_slot, _SLOT_TRIM)
        if session.varps.get_varbit(trim_varbit) < len(parts.unpainted_trim_locs):
            _set_varbit(session, trim_varbit, tier)
    session._shipyard_boat_type = fitted
    inv_send(session, backpack)
    if option.construction_xp:
        stat_advance(session, STAT_CONSTRUCTION, option.construction_xp)
    close_modals(session)
    session.open_modal_ifaces = []
    _handle_customisation_close(session)
    _fade_to_black(session)
    if hull_preview is not None:
        region = _replace_hull_preview(session, region, hull_preview)

    def update_preview(rider):
        if (getattr(rider, "_shipyard_region", None) is not region
                or getattr(rider, "_shipyard_boat_type", None) is not fitted):
            return
        if part in ("sails", "sail_pattern"):
            _refresh_mast_preview(rider, region, fitted, mast_tier, mast)
        else:
            if part != "hull":
                _send_fitted_deck_changes(rider, region, boat_type, fitted)
            _refresh_hull_keel_steering(rider, fitted, boat_slot, parts, server)
        _synth_sound(rider, SYNTH_PART_SWAP)
        _synth_sound(rider, SYNTH_PART_SWAP_AFTER, delay=SYNTH_PART_SWAP_AFTER_DELAY)

    def reveal(rider):
        if getattr(rider, "_shipyard_region", None) is not region:
            return
        _fade_from_black(rider)
        mesbox(rider, f"With the help of some workers, you swap out the {_PART_NAMES[part]} your boat.", None)

    queue_action(session, 1, update_preview)
    queue_action(session, 4, reveal)


def _stage_hull_preview(session, boat_type, boat_slot, facility_definitions):
    from api.instances.instance_region import get_region_manager
    from api.sailing.boat_scene import alloc_boat_instance, make_zone_lookup
    from net.npc_codecs import encode_npc_info_we_add
    from net.rebuild import rebuild_world_entity_scene

    scene = getattr(session, "_shipyard_scene", None)
    if scene is None:
        logger.warning("[%s] Shipyard preview has no active scene", session.username)
        mes(session, "The preview is unavailable. Reopen the shipyard and try again.")
        return None
    try:
        scene.require_layout(boat_type.we_type_id, boat_type.subscene_size)
    except ValueError as error:
        logger.warning("[%s] Cannot rebuild shipyard preview: %s", session.username, error)
        mes(session, "The preview is unavailable. Reopen the shipyard and try again.")
        return None

    try:
        region = alloc_boat_instance(boat_type)
    except RuntimeError as error:
        if str(error) != "Instance working area exhausted":
            raise
        mes(session, "There isn't room to rebuild your boat right now.")
        return None

    try:
        rebuild = scene.rebuild(region, make_zone_lookup(boat_type, region))
        hp_x, hp_z, _ = boat_type.hp_npc_pos
        npc = encode_npc_info_we_add(boat_type.hp_npc_index, boat_type.hp_npc_id, hp_x, hp_z)
        packets = rebuild_world_entity_scene(rebuild, npc)
        packets.extend(_build_shipyard_deck_locs(region, boat_type, session, boat_slot, facility_definitions))
        return region, packets
    except Exception:
        get_region_manager().free(region)
        raise


def _replace_hull_preview(session, previous, preview):
    from api.instances.instance_region import get_region_manager
    from api.sailing.boat_scene import send_we_zone_block

    region, packets = preview
    session._shipyard_region = region
    if previous.contains(session.cur_x, session.cur_z):
        telejump(session, region.base_x + session.cur_x - previous.base_x,
                 region.base_z + session.cur_z - previous.base_z, session.cur_level)
    get_region_manager().free(previous)
    send_we_zone_block(session, packets)
    return region


def _send_fitted_deck_changes(session, region, previous, fitted):
    from api.sailing.boat_scene import instance_coord, send_we_zone_block
    from net.zone_codecs import build_loc_add_change, loc_del, partial_header

    before = {(loc.x, loc.z, loc.level, loc.shape): loc for loc in previous.deck_locs}
    after = {(loc.x, loc.z, loc.level, loc.shape): loc for loc in fitted.deck_locs}
    packets = []
    for key in dict.fromkeys((*before, *after)):
        old, new = before.get(key), after.get(key)
        if old == new:
            continue
        loc = new if new is not None else old
        x, z = instance_coord(fitted, region, loc.x, loc.z)
        flags = OPFLAGS_SHIPYARD_HELM if (loc.x, loc.z) == fitted.helm_tile and loc.level == 1 else loc.op_flags
        packets.append((*partial_header(region.base_x, region.base_z, x, z, loc.level), "WE_ZONE_HDR(part swap)"))
        if new is None:
            packets.append((*loc_del(x, z, loc.shape, loc.rotation), f"WE_LOC_DEL({loc.loc_id}@{x},{z})"))
        else:
            packets.append((*build_loc_add_change(loc.loc_id, x, z, loc.shape, loc.rotation, op_flags=flags),
                            f"WE_LOC_ADD({loc.loc_id}@{x},{z})"))
    if packets:
        send_we_zone_block(session, packets)


def _refresh_hull_keel_steering(session, fitted, slot, parts, server):
    stats = fitted_hull_keel(server.sailing_hull_keel_definitions, session.varps, fitted.key, slot)
    steering_tier, steering = fitted_part(parts, session.varps, slot, "steering")
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HULL, stats.hull_tier)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_KEEL, stats.keel_tier)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HELM, steering_tier)
    _set_varbit(session, VB_SIDEPANEL_RAPID_RESISTANCE, steering.rapid_resistance)
    _set_varbit(session, VB_SIDEPANEL_HP_MAX, stats.hitpoints)
    _set_varbit(session, VB_SIDEPANEL_HP, stats.hitpoints)
    _set_varbit(session, VB_SIDEPANEL_BASESPEED, stats.base_speed)
    _set_varbit(session, VB_SIDEPANEL_SPEEDCAP, stats.speed_cap)
    _set_varp(session, VP_SIDEPANEL_BOAT_ARMOUR, stats.armour)
    sync_cosmetic_sidepanel(session.varps, parts, slot)
    _flush_varps(session)


def _refresh_mast_preview(session, region, boat_type, tier, mast):
    from api.sailing.boat_scene import instance_coord, send_we_zone_block
    from net.zone_codecs import build_loc_add_change, partial_header

    sail = boat_type.sail
    packets = []
    for tile, loc_id in ((sail.wood_tile, mast.mast_loc_id), (sail.linen_tile, sail.linen_loc_id)):
        x, z = instance_coord(boat_type, region, *tile)
        packets.append((*partial_header(region.base_x, region.base_z, x, z, 1), "WE_ZONE_HDR(sail swap)"))
        packets.append((*build_loc_add_change(loc_id, x, z, 10, 0, op_flags=OPFLAGS_SHIPYARD_SAIL),
                        f"WE_LOC_ADD({loc_id}@{x},{z})"))
    send_we_zone_block(session, packets)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_SAIL, tier)
    _set_varbit(session, VB_SIDEPANEL_BOOST_DURATION, mast.boost_ticks)
    _set_varbit(session, VB_SIDEPANEL_ACCELERATION, mast.acceleration)
    _flush_varps(session)


def _facility_build_close(session):
    """T+0: close the 939 modal, play build anim + sound.
    Capture: build_hook_location.txt tick 490."""
    from api.player_output.ui_api import close_modals
    from api.player_output.output import _synth_sound

    _set_varbit(session, VB_CUST_TYPE, 0)
    _set_varbit(session, VB_CUST_HOTSPOT_ID, 0)
    _set_varbit(session, VB_CUST_BOAT_SLOT, 0)
    _set_varp(session, VP_CUST_BOAT, -1)
    _flush_varps(session)

    session.player_info_state.set_sequence(SEQ_BUILD)
    close_modals(session)
    _synth_sound(session, SYNTH_BUILD)


# Facility rotation by subtype (facility_subtype from dump.dbrow).
# Four categories, each verified in-game.
_OUTBOARD_SUBTYPES = frozenset({1, 4, 10, 11})
#  1 = salvaging hook
#  4 = cannon
# 10 = trawling net
_FORE_SUBTYPES = frozenset({8})
#  8 = wind/gale catcher
_AFT_SUBTYPES = frozenset({14})
# 14 = anchor


def _facility_rotation(hs_def, facility):
    """Return the loc rotation for a built facility.

    Uses hs_def.facing (int1 from dump.dbrow) — NOT hs_def.rotation
    (which is always 1 for placeholder rendering).

    Four categories:
      outboard → hs_def.facing          (away from boat center)
      fore     → 0                      (south/bow, constant)
      aft      → 2                      (north/stern, constant)
      inboard  → (4 - hs_def.facing) % 4 (toward boat center)
    """
    if facility.subtype in _OUTBOARD_SUBTYPES:
        return hs_def.facing
    if facility.subtype in _FORE_SUBTYPES:
        return 0
    if facility.subtype in _AFT_SUBTYPES:
        return 2
    return (4 - hs_def.facing) % 4


def _fit_cargo_after_facility_change(session, server, boat_type, boat_slot, hotspot, option_value):
    definitions = server.sailing_facility_definitions
    before = cargo_capacity_of(definitions, session.varps, boat_type.key, boat_slot)
    after = cargo_capacity_of(definitions, session.varps, boat_type.key, boat_slot,
                              replacement=(hotspot, option_value))
    if after >= before:
        return True
    cargo = get_inv(session, INV_CARGO_HOLD[boat_slot])
    if fit_cargo_into(cargo, after):
        return True
    mes(session, "You'll need to empty your cargo hold first.")
    _set_varbit(session, VB_BUSY, 0)
    _flush_varps(session)
    return False


def _facility_build_commit(session, edit, option_index, facility, server):
    """T+1: consume materials, set facility state, WE zone update,
    sidepanel refresh, clear busy.
    Capture: build_hook_location.txt tick 491."""
    from content.skills.sailing.sailing_defs import (
        hotspot_varbit, boat_slot_varbit, _SLOT_FACILITIES_UNALT,
    )
    from api.sailing.boat_scene import (
        send_we_zone_block as _send_we_zone_block,
        instance_coord as _instance_coord,
    )
    from net.zone_codecs import partial_header, build_loc_add_change

    if not _facility_edit_current(session, edit):
        return
    boat_type, boat_slot, hotspot, region = edit.model, edit.slot, edit.index, edit.region
    if (edit.original_value == option_index + 1
            or server.sailing_facility_definitions.get_facility(boat_type.key, hotspot, option_index) != facility):
        _set_varbit(session, VB_BUSY, 0)
        _flush_varps(session)
        return

    inv = get_inv(session, INV_INVENTORY)
    facility_value = option_index + 1
    requirements = facility.build_requirements
    refusal = _build_requirement_refusal(session, requirements, inv, "You don't have the required materials.")
    if refusal:
        mes(session, refusal)
        _set_varbit(session, VB_BUSY, 0)
        _flush_varps(session)
        return
    if not _fit_cargo_after_facility_change(session, server, boat_type, boat_slot, hotspot, facility_value):
        return
    for obj_id, count in requirements.material_totals():
        inv_remove(inv, obj_id, count)
    inv_send(session, inv)

    vb_state = hotspot_varbit(boat_slot, hotspot)

    # Clear old facility collision if replacing
    old_fv = session.varps.get_varbit(vb_state)
    if old_fv > 0:
        old_fac = server.sailing_facility_definitions.get_facility(boat_type.key, hotspot, old_fv - 1)
        if old_fac is not None:
            old_hs = None
            for h in boat_type.hotspots:
                if h.index == hotspot:
                    old_hs = h
                    break
            if old_hs is not None:
                old_rot = _facility_rotation(old_hs, old_fac)
                hx_c, hz_c = _instance_coord(boat_type, region,
                                             old_hs.x, old_hs.z)
                from api.sailing.boat_scene import toggle_facility_collision
                toggle_facility_collision(
                    session, old_fac.loc_id, hx_c, hz_c,
                    old_hs.level, old_rot, add=False)

    _set_varbit(session, vb_state, facility_value)

    vb_unalt = boat_slot_varbit(boat_slot, _SLOT_FACILITIES_UNALT)
    _set_varbit(session, vb_unalt, 0)

    sp_vb = _sidepanel_hotspot_varbit(hotspot)
    if sp_vb is not None:
        _set_varbit(session, sp_vb, facility_value)

    _set_varbit(session, VB_BUSY, 0)
    _flush_varps(session)

    hs_def = None
    for h in boat_type.hotspots:
        if h.index == hotspot:
            hs_def = h
            break
    if hs_def is None:
        return

    hx, hz = _instance_coord(boat_type, region, hs_def.x, hs_def.z)
    zone_hdr = partial_header(region.base_x, region.base_z,
                                     hx, hz, hs_def.level)
    # Build capture shows 3 LOC_ADDs — all use facility loc_id:
    #   1. at placeholder rotation  → clears the shape+angle slot
    #   2. at facility rotation     → places facility correctly
    #   3. at facility rotation     → with opflags=0b10000 (op5 only)
    fac_rot = _facility_rotation(hs_def, facility)
    loc_clear = build_loc_add_change(facility.loc_id, hx, hz, 10,
                                     hs_def.rotation)
    loc_place = build_loc_add_change(facility.loc_id, hx, hz, 10, fac_rot)
    loc_ops = build_loc_add_change(facility.loc_id, hx, hz, 10, fac_rot,
                                   op_flags=0b10000)

    _send_we_zone_block(session, [
        (*zone_hdr,
         f"WE_ZONE_HDR(facility@{hx},{hz})"),
        (*loc_clear,
         f"WE_LOC_ADD({facility.loc_id}@{hx},{hz} clear@rot={hs_def.rotation})"),
        (*loc_place,
         f"WE_LOC_ADD({facility.loc_id}@{hx},{hz} place@fac_rot={fac_rot})"),
        (*loc_ops,
         f"WE_LOC_ADD({facility.loc_id}@{hx},{hz} ops=0b10000@fac_rot={fac_rot})"),
    ])

    # Stamp new facility collision
    from api.sailing.boat_scene import toggle_facility_collision
    toggle_facility_collision(
        session, facility.loc_id, hx, hz,
        hs_def.level, fac_rot, add=True)

    from api.player_output.ui_api import run_client_script
    run_client_script(session, CS2_SCRIPT8776)

    ev_end = boat_type.stats.get("sidepanel_events_end", 16)
    from api.player_output.interfaces import IfEvent
    _if_setevents(session, *COMP_SIDEPANEL_SWITCH_BUTTON,
                  0, 12, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_FACILITIES_CLICKLAYER,
                  0, ev_end, IfEvent.Op1, IfEvent.Op2,
                  IfEvent.Op3, IfEvent.Op4)
    _if_setevents(session, *COMP_SIDEPANEL_FACILITIES_NPC_TARGET,
                  0, ev_end, IfEvent.TgtNpc)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER,
                  0, ev_end, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_ASSIGN_BACK,
                  0, 11, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER,
                  0, 1, IfEvent.TgtPlayer)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_RADIO_BUTTONS,
                  0, 3, IfEvent.Op1)

    logger.info(f"[{session.username}] SHIPYARD: built {facility.name} "
                f"(loc={facility.loc_id}) at hotspot {hotspot} "
                f"slot={boat_slot} value={facility_value}")


def _sidepanel_hotspot_varbit(hotspot):
    """Map hotspot index (0–12) to VB_SIDEPANEL_HOTSPOT varbits.
    19156–19166 = hotspots 0–10, 20185/20186 = hotspots 11–12."""
    if 0 <= hotspot <= 10:
        return 19156 + hotspot
    if hotspot == 11:
        return 20185
    if hotspot == 12:
        return 20186
    return None


# ═══════════════════════════════════════════════════════════════════
# FACILITY OP5 — Modify / Remove / Replace
# ═══════════════════════════════════════════════════════════════════

def _handle_facility_op5(session, info, server):
    """OPLOC5 on a built facility loc.  Opens the modify chatmenu:
    'Completely remove it | Replace it | Do nothing.'
    Capture: options_replace_it.txt tick 621, options_remove_it.txt tick 691."""
    if not getattr(session, "_shipyard_active", False):
        return

    boat_type = getattr(session, "_shipyard_boat_type", None)
    boat_slot = getattr(session, "_shipyard_boat_slot", 1)
    if boat_type is None or not owns_slot(session, boat_slot):
        return

    # Identify which hotspot was clicked by matching the loc_id against
    # what the facility varbits say is built at each hotspot.
    from content.skills.sailing.sailing_defs import hotspot_varbit

    loc_id = info.get("id") if isinstance(info, dict) else getattr(info, "id", None)

    clicked_hotspot = None
    for hs in boat_type.hotspots:
        vb_state = hotspot_varbit(boat_slot, hs.index)
        fv = session.varps.get_varbit(vb_state)
        if fv > 0:
            fac = server.sailing_facility_definitions.get_facility(boat_type.key, hs.index, fv - 1)
            if fac is not None and fac.loc_id == loc_id:
                clicked_hotspot = hs.index
                break

    if clicked_hotspot is None:
        return
    edit = _capture_facility_edit(session, boat_type, boat_slot, clicked_hotspot)
    if edit is None:
        return

    from api.player_output.dialogs import choice_dialog

    def _on_modify_choice(pick):
        if not _facility_edit_current(session, edit):
            return
        if pick == 1:
            # "Completely remove it" — confirmation dialog
            _confirm_remove(session, edit, server)
        elif pick == 2:
            # "Replace it" — open IF 939 focused on this hotspot
            _open_customisation(session, boat_type, boat_slot, clicked_hotspot, 1,
                                server.sailing_facility_definitions)
        # pick == 3 "Do nothing" — just dismiss

    choice_dialog(session,
                  "How would you like to modify this facility?",
                  ["Completely remove it.", "Replace it.", "Do nothing."],
                  _on_modify_choice)

    def _set_busy(s):
        if _facility_edit_current(s, edit):
            _set_varbit(s, VB_BUSY, 1)
            _flush_varps(s)
    queue_action(session, 1, _set_busy)


def _confirm_remove(session, edit, server):
    """'Completely remove it' — second confirmation dialog.
    Capture: options_remove_it.txt tick 695."""
    from api.player_output.dialogs import choice_dialog

    def _on_confirm(pick):
        if pick == 1:
            # "Yes" — perform removal
            _do_remove(session, edit, server)
        # pick == 2 "No" — dismiss

    choice_dialog(session,
                  "Really remove it?",
                  ["Yes.", "No."],
                  _on_confirm)


def _do_remove(session, edit, server):
    """Execute facility removal.  Capture: options_remove_it.txt ticks 698–699.
    T+0: anim + synth + close chat.  T+1: varbits + zone update."""
    from api.player_output.output import _synth_sound

    if not _facility_edit_current(session, edit):
        return

    # T+0: anim + sound (chatmenu already closed by dialog system's
    # handle_resume_pausebutton before this callback fires)
    session.player_info_state.set_sequence(SEQ_REMOVE)
    _synth_sound(session, SYNTH_REMOVE)

    # T+1: commit the removal
    queue_action(session, 1,
                 lambda s: _facility_remove_commit(
                     s, edit, server))


def _facility_remove_commit(session, edit, server):
    """T+1: clear varbit, zone update to restore placeholder, sidepanel
    refresh, busy clear.  Capture: options_remove_it.txt tick 699."""
    from content.skills.sailing.sailing_defs import hotspot_varbit
    from api.sailing.boat_scene import (
        send_we_zone_block as _send_we_zone_block,
        instance_coord as _instance_coord,
    )
    from net.zone_codecs import partial_header, build_loc_add_change

    if not _facility_edit_current(session, edit):
        return
    boat_type, boat_slot, hotspot, region = edit.model, edit.slot, edit.index, edit.region

    if not _fit_cargo_after_facility_change(session, server, boat_type, boat_slot, hotspot, 0):
        return

    # Clear old facility collision before clearing state
    vb_state = hotspot_varbit(boat_slot, hotspot)
    old_fv = session.varps.get_varbit(vb_state)
    if old_fv > 0:
        old_fac = server.sailing_facility_definitions.get_facility(boat_type.key, hotspot, old_fv - 1)
        if old_fac is not None:
            old_hs = None
            for h in boat_type.hotspots:
                if h.index == hotspot:
                    old_hs = h
                    break
            if old_hs is not None:
                old_rot = _facility_rotation(old_hs, old_fac)
                hx_c, hz_c = _instance_coord(boat_type, region,
                                             old_hs.x, old_hs.z)
                from api.sailing.boat_scene import toggle_facility_collision
                toggle_facility_collision(
                    session, old_fac.loc_id, hx_c, hz_c,
                    old_hs.level, old_rot, add=False)

    # Clear facility state varbit
    _set_varbit(session, vb_state, 0)

    # Clear sidepanel hotspot varbit
    sp_vb = _sidepanel_hotspot_varbit(hotspot)
    if sp_vb is not None:
        _set_varbit(session, sp_vb, 0)

    _set_varbit(session, VB_BUSY, 0)
    _flush_varps(session)

    # Restore placeholder loc — capture shows TWO loc_adds:
    #   1. placeholder with opflags=0b10000 (clears facility's op state)
    #   2. placeholder with default opflags (restores op1 "Build")
    hs_def = None
    for h in boat_type.hotspots:
        if h.index == hotspot:
            hs_def = h
            break
    if hs_def is None:
        return

    hx, hz = _instance_coord(boat_type, region, hs_def.x, hs_def.z)
    zone_hdr = partial_header(region.base_x, region.base_z,
                                     hx, hz, hs_def.level)
    loc_clear = build_loc_add_change(hs_def.loc_id, hx, hz, 10, hs_def.rotation,
                                     op_flags=0b10000)
    loc_restore = build_loc_add_change(hs_def.loc_id, hx, hz, 10,
                                       hs_def.rotation)

    _send_we_zone_block(session, [
        (*zone_hdr,
         f"WE_ZONE_HDR(remove@{hx},{hz})"),
        (*loc_clear,
         f"WE_LOC_ADD({hs_def.loc_id}@{hx},{hz} clear)"),
        (*loc_restore,
         f"WE_LOC_ADD({hs_def.loc_id}@{hx},{hz} restore)"),
    ])

    # Sidepanel refresh (capture tick 699)
    from api.player_output.ui_api import run_client_script
    run_client_script(session, CS2_SCRIPT8776,
                      session.username or "", 1, "", 1)

    ev_end = boat_type.stats.get("sidepanel_events_end", 40)
    from api.player_output.interfaces import IfEvent
    _if_setevents(session, *COMP_SIDEPANEL_SWITCH_BUTTON,
                  0, 12, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_FACILITIES_CLICKLAYER,
                  0, ev_end, IfEvent.Op1, IfEvent.Op2,
                  IfEvent.Op3, IfEvent.Op4)
    _if_setevents(session, *COMP_SIDEPANEL_FACILITIES_NPC_TARGET,
                  0, ev_end, IfEvent.TgtNpc)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER,
                  0, ev_end, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_ASSIGN_BACK,
                  0, 11, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER,
                  0, 1, IfEvent.TgtPlayer)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_RADIO_BUTTONS,
                  0, 3, IfEvent.Op1)

    combat_level = getattr(session, "combat_level", 3)
    run_client_script(session, CS2_PVP_COMBAT_RANGE, combat_level)
    from api.player_output.ui_api import if_set_text
    if_set_text(session, COMP_COMBAT_CATEGORY, "Category: Unarmed")

    logger.info(f"[{session.username}] SHIPYARD: removed facility at "
                f"hotspot {hotspot} (slot={boat_slot})")


# ═══════════════════════════════════════════════════════════════════
# OMNISHOP — boat purchase (OPNPC3 on shipwright)
# ═══════════════════════════════════════════════════════════════════

def _handle_shipwright_buy(session, info, server, npc=None):
    """OPNPC3 on a shipwright NPC — open the omnishop boat purchase UI.

    Rev-239 flow (verified against osrs-dumps CS2 scripts):
      1. CS2 917 background + IF_OPENSUB 819 (main) + 806 (side)
      2. CS2 7140 omnishop_main_init(dbrow, inv, dbrow)
      3. CS2 7246 omnishop_side_init(dbrow)
      4. IF_SETEVENTS on rev-239 component IDs (NOT live-capture IDs)
      5. No IF_SCRIPT_TRIGGER — trigger components don't exist in rev-239

    Script 9772 does NOT exist in rev-239 (max CS2 ID = 9714).
    Info text is delivered via RUNCLIENTSCRIPT 7146 instead.
    """
    db = DBROW_SAILING_BOAT_SHOP

    # Reset the previous selection before the client runs the init scripts.
    _set_varp(session, VP_OMNISHOP_SELECTED_ID, -1)
    _flush_varps(session)

    # Open omnishop modal pair (CS2 917 background + both subs)
    if_open_main_side_pair(session, IF_OMNISHOP_MAIN, IF_OMNISHOP_SIDE,
                           colour=-1, transparency=-3)
    session._boat_shop_stock = server.sailing_boat_stock
    session._boat_shop_open = True

    # Init scripts
    run_client_script(session, CS2_OMNISHOP_MAIN_INIT, db, -1, db)
    run_client_script(session, CS2_OMNISHOP_SIDE_INIT, db)

    # IF_SETEVENTS — rev-239 component IDs
    # List: ops 1-6 + 10 (Select, Buy-1/5/10/50, Examine), end=36 (3 items × 12 children)
    _if_setevents(session, IF_OMNISHOP_MAIN, COMP_OMNISHOP_LIST, 0, len(_boat_stock(session)) * 12,
                  IfEvent.Op1, IfEvent.Op2, IfEvent.Op3,
                  IfEvent.Op4, IfEvent.Op5, IfEvent.Op6,
                  IfEvent.Op10)

    # Side items
    _if_setevents(session, IF_OMNISHOP_SIDE, COMP_SIDE_ITEMS, 0, 28,
                  IfEvent.Op1, IfEvent.Op2, IfEvent.Op3,
                  IfEvent.Op4, IfEvent.Op5, IfEvent.Op6,
                  IfEvent.Op10, IfEvent.Depth1, IfEvent.DragTarget)

    # Side info layer
    _if_setevents(session, IF_OMNISHOP_SIDE, COMP_SIDE_INFO_LAYER, 0, 0,
                  IfEvent.Op1)

    # Dropdown filter
    _if_setevents(session, IF_OMNISHOP_MAIN, COMP_OMNISHOP_DROPDOWN, 0, 8,
                  IfEvent.Op1)

    _flush_varps(session)
    logger.info(f"[{session.username}] Omnishop opened (shipwright buy)")


def _omnishop_send_info(session, stock_index):
    """Send item info text via RUNCLIENTSCRIPT 7146.

    Script 7146 = [clientscript,omnishop_main_info_setup]:
      params: dbrow, inv, stock_count, int, int, int, string, boolean
    The proc uses stock_count for "N in stock" and button visibility.
    Pass -1 for unlimited stock.
    """
    if stock_index < 0 or stock_index >= len(_boat_stock(session)):
        return
    desc = _boat_stock_description(_boat_stock(session)[stock_index])
    run_client_script(session, CS2_OMNISHOP_INFO_SETUP,
                      DBROW_SAILING_BOAT_SHOP,  # dbrow
                      -1,                        # inv (null)
                      1,                         # stock count (1 → only Buy button)
                      0, 0, -1,                  # int3, int4, int5 (unused)
                      desc,                      # description text
                      0)                         # boolean (don't reset scroll)


def _boat_shop_is_open(session):
    interfaces = getattr(session, "open_modal_ifaces", ()) or ()
    return (getattr(session, "_boat_shop_open", False)
            and IF_OMNISHOP_MAIN in interfaces and IF_OMNISHOP_SIDE in interfaces)


def _handle_omnishop_list_click(session, op=1, sub=-1, **kw):
    """IF_BUTTONX on omnishop_main:list (819:34).

    Each stock item uses 12 child components (from CS2 list_item_setup:
    $int5 = calc($int0 * 12)).  sub // 12 = stock index.

    Ops (from cc_setop in list_item_setup):
      1 = Select   → set varp + send info
      2 = Buy-1    → attempt purchase of 1
      3 = Buy-5    → attempt purchase of 5
      4 = Buy-10   → attempt purchase of 10
      5 = Buy-50   → attempt purchase of 50
      10 = Examine → game message with description
    """
    if not _boat_shop_is_open(session):
        return
    stock_index = sub // 12 if sub >= 0 else -1
    if stock_index < 0 or stock_index >= len(_boat_stock(session)):
        return

    if op == 1:
        # Select: update varp and send info text
        _set_varp(session, VP_OMNISHOP_SELECTED_ID, stock_index)
        _flush_varps(session)
        _omnishop_send_info(session, stock_index)
    elif op == 10:
        # Examine
        desc = _boat_stock_description(_boat_stock(session)[stock_index])
        plain = desc.replace("<br>", " ").replace("<br><br>", " ")
        mes(session, plain)
    elif 2 <= op <= 5:
        # Direct buy from list (Buy-1/5/10/50)
        # Boats are one-at-a-time, but handle the op correctly
        _omnishop_try_buy(session, stock_index)


def _handle_omnishop_buy_button(session, button_child, op=1, sub=-1, **kw):
    """IF_BUTTONX on omnishop_main:button_1..4 (819:22..25).

    All buy buttons fire Op1. The selected stock item is in VP 3869.
    button_child identifies the quantity:
      22 (button_1) = Buy-1
      23 (button_2) = Buy-5
      24 (button_3) = Buy-10
      25 (button_4) = Buy-50
    Boats are single-purchase items, so quantity doesn't matter —
    we just process one purchase.
    """
    if op != 1 or not _boat_shop_is_open(session):
        return
    stock_index = session.varps.get_varp(VP_OMNISHOP_SELECTED_ID)
    if stock_index < 0 or stock_index >= len(_boat_stock(session)):
        mes(session, "Please select an item first.")
        return
    _omnishop_try_buy(session, stock_index)


def _omnishop_try_buy(session, stock_index):
    """Validate and process a boat purchase."""
    if not _boat_shop_is_open(session) or not 0 <= stock_index < len(_boat_stock(session)):
        return

    entry = _boat_stock(session)[stock_index]
    type_id, level_req, cost = entry.type_id, entry.level_required, entry.cost

    # Check sailing level
    stats = getattr(session, "stats", None)
    sailing_level = stats[STAT_SAILING][0] if stats and STAT_SAILING in stats else 1
    if sailing_level < level_req:
        mes(session, f"You need a Sailing level of {level_req} to purchase this boat.")
        return

    # Count every occupied slot, including sparse/restored ownership, then
    # fill the first gap without overwriting an existing boat.
    max_allowed = _max_boats(sailing_level)
    free_slot = plan_owned_slot(
        (session.varps.get_varbit(vb) for vb in _BOAT_OWNED_VBS), max_allowed)
    if free_slot is SlotRefusal.LIMIT:
        mes(session,
            f"You can only have a maximum of {_num_word(max_allowed)} "
            f"boat{'s' if max_allowed != 1 else ''} at your Sailing level.")
        return
    if free_slot is SlotRefusal.FULL:
        mes(session, "You have no free boat slots available.")
        return
    data_slot = free_slot + 1  # 1-indexed for boat_slot_varbit

    # Check cost (coins)
    if cost > 0:
        backpack = get_inv(session, INV_INVENTORY)
        if inv_count(backpack, OBJ_COINS) < cost:
            mes(session, "You don't have enough coins.")
            return
        inv_remove(backpack, OBJ_COINS, cost)
        inv_send(session, backpack, force_full=False)

    # Grant the boat — type_id is the small enum (0=raft, 1=skiff, 2=sloop),
    # NOT the dbrow.  CS2 sailing_boat_get_type reads this value and
    # looks it up via db_find(sailing_boat:type_id, value).
    _set_varbit(session, _BOAT_OWNED_VBS[free_slot], 1)
    _set_varbit(session, _BOAT_TYPE_VBS[free_slot], type_id)

    # Pre-built facilities (e.g. skiff's cargo hold at hotspot 6).
    # Set the per-slot hotspot varbit so it persists across sessions.
    from content.skills.sailing.sailing_defs import (
        resolve_boat_type, hotspot_varbit, VB_SIDEPANEL_HOTSPOT0,
    )
    _type_key = {0: "raft", 1: "skiff", 2: "sloop"}.get(type_id)
    bt = resolve_boat_type(_type_key) if _type_key else None
    if bt is not None:
        bt_stats = bt.stats
        prebuilt_val = bt_stats.get("hotspot_val", 0)
        if prebuilt_val > 0:
            prebuilt_vb = bt_stats["hotspot_vb"]
            # Compute hotspot index from sidepanel varbit ID
            hs_index = prebuilt_vb - VB_SIDEPANEL_HOTSPOT0
            if 0 <= hs_index <= 10:
                vb_slot = hotspot_varbit(data_slot, hs_index)
                _set_varbit(session, vb_slot, prebuilt_val)

    _flush_varps(session)

    boat_names = {0: "raft", 1: "skiff", 2: "sloop"}
    name = boat_names.get(type_id, "boat")
    mes(session,
        f"You have purchased a {name}! It has been added to boat slot "
        f"{data_slot}.")
    logger.info(f"[{session.username}] Bought {name} (slot {data_slot}, "
                f"type_id {type_id})")


def _handle_omnishop_close(session, **kw):
    """IF_CLOSE for omnishop (IF 819).

    Clean up omnishop varps so the next open starts fresh.
    The init script (7140) checks omnishop_lastshop != current shop
    to decide whether to reset selection — but we clean up anyway
    to be safe.
    """
    session._boat_shop_open = False
    session._boat_shop_stock = ()
    _set_varp(session, VP_OMNISHOP_SELECTED_ID, -1)
    _set_varp(session, VP_OMNISHOP_SELECTED_SIDE, -1)
    _flush_varps(session)
    logger.debug(f"[{session.username}] Omnishop closed")


def _num_word(n):
    """Small integer → English word for game messages."""
    return {1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}.get(n, str(n))


# ═══════════════════════════════════════════════════════════════════
# SHIPYARD MANAGER — shop (OPNPC3) + repair (OPNPC4)
# ═══════════════════════════════════════════════════════════════════

def _handle_manager_shop(session, info, server):
    """OPNPC3 on shipyard_manager — open Seb's Shipyard Supplies.

    Capture (repair_boat.txt tick 336): standard shop interface
    (IF 300 main + IF 301 side) with shipyard_shop (inv 969).
    """
    # Send shop inventory (create/populate if needed)
    shop_inv = get_inv(session, INV_SHIPYARD_SHOP)
    if not any(slot is not None for slot in shop_inv.slots):
        for i, (obj_id, count) in enumerate(SHOP_STOCK):
            shop_inv.slots[i] = (obj_id, count)
            shop_inv.modified.add(i)
    inv_send(session, shop_inv, force_full=True)

    # Send backpack
    backpack = get_inv(session, INV_INVENTORY)
    inv_send(session, backpack, force_full=True)

    # Open shop interfaces (main + side)
    run_client_script(session, CS2_MAINMODAL_BG, -1, -1)
    if_open_main_modal(session, IF_SHOPMAIN)
    from api.player_output.ui_api import if_open_side
    if_open_side(session, IF_SHOPSIDE)

    # Shop init: shop_main_init(inv, name, obj, tab, ironman)
    run_client_script(session, CS2_SHOP_MAIN_INIT,
                      INV_SHIPYARD_SHOP, SHOP_NAME, -1, 0, 1)

    # Shop item events: start=1, end=5, OP1-OP6 + OP10
    _if_setevents(session, *COMP_SHOP_ITEMS, 1, 5,
                  IfEvent.Op1, IfEvent.Op2, IfEvent.Op3,
                  IfEvent.Op4, IfEvent.Op5, IfEvent.Op6,
                  IfEvent.Op10)

    # Shopside (player inventory) init
    # interface_inv_init(comp, inv, cols, rows, pad, dragTarget,
    #                    op1..op5 labels)
    run_client_script(session, CS2_INV_INIT,
                      (COMP_SHOPSIDE_ITEMS[0] << 16)
                      | COMP_SHOPSIDE_ITEMS[1],
                      INV_INVENTORY, 4, 7, 0,
                      0xFFFFFFFF,  # -1:-1 packed = no drag target
                      "Value<col=ff9040>",
                      "Sell 1<col=ff9040>",
                      "Sell 5<col=ff9040>",
                      "Sell 10<col=ff9040>",
                      "Sell 50<col=ff9040>")

    # Shopside item events: start=0, end=27, OP1-OP5 + OP10
    _if_setevents(session, *COMP_SHOPSIDE_ITEMS, 0, 27,
                  IfEvent.Op1, IfEvent.Op2, IfEvent.Op3,
                  IfEvent.Op4, IfEvent.Op5, IfEvent.Op10)

    logger.info(f"[{session.username}] SHIPYARD: shop opened")


def _repair_selection_current(session, region, boat_type, boat_slot):
    return (region is not None and boat_type is not None
            and getattr(session, "_shipyard_active", False)
            and getattr(session, "_shipyard_region", None) is region
            and getattr(session, "_shipyard_boat_type", None) is boat_type
            and getattr(session, "_shipyard_boat_slot", None) == boat_slot
            and owns_slot(session, boat_slot))


def _handle_manager_repair(session, info, server):
    """OPNPC4 on shipyard_manager — repair boat dialog.

    Capture (repair_boat.txt tick 355): multi-choice dialog
    "Have your boat repaired for 500 coins?" with three options.
    On Yes: deduct coins, restore HP, fade, message.
    """
    boat_type = getattr(session, "_shipyard_boat_type", None)
    boat_slot = getattr(session, "_shipyard_boat_slot", None)
    region = getattr(session, "_shipyard_region", None)
    if not _repair_selection_current(session, region, boat_type, boat_slot):
        return

    current_hp = session.varps.get_varbit(stored_boat_hp_varbit(boat_slot))
    max_hp = fitted_hull_keel(server.sailing_hull_keel_definitions, session.varps,
                              boat_type.key, boat_slot).hitpoints

    # Already full HP?
    if current_hp >= max_hp:
        mes(session, "Your boat doesn't need repairs.")
        return

    # Multi-choice dialog
    from api.player_output.dialogs import choice_dialog
    choice_dialog(session,
                  "Have your boat repaired for 500 coins?",
                  ["Yes.", "Yes, and don't ask again.", "No."],
                  lambda choice: _repair_callback(session, choice, region, boat_type, boat_slot, server))


def _repair_callback(session, choice, region, boat_type, boat_slot, server):
    """Dialog callback for the repair choice."""
    if choice not in (1, 2):
        return

    from api.player_output.ui_api import mes, _open_sub, SUB_OVERLAY
    from api.player_output.output import _synth_sound

    if not _repair_selection_current(session, region, boat_type, boat_slot):
        return

    hp_varbit = stored_boat_hp_varbit(boat_slot)
    max_hp = fitted_hull_keel(server.sailing_hull_keel_definitions, session.varps,
                              boat_type.key, boat_slot).hitpoints
    if session.varps.get_varbit(hp_varbit) >= max_hp:
        mes(session, "Your boat doesn't need repairs.")
        return

    # Check coins
    backpack = get_inv(session, INV_INVENTORY)
    if inv_count(backpack, OBJ_COINS) < REPAIR_COST:
        mes(session, "You don't have enough coins.")
        return

    # Deduct coins
    inv_remove(backpack, OBJ_COINS, REPAIR_COST)
    inv_send(session, backpack)

    # Track coins lost
    old_lost = session.varps.get_varp(VP_TRACKING_COINS_LOST)
    _set_varp(session, VP_TRACKING_COINS_LOST, old_lost + REPAIR_COST)

    # Restore boat HP
    _set_varbit(session, hp_varbit, max_hp)
    _set_varbit(session, VB_SIDEPANEL_HP, max_hp)
    _flush_varps(session)

    # Message + fade to black
    mes(session, "Some workers make repairs to your boat.")
    _if_settext(session, *COMP_FADE_MESSAGE, "")
    _open_sub(session, IF_FADE_OVERLAY, *SLOT_OVERLAY_ATMO,
              SUB_OVERLAY, "fade_overlay")
    run_client_script(session, CS2_FADE_OVERLAY, 0, 255, 0, 0, 15)
    _if_sethide(session, *COMP_HPBAR_HP, True)
    run_client_script(session, CS2_CC_DELETEALL,
                      (COMP_HPBAR_CONTAINER[0] << 16)
                      | COMP_HPBAR_CONTAINER[1])

    # Repair sounds
    _synth_sound(session, SYNTH_REPAIR_1)
    _synth_sound(session, SYNTH_REPAIR_2, delay=SYNTH_REPAIR_2_DELAY)

    # Fade back + second message after 3 ticks
    def _repair_reveal(s):
        if not _repair_selection_current(s, region, boat_type, boat_slot):
            return
        from api.player_output.ui_api import mes as _mes, _open_sub as _os
        _if_settext(s, *COMP_FADE_MESSAGE, "")
        _os(s, IF_FADE_OVERLAY, *SLOT_OVERLAY_ATMO,
            SUB_OVERLAY, "fade_overlay")
        run_client_script(s, CS2_FADE_OVERLAY, 0, 0, 0, 255, 15)
        _if_sethide(s, *COMP_HPBAR_HP, True)
        run_client_script(s, CS2_CC_DELETEALL,
                          (COMP_HPBAR_CONTAINER[0] << 16)
                          | COMP_HPBAR_CONTAINER[1])
        _mes(s, "Some workers make repairs to your boat.")

    queue_action(session, 3, _repair_reveal)

    logger.info(f"[{session.username}] SHIPYARD: boat repaired, "
                f"HP→{max_hp}, cost {REPAIR_COST}gp")



# ═══════════════════════════════════════════════════════════════════
# GANGPLANK — OPLOC1 on sailing_gangplank_shipyard (59719)
#
# Bidirectional (captures: board_boat_for_customising.txt tick 162,
# leave_boat.txt ticks 590-592). The SAME loc boards and disembarks;
# direction = the boarded_boat varbit.
#
# Board (dock -> deck): boarding varbits + teleport into the Phase-1
#   instance + wide sidepanel events + sailing camera. NO new WE, no
#   REBUILD, no entity section, no fade — the WE placed at shipyard
#   entry already carries the built scene.
# Disembark (deck -> dock): instant teleport back (no fade), varbit
#   teardown next tick with the helm inactive anim in a one-shot
#   entity context, sidepanel narrowed to preview mode, camera reset.
# ═══════════════════════════════════════════════════════════════════

def _handle_shipyard_gangplank(session, info, server):
    """OPLOC1 on the shipyard gangplank — board or disembark the
    display boat depending on current aboard state."""
    if not getattr(session, "_shipyard_active", False):
        return
    if session.varps.get_varbit(VB_BOARDED_BOAT):
        _shipyard_disembark_tick0(session, info)
    else:
        _shipyard_board_tick0(session, server)


def _shipyard_board_tick0(session, server):
    """Board tick — capture tick 162: varbits, teleport, CS2, wide
    events, camera. Everything on ONE tick."""
    boat_type = getattr(session, "_shipyard_boat_type", None)
    region = getattr(session, "_shipyard_region", None)
    if boat_type is None or region is None:
        logger.warning(f"[{session.username}] SHIPYARD GANGPLANK: "
                       f"no boat_type/region — ignoring board")
        return
    from api.sailing.boat_scene import instance_coord as _instance_coord
    from api.sailing.boat_definitions import BOAT_TYPE_IDS

    # 1. Boarding varbits — capture tick 162 shows EXACTLY these
    #    seven change. NOT _set_aboard_varbits: that would flip
    #    shipyard_mode to 0 and write busy/tabs/music/ownership —
    #    none of which the capture shows; everything else is already
    #    correct from shipyard entry.
    world = getattr(server, "world_id", 387)
    _set_varbit(session, VB_BOARDED_BOAT, 1)
    _set_varbit(session, VB_BOARDED_BOAT_TYPE,
                BOAT_TYPE_IDS.get(boat_type.key, 0))
    _set_varbit(session, VB_BOARDED_BOAT_WORLD, world)
    _set_varbit(session, VB_PLAYER_IS_ON_PLAYER_BOAT, 1)
    _set_varbit(session, VB_SIDEPANEL_PLAYERS_TOTAL, 1)
    _set_varbit(session, VB_SIDEPANEL_AMMO_UPDATE, 1)
    _set_varbit(session, VB_SIDEPANEL_STATS_UPDATE, 1)
    _flush_varps(session)

    # 2. Teleport into the Phase-1 instance. No WE packets: the
    #    client already tracks the entity with a built scene.
    dest_x, dest_z, dest_level = boat_type.board_dest
    ix, iz = _instance_coord(boat_type, region, dest_x, dest_z)
    telejump(session, ix, iz, dest_level)

    # 3. CS2 + wide sidepanel events (capture order: 8776 ->
    #    sidebutton -> events -> pvp -> category -> zoom)
    run_client_script(session, CS2_SCRIPT8776,
                      session.username or "", 1, "", 1)
    run_client_script(session, CS2_SIDEBUTTON_SWITCH, 0)

    ev_end = boat_type.stats.get("sidepanel_events_end", 16)
    _if_setevents(session, *COMP_SIDEPANEL_SWITCH_BUTTON,
                  0, 12, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_FACILITIES_CLICKLAYER,
                  0, ev_end, IfEvent.Op1, IfEvent.Op2, IfEvent.Op3,
                  IfEvent.Op4)
    _if_setevents(session, *COMP_SIDEPANEL_FACILITIES_NPC_TARGET,
                  0, ev_end, IfEvent.TgtNpc)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER,
                  0, ev_end, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_ASSIGN_BACK,
                  0, 11, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER,
                  0, 1, IfEvent.TgtPlayer)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_RADIO_BUTTONS,
                  0, 3, IfEvent.Op1)

    from api.player_output.ui_api import if_set_text
    combat_level = getattr(session, "combat_level", 3)
    run_client_script(session, CS2_PVP_COMBAT_RANGE, combat_level)
    if_set_text(session, COMP_COMBAT_CATEGORY, "Category: Unarmed")

    # 4. Sailing camera zoom
    run_client_script(session, CS2_CAMERA_ZOOM, *CAMERA_ZOOM_SAILING)

    # 5. Next tick: needs-update flags -> 0 (capture tick 163)
    queue_action(session, 1, _shipyard_board_tick1)

    logger.info(f"[{session.username}] SHIPYARD GANGPLANK: boarded "
                f"-> instance ({ix},{iz},{dest_level})")


def _shipyard_board_tick1(session):
    """Capture tick 163: ammo/stats needs-update flags clear."""
    _set_varbit(session, VB_SIDEPANEL_AMMO_UPDATE, 0)
    _set_varbit(session, VB_SIDEPANEL_STATS_UPDATE, 0)
    _flush_varps(session)


def _shipyard_disembark_tick0(session, info):
    """Disembark tick — capture tick 590: instant teleport back to
    the dock (no fade), face the gangplank."""
    telejump(session, SHIPYARD_DISEMBARK_X, SHIPYARD_DISEMBARK_Z,
             SHIPYARD_DISEMBARK_LEVEL)
    # Face the clicked gangplank (capture: facing (2087,2723))
    session.player_info_state.set_face_square(
        info.get("x", 2087), info.get("z", 2723), 1, 1)
    queue_action(session, 1, _shipyard_disembark_tick1)
    logger.info(f"[{session.username}] SHIPYARD GANGPLANK: disembark "
                f"-> dock ({SHIPYARD_DISEMBARK_X},{SHIPYARD_DISEMBARK_Z})")


def _shipyard_disembark_tick1(session):
    """Capture tick 591: boarding varbits cleared, sequence -1, helm
    inactive anim in a one-shot entity context, sidepanel narrowed
    back to preview mode, camera reset, hint reset."""
    boat_type = getattr(session, "_shipyard_boat_type", None)
    region = getattr(session, "_shipyard_region", None)

    # 1. Boarding varbit teardown (players_total stays until t+1)
    _set_varbit(session, VB_BOARDED_BOAT, 0)
    _set_varbit(session, VB_BOARDED_BOAT_TYPE, 0)
    _set_varbit(session, VB_BOARDED_BOAT_WORLD, 0)
    _set_varbit(session, VB_PLAYER_IS_ON_PLAYER_BOAT, 0)
    _flush_varps(session)

    # 2. sequence -1 (capture: player_info idle + sequence=-1)
    session.player_info_state.set_sequence(-1)

    # 3. Helm inactive anim — the ONE operation that needs the entity
    #    context after entry. worldentity_ride is still set in
    #    preview mode, so send_we_zone_block addresses the right WE
    #    index. Same proven block as the gangplank disembark.
    if boat_type is not None and region is not None:
        from api.sailing.boat_scene import (
            send_we_zone_block as _send_we_zone_block,
            instance_coord as _instance_coord,
        )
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

    # 4. Narrow sidepanel events — preview mode (capture: OP1-only
    #    on facilities/crew-assign, 937:26 NOT re-sent, ranges use
    #    the boat's sidepanel_events_end)
    ev_end = (boat_type.stats.get("sidepanel_events_end", 16)
              if boat_type else 16)
    _if_setevents(session, *COMP_SIDEPANEL_SWITCH_BUTTON,
                  0, 12, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_FACILITIES_CLICKLAYER,
                  0, ev_end, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER,
                  0, ev_end, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_ASSIGN_BACK,
                  0, 11, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER,
                  0, 1, IfEvent.TgtPlayer)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_RADIO_BUTTONS,
                  0, 3, IfEvent.Op1)

    from api.player_output.ui_api import if_set_text
    combat_level = getattr(session, "combat_level", 3)
    run_client_script(session, CS2_PVP_COMBAT_RANGE, combat_level)
    if_set_text(session, COMP_COMBAT_CATEGORY, "Category: Unarmed")
    run_client_script(session, CS2_PVP_COMBAT_RANGE, combat_level)

    # 5. Camera reset + hint arrow reset (capture tail)
    run_client_script(session, CS2_CAMERA_ZOOM, *CAMERA_ZOOM_DEFAULT)
    from content.skills.sailing.sailing_gangplank import _hint_arrow_reset
    _hint_arrow_reset(session)

    # 6. Next tick: players_total -> 0 (capture tick 592)
    queue_action(session, 1, _shipyard_disembark_tick2)


def _shipyard_disembark_tick2(session):
    """Capture tick 592: players-on-board counter clears."""
    _set_varbit(session, VB_SIDEPANEL_PLAYERS_TOTAL, 0)
    _flush_varps(session)


# ═══════════════════════════════════════════════════════════════════
# EXIT — OPLOC1 on sailing_shipyard_portal_exit (59722)
#
# Capture: leave_boat_custom_area.txt (Port Sarim shipyard)
#   tick 661 — busy=1, minimap=2, fade to black
#   tick 662 — varbit teardown, rebuild_normal to (3023,3206),
#              WE deleted, combat tab + sidepanel events restored
#   tick 663 — busy=0, minimap=0, fade from black, music
# ═══════════════════════════════════════════════════════════════════

def _handle_exit_portal(session, info, server):
    """OPLOC1 on the shipyard exit portal.  Starts the 3-tick exit
    sequence (fade → teardown/teleport → reveal)."""
    if not getattr(session, "_shipyard_active", False):
        return

    # ── Tick 0: fade to black ──
    _set_varbit(session, VB_BUSY, 1)
    from api.sailing.sailing_ui_helpers import _fade_to_black
    _fade_to_black(session)
    _flush_varps(session)

    delay(session, 3)

    def _do_exit(s):
        _exit_shipyard_tick1(s, server)
    queue_action(session, 1, _do_exit)

    logger.info(f"[{session.username}] SHIPYARD EXIT: fade started")


def _exit_shipyard_tick1(session, server):
    """Tick 1: clear all shipyard state, teleport to dock, restore
    combat tab.  Wire shape per capture tick 662."""
    if not getattr(session, "_shipyard_active", False):
        return

    # ── A. Clear shipyard varbits (capture tick 662 order) ──
    _set_varbit(session, VB_SIDEPANEL_SHIPYARD_MODE, 0)
    _set_varbit(session, VB_SHIPYARD_BOAT_ANGLE, 0)
    _set_varbit(session, VB_SHIPYARD_BOAT_OFFSET_FX, 0)
    _set_varbit(session, VB_SIDEPANEL_STATS_UPDATE, 1)
    _set_varp(session, VP_SIDEPANEL_BOAT_TYPE, -1)
    _set_varbit(session, VB_SIDEPANEL_HOTSPOT6, 0)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_SAIL, 0)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HULL, 0)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_KEEL, 0)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HELM, 0)
    _set_varbit(session, VB_SIDEPANEL_RAPID_RESISTANCE, 0)
    clear_cosmetic_sidepanel(session.varps)
    _set_varbit(session, VB_SIDEPANEL_HELM_STATUS, 0)
    _set_varbit(session, VB_SIDEPANEL_HP_MAX, 0)
    _set_varp(session, VP_SIDEPANEL_BOAT_DEFENCE, 0)
    _set_varp(session, VP_SIDEPANEL_STAB_DEF, 0)
    _set_varp(session, VP_SIDEPANEL_SLASH_DEF, 0)
    _set_varp(session, VP_SIDEPANEL_CRUSH_DEF, 0)
    _set_varp(session, VP_SIDEPANEL_HEAVY_RANGE, 0)
    _set_varp(session, VP_SIDEPANEL_STD_RANGE, 0)
    _set_varp(session, VP_SIDEPANEL_LIGHT_RANGE, 0)
    _set_varp(session, VP_SIDEPANEL_MAGIC_DEF, 0)
    _set_varp(session, VP_SIDEPANEL_BOAT_ARMOUR, 0)
    _set_varbit(session, VB_SIDEPANEL_BASESPEED, 0)
    _set_varbit(session, VB_SIDEPANEL_BOOST_DURATION, 0)
    _set_varbit(session, VB_SIDEPANEL_SPEEDCAP, 0)
    _set_varbit(session, VB_SIDEPANEL_ACCELERATION, 0)
    _set_varbit(session, VB_SIDEPANEL_VISIBLE, 0)
    # Aboard-state guard: the exit portal can be clicked from the
    # deck (cross-world reach). Clear the boarding varbits so no
    # aboard state leaks out of the shipyard.
    if session.varps.get_varbit(VB_BOARDED_BOAT):
        _set_varbit(session, VB_BOARDED_BOAT, 0)
        _set_varbit(session, VB_BOARDED_BOAT_TYPE, 0)
        _set_varbit(session, VB_BOARDED_BOAT_WORLD, 0)
        _set_varbit(session, VB_PLAYER_IS_ON_PLAYER_BOAT, 0)
        _set_varbit(session, VB_SIDEPANEL_PLAYERS_TOTAL, 0)
    _flush_varps(session)

    # ── C. Delete worldentity + free instance ──
    we_idx = getattr(session, "_shipyard_we_index", None)
    if we_idx is not None:
        from net.worldentity_codecs import remove_shipyard_boat
        we_del = remove_shipyard_boat()
        session.player_info_state._we_pending = (
            we_del, None, None, None, [])

    region = getattr(session, "_shipyard_region", None)
    if region is not None:
        mgr = get_region_manager()
        if mgr is not None:
            mgr.free(region)

    # ── D. Clear ride state ──
    session.worldentity_ride = None

    # ── E. Teleport to shipwright tile (capture: 3023, 3206, 0) ──
    telejump(session, SHIPYARD_EXIT_X, SHIPYARD_EXIT_Z,
             SHIPYARD_EXIT_LEVEL)

    # ── F. Restore combat tab + sidepanel events ──
    from api.player_output.ui_api import _open_sub, SUB_OVERLAY
    combat_level = getattr(session, "combat_level", 3)
    run_client_script(session, CS2_PVP_COMBAT_RANGE, combat_level)
    _open_sub(session, IF_COMBAT_INTERFACE, *SLOT_SIDE0,
              SUB_OVERLAY, "combat_interface")

    # Sidepanel events — capture shows these re-sent on exit tick
    _if_setevents(session, *COMP_SIDEPANEL_SWITCH_BUTTON,
                  0, 12, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_FACILITIES_CLICKLAYER,
                  0, 40, IfEvent.Op1, IfEvent.Op2, IfEvent.Op3,
                  IfEvent.Op4)
    _if_setevents(session, *COMP_SIDEPANEL_FACILITIES_NPC_TARGET,
                  0, 40, IfEvent.TgtNpc)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_ASSIGN_CLICKLAYER,
                  0, 40, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_ASSIGN_BACK,
                  0, 11, IfEvent.Op1)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_CONTENT_CLICKLAYER,
                  0, 1, IfEvent.TgtPlayer)
    _if_setevents(session, *COMP_SIDEPANEL_CREW_RADIO_BUTTONS,
                  0, 3, IfEvent.Op1)

    # Combat tab CS2 scripts (capture tick 662)
    run_client_script(session, CS2_PVP_COMBAT_RANGE, combat_level)
    run_client_script(session, CS2_SCRIPT8776,
                      session.username or "", 1, "", 1)
    run_client_script(session, CS2_PVP_COMBAT_RANGE, combat_level)

    # ── G. Clean up session attrs ──
    session._shipyard_active = False
    session._shipyard_dock = None
    session._shipyard_boat_type = None
    session._shipyard_region = None
    session._shipyard_scene = None
    session._shipyard_we_index = None
    session._shipyard_boat_slot = None

    # ── H. Schedule arrival tick ──
    queue_action(session, 1, _exit_shipyard_tick2)

    logger.info(f"[{session.username}] SHIPYARD EXIT: teleported to "
                f"({SHIPYARD_EXIT_X},{SHIPYARD_EXIT_Z})")


def _exit_shipyard_tick2(session):
    """Tick 2: fade back, minimap restore, busy clear, music.
    Wire shape per capture tick 663."""
    _set_varbit(session, VB_MINIMAP_STATE, 0)
    _set_varbit(session, VB_BUSY, 0)
    _flush_varps(session)

    from api.sailing.sailing_ui_helpers import _fade_from_black
    _fade_from_black(session)

    # Area music (capture: midi 35 = sea_shanty2, Port Sarim)
    run_client_script(session, CS2_MUSIC_TAB_INIT)

    _minimap_toggle(session, 0)

    logger.info(f"[{session.username}] SHIPYARD EXIT: complete")


# ═══════════════════════════════════════════════════════════════════
# PLUGIN — auto-discovered by load_plugins
# ═══════════════════════════════════════════════════════════════════

class SailingShipyardScript(PluginScript):
    """Shipwright OPNPC4 → boat selection → shipyard teleport."""

    def startup(self, bus, server):
        self.server = server
        on_op_held(bus, 1, OBJ_ETERNAL_BRAZIER_SCHEMATIC, _read_brazier_schematic)

        # Register OPNPC4 for each known shipwright NPC
        for npc_id in _SHIPWRIGHT_DOCK:
            on_op_npc(bus, 4, npc_id,
                lambda session, dispatcher=None, info=None,
                       npc=None, _s=server, **kw:
                    _handle_shipwright_customise(session, info or kw, _s,
                                                 npc=npc))

        # Boat selection (IF 934) — single owner is
        # api.sailing.boat_lifecycle; register the shipyard purpose.
        from api.sailing.boat_lifecycle import register_selection_purpose
        register_selection_purpose("shipyard", _shipyard_boat_selected)

        # Register OPLOC1 on schematics table (customisation interface)
        from api.script.script_dsl import on_op_loc, on_if_close_id
        on_op_loc(bus, 1, LOC_SHIPYARD_SCHEMATICS,
            lambda session, dispatcher=None, info=None, _s=server, **kw:
                _handle_schematics_open(session, info or kw, _s))

        for _ph_loc in _PLACEHOLDER_TO_HOTSPOT:
            on_op_loc(bus, 1, _ph_loc,
                lambda session, dispatcher=None, info=None, _s=server, **kw:
                    _handle_placeholder_click(session, info or kw, _s))

        # OPLOC5 on built facility locs — "Modify" menu
        facility_locs = {facility.loc_id for facility in server.sailing_facility_definitions.facilities.values()}
        for _fac_loc in sorted(facility_locs):
            on_op_loc(bus, 5, _fac_loc,
                lambda session, dispatcher=None, info=None, _s=server, **kw:
                    _handle_facility_op5(session, info or kw, _s))

        # Register OPLOC1 on exit portal (leave shipyard)
        on_op_loc(bus, 1, LOC_SHIPYARD_PORTAL_EXIT,
            lambda session, dispatcher=None, info=None, _s=server, **kw:
                _handle_exit_portal(session, info or kw, _s))

        # Gangplank — bidirectional board/disembark. Register the
        # MULTILOC VARIANTS (59721 board / 59720 disembark), not the
        # base 59719: the client sends the variant id, and id-keyed
        # dispatch must shadow the dock gangplank’s generic
        # "Board"/"Disembark" TEXT handlers for exactly these locs —
        # otherwise the dock flow opens the boat-selection interface
        # (934) inside the shipyard. Direction stays varbit-driven in
        # the handler (server-authoritative, immune to client desync).
        for _gp_loc in (LOC_GANGPLANK_SHIPYARD_BOARD,
                        LOC_GANGPLANK_SHIPYARD_DISEMBARK):
            on_op_loc(bus, 1, _gp_loc,
                lambda session, dispatcher=None, info=None, _s=server, **kw:
                    _handle_shipyard_gangplank(session, info or kw, _s))

        # Register IF_CLOSE for customisation interface (IF 939)
        on_if_close_id(bus, IF_CUSTOMISATION,
            lambda session, **kw: _handle_customisation_close(session))

        # IF_SCRIPT_TRIGGER — facility build from 939:17
        from net.protocol import register_interface_handler
        register_interface_handler(
            server.packet_registry, "IF_SCRIPT_TRIGGER",
            lambda session, info, _players: _handle_facility_build_trigger(session, info, server),
        )

        # Shipyard manager — OPNPC3 (shop) + OPNPC4 (repair)
        on_op_npc(bus, 3, NPC_SHIPYARD_MANAGER,
            lambda session, dispatcher=None, info=None,
                   npc=None, _s=server, **kw:
                _handle_manager_shop(session, info or kw, _s))
        on_op_npc(bus, 4, NPC_SHIPYARD_MANAGER,
            lambda session, dispatcher=None, info=None,
                   npc=None, _s=server, **kw:
                _handle_manager_repair(session, info or kw, _s))

        # ── Omnishop (boat purchase — OPNPC3 on shipwright) ──
        for npc_id in _SHIPWRIGHT_DOCK:
            on_op_npc(bus, 3, npc_id,
                lambda session, dispatcher=None, info=None,
                       npc=None, _s=server, **kw:
                    _handle_shipwright_buy(session, info or kw, _s,
                                           npc=npc))

        # List item click (819:34)
        on_if_button_id(bus, IF_OMNISHOP_MAIN, COMP_OMNISHOP_LIST,
            lambda session, **kw:
                _handle_omnishop_list_click(session, **kw))

        # Buy buttons (819:22..25)
        for _child in (COMP_OMNISHOP_BUTTON_1, COMP_OMNISHOP_BUTTON_2,
                        COMP_OMNISHOP_BUTTON_3, COMP_OMNISHOP_BUTTON_4):
            on_if_button_id(bus, IF_OMNISHOP_MAIN, _child,
                lambda session, _c=_child, **kw:
                    _handle_omnishop_buy_button(session, _c, **kw))

        # Dropdown filter (819:37) — acknowledge but no server action needed
        on_if_button_id(bus, IF_OMNISHOP_MAIN, COMP_OMNISHOP_DROPDOWN,
            lambda session, **kw: None)

        # Close cleanup
        on_if_close_id(bus, IF_OMNISHOP_MAIN,
            lambda session, **kw: _handle_omnishop_close(session, **kw))

        logger.info("Sailing shipyard: shipwright OPNPC3 (omnishop) + "
                     "OPNPC4 + boat selection (IF 934) + schematics "
                     "(IF 939) + placeholders (21 locs) + exit portal "
                     "(59722) + manager shop/repair registered")
