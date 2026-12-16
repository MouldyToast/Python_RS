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

Schematic unlock gates are the packed CS2 9078 rows; learned through Read.
"""

import logging

from net.protocol import encode_if_open_sub
from api.config import refs
from engine.plugin.scripts.plugin_script import PluginScript
from api.script.script_dsl import (
    on_op_npc, on_op_held, on_if_button_id, on_if_buttonx_id, on_if_close_id, on_player_logout,
)
from api.player_output.ui_api import (
    run_client_script, if_open_main_modal,
    if_open_main_side_pair, mes,
)
from api.player_output.interfaces import IfEvent
from engine.game.entity.pathing_entity import delay
from engine.game.player_queue import queue_action
from engine.game.entity.util.pathing_entity_common import telejump
from engine.game.inv import get_inv, inv_send, inv_count, inv_remove, INV_INVENTORY
from api.instances.placement_edit import PlacementEdit
from api.repo.region.region_repository import RegionRepository
from api.mechanics.owned_slots import SlotRefusal, plan_owned_slot
from api.mechanics.service_payment import pay_service_fee
from api.skills.build_requirements import BuildRefusal
from api.skills.recipe_unlocks import LearnResult, learn_from_item
from api.sailing.boat_shop import BOAT_SHOP_ROW, SHIPYARD_SUPPLY_NAME
from api.sailing.workbench_definitions import has_build_tools
from api.sailing.dock_definitions import DOCK_BY_SHIPWRIGHT_ID
from api.sailing.sailing_state import (
    BOAT_SLOT_COUNT, _SLOT_FACILITIES_UNALT, _SLOT_OWNED, _SLOT_TYPE,
    BoatLocation, boat_slot_varbit, boat_type_for_slot, current_boat_hp, get_sailing_state,
    hotspot_varbit, owns_slot, previous_boat_slot,
    saved_boat_name, set_saved_boat_name, store_boat_hp, sync_boarded_boat_name, sync_boat_hp,
)
from api.stats.stats import STAT_SAILING, xp_for_level
from content.skills.sailing.sailing_sidepanel import set_sidepanel_events

from content.skills.sailing.sailing_defs import (
    # Struct lookups
    resolve_boat_type,
    # Interfaces / components (shared with gangplank)
    IF_SIDEPANEL, IF_FADE_OVERLAY,
    COMP_FADE_MESSAGE, COMP_HPBAR_HP, COMP_HPBAR_CONTAINER,
    SLOT_SIDE0, SLOT_STONE0, SLOT_OVERLAY_ATMO,
    # Varbits — sidepanel stats (shared)
    VB_SIDEPANEL_VISIBLE, VB_SIDEPANEL_TABS,
    VB_SIDEPANEL_HP_MAX, VB_SIDEPANEL_HP,
    VB_SIDEPANEL_HOTSPOT6, VB_SIDEPANEL_HOTSPOTS_ALL,
    VB_SIDEPANEL_HELM_STATUS, VB_SIDEPANEL_REPAIRKITS,
    VB_SIDEPANEL_STATS_UPDATE, VB_SIDEPANEL_AMMO_UPDATE,
    VB_SIDEPANEL_PLAYERS_TOTAL,
    VB_BOARDED_BOAT, VB_BOARDED_BOAT_TYPE, VB_BOARDED_BOAT_WORLD,
    VB_PLAYER_IS_ON_PLAYER_BOAT,
    VP_SIDEPANEL_BOAT_ARMOUR,
    VB_SIDEPANEL_BASESPEED, VB_SIDEPANEL_SPEEDCAP,
    VB_SIDEPANEL_BOOST_DURATION, VB_SIDEPANEL_ACCELERATION, VB_SIDEPANEL_FACILITY_SAIL,
    VB_SIDEPANEL_FACILITY_HULL, VB_SIDEPANEL_FACILITY_KEEL,
    VB_SIDEPANEL_FACILITY_HELM, VB_SIDEPANEL_RAPID_RESISTANCE,
    VB_MINIMAP_STATE, VB_BUSY,
    VP_SIDEPANEL_BOAT_TYPE, VP_SIDEPANEL_BOAT_DEFENCE,
    VP_SIDEPANEL_STAB_DEF, VP_SIDEPANEL_SLASH_DEF,
    VP_SIDEPANEL_CRUSH_DEF, VP_SIDEPANEL_MAGIC_DEF,
    VP_SIDEPANEL_HEAVY_RANGE, VP_SIDEPANEL_STD_RANGE,
    VP_SIDEPANEL_LIGHT_RANGE,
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
from api.sailing.boat_definitions import BOAT_TYPE_IDS
from api.sailing.boat_part_definitions import (
    clear_cosmetic_sidepanel, part_varbit, sync_cosmetic_sidepanel,
)
from api.sailing.facility_definitions import initialize_facilities, sync_facility_sidepanel
from api.sailing.sailing_ui_helpers import (
    _pkt, _set_varbit, _set_varp, _if_sethide, _if_settext,
    _minimap_toggle, _play_music, _if_setevents, supplemental_defence_varps,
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
IF_SHOPMAIN = refs.interfaces.shopmain
IF_SHOPSIDE = refs.interfaces.shopside
COMP_SHOP_ITEMS = refs.components.shopmain_items
COMP_SHOPSIDE_ITEMS = refs.components.shopside_items
CS2_SHOP_MAIN_INIT = refs.client_scripts.shop_main_init
CS2_INV_INIT = refs.client_scripts.interface_inv_init
# TSPS ShopManager quantity mode; component/varbit names verified in rev243 symbols.
VB_SHOP_QUANTITY = refs.varbits.shop_quantity
SHOP_QUANTITY_BUTTONS = (
    refs.components.shopmain_value, refs.components.shopmain_quantity1,
    refs.components.shopmain_quantity5, refs.components.shopmain_quantity10,
    refs.components.shopmain_quantity50,
)
SHOP_QUANTITIES = (0, 1, 5, 10, 50)

# Repair
# Supplemental rule: pinned TSPS shipwrightrepairs/Repair.ShipwrightRepairs.js.
REPAIR_COST_PER_HP          = 50
VB_REPAIR_WARNING_DISMISSED = refs.varbits.boat_repair_cost_warning_dismissed
VP_TRACKING_COINS_LOST      = refs.varps.tracking_coins_lost
SYNTH_REPAIR_1              = 2104
SYNTH_REPAIR_2              = 2103
SYNTH_REPAIR_2_DELAY        = 15

# -- Omnishop (boat purchase — OPNPC3 on shipwright) --
IF_OMNISHOP_MAIN            = refs.interfaces.omnishop_main           # omnishop_main
IF_OMNISHOP_SIDE            = refs.interfaces.omnishop_side           # omnishop_side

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
SYNTH_READ_SCHEMATIC         = 2655

SYNTH_BUILD                 = 938
SEQ_BUILD                   = 3676         # human_poh_build
SEQ_REMOVE                  = 3685         # human_throw_away
SYNTH_REMOVE                = 10753

# Supplemental ownership limits, not part of the packed stock price.
# TSPS 62775a1694d0 BoatShop.Sailing.js slotsFor checks base levels.
_BOAT_SLOT_LEVELS = (1, 15, 50, 78, 91)


def _max_boats(sailing_xp):
    return sum(sailing_xp >= xp_for_level(level) * 100 for level in _BOAT_SLOT_LEVELS)


# ═══════════════════════════════════════════════════════════════════
# PHASE 1: OPNPC4 — open boat selection
# ═══════════════════════════════════════════════════════════════════

def _handle_shipwright_customise(session, info, server, npc=None):
    """OPNPC4 on a shipwright NPC.  Opens the boat selection modal via
    api.sailing.boat_lifecycle (IF 934 single owner);
    _shipyard_boat_selected continues when the player picks a slot."""
    npc_id = getattr(npc, "type_id", 0) if npc else 0
    dock = DOCK_BY_SHIPWRIGHT_ID.get(npc_id)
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
    # TSPS 62775a1694d0 Shipyard.Sailing.js enterShipyard/beginVisit stores
    # the player's standing tile for the lifetime of the visit.
    session._shipyard_return_coords = (session.cur_x, session.cur_z, session.cur_level)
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

    # ── A. Shipyard varbits ──────────────────────────────────────
    _set_varbit(session, VB_SIDEPANEL_TABS, 1)
    _set_varbit(session, VB_SIDEPANEL_STATS_UPDATE, 1)
    _set_varp(session, VP_SIDEPANEL_BOAT_TYPE,
              server.sailing_content.boats[BOAT_TYPE_IDS[boat_type.key]].row_id)
    _set_varbit(session, VB_SIDEPANEL_SHIPYARD_MODE, 1)

    boat_slot = getattr(session, "_shipyard_boat_slot", 1)
    sync_facility_sidepanel(server.sailing_content.facilities, session.varps, boat_type.key, boat_slot)

    sync_boarded_boat_name(session.varps, saved_boat_name(session.varps, boat_slot),
                           server.sailing_content.appearance.name_word_limits)
    parts = server.sailing_content.boat_parts[BOAT_TYPE_IDS[boat_type.key]]
    fitted_parts = parts.fitted(session.varps, boat_slot)
    part_stats = fitted_parts.stats()
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HULL, fitted_parts.tier("hull"))
    _set_varbit(session, VB_SIDEPANEL_FACILITY_KEEL, fitted_parts.tier("keel"))
    _set_varbit(session, VB_SIDEPANEL_HP_MAX, part_stats.hitpoints)
    _set_varbit(session, VB_SIDEPANEL_HP,
                sync_boat_hp(session.varps, boat_slot, part_stats.hitpoints))
    _set_varp(session, VP_SIDEPANEL_BOAT_ARMOUR, part_stats.armour)
    _set_varbit(session, VB_SIDEPANEL_HELM_STATUS, 1)
    _set_varbit(session, VB_SIDEPANEL_REPAIRKITS, stats.repairkits)
    _set_varbit(session, VB_SIDEPANEL_STATS_UPDATE, 0)

    # Defence stats
    _set_varp(session, VP_SIDEPANEL_BOAT_DEFENCE, 1)
    for varp, value in supplemental_defence_varps(stats):
        _set_varp(session, varp, value)

    # Speed stats
    _set_varbit(session, VB_SIDEPANEL_BASESPEED, part_stats.base_speed)
    _set_varbit(session, VB_SIDEPANEL_SPEEDCAP, part_stats.speed_cap)
    boat_type = parts.spec_for(boat_type, fitted_parts)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HELM, fitted_parts.tier("steering"))
    _set_varbit(session, VB_SIDEPANEL_RAPID_RESISTANCE, part_stats.rapid_resistance)
    session._shipyard_boat_type = boat_type
    sync_cosmetic_sidepanel(session.varps, fitted_parts)
    _set_varbit(session, VB_SIDEPANEL_FACILITY_SAIL, fitted_parts.tier("sails"))
    _set_varbit(session, VB_SIDEPANEL_BOOST_DURATION, part_stats.boost_ticks)
    _set_varbit(session, VB_SIDEPANEL_ACCELERATION, part_stats.acceleration)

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
        _prepare_shipyard_entity(session, boat_type, server.sailing_content.facilities, server.region_repo,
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

def _prepare_shipyard_entity(session, boat_type, facility_definitions, regions, *, world_entity_types=None):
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
    region = _alloc_boat_instance(boat_type, regions)
    session._shipyard_region = region
    session._shipyard_scene = scene
    we_index = _next_we_index()
    session._shipyard_we_index = we_index

    # Per-boat-type fine position: the boat faces East (angle 1536)
    # so its length axis runs along Z; bigger boats take a southward
    # offset so the bow doesn't clip dock structures (handoff 2d).
    dx, dz = boat_type.shipyard_fine_offset
    fine_x = SHIPYARD_BOAT_FINE_X + dx
    fine_z = SHIPYARD_BOAT_FINE_Z + dz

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
    from api.sailing.boat_scene import instance_coord as _instance_coord, place_hotspot_locs

    # Resolve preview-specific properties on the base deck, then append
    # the same fitted placements used by boarding (with yard-only ops).
    locations = []
    for dl in boat_type.deck_locs:
        loc_id, flags = dl.loc_id, dl.op_flags
        if (dl.x, dl.z) == boat_type.helm_tile and dl.level == 1 and dl.shape == 10:
            flags = OPFLAGS_SHIPYARD_HELM
        elif (dl.x, dl.z) in (boat_type.sail.wood_tile, boat_type.sail.linen_tile) and dl.shape == 10:
            flags = OPFLAGS_SHIPYARD_SAIL
        if loc_id == LOC_OCEAN_GULLS:
            loc_id = LOC_SHIPYARD_WATER_DROPS
        elif loc_id == LOC_OCEAN_BG:
            loc_id = LOC_SHIPYARD_WATER_WIND
        lx, lz = _instance_coord(boat_type, region, dl.x, dl.z)
        locations.append(DeckLoc(loc_id, lx, lz, dl.level, dl.shape, dl.rotation, flags))
    locations.extend(place_hotspot_locs(session, region, boat_type, boat_slot,
                                        facility_definitions, shipyard=True))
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
    set_sidepanel_events(session, getattr(session, "_shipyard_boat_type", None), preview=True)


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

def _open_customisation(session, boat_type, boat_slot, hotspot, cust_type, server):
    """Open IF 939 with context varbits, events, and double CS2 init.

    cust_type: 0 = schematics (full boat), 1 = hotspot (single slot).
    All three open paths (placeholder click, schematics, replace)
    route through here.
    """
    from api.player_output.interfaces import IfEvent

    session._shipyard_pending_build = None
    _set_varbit(session, VB_CUST_HOTSPOT_ID, hotspot)
    _set_varp(session, VP_CUST_BOAT,
              server.sailing_content.boats[BOAT_TYPE_IDS[boat_type.key]].row_id)
    _set_varbit(session, VB_CUST_TYPE, cust_type)
    _set_varbit(session, VB_CUST_BOAT_SLOT, boat_slot)
    _flush_varps(session)

    if_open_main_modal(session, IF_CUSTOMISATION)
    run_client_script(session, CS2_CUSTOMISATION_INIT)

    trigger = getattr(IfEvent, "IfScriptTrigger", 1 << 23)
    options = tuple(h.options for h in server.sailing_content.facilities.hotspots_for(boat_type.key))
    if cust_type == 1 and hotspot < len(options):
        end = len(options[hotspot]) - 1
    elif options:
        end = max(len(hs) for hs in options) - 1
    else:
        end = 25
    _if_setevents(session, *COMP_CUST_FACILITY_CLICKS, 0, end,
                  IfEvent.Op1, trigger)

    run_client_script(session, CS2_CUSTOMISATION_INIT)


def _clicked_hotspot(session, info, server, op):
    """Resolve a deck click against the owner's current preview and option.

    TSPS ShipyardFacilities.Sailing.js clickedHotspot / BoatFacilities.Sailing.js
    hotspotAt (62775a1694d0) use coordinates, not the first matching loc ID.
    Revision 243 OPLOC supplies instance x/z; the player's plane supplies level.
    """
    from api.sailing.boat_scene import hotspot_loc, instance_coord

    boat_type = getattr(session, "_shipyard_boat_type", None)
    boat_slot = getattr(session, "_shipyard_boat_slot", None)
    region = getattr(session, "_shipyard_region", None)
    if (not getattr(session, "_shipyard_active", False) or boat_type is None
            or region is None or not owns_slot(session, boat_slot)
            or not region.contains(session.cur_x, session.cur_z)):
        return None

    if isinstance(info, dict):
        loc_id, x, z = info.get("id"), info.get("x"), info.get("z")
    else:
        loc_id, x, z = getattr(info, "id", None), getattr(info, "x", None), getattr(info, "z", None)

    definitions = server.sailing_content.facilities
    for hotspot in definitions.hotspots_for(boat_type.key):
        if (hotspot.level != session.cur_level
                or instance_coord(boat_type, region, hotspot.x, hotspot.z) != (x, z)):
            continue
        edit = _capture_facility_edit(session, boat_type, boat_slot, hotspot.index, server)
        if edit is None:
            return None
        facility = (definitions.get_facility(boat_type.key, hotspot.index, edit.original_value - 1)
                    if edit.original_value > 0 else None)
        loc = hotspot_loc(region, boat_type, hotspot, facility, shipyard=True)
        if loc.loc_id == loc_id and loc.op_flags & (1 << (op - 1)):
            return edit
        return None
    return None


def _handle_placeholder_click(session, info, server):
    """OPLOC1 on the current empty hotspot opens its customisation modal."""
    edit = _clicked_hotspot(session, info, server, 1)
    if edit is None:
        return

    _open_customisation(session, edit.model, edit.slot, edit.index, 1, server)

    def _set_busy(s):
        if (_facility_edit_current(s, edit, server)
                and IF_CUSTOMISATION in getattr(s, "open_modal_ifaces", ())
                and s.varps.get_varbit(VB_CUST_TYPE) == 1
                and s.varps.get_varbit(VB_CUST_HOTSPOT_ID) == edit.index):
            _set_varbit(s, VB_BUSY, 1)
            _flush_varps(s)
    queue_action(session, 1, _set_busy)

    logger.info(f"[{session.username}] SHIPYARD: placeholder click "
                f"hotspot={edit.index} (boat slot {edit.slot})")


def _handle_schematics_open(session, info, server):
    """OPLOC1 on sailing_shipyard_schematics (59718).
    Opens the customisation interface (IF 939) as a modal."""
    if not getattr(session, "_shipyard_active", False):
        return

    boat_type = getattr(session, "_shipyard_boat_type", None)
    boat_slot = getattr(session, "_shipyard_boat_slot", 1)
    if boat_type is None or not owns_slot(session, boat_slot):
        return

    _open_customisation(session, boat_type, boat_slot, 0, 0, server)

    def _set_busy(s):
        if (IF_CUSTOMISATION in getattr(s, "open_modal_ifaces", ())
                and s.varps.get_varbit(VB_CUST_TYPE) == 0
                and s.varps.get_varbit(VB_CUST_BOAT_SLOT) == boat_slot):
            _set_varbit(s, VB_BUSY, 1)
            _flush_varps(s)
    queue_action(session, 1, _set_busy)

    logger.info(f"[{session.username}] SHIPYARD: customisation "
                f"interface opened (boat slot {boat_slot})")


def _read_schematic(session, slot, *, schematic, **_):
    from api.player_output.dialogs import item_statement
    from api.player_output.output import _synth_sound

    if (session.varps.get_varbit(VB_BUSY) or getattr(session, "open_modal_ifaces", ())
            or getattr(session, "active_coroutine", None) is not None):
        return
    backpack = get_inv(session, INV_INVENTORY)
    result = learn_from_item(backpack, slot, schematic.item_id, schematic.learned_varbit,
                             session.varps.get_varbit, session.varps.set_varbit)
    if result is LearnResult.INVALID_ITEM:
        return
    if result is LearnResult.ALREADY_LEARNED:
        mes(session, "You already know everything this schematic can teach you.")
        return

    _flush_varps(session)
    inv_send(session, backpack)
    _synth_sound(session, SYNTH_READ_SCHEMATIC)
    item_statement(session, schematic.item_id, "You read the schematic. It details how to build "
                   f"<col=000080>{schematic.part}<col=000000> on boats. You take in everything "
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

def _capture_facility_edit(session, boat_type, boat_slot, hotspot, server):
    region = getattr(session, "_shipyard_region", None)
    if (not getattr(session, "_shipyard_active", False) or region is None
            or getattr(session, "_shipyard_boat_type", None) is not boat_type
            or getattr(session, "_shipyard_boat_slot", None) != boat_slot
            or not owns_slot(session, boat_slot) or not 0 <= hotspot <= 12
            or server.sailing_content.facilities.get_hotspot(boat_type.key, hotspot) is None):
        return None
    return PlacementEdit(region, boat_type, boat_slot, hotspot,
                         session.varps.get_varbit(hotspot_varbit(boat_slot, hotspot)))


def _facility_edit_current(session, edit, server):
    current = _capture_facility_edit(session, edit.model, edit.slot, edit.index, server)
    return current is not None and edit.matches(current.region, current.model, current.slot,
                                                current.original_value)


def _build_requirement_refusal(session, requirements, inventory, material_message, *, already_fitted=False):
    # TSPS Shipyard.refusal uses getMaxLevel, not temporary boosts/drains.
    stats = getattr(session, "stats", {}) or {}

    def base_level(skill):
        xp = stats.get(skill, (0, 0))[1] // 100
        return next((level for level in range(99, 0, -1) if xp >= xp_for_level(level)), 0)

    refusal = requirements.refusal(base_level,
                                  session.varps.get_varbit,
                                  lambda item_id: inv_count(inventory, item_id))
    if refusal is BuildRefusal.LOCKED:
        return "You need to find and read the relevant schematic before you can build that."
    if already_fitted:
        return "Your boat already has that."
    if refusal is BuildRefusal.LEVEL:
        sailing, construction = (minimum for _, minimum in requirements.levels)
        return f"You need a Sailing level of {sailing} and a Construction level of {construction} to build that."
    if refusal is BuildRefusal.MATERIALS:
        return material_message
    return None


def _cancel_pending_facility_build(session, **_):
    if getattr(session, "_shipyard_pending_build", None) is not None:
        session._shipyard_pending_build = None
        _set_varbit(session, VB_BUSY, 0)
        _flush_varps(session)


def _facility_refusal(session, edit, option_index, facility, server):
    if not has_build_tools(session, server.sailing_content.workbench):
        return "tools"
    refusal = _build_requirement_refusal(
        session, facility.build_requirements, get_inv(session, INV_INVENTORY),
        "You don't have the materials needed to build that.",
        already_fitted=edit.original_value == option_index + 1)
    if refusal:
        return refusal
    return server.sailing_content.facilities.build_limit_refusal(
        session.varps, edit.model.key, edit.slot, edit.index, facility)


def _facility_tools_box(session, edit, server):
    from api.player_output.dialogs import double_item_statement
    from api.player_output.ui_api import close_modals

    close_modals(session)
    session.open_modal_ifaces = []
    _handle_customisation_close(session)

    def reopen():
        position = (session.cur_x, session.cur_z, session.cur_level)

        def next_tick(s):
            if (_facility_edit_current(s, edit, server)
                    and edit.region.contains(s.cur_x, s.cur_z)
                    and (s.cur_x, s.cur_z, s.cur_level) == position
                    and not getattr(s, "open_modal_ifaces", ())):
                _open_customisation(s, edit.model, edit.slot, edit.index, 1, server)
        queue_action(session, 1, next_tick)

    # These tool IDs are members of the packed workbench tool sets.
    double_item_statement(session, 8794, 2347,
                          "You need a saw and a hammer in order to build a<br>facility.", reopen)


def _handle_facility_build_trigger(session, info, server):
    """Route revision-243 939:17 Build only for the currently open selection."""
    if (info["interface_id"], info["component_id"]) != (IF_CUSTOMISATION, 17):
        return
    if (not getattr(session, "_shipyard_active", False)
            or IF_CUSTOMISATION not in getattr(session, "open_modal_ifaces", ())
            or getattr(session, "_shipyard_pending_build", None) is not None):
        return

    boat_type = getattr(session, "_shipyard_boat_type", None)
    boat_slot = getattr(session, "_shipyard_boat_slot", None)
    if (boat_type is None or not owns_slot(session, boat_slot)
            or session.varps.get_varbit(VB_CUST_BOAT_SLOT) != boat_slot):
        return
    trigger_args = info.get("trigger_args", [])
    if not trigger_args:
        run_client_script(session, CS2_CUSTOMISATION_INIT)
        return
    row = trigger_args[0]
    mode = session.varps.get_varbit(VB_CUST_TYPE)
    if mode == 0:
        if not _try_build_part(session, boat_type, boat_slot, row, server):
            run_client_script(session, CS2_CUSTOMISATION_INIT)
        return
    if mode != 1:
        return

    hotspot = session.varps.get_varbit(VB_CUST_HOTSPOT_ID)
    edit = _capture_facility_edit(session, boat_type, boat_slot, hotspot, server)
    if edit is None or not edit.region.contains(session.cur_x, session.cur_z):
        return
    facility, option_index = server.sailing_content.facilities.get_facility_by_dbrow(
        boat_type.key, hotspot, row)
    if facility is None:
        run_client_script(session, CS2_CUSTOMISATION_INIT)
        return
    refusal = _facility_refusal(session, edit, option_index, facility, server)
    if refusal == "tools":
        _facility_tools_box(session, edit, server)
        return
    if refusal:
        mes(session, refusal)
        run_client_script(session, CS2_CUSTOMISATION_INIT)
        return

    _facility_build_close(session)
    token = session._shipyard_pending_build = object()

    def commit(s):
        if getattr(s, "_shipyard_pending_build", None) is not token:
            return
        s._shipyard_pending_build = None
        if edit.region.contains(s.cur_x, s.cur_z) and _facility_edit_current(s, edit, server):
            _facility_build_commit(s, edit, option_index, facility, server)
        else:
            _set_varbit(s, VB_BUSY, 0)
            _flush_varps(s)
    queue_action(session, 1, commit)


_PART_NAMES = {
    "sails": "mast and sails on", "sail_pattern": "sail pattern on",
    "hull": "hull of", "keel": "keel of", "steering": "helm on",
    "flag": "flag on", "brazier": "brazier on", "trim": "trim on",
}


def _try_build_part(session, boat_type, boat_slot, row_id, server):
    parts = server.sailing_content.boat_parts[BOAT_TYPE_IDS[boat_type.key]]
    selection = parts.option_for(row_id)
    if selection is None:
        return False
    part, tier, option = selection
    if tier is None:
        tier, _ = parts.fitted_part(session.varps, boat_slot, "hull")
    _build_part(session, boat_type, boat_slot, part, tier, option, parts, server)
    return True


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

    tier_varbit = part_varbit(boat_slot, part)
    backpack = get_inv(session, INV_INVENTORY)
    current = (parts.fitted_part(session.varps, boat_slot, "trim")[0]
               if part == "trim" else session.varps.get_varbit(tier_varbit))
    requirements = option.build_requirements
    refusal = _build_requirement_refusal(session, requirements, backpack,
                                          "You don't have the materials needed to build that.",
                                          already_fitted=current == tier)
    if refusal:
        mes(session, refusal)
        run_client_script(session, CS2_CUSTOMISATION_INIT)
        return

    fitted_parts = parts.fitted(session.varps, boat_slot, (part, tier))
    fitted = parts.spec_for(boat_type, fitted_parts)

    hull_preview = None
    if part == "hull":
        hull_preview = _stage_hull_preview(session, fitted, boat_slot, server.sailing_content.facilities, server.region_repo)
        if hull_preview is None:
            run_client_script(session, CS2_CUSTOMISATION_INIT)
            return

    for obj_id, count in requirements.material_totals():
        if obj_id not in option.kept_materials:
            inv_remove(backpack, obj_id, count)
    _set_varbit(session, tier_varbit, tier)
    if part == "hull" and parts.unpainted_trim_count:
        trim_varbit = part_varbit(boat_slot, "trim")
        if session.varps.get_varbit(trim_varbit) < parts.unpainted_trim_count:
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
        region = _replace_hull_preview(session, region, hull_preview, server.region_repo)

    def update_preview(rider):
        if (getattr(rider, "_shipyard_region", None) is not region
                or getattr(rider, "_shipyard_boat_type", None) is not fitted):
            return
        if part in ("sails", "sail_pattern"):
            _refresh_mast_preview(rider, region, fitted, fitted_parts)
        else:
            if part != "hull":
                _send_fitted_deck_changes(rider, region, boat_type, fitted)
            _refresh_hull_keel_steering(rider, boat_slot, parts.fitted(rider.varps, boat_slot))
        _synth_sound(rider, SYNTH_PART_SWAP)
        _synth_sound(rider, SYNTH_PART_SWAP_AFTER, delay=SYNTH_PART_SWAP_AFTER_DELAY)

    def reveal(rider):
        if getattr(rider, "_shipyard_region", None) is not region:
            return
        _fade_from_black(rider)
        mesbox(rider, f"With the help of some workers, you swap out the {_PART_NAMES[part]} your boat.", None)

    queue_action(session, 1, update_preview)
    queue_action(session, 4, reveal)


def _stage_hull_preview(session, boat_type, boat_slot, facility_definitions, regions):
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
        region = alloc_boat_instance(boat_type, regions)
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
        regions.registry.unregister(region)
        raise


def _replace_hull_preview(session, previous, preview, regions):
    from api.sailing.boat_scene import send_we_zone_block

    region, packets = preview
    session._shipyard_region = region
    if previous.contains(session.cur_x, session.cur_z):
        telejump(session, region.base_x + session.cur_x - previous.base_x,
                 region.base_z + session.cur_z - previous.base_z, session.cur_level)
    regions.registry.unregister(previous)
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


def _refresh_hull_keel_steering(session, slot, fitted_parts):
    stats = fitted_parts.stats()
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HULL, fitted_parts.tier("hull"))
    _set_varbit(session, VB_SIDEPANEL_FACILITY_KEEL, fitted_parts.tier("keel"))
    _set_varbit(session, VB_SIDEPANEL_FACILITY_HELM, fitted_parts.tier("steering"))
    _set_varbit(session, VB_SIDEPANEL_RAPID_RESISTANCE, stats.rapid_resistance)
    _set_varbit(session, VB_SIDEPANEL_HP_MAX, stats.hitpoints)
    _set_varbit(session, VB_SIDEPANEL_HP,
                sync_boat_hp(session.varps, slot, stats.hitpoints))
    _set_varbit(session, VB_SIDEPANEL_BASESPEED, stats.base_speed)
    _set_varbit(session, VB_SIDEPANEL_SPEEDCAP, stats.speed_cap)
    _set_varp(session, VP_SIDEPANEL_BOAT_ARMOUR, stats.armour)
    sync_cosmetic_sidepanel(session.varps, fitted_parts)
    _flush_varps(session)


def _refresh_mast_preview(session, region, boat_type, fitted_parts):
    from api.sailing.boat_scene import instance_coord, send_we_zone_block
    from net.zone_codecs import build_loc_add_change, partial_header

    sail = boat_type.sail
    packets = []
    for loc in boat_type.deck_locs:
        if (loc.x, loc.z) not in (sail.wood_tile, sail.linen_tile) or loc.shape != 10 or loc.level != 1:
            continue
        x, z = instance_coord(boat_type, region, loc.x, loc.z)
        packets.append((*partial_header(region.base_x, region.base_z, x, z, loc.level), "WE_ZONE_HDR(sail swap)"))
        packets.append((*build_loc_add_change(loc.loc_id, x, z, loc.shape, loc.rotation, op_flags=OPFLAGS_SHIPYARD_SAIL),
                        f"WE_LOC_ADD({loc.loc_id}@{x},{z})"))
    send_we_zone_block(session, packets)
    stats = fitted_parts.stats()
    _set_varbit(session, VB_SIDEPANEL_FACILITY_SAIL, fitted_parts.tier("sails"))
    _set_varbit(session, VB_SIDEPANEL_BOOST_DURATION, stats.boost_ticks)
    _set_varbit(session, VB_SIDEPANEL_ACCELERATION, stats.acceleration)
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
    session.open_modal_ifaces = []
    _synth_sound(session, SYNTH_BUILD)


def _fit_cargo_after_facility_change(session, server, boat_type, boat_slot, hotspot, option_value):
    definitions = server.sailing_content.facilities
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
    from api.sailing.boat_scene import (
        send_we_zone_block as _send_we_zone_block,
        hotspot_loc, toggle_facility_collision,
    )
    from net.zone_codecs import partial_header, build_loc_add_change

    if not _facility_edit_current(session, edit, server):
        return
    boat_type, boat_slot, hotspot, region = edit.model, edit.slot, edit.index, edit.region
    if (edit.original_value == option_index + 1
            or server.sailing_content.facilities.get_facility(boat_type.key, hotspot, option_index) != facility):
        _set_varbit(session, VB_BUSY, 0)
        _flush_varps(session)
        return

    inv = get_inv(session, INV_INVENTORY)
    facility_value = option_index + 1
    requirements = facility.build_requirements
    refusal = _facility_refusal(session, edit, option_index, facility, server)
    if refusal == "tools":
        refusal = "You need a saw and a hammer in order to build a facility."
    if refusal:
        mes(session, refusal)
        _set_varbit(session, VB_BUSY, 0)
        _flush_varps(session)
        return
    if not _fit_cargo_after_facility_change(session, server, boat_type, boat_slot, hotspot, facility_value):
        return
    for obj_id, count in requirements.material_totals():
        if obj_id not in facility.kept_materials:
            inv_remove(inv, obj_id, count)
    inv_send(session, inv)

    # Clear the old projection, including any solid empty hotspot.
    definitions = server.sailing_content.facilities
    hs_def = definitions.get_hotspot(boat_type.key, hotspot)
    old_fac = (definitions.get_facility(boat_type.key, hotspot, edit.original_value - 1)
               if edit.original_value > 0 else None)
    old_loc = hotspot_loc(region, boat_type, hs_def, old_fac, shipyard=True)
    toggle_facility_collision(session, old_loc, add=False)
    vb_state = hotspot_varbit(boat_slot, hotspot)

    _set_varbit(session, vb_state, facility_value)

    vb_unalt = boat_slot_varbit(boat_slot, _SLOT_FACILITIES_UNALT)
    _set_varbit(session, vb_unalt, 0)

    sp_vb = _sidepanel_hotspot_varbit(hotspot)
    if sp_vb is not None:
        _set_varbit(session, sp_vb, facility_value)

    _set_varbit(session, VB_BUSY, 0)
    _flush_varps(session)

    new_loc = hotspot_loc(region, boat_type, hs_def, facility, shipyard=True)
    hx, hz = new_loc.x, new_loc.z
    zone_hdr = partial_header(region.base_x, region.base_z,
                                     hx, hz, hs_def.level)
    # Build capture shows 3 LOC_ADDs — all use facility loc_id:
    #   1. at placeholder rotation  → clears the shape+angle slot
    #   2. at facility rotation     → places facility correctly
    #   3. at facility rotation     → with opflags=0b10000 (op5 only)
    fac_rot = new_loc.rotation
    loc_clear = build_loc_add_change(facility.loc_id, hx, hz, 10,
                                     hs_def.rotation)
    loc_place = build_loc_add_change(facility.loc_id, hx, hz, 10, fac_rot)
    loc_ops = build_loc_add_change(facility.loc_id, hx, hz, 10, fac_rot,
                                   op_flags=new_loc.op_flags)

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

    toggle_facility_collision(session, new_loc)

    from api.player_output.ui_api import run_client_script
    run_client_script(session, CS2_SCRIPT8776)

    set_sidepanel_events(session, boat_type)

    if facility.construction_xp:
        from api.skills.skill_xp import stat_advance
        from api.stats.stats import STAT_CONSTRUCTION
        stat_advance(session, STAT_CONSTRUCTION, facility.construction_xp)

    logger.info(f"[{session.username}] SHIPYARD: built {facility.name} "
                f"(loc={facility.loc_id}) at hotspot {hotspot} "
                f"slot={boat_slot} value={facility_value}")


def _sidepanel_hotspot_varbit(hotspot):
    return VB_SIDEPANEL_HOTSPOTS_ALL[hotspot] if 0 <= hotspot < len(VB_SIDEPANEL_HOTSPOTS_ALL) else None


# ═══════════════════════════════════════════════════════════════════
# FACILITY OP5 — Modify / Remove / Replace
# ═══════════════════════════════════════════════════════════════════

def _handle_facility_op5(session, info, server):
    """OPLOC5 on a built facility loc.  Opens the modify chatmenu:
    'Completely remove it | Replace it | Do nothing.'
    Capture: options_replace_it.txt tick 621, options_remove_it.txt tick 691."""
    edit = _clicked_hotspot(session, info, server, 5)
    if edit is None:
        return

    from api.player_output.dialogs import choice_dialog

    def _on_modify_choice(pick):
        if not _facility_edit_current(session, edit, server):
            return
        if pick == 1:
            # "Completely remove it" — confirmation dialog
            _confirm_remove(session, edit, server)
        elif pick == 2:
            # "Replace it" — open IF 939 focused on this hotspot
            _open_customisation(session, edit.model, edit.slot, edit.index, 1, server)
        # pick == 3 "Do nothing" — just dismiss

    choice_dialog(session,
                  "How would you like to modify this facility?",
                  ["Completely remove it.", "Replace it.", "Do nothing."],
                  _on_modify_choice)

    def _set_busy(s):
        if _facility_edit_current(s, edit, server):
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

    if not _facility_edit_current(session, edit, server):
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
    from api.sailing.boat_scene import (
        send_we_zone_block as _send_we_zone_block,
        hotspot_loc, toggle_facility_collision,
    )
    from net.zone_codecs import partial_header, build_loc_add_change

    if not _facility_edit_current(session, edit, server):
        return
    boat_type, boat_slot, hotspot, region = edit.model, edit.slot, edit.index, edit.region

    if not _fit_cargo_after_facility_change(session, server, boat_type, boat_slot, hotspot, 0):
        return

    # Clear the old projection, including any solid empty hotspot.
    definitions = server.sailing_content.facilities
    hs_def = definitions.get_hotspot(boat_type.key, hotspot)
    old_fac = (definitions.get_facility(boat_type.key, hotspot, edit.original_value - 1)
               if edit.original_value > 0 else None)
    old_loc = hotspot_loc(region, boat_type, hs_def, old_fac, shipyard=True)
    toggle_facility_collision(session, old_loc, add=False)
    vb_state = hotspot_varbit(boat_slot, hotspot)

    _set_varbit(session, vb_state, 0)
    _set_varbit(session, boat_slot_varbit(boat_slot, _SLOT_FACILITIES_UNALT), 0)

    # Clear sidepanel hotspot varbit
    sp_vb = _sidepanel_hotspot_varbit(hotspot)
    if sp_vb is not None:
        _set_varbit(session, sp_vb, 0)

    _set_varbit(session, VB_BUSY, 0)
    _flush_varps(session)

    # Restore placeholder loc — capture shows TWO loc_adds:
    #   1. placeholder with opflags=0b10000 (clears facility's op state)
    #   2. placeholder with default opflags (restores op1 "Build")
    new_loc = hotspot_loc(region, boat_type, hs_def, None, shipyard=True)
    hx, hz = new_loc.x, new_loc.z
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

    toggle_facility_collision(session, new_loc)

    # Sidepanel refresh (capture tick 699)
    from api.player_output.ui_api import run_client_script
    run_client_script(session, CS2_SCRIPT8776,
                      session.username or "", 1, "", 1)

    set_sidepanel_events(session, boat_type)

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
    dock = DOCK_BY_SHIPWRIGHT_ID.get(getattr(npc, "type_id", None))
    if dock is None:
        return
    db = BOAT_SHOP_ROW

    # Reset the previous selection before the client runs the init scripts.
    _set_varp(session, VP_OMNISHOP_SELECTED_ID, -1)
    _flush_varps(session)

    # Open omnishop modal pair (CS2 917 background + both subs)
    if_open_main_side_pair(session, IF_OMNISHOP_MAIN, IF_OMNISHOP_SIDE,
                           colour=-1, transparency=-3)
    session._boat_shop_stock = server.sailing_content.shops.boat_stock
    session._boat_shop_parts = server.sailing_content.boat_parts
    session._boat_shop_dock = dock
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
                      BOAT_SHOP_ROW,  # dbrow
                      -1,                        # inv (null)
                      1,                         # stock count (1 → only Buy button)
                      0, 0, -1,                  # int3, int4, int5 (unused)
                      desc,                      # description text
                      0)                         # boolean (don't reset scroll)


def _boat_shop_is_open(session):
    interfaces = getattr(session, "open_modal_ifaces", ()) or ()
    return (getattr(session, "_boat_shop_open", False)
            and getattr(session, "_boat_shop_dock", None) is not None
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

    # The reference checks base levels, not temporarily boosted/drained levels.
    _, sailing_xp = session.stats.get(STAT_SAILING, (1, 0))
    if sailing_xp < xp_for_level(level_req) * 100:
        mes(session, f"You need a Sailing level of {level_req} to purchase this boat.")
        return

    # Count every occupied slot, including sparse/restored ownership, then
    # fill the first gap without overwriting an existing boat.
    max_allowed = _max_boats(sailing_xp)
    free_slot = plan_owned_slot(
        (owns_slot(session, slot) for slot in range(1, BOAT_SLOT_COUNT + 1)), max_allowed)
    if free_slot is SlotRefusal.LIMIT:
        mes(session,
            f"You can only have a maximum of {_num_word(max_allowed)} "
            f"boat{'s' if max_allowed != 1 else ''} at your Sailing level.")
        return
    if free_slot is SlotRefusal.FULL:
        mes(session, "You have no free boat slots available.")
        return
    data_slot = free_slot + 1  # 1-indexed for boat_slot_varbit
    name = next(key for key, value in BOAT_TYPE_IDS.items() if value == type_id)
    dock = session._boat_shop_dock
    state = get_sailing_state(session)
    # Preserve the previous selection, including legacy varp-only saves.
    previous = previous_boat_slot(session)

    # Check cost (coins)
    if cost > 0:
        backpack = get_inv(session, INV_INVENTORY)
        if inv_count(backpack, OBJ_COINS) < cost:
            mes(session, "You don't have enough coins.")
            return
        inv_remove(backpack, OBJ_COINS, cost)

    # CS2 sailing_boat_get_type looks up the saved type ID in sailing_boat:type_id.
    _set_varbit(session, boat_slot_varbit(data_slot, _SLOT_OWNED), 1)
    _set_varbit(session, boat_slot_varbit(data_slot, _SLOT_TYPE), type_id)

    set_saved_boat_name(session.varps, data_slot, resolve_boat_type(name).initial_name)
    initialize_facilities(session.varps, type_id, data_slot)
    parts = session._boat_shop_parts[type_id]
    maximum = parts.fitted(session.varps, data_slot).stats().hitpoints
    sync_boat_hp(session.varps, data_slot, maximum, new_boat=True)
    # TSPS BoatShop.Sailing.js deliver -> Sailing.giveBoat: record delivery
    # at the selling shipwright's dock without selecting a different owned boat.
    state.active_boat_slot = previous
    state.record(data_slot, name, BoatLocation("docked", dock.name), activate=False)

    if cost > 0:
        inv_send(session, backpack, force_full=False)
    _flush_varps(session)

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
    session._boat_shop_parts = None
    session._boat_shop_dock = None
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
    stock = server.sailing_content.shops.supplies
    stock.restock(server.tick)
    _send_supply_stock(session, stock)
    # Send backpack, using the existing player-owned inventory.
    inv_send(session, get_inv(session, INV_INVENTORY), force_full=True)
    if_open_main_side_pair(session, IF_SHOPMAIN, IF_SHOPSIDE)
    _set_varbit(session, VB_SHOP_QUANTITY, 0)
    _flush_varps(session)

    # Shop init: shop_main_init(inv, name, obj, tab, offers_buy_fifty)
    run_client_script(session, CS2_SHOP_MAIN_INIT,
                      stock.inv_id, SHIPYARD_SUPPLY_NAME, -1, 0, 1)

    # The first child is reserved by the existing shop-main script.
    _if_setevents(session, *COMP_SHOP_ITEMS, 1, stock.capacity,
                  IfEvent.Op1, IfEvent.Op2, IfEvent.Op3,
                  IfEvent.Op4, IfEvent.Op5, IfEvent.Op10)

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


def _supply_shop_open(session):
    return getattr(session, "open_modal_ifaces", None) == [IF_SHOPMAIN, IF_SHOPSIDE]


def _send_supply_stock(session, stock):
    inv_send(session, stock.display(), force_full=True)
    session._supply_stock_view = tuple(stock.counts.items())


def _refresh_supply_shop(session, server):
    if not _supply_shop_open(session):
        return
    stock = server.sailing_content.shops.supplies
    stock.restock(server.tick)
    if getattr(session, "_supply_stock_view", None) != tuple(stock.counts.items()):
        _send_supply_stock(session, stock)


def _supply_quantity(session, mode):
    if _supply_shop_open(session):
        _set_varbit(session, VB_SHOP_QUANTITY, mode)


def _supply_slot_op(session, server, *, buying, op, sub, obj):
    # This modal pair owns the item-aware event only while actually open.
    # Otherwise 300:16 belongs to the pre-existing item picker.
    if not _supply_shop_open(session):
        return False
    stock = server.sailing_content.shops.supplies
    stock.restock(server.tick)
    backpack = get_inv(session, INV_INVENTORY)
    if buying:
        slot = sub - 1
        ids = tuple(stock.original)
        current = ids[slot] if 0 <= slot < len(ids) else None
    else:
        slot = sub
        held = backpack[slot] if 0 <= slot < len(backpack) else None
        current = held[0] if held else None
    if current is None or obj != current:
        _refresh_supply_shop(session, server)
        return True
    typ = server.obj_types.get(obj)
    if typ is None:
        return True
    if op == 10:
        entity = server.entity_defs.objs.get(obj)
        mes(session, (entity.raw.get("desc") if entity else None)
            or typ.desc or typ.name)
        return True
    amount = {2: 1, 3: 5, 4: 10, 5: 50}.get(op, 0)
    if buying and op == 1:
        mode = session.varps.get_varbit(VB_SHOP_QUANTITY)
        if 0 <= mode < len(SHOP_QUANTITIES):
            amount = SHOP_QUANTITIES[mode]
    stock_id = obj if buying else stock.sale_stock_id(server.obj_types, obj)
    price = stock.price(server.obj_types, stock_id, buying=buying)
    if price is None:
        mes(session, "This shop does not trade that item.")
        return True
    if op == 1 and not amount:
        mes(session, f"{typ.name}: {price:,} coins each.")
        return True
    if not amount:
        return True
    moved = (stock.buy(backpack, server, obj, amount) if buying
             else stock.sell(backpack, server, slot, obj, amount))
    if moved:
        inv_send(session, backpack)
        _send_supply_stock(session, stock)
        # Broadcast the same shared stock to other currently open viewers.
        for viewer in server._players.values():
            if viewer is not session and _supply_shop_open(viewer):
                _refresh_supply_shop(viewer, server)
    else:
        mes(session, "The transaction could not be completed.")
        _refresh_supply_shop(session, server)
    return True


def _register_supply_shop(bus, server):
    # The placed NPC is the visible variant, while both packed types
    # expose the same service options.
    for npc_id in (NPC_SHIPYARD_MANAGER, NPC_SHIPYARD_MANAGER_VIS):
        on_op_npc(bus, 3, npc_id,
            lambda session, info=None, **kw:
                _handle_manager_shop(session, info or kw, server))
    for buying, component in ((True, COMP_SHOP_ITEMS), (False, COMP_SHOPSIDE_ITEMS)):
        on_if_buttonx_id(bus, *component,
            lambda session, op, sub, obj, _buy=buying:
                _supply_slot_op(session, server, buying=_buy, op=op, sub=sub, obj=obj))
    for mode, component in enumerate(SHOP_QUANTITY_BUTTONS):
        on_if_button_id(bus, *component,
            lambda session, _mode=mode, **_: _supply_quantity(session, _mode))
    bus.subscribe_unbound("player_tick",
        lambda session, **_: _refresh_supply_shop(session, server))


def _repair_selection_current(session, region, boat_type, boat_slot):
    return (region is not None and boat_type is not None
            and getattr(session, "_shipyard_active", False)
            and getattr(session, "_shipyard_region", None) is region
            and getattr(session, "_shipyard_boat_type", None) is boat_type
            and getattr(session, "_shipyard_boat_slot", None) == boat_slot
            and owns_slot(session, boat_slot))


def _repair_npc_current(session, npc, server):
    # NPC interaction processing already validates reach on the first click.
    # Confirm the same live target remains nearby when the quote commits.
    return (npc is None or
            (server.npc_world.get(npc.slot_id) is npc and not npc.dead
             and npc.level == session.cur_level
             and max(abs(npc.cur_x - session.cur_x), abs(npc.cur_z - session.cur_z)) <= 5))


def _repair_eligible(session, region, boat_type, boat_slot, npc, server):
    if (not _repair_selection_current(session, region, boat_type, boat_slot)
            or session.varps.get_varbit(VB_BUSY)
            or not _repair_npc_current(session, npc, server)):
        return False
    boat = get_sailing_state(session).boats.get(boat_slot)
    dock = getattr(session, "_shipyard_dock", None)
    # The pre-existing visit entry supports legacy owned slots with no
    # saved location; a recorded boat must still be docked at this visit.
    return boat is None or (dock is not None and boat.location.docked_at(dock))


def _handle_manager_repair(session, info, server, npc=None):
    """Quote a repair for the selected owned boat's actual missing HP."""
    session._repair_quote = None
    boat_type = getattr(session, "_shipyard_boat_type", None)
    boat_slot = getattr(session, "_shipyard_boat_slot", None)
    region = getattr(session, "_shipyard_region", None)
    if not _repair_eligible(session, region, boat_type, boat_slot, npc, server):
        return

    parts = server.sailing_content.boat_parts[BOAT_TYPE_IDS[boat_type.key]]
    max_hp = parts.fitted(session.varps, boat_slot).stats().hitpoints
    current_hp = current_boat_hp(session.varps, boat_slot, max_hp)
    if current_hp >= max_hp:
        mes(session, "Your boat doesn't need repairs.")
        return
    if current_hp <= 0:
        mes(session, "This boat must be recovered before it can be repaired.")
        return
    fee = (max_hp - current_hp) * REPAIR_COST_PER_HP
    quote = object()
    session._repair_quote = quote

    def confirm(choice):
        _repair_callback(session, choice, region, boat_type, boat_slot, server,
                         npc, quote, current_hp, max_hp, fee)

    if session.varps.get_varbit(VB_REPAIR_WARNING_DISMISSED):
        confirm(1)
        return
    from api.player_output.dialogs import choice_dialog
    choice_dialog(session, f"Repair your boat for {fee:,} coins?",
                  ["Yes.", "Yes, and don't ask again.", "No."], confirm)


def _repair_callback(session, choice, region, boat_type, boat_slot, server,
                     npc, quote, current_hp, max_hp, fee):
    """Consume the quote once, revalidate HP and charge inventory first."""
    if getattr(session, "_repair_quote", None) is not quote:
        return
    session._repair_quote = None
    if choice not in (1, 2):
        return

    from api.player_output.ui_api import mes, _open_sub, SUB_OVERLAY
    from api.player_output.output import _synth_sound
    from engine.game.inv import INV_BANK

    if not _repair_eligible(session, region, boat_type, boat_slot, npc, server):
        return
    parts = server.sailing_content.boat_parts[BOAT_TYPE_IDS[boat_type.key]]
    fitted_max = parts.fitted(session.varps, boat_slot).stats().hitpoints
    if fitted_max != max_hp or current_boat_hp(session.varps, boat_slot, fitted_max) != current_hp:
        mes(session, "Your repair quote has changed. Ask for a new quote.")
        return

    funds = pay_service_fee(session, fee)
    if funds is None:
        mes(session, f"You need {fee:,} coins in your inventory or bank.")
        return

    # Payment and stored health commit synchronously; no currency or
    # health mutation is deferred to the presentation callback.
    old_lost = session.varps.get_varp(VP_TRACKING_COINS_LOST)
    _set_varp(session, VP_TRACKING_COINS_LOST, old_lost + fee)
    store_boat_hp(session.varps, boat_slot, max_hp, max_hp)
    _set_varbit(session, VB_SIDEPANEL_HP_MAX, max_hp)
    _set_varbit(session, VB_SIDEPANEL_HP, max_hp)
    if choice == 2:
        _set_varbit(session, VB_REPAIR_WARNING_DISMISSED, 1)
    inv_send(session, funds)
    if funds.inv_id == INV_BANK:
        mes(session, "Payment taken from your bank.")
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
                f"HP→{max_hp}, cost {fee}gp")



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

    set_sidepanel_events(session, boat_type)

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
    #    on facilities/crew-assign, 937:26 NOT re-sent).
    set_sidepanel_events(session, boat_type, preview=True, include_npc_target=False)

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
    if (not getattr(session, "_shipyard_active", False)
            or getattr(session, "_shipyard_return_coords", None) is None):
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


def _clear_shipyard_projection(session):
    """Clear the transient preview varps for both exit and logout."""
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

def _release_shipyard_region(session, regions):
    region = getattr(session, "_shipyard_region", None)
    if region is not None:
        regions.registry.unregister(region)
        session._shipyard_region = None


def _forget_shipyard_visit(session):
    session._shipyard_pending_build = None
    session._shipyard_active = False
    session._shipyard_dock = None
    session._shipyard_return_coords = None
    session._shipyard_boat_type = None
    session._shipyard_region = None
    session._shipyard_scene = None
    session._shipyard_we_index = None
    session._shipyard_boat_slot = None


def normalize_shipyard_save(session):
    """Save a disconnected visitor at their entry point, not the preview instance."""
    origin = getattr(session, "_shipyard_return_coords", None)
    if origin is None:
        return
    if getattr(session, "_shipyard_active", False):
        # A separate teleport may have already taken the player elsewhere.
        # Like TSPS inShipyard, identify the root map square or preview deck;
        # never replace a later, unrelated saved position with the visit origin.
        region = getattr(session, "_shipyard_region", None)
        x, z = session.cur_x, session.cur_z
        in_yard = (x >> 6, z >> 6) == (SHIPYARD_PLAYER_X >> 6, SHIPYARD_PLAYER_Z >> 6)
        if not in_yard and not (region is not None and region.contains(x, z)):
            return
        _clear_shipyard_projection(session)
        session.cur_x, session.cur_z, session.cur_level = origin
        session.worldentity_ride = None
    _set_varbit(session, VB_BUSY, 0)
    _set_varbit(session, VB_MINIMAP_STATE, 0)


def _logout_shipyard(session, regions, **_):
    if getattr(session, "_shipyard_return_coords", None) is not None:
        _release_shipyard_region(session, regions)
        _forget_shipyard_visit(session)


def _shipyard_exit_tile(server, origin):
    """Prefer the actual entry tile; use the existing collision map if it is blocked."""
    from engine.routefinder.flag.collision_flag import LOC, BLOCK_WALK, GROUND_DECOR, BLOCK_PLAYERS, BLOCK_NPCS

    loader = getattr(server, "map_loader", None)
    if loader is None:
        return origin
    x, z, level = origin
    occupied = BLOCK_PLAYERS | BLOCK_NPCS
    blocked = LOC | BLOCK_WALK | GROUND_DECOR | occupied
    if not loader.collision.get(x, z, level) & blocked:
        return origin

    # TSPS tileBeside checks adjacent open destinations, including a diagonal
    # accessible by two straight steps. Reuse the normal movement validator.
    def step(from_x, from_z, dx, dz):
        return loader.can_travel(level, from_x, from_z, dx, dz, extra_flag=occupied)

    for dx, dz in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
        if loader.collision.get(x + dx, z + dz, level) & blocked:
            continue
        if (step(x, z, dx, dz) or
                (dx and dz and ((step(x, z, dx, 0) and step(x + dx, z, 0, dz))
                                or (step(x, z, 0, dz) and step(x, z + dz, dx, 0))))):
            return x + dx, z + dz, level
    return origin


def _exit_shipyard_tick1(session, server):
    """Tick 1: clear all shipyard state, teleport to entry point, restore
    combat tab. Wire shape per capture tick 662."""
    origin = getattr(session, "_shipyard_return_coords", None)
    if not getattr(session, "_shipyard_active", False) or origin is None:
        return

    _clear_shipyard_projection(session)
    _flush_varps(session)

    # Delete the preview entity before releasing its instance.
    we_idx = getattr(session, "_shipyard_we_index", None)
    if we_idx is not None:
        from net.worldentity_codecs import remove_shipyard_boat
        we_del = remove_shipyard_boat()
        session.player_info_state._we_pending = (
            we_del, None, None, None, [])
    _release_shipyard_region(session, server.region_repo)
    session.worldentity_ride = None

    destination = _shipyard_exit_tile(server, origin)
    telejump(session, *destination)

    # ── F. Restore combat tab + sidepanel events ──
    from api.player_output.ui_api import _open_sub, SUB_OVERLAY
    combat_level = getattr(session, "combat_level", 3)
    run_client_script(session, CS2_PVP_COMBAT_RANGE, combat_level)
    _open_sub(session, IF_COMBAT_INTERFACE, *SLOT_SIDE0,
              SUB_OVERLAY, "combat_interface")

    # Sidepanel events — capture shows these re-sent on exit tick
    set_sidepanel_events(session, last_slot=40)

    # Combat tab CS2 scripts (capture tick 662)
    run_client_script(session, CS2_PVP_COMBAT_RANGE, combat_level)
    run_client_script(session, CS2_SCRIPT8776,
                      session.username or "", 1, "", 1)
    run_client_script(session, CS2_PVP_COMBAT_RANGE, combat_level)

    # ── G. Clean up session attrs ──
    _forget_shipyard_visit(session)

    # ── H. Schedule arrival tick ──
    queue_action(session, 1, _exit_shipyard_tick2)

    logger.info(f"[{session.username}] SHIPYARD EXIT: teleported to {destination}")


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

    def __init__(self, regions: RegionRepository):
        self.regions = regions

    def _logout(self, session, **kwargs):
        _logout_shipyard(session, self.regions, **kwargs)

    def startup(self, context, server):
        bus = context.event_bus
        self.server = server
        on_player_logout(bus, self._logout)
        bus.subscribe_unbound("dialog_close", _cancel_pending_facility_build)
        for schematic in server.sailing_content.schematics.by_item.values():
            on_op_held(bus, 1, schematic.item_id,
                       lambda session, slot, _schematic=schematic, **kw:
                       _read_schematic(session, slot, schematic=_schematic, **kw))

        # Register OPNPC4 for each known shipwright NPC
        for npc_id in DOCK_BY_SHIPWRIGHT_ID:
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

        placeholder_locs = {h.loc_id for hotspots in server.sailing_content.facilities.hotspots_by_type.values()
                            for h in hotspots}
        for _ph_loc in sorted(placeholder_locs):
            on_op_loc(bus, 1, _ph_loc,
                lambda session, dispatcher=None, info=None, _s=server, **kw:
                    _handle_placeholder_click(session, info or kw, _s))

        # OPLOC5 on built facility locs — "Modify" menu
        facility_locs = {facility.loc_id for facility in server.sailing_content.facilities.facilities.values()}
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
        _register_supply_shop(bus, server)
        for npc_id in (NPC_SHIPYARD_MANAGER, NPC_SHIPYARD_MANAGER_VIS):
            on_op_npc(bus, 4, npc_id,
                lambda session, dispatcher=None, info=None,
                       npc=None, _s=server, **kw:
                    _handle_manager_repair(session, info or kw, _s, npc=npc))

        # ── Omnishop (boat purchase — OPNPC3 on shipwright) ──
        for npc_id in DOCK_BY_SHIPWRIGHT_ID:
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
