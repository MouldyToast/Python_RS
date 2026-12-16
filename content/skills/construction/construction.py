"""
content/skills/construction/construction.py — POH Construction plugin.

Sitting 2 of construction_masterplan_v1.md: the house model, persistence,
and the enter/leave flow with the default garden.  Later sittings extend
this module in place (S3 rooms, S4 build menu, S5 doors/strip, S6+
object interactions).

Port of Zenyte `construction/Construction.java` enterHouse/leaveHouse/
createLandscape/createRooms/addRoof/fillRooms onto rsprox-py
infrastructure:

    Zenyte MapBuilder.copySquare(...)   -> instance_region.allocate_zoned
    Zenyte World.spawnObject overlay    -> LocWorld swap/remove (persistent
                                           _changes replay survives rebuilds)
    Zenyte region-load poll + unlock    -> MAP_BUILD_COMPLETE handshake
                                           (bus "map_build_complete", input-
                                           process patch)
    Zenyte logout-controller teardown   -> bus "pre_save_logout" (logout-
                                           process patch, fires BEFORE the
                                           character save so the persisted
                                           coords are the outside-portal tile)

Faithfulness notes (verbatim Zenyte rules):
  * default house = GARDEN at grid (4,4), plane 1, rotation 1, with
    EXIT_PORTAL built on CENTREPIECE_SPACE at chunk-local (3, 3),
    shape 10, angle 1  (Construction.java:208-210)
  * yard = 9 zones at construction >= 75 else 5 + lvl // 15;
    offset = (10 - yard) // 2; the allocated area is yard x yard and
    house-grid coords map into it via grid - offset
  * landscape: every yard cell gets DUNGEON_LAND at plane 0 and LAND at
    plane 1, rot 0, src level 2 for style 2 / 3 for style 3 / else 0
  * rooms: template chunk + 8 zones east for bank styles, src level =
    style & 3, dest plane = room plane, room rotation
  * roofs: plane > 0 rooms only, at plane + 1, ROOFS_A (base styles) /
    ROOFS_B (bank styles) at style src level, room rotation, skipped
    for open-air rooms and when a room exists directly above
  * fill: live scan of the composed zones for space hotspot ids,
    swapped by matched index to the furniture loc set — the scan finds
    hotspots wherever room rotation put them, so no stored-coordinate
    rotation math is needed (Zenyte refreshObjectsInChunk)
  * varbits on enter: 2176 building mode, 6269 doors-open,
    4744 = 0 when teleport-inside else 1 (inverted, Zenyte
    refreshHouseOptions)

Sitting 2 scope limits (masterplan): own house only ("Friend's house"
declines politely); normal-mode stripping of UNBUILT hotspots is S5, so
normal mode still shows hotspot locs for empty spaces; house location /
style varbits (2187/2188) and the minimap-disable toggle during load are
deferred cosmetics.
"""
from net import interface_output
import logging

from api.config import refs
from engine.plugin.scripts.plugin_script import PluginScript
from engine.game.movement import telejump
from api.stats.stats import STAT_CONSTRUCTION
from api.account.character.persistence_registry import PersistenceSegment
from api.instances.instance_region import (
    get_region_manager, in_instance_area, rotate_zone_local,
)
from api.player_output.ui_api import (
    mes, if_open_overlay, if_open_main_modal, if_close_sub, if_set_text,
    close_modals, run_client_script, FLOATER, OVERLAY_ATMOSPHERE,
)
from api.player_output.output import (
    _synth_sound, _play_player_anim, _send as _send_now,
)
from api.player_output.dialogs import (
    choice_dialog, mesbox, register_pausebutton_handler,
)
from api.cheat.cheat_handler_builder import command, CommandError
from api.skills import production_task
from api.skills.skill_xp import stat_advance
from api.stats.stats import (
    STAT_SMITHING, STAT_COOKING, STAT_FARMING, STAT_RUNECRAFT,
)
from engine.game.inv import _get_inv, inv_count, inv_remove, inv_send

from content.skills.construction.construction_defs import (
    HOUSES, ROOMS, STYLES, FURNITURE, SPACES, OPEN_AIR_ROOMS,
    GROUND_ONLY_ROOMS, DUNGEON_ONLY_ROOMS, ROOM_BY_SLOT,
    HOTSPOT_TO_SPACE, LOC_TO_FURNITURE, CENTER_BY_YARD,
    EXIT_PORTAL_LOC, WINDOW_HOTSPOT, COINS, HAMMER, SAW, NAILS,
    ANIM_BUILD, ANIM_BUILD_FLOOR, ANIM_BUILD_WALL, ANIM_WATERING,
    IF_LOADING, IF_ADD_ROOM, IF_BUILD_MENU, IF_HOUSE_OPTIONS,
    CS_BUILD_MENU_ENTRY,
    CS_BUILD_MENU_LAYOUT, COMPONENT_ROOM_COUNT, SOUND_ENTER_HOUSE,
    VARBIT_BUILDING_MODE, VARBIT_DOORS_OPTION, VARBIT_TELE_INSIDE,
)

from api.script.script_dsl import on_if_button_id
from api.config.refs import components as _comps

logger = logging.getLogger("rsprox.construction")

# STYLES tuple layout (construction_defs):
#   (name, src_level, bank, wall, window, doors_closed, doors_open)
_STYLE_SRC_LEVEL = 1
_STYLE_BANK = 2
_STYLE_WALL = 3
_STYLE_WINDOW = 4
_STYLE_DOORS_CLOSED = 5
_STYLE_DOORS_OPEN = 6

# Chapel "Window space" hotspots (name="Window space" in rev-239
# dump.loc).  Zenyte removeHotspot swaps these to WALL_IDS[decoration]
# in normal mode instead of deleting them outright.
WINDOW_SPACE_HOTSPOTS = frozenset({13730, 13731, 13732, 13733})

# Door hotspot left / right classification — the style's
# doors_closed / doors_open tuples are (left, right).
DOOR_LEFT = frozenset({
    15305, 15307, 15309, 15311, 15313, 15315,   # surface styles
    15317, 15318, 15319,                          # dungeon
    27068,                                        # deathly
})
DOOR_RIGHT = frozenset({
    15306, 15308, 15310, 15312, 15314, 15316,   # surface styles
    15320, 15321, 15322,                          # dungeon
    27069,                                        # deathly
})

# portal loc id -> HOUSES key
PORTAL_TO_HOUSE = {v[2]: k for k, v in HOUSES.items()}

# Build-mode door hotspots (op5 "Build", name "Door hotspot").  One
# L/R pair per house style plus the six dungeon variants — all present
# inside the room templates, verified in rev-239 loc.sym.
DOOR_HOTSPOTS = frozenset({
    15305, 15306,   # poh_hotspot_doorl/r_brimhaven   (tropical wood)
    15307, 15308,   # poh_hotspot_doorl/r_lumbridge   (basic stone)
    15309, 15310,   # poh_hotspot_doorl/r_pollnivneach (whitewashed)
    15311, 15312,   # poh_hotspot_doorl/r_rellekka    (fremennik)
    15313, 15314,   # poh_hotspot_doorl/r_rimmington  (basic wood)
    15315, 15316,   # poh_hotspot_doorl/r_yanille     (fancy stone)
    15317, 15318, 15319, 15320, 15321, 15322,   # poh_hotspot_door_dungeon 1-6
    27068, 27069,   # poh_hotspot_doorl/r_deathly
})

# All POH door loc IDs (closed + open, every style).  Keyed handlers
# registered on these bypass the generic door_mechanics system and use
# the Zenyte HouseDoor.java coordinate-based open/close logic instead.
_POH_DOOR_IDS = frozenset({
    13100, 13101, 13102, 13103,   # village (basic wood)
    13107, 13108, 13109, 13110,   # rellekka (fremennik)
    13118, 13119, 13120, 13121,   # yanille (basic/fancy stone, whitewashed, tropical)
    27084, 27085, 27086, 27087,   # deathly mansion
})

# Zenyte roomPreview filter: on planes above the dungeon only locs
# carrying a "Build" op are previewed.  We approximate that with the
# rev-239-verified hotspot universe (furniture spaces + door + window
# hotspots) rather than parsing loc op strings.
PREVIEW_LOCS = frozenset(HOTSPOT_TO_SPACE) | DOOR_HOTSPOTS | {
    WINDOW_HOTSPOT}

# Staircase hall bookkeeping for the _DS auto-mutation on create.
_HALL_STAIR_SPACE = {"SKILL_HALL": "SKILL_HALL_STAIRCASE",
                     "QUEST_HALL": "QUEST_HALL_STAIRCASE"}
_HALL_TO_DS = {"SKILL_HALL": "SKILL_HALL_DS",
               "SKILL_HALL_DS": "SKILL_HALL_DS",
               "QUEST_HALL": "QUEST_HALL_DS",
               "QUEST_HALL_DS": "QUEST_HALL_DS"}
_DS_STAIR_SPACE = {"SKILL_HALL_DS": "SKILL_HALL_STAIRCASE_DS",
                   "QUEST_HALL_DS": "QUEST_HALL_STAIRCASE_DS"}

# Watering cans, any charge (5331 watering_can_0 .. 5340 _8; 5332 is
# the noted cert and excluded).
WATERING_CANS = (5331, 5333, 5334, 5335, 5336, 5337, 5338, 5339, 5340)

# Nail id -> bend% (Zenyte max(index*10, 5) over the best-first NAILS
# order: rune 5, adamant 10, mithril 20, black 30, steel 40, iron 50,
# bronze 60 — approximation, wiki-exact rates are a masterplan item).
NAIL_BEND = {nid: max(i * 10, 5) for i, nid in enumerate(NAILS)}

# ── POH door helpers (Zenyte HouseDoor.java) ─────────────────────
# POH doors sit on room-boundary edges (chunk-local 0 or 7) at
# positions 3 and 4.  Open/close is determined by rotation vs edge,
# not by comparing against a closed/open ID table.

def _poh_process_half(loc_world, x, z, level):
    """Process one door half at (x, z).  Finds the wall-layer loc,
    checks if it's a POH door, and toggles it."""
    entry = loc_world._changes.get((x, z, level, 0))   # layer 0 = wall
    if entry is None or entry.get("deleted"):
        return
    old_id = entry["id"]
    if old_id not in _POH_DOOR_IDS:
        return
    old_angle = entry["angle"]
    old_shape = entry.get("shape", 0)
    cx, cz = x & 7, z & 7

    # Zenyte handleDoor: closed when rotation matches the edge's
    # resting angle.
    if ((cx == 0 and old_angle == 0) or (cx == 7 and old_angle == 2)
            or (cz == 0 and old_angle == 3)
            or (cz == 7 and old_angle == 1)):
        new_id, new_x, new_z, new_rot = _poh_open(old_id, x, z, cx, cz)
    else:
        new_id, new_x, new_z, new_rot = _poh_close(old_id, x, z, cx, cz)

    loc_world.remove_loc(x, z, level, old_id, old_shape, old_angle)
    loc_world.place_loc(new_x, new_z, level, new_id, old_shape, new_rot)


def _poh_open(old_id, x, z, cx, cz):
    """Zenyte openDoor: move outward from room centre, ID += 2."""
    if cz == 0 or cz == 7:
        nz = z + (1 if cz == 7 else -1)
        rot = 0 if cx == 3 else (2 if cx == 4 else 0)
        return old_id + 2, x, nz, rot
    else:
        nx = x + (1 if cx == 7 else -1)
        rot = 3 if cz == 3 else (1 if cz == 4 else 0)
        return old_id + 2, nx, z, rot


def _poh_close(old_id, x, z, cx, cz):
    """Zenyte closeDoor: move inward toward room centre, ID -= 2."""
    if cz == 0 or cz == 7:
        nz = z + (1 if cz == 7 else -1)
        rot = 3 if cz == 7 else 1
        return old_id - 2, x, nz, rot
    else:
        nx = x + (1 if cx == 7 else -1)
        rot = 0 if cx == 7 else 2
        return old_id - 2, nx, z, rot


# cache level_requirement stat name -> STAT_* id (secondary reqs).
_REQ_STAT = {"smithing": STAT_SMITHING, "cooking": STAT_COOKING,
             "farming": STAT_FARMING, "runecraft": STAT_RUNECRAFT}

_STAIR_SPACES = frozenset({"SKILL_HALL_STAIRCASE",
                           "QUEST_HALL_STAIRCASE",
                           "SKILL_HALL_STAIRCASE_DS",
                           "QUEST_HALL_STAIRCASE_DS"})
_HALL_STAIR_TO_DS_SPACE = {"SKILL_HALL_STAIRCASE":
                           "SKILL_HALL_STAIRCASE_DS",
                           "QUEST_HALL_STAIRCASE":
                           "QUEST_HALL_STAIRCASE_DS"}

_DS_ROOM_TO_PLAIN = {"SKILL_HALL_DS": "SKILL_HALL",
                     "QUEST_HALL_DS": "QUEST_HALL"}

# Built loc ids whose op4 is "Upgrade" at rev 239.  For any hotspot
# space that contains an upgrade chain (at least one upg=True entry),
# every non-final entry is an upgrade SOURCE — the cache gives it
# op4=Upgrade because you can upgrade FROM it.  The final entry has
# no op4 (nothing to upgrade to).  This correctly includes base-tier
# entries like RESTORATION_POOL (29237) and WOODEN_WORKBENCH (6791)
# which have no upg flag but DO have op4=Upgrade in the cache.
UPGRADE_LOCS = frozenset(
    loc
    for _spots, fkeys in SPACES.values()
    if any(FURNITURE.get(fk, {}).get("upg") for fk in fkeys)
    for fk in fkeys[:-1]
    for loc in FURNITURE.get(fk, {}).get("locs", ()))

# Every built furniture loc (op5 "Remove" routing).
BUILT_LOCS = frozenset(LOC_TO_FURNITURE)


# ─────────────────────────────────────────────────────────────────────
# House model (Zenyte RoomReference / FurnitureData)
# ─────────────────────────────────────────────────────────────────────

class FurnitureItem:
    """One built furniture on one hotspot group of a room.

    x/z are chunk-local template coords (0-7, PRE-rotation) — the
    persistence identity of which hotspot instance this is.  shape/rot
    are the hotspot's template loc shape and angle.  The live world
    position is re-discovered by scanning the composed zone (fill), so
    these fields are identity + future-proofing, not placement math.
    """

    __slots__ = ("space", "furniture", "x", "z", "shape", "rot")

    def __init__(self, space, furniture, x, z, shape, rot):
        self.space = space
        self.furniture = furniture
        self.x = x
        self.z = z
        self.shape = shape
        self.rot = rot

    def to_dict(self):
        return {"space": self.space, "furniture": self.furniture,
                "x": self.x, "z": self.z, "shape": self.shape,
                "rot": self.rot}

    @classmethod
    def from_dict(cls, d):
        return cls(d["space"], d.get("furniture"), d["x"], d["z"],
                   d.get("shape", 10), d.get("rot", 0))


class Room:
    """Zenyte RoomReference."""

    __slots__ = ("kind", "grid_x", "grid_z", "plane", "rot", "furniture")

    def __init__(self, kind, grid_x, grid_z, plane, rot, furniture=None):
        self.kind = kind
        self.grid_x = grid_x
        self.grid_z = grid_z
        self.plane = plane
        self.rot = rot
        self.furniture = furniture if furniture is not None else []

    def to_dict(self):
        return {"kind": self.kind, "gx": self.grid_x, "gz": self.grid_z,
                "plane": self.plane, "rot": self.rot,
                "furniture": [f.to_dict() for f in self.furniture]}

    @classmethod
    def from_dict(cls, d):
        return cls(d["kind"], d["gx"], d["gz"], d["plane"], d["rot"],
                   [FurnitureItem.from_dict(f)
                    for f in d.get("furniture", ())])


class House:
    """The persisted per-player house."""

    __slots__ = ("location", "style", "rooms", "build_mode",
                 "doors_option", "tele_inside")

    def __init__(self, location="RIMMINGTON", style=0, rooms=None,
                 build_mode=True, doors_option=0, tele_inside=True):
        self.location = location
        self.style = style
        self.rooms = rooms if rooms is not None else []
        self.build_mode = build_mode
        self.doors_option = doors_option   # 0=closed, 1=open, 2=none
        self.tele_inside = tele_inside

    def room_at(self, grid_x, grid_z, plane):
        for r in self.rooms:
            if (r.grid_x == grid_x and r.grid_z == grid_z
                    and r.plane == plane):
                return r
        return None

    def to_dict(self):
        return {"location": self.location, "style": self.style,
                "build_mode": self.build_mode,
                "doors_option": self.doors_option,
                "tele_inside": self.tele_inside,
                "rooms": [r.to_dict() for r in self.rooms]}

    @classmethod
    def from_dict(cls, d):
        loc = d.get("location", "RIMMINGTON")
        if loc not in HOUSES:
            loc = "RIMMINGTON"
        style = d.get("style", 0)
        if not (0 <= style < len(STYLES)):
            style = 0
        # doors_option: prefer new key, fall back to old bool key.
        doors = d.get("doors_option", None)
        if doors is None:
            doors = 1 if d.get("doors_open", False) else 0
        return cls(loc, style,
                   [Room.from_dict(r) for r in d.get("rooms", ())],
                   d.get("build_mode", True), int(doors),
                   d.get("tele_inside", True))


def _default_rooms():
    """Zenyte Construction.java:208-210 — the fresh-house garden."""
    garden = Room("GARDEN", 4, 4, 1, 1)
    garden.furniture.append(
        FurnitureItem("CENTREPIECE_SPACE", "EXIT_PORTAL", 3, 3, 10, 1))
    return [garden]


class ActiveHouse:
    """A composed, entered house instance."""

    __slots__ = ("owner", "house", "region", "yard", "off",
                 "occupants", "pending_load", "portal_tile",
                 "nexus_tile", "amulet_xeric", "amulet_digsite")

    def __init__(self, owner, house, region, yard, off):
        self.owner = owner
        self.house = house
        self.region = region
        self.yard = yard
        self.off = off
        self.occupants = set()
        self.pending_load = set()
        self.portal_tile = None      # world (x, z, level) of exit portal
        self.nexus_tile = None       # (x, z, level, loc_id, shape, angle)
        self.amulet_xeric = None     # (x, z, level, loc_id, shape, angle)
        self.amulet_digsite = None   # (x, z, level, loc_id, shape, angle)


# ─────────────────────────────────────────────────────────────────────
# Persistence
# ─────────────────────────────────────────────────────────────────────

class ConstructionPersistence(PersistenceSegment):
    key = "construction"

    def save(self, session):
        house = getattr(session, "poh_house", None)
        if house is None:
            return None
        return house.to_dict()

    def load(self, session, data):
        try:
            session.poh_house = House.from_dict(data)
        except Exception:
            logger.exception(
                f"[{session.username}] corrupt construction save — "
                f"resetting house")
            session.poh_house = None


# ─────────────────────────────────────────────────────────────────────
# The plugin
# ─────────────────────────────────────────────────────────────────────

class ConstructionPlugin(PluginScript):

    def __init__(self):
        self.server = None
        self.bus = None
        self._active = {}       # owner username -> ActiveHouse

    # ── startup ──────────────────────────────────────────────────

    def startup(self, context, server):
        bus = context.event_bus
        self.server = server
        self.bus = bus

        reg = getattr(server, "persistence_registry", None)
        if reg is not None:
            reg.register(ConstructionPersistence())
        else:
            logger.warning("persistence_registry missing — houses will "
                           "not save")

        # House portals: op1 Enter / op2 Home / op3 Build mode /
        # op4 Friend's house (rev-239 dump.loc, poh_*_portal).
        for portal_id in PORTAL_TO_HOUSE:
            bus.subscribe("loc_op1", portal_id, self._portal_enter)
            bus.subscribe("loc_op2", portal_id, self._portal_home)
            bus.subscribe("loc_op3", portal_id, self._portal_build)
            bus.subscribe("loc_op4", portal_id, self._portal_friend)

        # Exit portal inside the house: op1 Enter leaves.
        bus.subscribe("loc_op1", EXIT_PORTAL_LOC, self._exit_portal)

        # Door hotspots (op5 "Build") — room creation / removal entry.
        for hotspot_id in DOOR_HOTSPOTS:
            bus.subscribe("loc_op5", hotspot_id, self._door_hotspot)
        # POH door open/close: keyed on each door loc ID so they
        # fire BEFORE the generic "Open"/"Close" text handlers in
        # doors.py.  Zenyte HouseDoor.java — coordinate-based logic.
        for door_id in _POH_DOOR_IDS:
            bus.subscribe("loc_op1", door_id, self._poh_door_click)

        # Interface 212 room pick (client cc_resume_pausebutton,
        # sub == poh_room slot) + pending-state clear on close.
        register_pausebutton_handler(IF_ADD_ROOM, self._room_menu_pick)
        bus.subscribe("if_close", IF_ADD_ROOM, self._on_add_room_close)

        # Furniture hotspots (op5 "Build") -> the 458 build menu.
        # Hotspot and built loc-id universes are disjoint (verified),
        # so op5 routing is unambiguous.
        for spot_id in HOTSPOT_TO_SPACE:
            bus.subscribe("loc_op5", spot_id, self._furniture_hotspot)
        # Built furniture: op5 "Remove", op4 "Upgrade" (upg tiers).
        for built_id in BUILT_LOCS:
            bus.subscribe("loc_op5", built_id, self._remove_clicked)
        for upg_id in UPGRADE_LOCS:
            bus.subscribe("loc_op4", upg_id, self._upgrade_clicked)
        register_pausebutton_handler(IF_BUILD_MENU, self._build_menu_pick)
        bus.subscribe("if_close", IF_BUILD_MENU, self._on_build_menu_close)

        # Hammer loop rides the shared production driver.
        production_task.register("poh_build_task")
        bus.subscribe_unbound("player_tick", self._build_tick)

        # New engine events (Sitting 2 patches).
        bus.subscribe_unbound("map_build_complete", self._on_map_built)
        bus.subscribe_unbound("pre_save_logout", self._on_pre_save_logout)
        bus.subscribe_unbound("session_login", self._on_session_login)

        # House Options interface (370 poh_options) — opened from
        # settings_side:houseoptions (116:31).
        on_if_button_id(bus, *_comps.settings_side_houseoptions,
                        self._open_house_options)
        # Buttons inside the interface.
        on_if_button_id(bus, 370, 5, self._opt_build_mode_on)   # build_mode_on
        on_if_button_id(bus, 370, 6, self._opt_build_mode_off)  # build_mode_off
        on_if_button_id(bus, 370, 20, self._opt_expel_guests)   # expel_guests
        on_if_button_id(bus, 370, 21, self._opt_leave_house)    # leave_house
        on_if_button_id(bus, 370, 22, self._opt_call_servant)   # call_servant
        # Door option buttons (radio + icon, all send IF_BUTTON).
        for comp in (14, 15):   # doors_closed radio + icon
            on_if_button_id(bus, 370, comp, self._opt_doors_closed)
        for comp in (16, 17):   # doors_open icon + radio
            on_if_button_id(bus, 370, comp, self._opt_doors_open)
        for comp in (18, 19):   # doors_none icon + radio
            on_if_button_id(bus, 370, comp, self._opt_doors_none)
        # Tele inside toggle buttons.
        on_if_button_id(bus, 370, 8, self._opt_tele_inside)     # tele_on
        on_if_button_id(bus, 370, 9, self._opt_tele_outside)    # tele_off
        # Persist tele on interface close (doors handled by re-enter).
        bus.subscribe("if_close", IF_HOUSE_OPTIONS, self._on_house_options_close)

        _register_commands(context, self, server)

        # ── Per-room object interactions ──────────────────────────
        # Each room file exports register_interactions(bus) when it
        # has handlers.  Adding interactions to a room = adding the
        # function there + one import line here.
        from content.skills.construction.rooms.superior_garden import (
            register_interactions as _reg_superior_garden,
        )
        _reg_superior_garden(bus)
        from content.skills.construction.rooms.portal_nexus import (
            register_interactions as _reg_portal_nexus,
        )
        _reg_portal_nexus(bus)

        # Dungeon entrance centrepiece (loc 4529): op1 = Enter,
        # op4 = Remove-room (remove the dungeon room below).
        bus.subscribe("loc_op1", 4529, self._dungeon_enter)
        bus.subscribe("loc_op4", 4529, self._dungeon_remove_room)

        # POH staircase locs — ladders.py already registered climb
        # handlers (via pass 2 heuristic: Climb-up / Climb-down /
        # Climb in _UP_OPS / _DOWN_OPS).  Those handlers compute the
        # correct destination tile.  Construction wraps them with a
        # gate: if the destination room doesn't exist yet, show the
        # build dialogue instead of climbing.
        for loc_id, dlevel in ((13497, +1), (13499, +1), (13501, +1),
                               (13498, -1), (13500, -1), (13502, -1)):
            saved = bus._keyed.get(("loc_op1", loc_id))
            bus._keyed[("loc_op1", loc_id)] = \
                self._make_stair_gate(dlevel, saved)

        # Spiral staircases — op1 "Climb" gets a choice dialogue
        # inside a POH; op2/op3 are gated like regular stairs.
        for loc_id in (13503, 13505):
            saved_up = bus._keyed.get(("loc_op2", loc_id))
            saved_down = bus._keyed.get(("loc_op3", loc_id))
            bus._keyed[("loc_op1", loc_id)] = \
                self._make_spiral_gate(saved_up, saved_down)
            bus._keyed[("loc_op2", loc_id)] = \
                self._make_stair_gate(+1, saved_up)
            bus._keyed[("loc_op3", loc_id)] = \
                self._make_stair_gate(-1, saved_down)

        logger.info(
            f"Construction: {len(FURNITURE)} furniture, "
            f"{len(SPACES)} spaces, {len(ROOMS)} rooms, "
            f"{len(PORTAL_TO_HOUSE)} house portals")

    # ── portal ops ───────────────────────────────────────────────

    def _house_of(self, session):
        house = getattr(session, "poh_house", None)
        if house is None:
            house = House()
            session.poh_house = house
        return house

    def _gate_portal(self, session, info):
        """Own-location check: a portal only serves the house that
        lives there."""
        house = self._house_of(session)
        here = PORTAL_TO_HOUSE.get(info["id"])
        if here != house.location:
            mes(session,
                f"Your house is in "
                f"{house.location.replace('_', ' ').title()}.")
            return None
        return house

    def _portal_enter(self, session, info, **_):
        house = self._gate_portal(session, info)
        if house is not None:
            self.enter_house(session, house.build_mode)

    def _portal_home(self, session, info, **_):
        house = self._gate_portal(session, info)
        if house is not None:
            self.enter_house(session, False)

    def _portal_build(self, session, info, **_):
        house = self._gate_portal(session, info)
        if house is not None:
            self.enter_house(session, True)

    def _portal_friend(self, session, **_):
        mes(session, "Visiting a friend's house is not available yet.")

    def _exit_portal(self, session, **_):
        active = getattr(session, "poh_active", None)
        if active is None:
            return
        self.leave_house(session)

    # ── enter / leave ────────────────────────────────────────────

    def enter_house(self, session, build_mode, spawn=None):
        """Compose the player's house and move them in.

        spawn: optional (grid_x, grid_z, local_x, local_z, plane)
        relational tile for rebuilds (S3) — None lands at the yard
        centre (Zenyte getCenter)."""
        mgr = get_region_manager()
        if mgr is None:
            mes(session, "Instancing is not available.")
            return

        house = self._house_of(session)
        house.build_mode = bool(build_mode)
        if not house.rooms:
            house.rooms = _default_rooms()

        # Re-entry / mode switch tears the old copy down first.
        old = self._active.pop(session.username, None)
        if old is not None:
            self._teardown(old)

        level = session.stats[STAT_CONSTRUCTION][0]
        yard = 9 if level >= 75 else 5 + level // 15
        off = (10 - yard) // 2

        placements = self._build_placements(house, yard, off)
        region = mgr.allocate_zoned(placements, yard, yard)

        active = ActiveHouse(session.username, house, region, yard, off)
        self._active[session.username] = active

        # Loading screen + room count text before the map lands.
        if_open_overlay(session, IF_LOADING, OVERLAY_ATMOSPHERE)
        if_set_text(session, COMPONENT_ROOM_COUNT,
                    f"Number of rooms: {len(house.rooms)}")
        self._send_house_varbits(session, house)

        self._fill_rooms(active, session)

        if spawn is not None:
            gx, gz, lx, lz, plane = spawn
            tx = region.base_x + ((gx - off) << 3) + lx
            tz = region.base_z + ((gz - off) << 3) + lz
        else:
            cx, cz = CENTER_BY_YARD[yard]
            tx, tz, plane = region.base_x + cx, region.base_z + cz, 1
        telejump(session, tx, tz, plane)
        # Force a REBUILD_REGION on the next tick — the old build_center
        # may overlap with the new instance slot, causing
        # build_area_processor to skip the rebuild (player doesn't cross
        # the 16-tile boundary).  Zeroing it guarantees the boundary
        # check fires.
        session.build_center_x = 0
        session.build_center_z = 0

        active.occupants.add(session)
        active.pending_load.add(session)
        session.poh_active = active
        logger.info(
            f"[{session.username}] entered house: {len(house.rooms)} "
            f"room(s), yard {yard}, build_mode={house.build_mode}, "
            f"slot base=({region.base_x},{region.base_z})")

    def leave_house(self, session):
        """Move the player to the outside portal and tear the copy
        down when it empties."""
        active = getattr(session, "poh_active", None)
        if active is None:
            return
        self._clear_preview(session)
        session.poh_pending_create = None
        session.poh_active = None
        active.occupants.discard(session)
        active.pending_load.discard(session)

        # Loading overlay may still be up if they bailed instantly.
        if_close_sub(session, OVERLAY_ATMOSPHERE, "poh_loading")
        self._clear_house_varbits(session)

        house = active.house
        _, _, _, (ox, oz) = HOUSES[house.location]
        telejump(session, ox, oz, 0)

        if not active.occupants:
            self._active.pop(active.owner, None)
            self._teardown(active)
        logger.info(f"[{session.username}] left house -> "
                    f"{house.location} ({ox},{oz})")

    def _teardown(self, active):
        region = active.region
        loc_world = getattr(self.server, "loc_world", None)
        if loc_world is not None:
            loc_world.clear_rect(
                region.base_x, region.base_z,
                region.base_x + region.width_tiles,
                region.base_z + region.length_tiles)
        mgr = get_region_manager()
        if mgr is not None and mgr.is_active(region):
            mgr.free(region)

    # ── engine events ────────────────────────────────────────────

    def _on_map_built(self, session, **_):
        active = getattr(session, "poh_active", None)
        if active is None or session not in active.pending_load:
            return
        active.pending_load.discard(session)
        if_close_sub(session, OVERLAY_ATMOSPHERE, "poh_loading")
        _synth_sound(session, SOUND_ENTER_HOUSE)
        # Send nexus portal loc override so op1 shows the correct
        # destination name (or is hidden) from the moment the portal
        # is visible.
        nexus = getattr(active, "nexus_tile", None)
        if nexus:
            nx, nz, nlevel, nloc, nshape, nangle = nexus
            dest_id = session.varps.get_varbit(refs.varbits.poh_nexus_left_click)  # _VB_LEFT_CLICK
            from content.skills.construction.rooms.portal_nexus import (
                _send_nexus_loc_override,
            )
            _send_nexus_loc_override(session, nloc, nx, nz, nlevel,
                                     dest_id)
        from content.skills.construction.rooms.portal_nexus import (
            apply_amulet_overrides,
        )
        apply_amulet_overrides(session, active)

    def _on_pre_save_logout(self, session, **_):
        # Fires BEFORE the character save — the persisted coords must
        # be the outside-portal tile, never instance space (mirrors
        # InstanceManager.handle_logout ordering).
        if getattr(session, "poh_active", None) is not None:
            self.leave_house(session)

    def _on_session_login(self, session, **_):
        # Safety net: a crash between free() and the save can persist
        # instance coords.  Nothing exists there after a restart.
        if in_instance_area(session.cur_x):
            house = self._house_of(session)
            _, _, _, (ox, oz) = HOUSES[house.location]
            session.cur_x, session.cur_z, session.cur_level = ox, oz, 0
            logger.warning(
                f"[{session.username}] login inside instance space — "
                f"relocated to {house.location}")

    # ── varbits ──────────────────────────────────────────────────

    def _send_house_varbits(self, session, house):
        vb = session.varps
        vb.set_varbit(VARBIT_BUILDING_MODE, 1 if house.build_mode else 0)
        vb.set_varbit(VARBIT_DOORS_OPTION, house.doors_option)
        # Inverted on the wire (Zenyte refreshHouseOptions).
        vb.set_varbit(VARBIT_TELE_INSIDE, 0 if house.tele_inside else 1)

    def _clear_house_varbits(self, session):
        session.varps.set_varbit(VARBIT_BUILDING_MODE, 0)

    # ── House Options interface (370 poh_options) ────────────────

    def _open_house_options(self, session, **_):
        """Settings panel → House Options button."""
        from api.player_output.ui_api import if_open_side
        if_open_side(session, IF_HOUSE_OPTIONS)
        house = self._house_of(session)
        if_set_text(session, COMPONENT_ROOM_COUNT,
                    f"Number of rooms: {len(house.rooms)}")
        # Ensure varbits reflect current state (the onload scripts
        # read them to draw radio buttons).
        self._send_house_varbits(session, house)
        # Cache has icon_doors_none (370:18) at x=63 — between the
        # closed and open icons.  Move it to x=144 beside its radio
        # button (370:19 at x=163).
        _send_now(session, *interface_output.set_position(370, 18, 143, 123),
                  "IF_SETPOSITION(poh_options:icon_doors_none)")

    def _opt_build_mode_on(self, session, **_):
        active = getattr(session, "poh_active", None)
        if active is None:
            return
        if active.house.build_mode:
            return  # already on
        close_modals(session)
        self.enter_house(session, True)

    def _opt_build_mode_off(self, session, **_):
        active = getattr(session, "poh_active", None)
        if active is None:
            return
        if not active.house.build_mode:
            return  # already off
        close_modals(session)
        self.enter_house(session, False)

    def _opt_leave_house(self, session, **_):
        if getattr(session, "poh_active", None) is None:
            return
        close_modals(session)
        self.leave_house(session)

    def _opt_expel_guests(self, session, **_):
        mes(session, "Expelling guests is not available yet.")

    def _opt_call_servant(self, session, **_):
        mes(session, "Servants are not available yet.")

    # ── door option handlers ─────────────────────────────────────

    def _set_doors_option(self, session, opt):
        active = getattr(session, "poh_active", None)
        if active is None:
            return
        house = active.house
        if house.doors_option == opt:
            return  # already set
        house.doors_option = opt
        session.varps.set_varbit(VARBIT_DOORS_OPTION, opt)
        if not house.build_mode:
            # Rebuild to re-place doors (same as build mode toggle).
            spawn = self._relational_spawn(session, active)
            close_modals(session)
            self.enter_house(session, False, spawn=spawn)

    def _opt_doors_closed(self, session, **_):
        self._set_doors_option(session, 0)

    def _opt_doors_open(self, session, **_):
        self._set_doors_option(session, 1)

    def _opt_doors_none(self, session, **_):
        self._set_doors_option(session, 2)

    # ── POH door open/close (Zenyte HouseDoor.java) ──────────────

    def _poh_door_click(self, session, info, dispatcher=None, **_):
        """Op1 on a POH door loc.  If inside a house, use the custom
        coordinate-based logic.  If outside (the same loc ID placed
        in the overworld), delegate to the generic door handler."""
        active = getattr(session, "poh_active", None)
        if active is None:
            # Not in a POH — fall back to generic door system.
            from api.locs.door_state import (
                handle_door_open, handle_door_close)
            defn = self.server.entity_defs.locs.get(info["id"])
            op1 = (defn.ops.get(1, "") if defn else "").lower()
            if op1 == "open":
                handle_door_open(session, dispatcher, info)
            elif op1 == "close":
                handle_door_close(session, dispatcher, info)
            return

        loc_world = self.server.loc_world
        x, z = info["x"], info["z"]
        level = session.cur_level
        cx, cz = x & 7, z & 7

        # Process the PARTNER half first, then the clicked half
        # (Zenyte order: partner → self).
        if cz == 0 or cz == 7:
            if cx == 3:
                _poh_process_half(loc_world, x + 1, z, level)
            elif cx == 4:
                _poh_process_half(loc_world, x - 1, z, level)
        elif cx == 0 or cx == 7:
            if cz == 3:
                _poh_process_half(loc_world, x, z + 1, level)
            elif cz == 4:
                _poh_process_half(loc_world, x, z - 1, level)

        _poh_process_half(loc_world, x, z, level)
        _synth_sound(session, 62)   # SYNTH_DOOR_OPEN

    def _opt_tele_inside(self, session, **_):
        active = getattr(session, "poh_active", None)
        if active is None:
            return
        active.house.tele_inside = True
        session.varps.set_varbit(VARBIT_TELE_INSIDE, 0)

    def _opt_tele_outside(self, session, **_):
        active = getattr(session, "poh_active", None)
        if active is None:
            return
        active.house.tele_inside = False
        session.varps.set_varbit(VARBIT_TELE_INSIDE, 1)

    def _on_house_options_close(self, session, **_):
        """Safety-net sync on close. Door/tele handlers already
        persist state; this catches any edge cases."""
        pass

    # ── map composition (masterplan §4) ──────────────────────────

    def _build_placements(self, house, yard, off):
        """(dest_dx, dest_dz, dest_level, src_zx, src_zz, src_level,
        rot) list for allocate_zoned — Zenyte createLandscape +
        createRooms + addRoof."""
        style = STYLES[house.style]
        bank_dx = 8 if style[_STYLE_BANK] else 0
        src_lvl = style[_STYLE_SRC_LEVEL]
        land_lvl = 2 if house.style == 2 else 3 if house.style == 3 else 0

        land_zx, land_zz = ROOMS["LAND"]["chunk"]
        dung_zx, dung_zz = ROOMS["DUNGEON_LAND"]["chunk"]
        roofs = ROOMS["ROOFS_B" if bank_dx else "ROOFS_A"]["chunk"]

        plc = {}
        for ax in range(yard):
            for az in range(yard):
                plc[(ax, az, 0)] = (dung_zx, dung_zz, land_lvl, 0)
                plc[(ax, az, 1)] = (land_zx, land_zz, land_lvl, 0)

        in_yard = []
        for room in house.rooms:
            ax, az = room.grid_x - off, room.grid_z - off
            if not (0 <= ax < yard and 0 <= az < yard):
                logger.warning(
                    f"room {room.kind} at grid "
                    f"({room.grid_x},{room.grid_z}) outside the "
                    f"level-{yard} yard — not composed")
                continue
            rzx, rzz = ROOMS[room.kind]["chunk"]
            plc[(ax, az, room.plane)] = (
                rzx + bank_dx, rzz, src_lvl, room.rot & 3)
            in_yard.append((room, ax, az))

        for room, ax, az in in_yard:
            if room.kind in OPEN_AIR_ROOMS or room.plane <= 0:
                continue
            if house.room_at(room.grid_x, room.grid_z, room.plane + 1):
                continue
            plc[(ax, az, room.plane + 1)] = (
                roofs[0], roofs[1], src_lvl, room.rot & 3)

        return [(dx, dz, lvl, szx, szz, slvl, rot)
                for (dx, dz, lvl), (szx, szz, slvl, rot)
                in sorted(plc.items())]

    # ── furniture overlay (Zenyte fillRooms, S2: built swaps) ────

    def _fill_rooms(self, active, session=None):
        """Swap hotspot locs for built furniture, then strip unbuilt
        hotspots in normal mode (Zenyte refreshObjectsInChunk).

        Pass 1 — built-furniture overlay: for every FurnitureItem on
        every room, swap the template hotspot loc for the built loc
        (and update loc_angles so pass 2 sees the post-swap state).

        Pass 2 — normal-mode stripping: when build_mode is False,
        re-scan each room's tiles and remove any loc still in the
        PREVIEW_LOCS set (unbuilt hotspots, door hotspots, window
        fillers).  In build mode this pass is skipped so all hotspots
        remain clickable."""
        house = active.house
        loc_world = getattr(self.server, "loc_world", None)
        if loc_world is None:
            return
        la = loc_world.loc_angles

        # Pass 1: swap built furniture onto hotspots.
        swapped = 0
        for room in house.rooms:
            tiles = self._room_tiles(active, room)
            for item in room.furniture:
                if item.furniture is None:
                    continue
                swapped += self._apply_item(active, room, item, tiles)

        # Pass 2a: WINDOW_HOTSPOT → style window (ALL modes).
        # Zenyte refreshWindows swaps the transparent wall filler to the
        # real window regardless of build mode.
        style = STYLES[house.style]
        win_swapped = 0
        for room in house.rooms:
            tiles = self._room_tiles(active, room)
            for x, z, loc_id, shape, angle in tiles:
                if loc_id != WINDOW_HOTSPOT:
                    continue
                win = style[_STYLE_WINDOW]
                loc_world.swap_loc(x, z, room.plane,
                                   loc_id, shape, angle, win)
                la.pop((x, z, room.plane, loc_id), None)
                la[(x, z, room.plane, win)] = (shape, angle)
                win_swapped += 1

        # Pass 2b: strip / replace remaining hotspots in normal mode.
        # Door hotspots → style door locs; chapel "Window space"
        # hotspots → style wall; everything else in PREVIEW_LOCS →
        # removed.
        stripped = 0
        if not house.build_mode:
            doors_opt = house.doors_option
            wall = style[_STYLE_WALL]
            for room in house.rooms:
                tiles = self._room_tiles(active, room)
                for x, z, loc_id, shape, angle in tiles:
                    if loc_id not in PREVIEW_LOCS:
                        continue
                    if loc_id in DOOR_HOTSPOTS:
                        if doors_opt == 2 \
                                or room.kind in OPEN_AIR_ROOMS:
                            # No doors, or open-air room (no walls)
                            # — strip hotspot.  Zenyte addDoors skips
                            # GARDEN/FORMAL_GARDEN/SUPERIOR_GARDEN/
                            # MENAGERIE_OUTDOORS entirely.
                            loc_world.remove_loc(x, z, room.plane,
                                                 loc_id, shape, angle)
                            la.pop((x, z, room.plane, loc_id), None)
                        else:
                            pair = style[_STYLE_DOORS_CLOSED] \
                                if doors_opt == 0 \
                                else style[_STYLE_DOORS_OPEN]
                            side = 0 if loc_id in DOOR_LEFT else 1
                            door = pair[side]
                            loc_world.swap_loc(x, z, room.plane,
                                               loc_id, shape, angle,
                                               door)
                            la.pop((x, z, room.plane, loc_id), None)
                            la[(x, z, room.plane, door)] = \
                                (shape, angle)
                    elif loc_id in WINDOW_SPACE_HOTSPOTS:
                        # Chapel "Window space" → style wall (Zenyte
                        # removeHotspot).
                        loc_world.swap_loc(x, z, room.plane,
                                           loc_id, shape, angle, wall)
                        la.pop((x, z, room.plane, loc_id), None)
                        la[(x, z, room.plane, wall)] = (shape, angle)
                    else:
                        # Unbuilt furniture hotspot — strip.
                        loc_world.remove_loc(x, z, room.plane,
                                             loc_id, shape, angle)
                        la.pop((x, z, room.plane, loc_id), None)
                    stripped += 1

        if swapped or win_swapped or stripped:
            logger.info(f"house fill: {swapped} swap(s), "
                        f"{win_swapped} window(s), "
                        f"{stripped} replaced/stripped "
                        f"(build_mode={house.build_mode})")

    def _room_tiles(self, active, room):
        """[(x, z, loc_id, shape, angle), ...] of the room's composed
        zone at its plane — the live scan the fill / build / remove
        passes share (Zenyte refreshObjectsInChunk)."""
        loc_world = self.server.loc_world
        x0 = active.region.base_x + ((room.grid_x - active.off) << 3)
        z0 = active.region.base_z + ((room.grid_z - active.off) << 3)
        out = []
        for (x, z, level, loc_id), (shape, angle) in \
                list(loc_world.loc_angles.items()):
            if level == room.plane and x0 <= x < x0 + 8 and \
                    z0 <= z < z0 + 8:
                out.append((x, z, loc_id, shape, angle))
        return out

    def _apply_item(self, active, room, item, tiles, remove=False):
        """Swap every hotspot of the item's space to the built loc at
        the matched index (or back, remove=True).  Grouped spaces (rug
        corners, ring pieces) resolve per spot index.

        loc_angles bookkeeping: swap_loc/remove_loc/place_loc only
        touch _changes and collision — loc_angles (the shared
        map_loader dict) retains stale template entries.  We patch it
        here so subsequent scans via _room_tiles see the post-swap
        state (critical for the normal-mode stripping pass)."""
        loc_world = self.server.loc_world
        la = loc_world.loc_angles
        space = SPACES.get(item.space)
        furn = FURNITURE.get(item.furniture)
        if space is None or furn is None:
            logger.warning(f"unknown space/furniture "
                           f"{item.space}/{item.furniture}")
            return 0
        spots, _menu = space
        locs = furn["locs"]
        n = 0
        for x, z, loc_id, shape, angle in tiles:
            if remove:
                if loc_id in spots:
                    # Pre-bookkeeping path: tile still has the
                    # hotspot ID (built == 0 entries, or edge cases
                    # where la wasn't patched).
                    i = spots.index(loc_id)
                    if i >= len(locs):
                        continue
                    built = locs[i]
                    if built > 0:
                        loc_world.swap_loc(x, z, room.plane, built,
                                           shape, angle, loc_id)
                        la.pop((x, z, room.plane, built), None)
                        la[(x, z, room.plane, loc_id)] = (shape, angle)
                    elif built == 0:
                        loc_world.place_loc(x, z, room.plane, loc_id,
                                            shape, angle)
                        la[(x, z, room.plane, loc_id)] = (shape, angle)
                    else:
                        continue
                elif loc_id in locs:
                    # Post-bookkeeping path: loc_angles was patched
                    # during build so the tile now carries the BUILT
                    # loc ID.  Reverse-map to the hotspot and swap
                    # back.
                    i = locs.index(loc_id)
                    if i >= len(spots):
                        continue
                    hotspot = spots[i]
                    loc_world.swap_loc(x, z, room.plane, loc_id,
                                       shape, angle, hotspot)
                    la.pop((x, z, room.plane, loc_id), None)
                    la[(x, z, room.plane, hotspot)] = (shape, angle)
                else:
                    continue
                n += 1
                continue
            if loc_id not in spots:
                continue
            i = spots.index(loc_id)
            if i >= len(locs):
                logger.warning(f"{item.furniture}: no loc for spot "
                               f"index {i} of {item.space}")
                continue
            built = locs[i]
            if built <= 0:
                loc_world.remove_loc(x, z, room.plane, loc_id,
                                     shape, angle)
                la.pop((x, z, room.plane, loc_id), None)
            else:
                loc_world.swap_loc(x, z, room.plane, loc_id, shape,
                                   angle, built)
                la.pop((x, z, room.plane, loc_id), None)
                la[(x, z, room.plane, built)] = (shape, angle)
            n += 1
            if item.furniture == "EXIT_PORTAL":
                active.portal_tile = (x, z, room.plane)
            if built in (33408, 33409, 33410):
                active.nexus_tile = (x, z, room.plane, built, shape, angle)
            if built == 33419:
                active.amulet_xeric = (x, z, room.plane, built, shape, angle)
            elif built == 33420:
                active.amulet_digsite = (x, z, room.plane, built, shape, angle)
        return n

    # ── room creation / removal (Sitting 3) ──────────────────────

    def _relational_spawn(self, session, active):
        """(grid_x, grid_z, local_x, local_z, plane) of the player's
        current tile — survives the yard resizing across a rebuild.
        (Zenyte getRelationalSpawnTile double-counts yardOffset; this
        is the corrected form.)"""
        gx = ((session.cur_x - active.region.base_x) >> 3) + active.off
        gz = ((session.cur_z - active.region.base_z) >> 3) + active.off
        return (gx, gz, session.cur_x & 7, session.cur_z & 7,
                session.cur_level)

    def _door_hotspot(self, session, info, **_):
        """Op5 "Build" on a door hotspot — Zenyte
        sendRoomCreationMenu.  The player walked to the doorway, so
        their own edge tile identifies the neighbouring target cell."""
        active = getattr(session, "poh_active", None)
        if active is None:
            return
        if active.owner != session.username:
            mes(session, "Only the house owner can build.")
            return
        if not active.house.build_mode:
            mes(session, "You can only do that in building mode.")
            return
        self._clear_preview(session)

        gx = ((session.cur_x - active.region.base_x) >> 3) + active.off
        gz = ((session.cur_z - active.region.base_z) >> 3) + active.off
        lx, lz = session.cur_x & 7, session.cur_z & 7
        if lx == 7:
            gx += 1
        elif lx == 0:
            gx -= 1
        elif lz == 7:
            gz += 1
        elif lz == 0:
            gz -= 1
        plane = session.cur_level

        target = active.house.room_at(gx, gz, plane)
        if target is not None:
            self._start_remove_dialog(session, active, target)
            return
        if plane == 2:
            below = active.house.room_at(gx, gz, 1)
            if below is None or below.kind in OPEN_AIR_ROOMS:
                mes(session, "You can't build a room that would have "
                             "no room to support it.")
                return
        session.poh_pending_create = (gx, gz, plane)
        if_open_main_modal(session, IF_ADD_ROOM)

    def _on_add_room_close(self, session, **_):
        session.poh_pending_create = None

    def _room_menu_pick(self, session, child, sub):
        """Interface 212 slot pick — Zenyte createRoom(slot)."""
        pending = getattr(session, "poh_pending_create", None)
        active = getattr(session, "poh_active", None)
        if pending is None or active is None:
            return
        kind = ROOM_BY_SLOT.get(sub)
        if kind is None:
            mes(session, "That room type is not recognized.")
            return
        gx, gz, plane = pending
        close_modals(session)
        session.poh_pending_create = None

        room_def = ROOMS[kind]
        # Plane gates.  Zenyte only blocked gardens on plane 0 and
        # nothing above — corrected: ground-only means exactly plane 1
        # and the dungeon accepts only dungeon rooms.
        if kind in GROUND_ONLY_ROOMS and plane != 1:
            mes(session, "This room can only be built on the ground.")
            return
        if kind in DUNGEON_ONLY_ROOMS and plane != 0:
            mes(session, "This room can only be built at the bottom.")
            return
        if plane == 0 and kind in OPEN_AIR_ROOMS:
            mes(session, "This room can't be built in the dungeon.")
            return
        ax, az = gx - active.off, gz - active.off
        if not (0 <= ax < active.yard and 0 <= az < active.yard):
            mes(session, "You can't place a room here.")
            return
        if session.stats[STAT_CONSTRUCTION][0] < room_def["lvl"]:
            mes(session, f"You need a Construction level of "
                         f"{room_def['lvl']} to build that room.")
            return
        if inv_count(_get_inv(session), COINS) < room_def["cost"]:
            mes(session, "You can't afford to build that room.")
            return

        session.poh_preview = {"kind": kind, "gx": gx, "gz": gz,
                               "plane": plane, "rot": 0,
                               "placed_keys": []}
        self._creation_dialog(session)

    def _creation_dialog(self, session):
        """The rotate/preview loop — Zenyte RoomCreationD."""
        st = getattr(session, "poh_preview", None)
        active = getattr(session, "poh_active", None)
        if st is None or active is None:
            return
        if not st["placed_keys"]:
            self._preview_place(active, st, session)

        def picked(pick):
            st2 = getattr(session, "poh_preview", None)
            act = getattr(session, "poh_active", None)
            if st2 is None or act is None:
                return
            if pick in (1, 2):
                self._preview_unplace(act, st2, session)
                st2["rot"] = (st2["rot"] + (1 if pick == 1 else -1)) & 3
                self._creation_dialog(session)
            elif pick == 3:
                # The commit recompose frees the slot; clear_rect in
                # the teardown purges the preview entries wholesale.
                session.poh_preview = None
                self._commit_room(session, act, st2)
            else:
                self._preview_unplace(act, st2, session)
                session.poh_preview = None

        choice_dialog(session, "Select an Option",
                      ["Rotate clockwise", "Rotate anticlockwise",
                       "Build", "Cancel"], picked)

    def _template_locs(self, house, kind):
        """[(local_x, local_z, loc_id, shape, angle), ...] of the
        room's template zone at the house's style."""
        style = STYLES[house.style]
        szx, szz = ROOMS[kind]["chunk"]
        if style[_STYLE_BANK]:
            szx += 8
        slvl = style[_STYLE_SRC_LEVEL]
        loader = self.server.map_loader
        loader.load_square(szx >> 3, szz >> 3)
        sx0, sz0 = szx << 3, szz << 3
        out = []
        for (x, z, level, loc_id), (shape, angle) in \
                list(loader.loc_angles.items()):
            if level == slvl and sx0 <= x < sx0 + 8 and \
                    sz0 <= z < sz0 + 8:
                out.append((x - sx0, z - sz0, loc_id, shape, angle))
        return out

    def _preview_place(self, active, st, session=None):
        """Place the candidate room's template locs at the target cell
        (Zenyte roomPreview place pass): floor decor (shape 22) never
        previews; above the dungeon only the hotspot universe does."""
        loader = self.server.map_loader
        lw = self.server.loc_world
        plane, rot = st["plane"], st["rot"]
        dx0 = active.region.base_x + ((st["gx"] - active.off) << 3)
        dz0 = active.region.base_z + ((st["gz"] - active.off) << 3)
        keys = st["placed_keys"]
        for lx, lz, loc_id, shape, angle in \
                self._template_locs(active.house, st["kind"]):
            if shape == 22:
                continue
            if plane != 0 and loc_id not in PREVIEW_LOCS:
                continue
            lt = loader._get_loc_type(loc_id)
            w, l = lt["width"], lt["length"]
            if angle & 1:
                w, l = l, w
            rx, rz = rotate_zone_local(lx, lz, rot, w, l)
            nx, nz = dx0 + rx, dz0 + rz
            na = (angle + rot) & 3
            lw.place_loc(nx, nz, plane, loc_id, shape, na)
            keys.append((nx, nz, plane, loc_id, shape, na))

        # Dungeon preview roof fix: swap the zone-copy entry at plane 0
        # from DUNGEON_LAND to the room template.  The room template's
        # terrain has TILE_REMOVE_ROOFS flags that tell the client to
        # hide the roof above.  A build_center reset forces the client
        # to re-fetch zone data via REBUILD_REGION_V2.
        if plane == 0 and session is not None:
            mgr = get_region_manager()
            if mgr is not None:
                style = STYLES[active.house.style]
                szx, szz = ROOMS[st["kind"]]["chunk"]
                if style[_STYLE_BANK]:
                    szx += 8
                slvl = style[_STYLE_SRC_LEVEL]
                dzx = (active.region.base_x >> 3) + (st["gx"] - active.off)
                dzz = (active.region.base_z >> 3) + (st["gz"] - active.off)
                key = (dzx, dzz, 0)
                if "zone_swap" not in st:
                    st["zone_swap"] = mgr._zone_copy.get(key)
                mgr._zone_copy[key] = (szx, szz, slvl, rot)
                session.build_center_x = 0
                session.build_center_z = 0

    def _preview_unplace(self, active, st, session=None):
        """Reverse of _preview_place, residue-free: remove_loc sends
        the zone LOC_DEL and untoggles collision, then the deleted
        marker it leaves in _changes is popped so nothing lingers to
        replay.  (A rect purge can't be used here — a 1-tile rotation
        bleed margin would clobber a neighbouring room's fill entries.
        Internal-access precedent: instance_region uses
        loader._get_loc_type the same way.)"""
        lw = self.server.loc_world
        for nx, nz, plane, loc_id, shape, na in st["placed_keys"]:
            lw.remove_loc(nx, nz, plane, loc_id, shape, na)
            layer = lw._shape_to_layer(shape)
            lw._changes.pop((nx, nz, plane, layer), None)
        st["placed_keys"] = []

        # Restore the zone-copy entry swapped during dungeon preview.
        if "zone_swap" in st and session is not None:
            mgr = get_region_manager()
            if mgr is not None:
                dzx = (active.region.base_x >> 3) + (st["gx"] - active.off)
                dzz = (active.region.base_z >> 3) + (st["gz"] - active.off)
                key = (dzx, dzz, 0)
                old = st.pop("zone_swap")
                if old is not None:
                    mgr._zone_copy[key] = old
                else:
                    mgr._zone_copy.pop(key, None)
                session.build_center_x = 0
                session.build_center_z = 0

    def _clear_preview(self, session):
        st = getattr(session, "poh_preview", None)
        active = getattr(session, "poh_active", None)
        if st is not None and active is not None and st["placed_keys"]:
            self._preview_unplace(active, st, session)
        session.poh_preview = None

    def _commit_room(self, session, active, st):
        """Zenyte createRoom(reference): coins, staircase _DS
        mutation, append, full recompose with relational spawn."""
        house = active.house
        kind, rot = st["kind"], st["rot"]
        gx, gz, plane = st["gx"], st["gz"], st["plane"]
        room = Room(kind, gx, gz, plane, rot)

        # Staircase auto-mutation: a hall built directly above a hall
        # whose staircase is set, with matching rotation, becomes the
        # _DS variant and inherits the staircase's upper half.
        # (Corrected to plane 2 over plane 1 — Zenyte tested plane 1
        # over plane 0, which halls can never satisfy.)
        if kind in _HALL_TO_DS and plane == 2:
            below = house.room_at(gx, gz, 1)
            if (below is not None and below.rot == rot
                    and below.kind in _HALL_STAIR_SPACE):
                stair_space = _HALL_STAIR_SPACE[below.kind]
                stair = next((f for f in below.furniture
                              if f.space == stair_space
                              and f.furniture), None)
                ds_name = stair.furniture + "_DS" if stair else None
                if ds_name and ds_name in FURNITURE:
                    room.kind = _HALL_TO_DS[kind]
                    room.furniture.append(FurnitureItem(
                        _DS_STAIR_SPACE[room.kind], ds_name,
                        stair.x, stair.z, stair.shape, stair.rot))

        inv = _get_inv(session)
        cost = ROOMS[kind]["cost"]
        if inv_count(inv, COINS) < cost:
            mes(session, "You can't afford to build that room.")
            return
        inv_remove(inv, COINS, cost)
        inv_send(session, inv)

        house.rooms.append(room)
        if_set_text(session, COMPONENT_ROOM_COUNT,
                    f"Number of rooms: {len(house.rooms)}")
        logger.info(f"[{session.username}] built {room.kind} at "
                    f"({gx},{gz},{plane}) rot {rot}")
        self.enter_house(session, house.build_mode,
                         spawn=self._relational_spawn(session, active))

    def _start_remove_dialog(self, session, active, room):
        """Zenyte RoomRemovingD via the target-cell click."""
        if room.plane == 1 and active.house.room_at(
                room.grid_x, room.grid_z, 2) is not None:
            mes(session, "You can't remove a room supporting another "
                         "room.")
            return
        name = room.kind.replace("_", " ").lower()

        def picked(pick):
            if pick != 1:
                return
            act = getattr(session, "poh_active", None)
            if act is None or room not in act.house.rooms:
                return
            act.house.rooms.remove(room)
            if_set_text(session, COMPONENT_ROOM_COUNT,
                        f"Number of rooms: {len(act.house.rooms)}")
            logger.info(f"[{session.username}] removed {room.kind} at "
                        f"({room.grid_x},{room.grid_z},{room.plane})")
            self.enter_house(session, act.house.build_mode,
                             spawn=self._relational_spawn(session, act))

        choice_dialog(session, f"Remove the {name}?", ["Yes", "No"],
                      picked)

    # ── dungeon entrance / staircase-to-dungeon ─────────────────
    # Shared "ClimbEmptyStaircaseD" flow — used by dungeon entrance
    # (loc 4529) and staircase tops (poh_stairstop_3/4/5).  Both
    # captures from the live game show the identical dialogue:
    #   mesbox  "These stairs do not lead anywhere. ..."
    #   choice  "Skill hall|Quest hall|Dungeon stairs room|Cancel"

    _STAIR_DOWN_CHOICES = (
        ("Skill hall",           "SKILL_HALL"),
        ("Quest hall",           "QUEST_HALL"),
        ("Dungeon stairs room",  "DUNGEON_STAIRS_ROOM"),
    )

    def _dungeon_enter(self, session, info=None, **_):
        """Op1 Enter on the dungeon entrance centrepiece (loc 4529).
        Not a geometric staircase — straight level change, confirmed
        working with grid-relative position."""
        self._handle_dungeon_descend(session)

    # ── staircase gate wrappers ──────────────────────────────────
    # Ladders.py handles the actual climb (BoundLocInfo offset math).
    # Construction wraps those handlers: if the destination room
    # doesn't exist, show the build dialogue instead.

    def _make_stair_gate(self, dlevel, original):
        """Wrap a ladders.py climb handler with a room-existence gate.

        dlevel: +1 for ascending, -1 for descending.
        original: the saved ladders.py handler (may be None if ladders
        didn't claim this op — shouldn't happen in practice)."""
        def handler(session, info=None, **kw):
            active = getattr(session, "poh_active", None)
            if active is None:
                # Not in a POH — original handler
                if original:
                    original(session, info=info, **kw)
                return
            gx = ((session.cur_x - active.region.base_x) >> 3) \
                + active.off
            gz = ((session.cur_z - active.region.base_z) >> 3) \
                + active.off
            target = session.cur_level + dlevel
            if target < 0 or target > 3:
                return
            if active.house.room_at(gx, gz, target) is not None:
                # Room exists — ladders handles the climb
                if original:
                    original(session, info=info, **kw)
                return
            # No room — owner + build mode gate
            if active.owner != session.username:
                mes(session, "These stairs do not lead anywhere.")
                return
            if not active.house.build_mode:
                mes(session, "These stairs do not lead anywhere.")
                return
            if dlevel > 0:
                if session.cur_level >= 2:
                    mes(session, "You cannot build any higher.")
                    return
                self._climb_empty_staircase_up_d(
                    session, active, gx, gz, session.cur_level)
            else:
                self._climb_empty_staircase_d(
                    session, active, gx, gz, target)
        return handler

    def _make_spiral_gate(self, saved_up, saved_down):
        """Op1 "Climb" on POH spirals: choice dialogue, then gated
        climb.  Outside a POH, delegates to ladders directly."""
        gate_up = self._make_stair_gate(+1, saved_up)
        gate_down = self._make_stair_gate(-1, saved_down)
        def handler(session, info=None, **kw):
            active = getattr(session, "poh_active", None)
            if active is None:
                # Not in a POH — ladders' op1 handler
                if saved_up:
                    saved_up(session, info=info, **kw)
                return
            def picked(pick):
                if pick == 1:
                    gate_up(session, info=info, **kw)
                elif pick == 2:
                    gate_down(session, info=info, **kw)
            choice_dialog(session, "Select an option",
                          ["Climb-up", "Climb-down", "Cancel"], picked)
        return handler

    # ── dungeon entrance descend (grid-relative, confirmed ok) ───

    def _handle_dungeon_descend(self, session):
        """Descend from the dungeon entrance centrepiece (loc 4529).
        Not a geometric staircase — uses grid-relative position for
        the straight level change.  Confirmed working."""
        active = getattr(session, "poh_active", None)
        if active is None:
            return
        gx = ((session.cur_x - active.region.base_x) >> 3) + active.off
        gz = ((session.cur_z - active.region.base_z) >> 3) + active.off
        target = session.cur_level - 1

        if target < 0:
            return

        below = active.house.room_at(gx, gz, target)
        if below is not None:
            tx = active.region.base_x + ((gx - active.off) << 3) \
                + (session.cur_x & 7)
            tz = active.region.base_z + ((gz - active.off) << 3) \
                + (session.cur_z & 7)
            telejump(session, tx, tz, target)
            return

        if active.owner != session.username:
            mes(session, "These stairs do not lead anywhere.")
            return
        if not active.house.build_mode:
            mes(session, "These stairs do not lead anywhere.")
            return

        self._climb_empty_staircase_d(session, active, gx, gz, target)

    def _climb_empty_staircase_d(self, session, active, gx, gz, target):
        """Zenyte ClimbEmptyStaircaseD — mesbox, then choice menu.
        Options include Dungeon stairs room only when target is
        plane 0 (dungeon level)."""
        if target == 0:
            choices = self._STAIR_DOWN_CHOICES
        else:
            choices = self._STAIR_UP_CHOICES

        def on_continue():
            labels = [label for label, _ in choices]
            labels.append("Cancel")

            def picked(pick):
                if pick < 1 or pick > len(choices):
                    return
                act = getattr(session, "poh_active", None)
                if act is None:
                    return
                _, kind = choices[pick - 1]
                room_def = ROOMS[kind]
                if session.stats[STAT_CONSTRUCTION][0] < room_def["lvl"]:
                    mes(session, f"You need a Construction level of "
                                 f"{room_def['lvl']} to build that room.")
                    return
                inv = _get_inv(session)
                cost = room_def["cost"]
                if inv_count(inv, COINS) < cost:
                    mes(session, "You can't afford to build that room.")
                    return
                inv_remove(inv, COINS, cost)
                inv_send(session, inv)

                current = act.house.room_at(gx, gz, session.cur_level)
                rot = current.rot if current else 0

                room = Room(kind, gx, gz, target, rot)
                act.house.rooms.append(room)
                if_set_text(session, COMPONENT_ROOM_COUNT,
                            f"Number of rooms: {len(act.house.rooms)}")
                logger.info(f"[{session.username}] built {kind} at "
                            f"({gx},{gz},{target}) rot {rot} "
                            f"(via descending staircase)")
                self.enter_house(session, act.house.build_mode,
                                 spawn=self._relational_spawn(session,
                                                              act))

            choice_dialog(session, "Select an option", labels, picked)

        mesbox(session,
               "These stairs do not lead anywhere. "
               "Do you want to build a room at the bottom?",
               on_continue)

    # ── staircase ascend (climb up) ──────────────────────────────

    _STAIR_UP_CHOICES = (
        ("Skill hall",  "SKILL_HALL"),
        ("Quest hall",  "QUEST_HALL"),
    )

    def _climb_empty_staircase_up_d(self, session, active, gx, gz, plane):
        """Ascending ClimbEmptyStaircaseD — mesbox, then choice menu.
        Capture shows: "Skill hall|Quest hall|Cancel"."""
        def on_continue():
            labels = [label for label, _ in self._STAIR_UP_CHOICES]
            labels.append("Cancel")

            def picked(pick):
                if pick < 1 or pick > len(self._STAIR_UP_CHOICES):
                    return
                act = getattr(session, "poh_active", None)
                if act is None:
                    return
                _, kind = self._STAIR_UP_CHOICES[pick - 1]
                room_def = ROOMS[kind]
                if session.stats[STAT_CONSTRUCTION][0] < room_def["lvl"]:
                    mes(session, f"You need a Construction level of "
                                 f"{room_def['lvl']} to build that room.")
                    return
                inv = _get_inv(session)
                cost = room_def["cost"]
                if inv_count(inv, COINS) < cost:
                    mes(session, "You can't afford to build that room.")
                    return
                inv_remove(inv, COINS, cost)
                inv_send(session, inv)

                # Use the current room's rotation so the staircase
                # opening aligns between floors.
                current = act.house.room_at(gx, gz, plane)
                rot = current.rot if current else 0

                room = Room(kind, gx, gz, plane + 1, rot)

                # _DS mutation: if the room below has a staircase
                # furniture item, convert the new hall to its _DS
                # variant and add the staircase's upper half.
                if kind in _HALL_TO_DS and current is not None:
                    for item in current.furniture:
                        if item.space not in _STAIR_SPACES or not item.furniture:
                            continue
                        ds_name = item.furniture + "_DS"
                        ds_space = _HALL_STAIR_TO_DS_SPACE.get(item.space)
                        if ds_name in FURNITURE and ds_space:
                            room.kind = _HALL_TO_DS[kind]
                            room.furniture.append(FurnitureItem(
                                ds_space, ds_name,
                                item.x, item.z, item.shape, item.rot))
                        break

                act.house.rooms.append(room)
                if_set_text(session, COMPONENT_ROOM_COUNT,
                            f"Number of rooms: {len(act.house.rooms)}")
                logger.info(f"[{session.username}] built {room.kind} at "
                            f"({gx},{gz},{plane + 1}) rot {rot} "
                            f"(via ascending staircase)")
                self.enter_house(session, act.house.build_mode,
                                 spawn=self._relational_spawn(session,
                                                              act))

            choice_dialog(session, "Select an option", labels, picked)

        mesbox(session,
               "These stairs do not lead anywhere. "
               "Do you want to build a room at the top?",
               on_continue)

    def _dungeon_remove_room(self, session, info=None, **_):
        """Op4 Remove-room on the dungeon entrance centrepiece.

        Removes the dungeon room at the same grid position on plane 0
        (if one exists) via the standard removal dialogue."""
        active = getattr(session, "poh_active", None)
        if active is None:
            return
        if active.owner != session.username:
            mes(session, "Only the house owner can do that.")
            return
        if not active.house.build_mode:
            mes(session, "You can only do that in building mode.")
            return
        gx = ((session.cur_x - active.region.base_x) >> 3) + active.off
        gz = ((session.cur_z - active.region.base_z) >> 3) + active.off

        below = active.house.room_at(gx, gz, 0)
        if below is None:
            mes(session, "You haven't built anything under here!")
            return
        self._start_remove_dialog(session, active, below)

    # ── furniture build menu + hammer loop (Sitting 4) ───────────

    def _gate_furniture(self, session):
        """Common owner/build-mode gate.  Returns the ActiveHouse or
        None (with the message already sent)."""
        active = getattr(session, "poh_active", None)
        if active is None:
            return None
        if active.owner != session.username:
            mes(session, "Only the house owner can build.")
            return None
        if not active.house.build_mode:
            mes(session, "You can only do that in building mode.")
            return None
        return active

    def _room_of_click(self, session, active):
        gx = ((session.cur_x - active.region.base_x) >> 3) + active.off
        gz = ((session.cur_z - active.region.base_z) >> 3) + active.off
        return active.house.room_at(gx, gz, session.cur_level)

    def _obj_name(self, obj_id):
        t = getattr(self.server, "obj_types", {}).get(obj_id)
        return t.name if t is not None and t.name != "null" \
            else f"item {obj_id}"

    def _mats_string(self, furn):
        """The 1404 materials string: lines split at the first '|'
        into the two right-hand text areas ([proc,script632])."""
        lines = [f"{amt} x {self._obj_name(oid)}"
                 for oid, amt in furn["mats"]]
        if furn.get("nails", -1) != -1:
            lines.append(f"{furn['nails']} x Nails")
        if not lines:
            return "|"
        return lines[0] + "|" + "<br>".join(lines[1:])

    def _space_item(self, room, space_key):
        for item in room.furniture:
            if item.space == space_key and item.furniture:
                return item
        return None

    def _can_build(self, session, f):
        """True when the player meets the level + material requirements
        for furniture dict *f*.  Pure check — no chat messages."""
        if getattr(session, "poh_free_build", False):
            return True
        if session.stats[STAT_CONSTRUCTION][0] < f["lvl"]:
            return False
        for stat_name, lvl in f.get("reqs", ()):
            stat_id = _REQ_STAT.get(stat_name)
            if stat_id is not None and \
                    session.stats[stat_id][0] < lvl:
                return False
        inv = _get_inv(session)
        if f.get("water"):
            if not any(inv_count(inv, wc) for wc in WATERING_CANS):
                return False
        else:
            if not (inv_count(inv, HAMMER) and inv_count(inv, SAW)):
                return False
        nails = f.get("nails", -1)
        if nails != -1 and not any(inv_count(inv, n) for n in NAILS):
            return False
        for oid, amt in f["mats"]:
            if inv_count(inv, oid) < amt:
                return False
        return True

    def _open_build_menu(self, session, active, room, space_key,
                         info, upgrade_from=None):
        """Fill + open interface 458 for the space.  Hidden rows
        (furniture:hidden_in_build_menu) are skipped, so the resume
        slot indexes the FILTERED list carried in the pending state."""
        spots, furn_keys = SPACES[space_key]
        current = self._space_item(room, space_key)
        shown = [k for k in furn_keys if not FURNITURE[k].get("hidden")]
        if not shown:
            mes(session, "Nothing can be built here.")
            return
        x, z = info["x"], info["z"]
        placed = self.server.loc_world.loc_angles.get(
            (x, z, session.cur_level, info["id"]))
        shape, angle = placed if placed is not None else (10, 0)

        if_open_main_modal(session, IF_BUILD_MENU)
        for i, fkey in enumerate(shown):
            f = FURNITURE[fkey]
            can = self._can_build(session, f)
            run_client_script(session, CS_BUILD_MENU_ENTRY, i + 1,
                              f["row"], f["lvl"],
                              self._mats_string(f),
                              1 if can else 0)
        run_client_script(session, CS_BUILD_MENU_LAYOUT, len(shown), 0)
        session.poh_pending_build = {
            "space": space_key, "furn": shown,
            "room": (room.grid_x, room.grid_z, room.plane),
            "x": x, "z": z, "shape": shape, "angle": angle,
            "upgrade_from": upgrade_from,
        }

    def _furniture_hotspot(self, session, info, **_):
        active = self._gate_furniture(session)
        if active is None:
            return
        space_key = HOTSPOT_TO_SPACE.get(info["id"])
        room = self._room_of_click(session, active)
        if space_key is None or room is None:
            return
        if self._space_item(room, space_key) is not None:
            # A composed hotspot for an already-built space should not
            # exist; defensive against stale state.
            mes(session, "Something is already built there.")
            return
        self._open_build_menu(session, active, room, space_key, info)

    def _find_item_by_click(self, room, loc_id, lx, lz):
        """The clicked BUILT loc -> the owning FurnitureItem.  Exact
        chunk-local coords first (Zenyte removeObject identity), then
        the sole-item-of-space fallback (covers the default portal,
        whose hardcoded coords predate the compose)."""
        exact, by_space = None, {}
        for item in room.furniture:
            if not item.furniture:
                continue
            locs = FURNITURE.get(item.furniture, {}).get("locs", ())
            if loc_id not in locs:
                continue
            by_space.setdefault(item.space, []).append(item)
            if item.x == lx and item.z == lz:
                exact = item
        if exact is not None:
            return exact
        for items in by_space.values():
            if len(items) == 1:
                return items[0]
        return None

    def _upgrade_clicked(self, session, info, **_):
        """Op4 "Upgrade" on a built upgrade-group tier — reopens the
        menu; the pick gate enforces the sequential step."""
        active = self._gate_furniture(session)
        if active is None:
            return
        room = self._room_of_click(session, active)
        if room is None:
            return
        lx, lz = info["x"] & 7, info["z"] & 7
        item = self._find_item_by_click(room, info["id"], lx, lz)
        if item is None:
            return
        self._open_build_menu(session, active, room, item.space, info,
                              upgrade_from=item.furniture)

    def _on_build_menu_close(self, session, **_):
        session.poh_pending_build = None

    def _build_menu_pick(self, session, child, sub):
        pend = getattr(session, "poh_pending_build", None)
        active = getattr(session, "poh_active", None)
        if pend is None or active is None:
            return
        if not (1 <= sub <= len(pend["furn"])):
            return
        fkey = pend["furn"][sub - 1]
        f = FURNITURE[fkey]
        close_modals(session)
        session.poh_pending_build = None

        room = active.house.room_at(*pend["room"])
        if room is None:
            return

        # Sequential-upgrade gate (cache upgrade_source_relative).
        upgrade_from = pend.get("upgrade_from")
        if f.get("upg"):
            idx = pend["furn"].index(fkey)
            need = pend["furn"][idx - 1] if idx > 0 else None
            if need != upgrade_from:
                if upgrade_from is None and idx > 0:
                    mes(session, "You must build the previous tier "
                                 "first.")
                    return
                if upgrade_from is not None and need != upgrade_from:
                    mes(session, "You can only upgrade to the next "
                                 "tier.")
                    return
        elif upgrade_from is not None:
            return

        free = getattr(session, "poh_free_build", False)
        if not free:
            if session.stats[STAT_CONSTRUCTION][0] < f["lvl"]:
                mes(session, f"You need a Construction level of "
                             f"{f['lvl']} to build that.")
                return
            for stat_name, lvl in f.get("reqs", ()):
                stat_id = _REQ_STAT.get(stat_name)
                if stat_id is not None and \
                        session.stats[stat_id][0] < lvl:
                    mes(session, f"You need a {stat_name.title()} level "
                                 f"of {lvl} to build that.")
                    return
            inv = _get_inv(session)
            if f.get("water"):
                if not any(inv_count(inv, wc) for wc in WATERING_CANS):
                    mes(session, "You need a watering can to plant that.")
                    return
            else:
                if not (inv_count(inv, HAMMER) and inv_count(inv, SAW)):
                    mes(session, "You need a hammer and a saw to build "
                                 "furniture.")
                    return
            nails = f.get("nails", -1)
            if nails != -1 and not any(inv_count(inv, n) for n in NAILS):
                mes(session, "You need some nails to build that.")
                return
            for oid, amt in f["mats"]:
                if inv_count(inv, oid) < amt:
                    mes(session, "You don't have enough materials to "
                                 "build that.")
                    return

        # Hall staircases prompt for direction before the hammer
        # comes out (BuildStaircaseD).
        if pend["space"] in ("SKILL_HALL_STAIRCASE",
                            "QUEST_HALL_STAIRCASE") and \
                session.cur_level >= 1:
            self._staircase_direction_dialog(session, active, room,
                                             pend, fkey)
            return
        self._start_build_task(session, active, room, pend, fkey,
                               direction=None)

    def _staircase_direction_dialog(self, session, active, room,
                                    pend, fkey):
        def picked(pick):
            act = getattr(session, "poh_active", None)
            if act is None:
                return
            r = act.house.room_at(*pend["room"])
            if r is None:
                return
            if pick == 1:      # Up
                if r.plane >= 2:
                    # Zenyte allowed this (rooms can't exist at plane
                    # 3) — corrected.
                    mes(session, "You cannot build any higher.")
                    return
                above = act.house.room_at(r.grid_x, r.grid_z,
                                          r.plane + 1)
                if above is not None and (
                        above.kind not in _HALL_TO_DS
                        or above.rot != r.rot):
                    mes(session, "You cannot connect stairs to the "
                                 "room above.")
                    return
                self._start_build_task(session, act, r, pend, fkey,
                                       direction="up")
            elif pick == 2:    # Down
                below = act.house.room_at(r.grid_x, r.grid_z,
                                          r.plane - 1)
                if below is not None and (
                        (below.kind not in _HALL_TO_DS
                         and below.kind != "DUNGEON_STAIRS_ROOM")
                        or below.rot != r.rot):
                    mes(session, "You cannot connect stairs to the "
                                 "room below.")
                    return
                self._start_build_task(session, act, r, pend, fkey,
                                       direction="down")

        choice_dialog(session, "Build stairs in which direction?",
                      ["Up", "Down"], picked)

    class _BuildTask:
        __slots__ = ("t", "cycle", "done", "count", "anchor", "anim",
                     "plugin", "session", "pend", "fkey",
                     "direction", "remaining", "nails")

        def __init__(self, plugin, session, pend, fkey, direction,
                     remaining, nails, anim, anchor):
            self.t = 0
            self.cycle = 1
            self.done = 0
            self.count = 999            # step() decides the real end
            self.plugin = plugin
            self.session = session
            self.pend = pend
            self.fkey = fkey
            self.direction = direction
            self.remaining = remaining
            self.nails = nails
            self.anim = anim
            self.anchor = anchor

        def step(self, session):
            return self.plugin._hammer_swing(session, self)

    def _start_build_task(self, session, active, room, pend, fkey,
                          direction):
        f = FURNITURE[fkey]
        nails = f.get("nails", -1)
        if f.get("water"):
            swings = 2
            anim = ANIM_WATERING
        else:
            if nails != -1:
                swings = nails
            else:
                import random as _r
                swings = _r.randint(f["ticks"], f["ticks"] + 3)
            shape = pend["shape"]
            anim = (ANIM_BUILD_FLOOR if shape == 22 else
                    ANIM_BUILD_WALL if shape == 5 else ANIM_BUILD)
        swings = min(swings, 10)

        production_task.cancel_others(session, keep="poh_build_task")
        session.poh_build_task = self._BuildTask(
            self, session, pend, fkey, direction, swings, nails,
            anim, (session.cur_x, session.cur_z))

    def _build_tick(self, session=None, **_):
        production_task.tick(session, "poh_build_task")

    def _hammer_swing(self, session, task):
        """One hammer swing per tick (Zenyte hammer()): consume a
        nail best-first, roll the bend, progress or abort.  Returning
        False ends the task."""
        if task.nails != -1 and not getattr(session, "poh_free_build",
                                            False):
            inv = _get_inv(session)
            nail_id = next((n for n in NAILS if inv_count(inv, n)),
                           None)
            if nail_id is None:
                # Zenyte's version completed the build here — a bug;
                # aborting leaves the materials intact (they are only
                # consumed at completion).
                mes(session, "You have run out of nails.")
                return False
            inv_remove(inv, nail_id, 1)
            inv_send(session, inv)
            import random as _r
            if _r.randrange(100) < NAIL_BEND[nail_id]:
                mes(session, "You accidentally bend a nail!")
                return True
        task.remaining -= 1
        if task.remaining > 0:
            return True
        self._complete_build(session, task)
        return False

    def _complete_build(self, session, task):
        active = getattr(session, "poh_active", None)
        if active is None:
            return
        pend, fkey = task.pend, task.fkey
        room = active.house.room_at(*pend["room"])
        if room is None:
            return
        f = FURNITURE[fkey]

        if not getattr(session, "poh_free_build", False):
            inv = _get_inv(session)
            for oid, amt in f["mats"]:
                if inv_count(inv, oid) < amt:
                    mes(session, "You don't have enough materials to "
                                 "build that.")
                    return
            for oid, amt in f["mats"]:
                inv_remove(inv, oid, amt)
            if f["mats"]:
                inv_send(session, inv)

        stat_advance(session, STAT_CONSTRUCTION, f["xp"])
        if f.get("water"):
            stat_advance(session, STAT_FARMING, f["xp"])

        lx, lz = pend["x"] & 7, pend["z"] & 7
        space_key = pend["space"]
        old = self._space_item(room, space_key)

        if task.direction == "down":
            # The hall becomes _DS and stores the _DS staircase at
            # the same tier index (defs order-aligned).
            ds_space = _HALL_STAIR_TO_DS_SPACE[space_key]
            ds_furn = SPACES[ds_space][1][
                SPACES[space_key][1].index(fkey)]
            room.kind = _HALL_TO_DS[room.kind]
            room.furniture.append(FurnitureItem(
                ds_space, ds_furn, lx, lz, pend["shape"],
                pend["angle"]))
            self.enter_house(session, active.house.build_mode,
                             spawn=self._relational_spawn(session,
                                                          active))
            return

        item = FurnitureItem(space_key, fkey, lx, lz, pend["shape"],
                             pend["angle"])
        if old is not None:
            room.furniture.remove(old)
        room.furniture.append(item)

        if task.direction == "up":
            above = active.house.room_at(room.grid_x, room.grid_z,
                                         room.plane + 1)
            if above is not None and above.kind in _HALL_STAIR_SPACE:
                # A plain hall above gains the opening + top half
                # (Zenyte left it unconverted — corrected).
                ds_name = fkey + "_DS"
                if ds_name in FURNITURE:
                    above.kind = _HALL_TO_DS[above.kind]
                    above.furniture.append(FurnitureItem(
                        _HALL_STAIR_TO_DS_SPACE[space_key], ds_name,
                        lx, lz, pend["shape"], pend["angle"]))
            self.enter_house(session, active.house.build_mode,
                             spawn=self._relational_spawn(session,
                                                          active))
            return

        if (space_key in ("QUEST_RUG_SPACE", "SKILL_RUG_SPACE")
                or f.get("refresh") == 2 or f.get("dyn")):
            self.enter_house(session, active.house.build_mode,
                             spawn=self._relational_spawn(session,
                                                          active))
            return

        tiles = self._room_tiles(active, room)
        if old is not None:
            self._apply_item(active, room,
                             FurnitureItem(space_key, old.furniture,
                                           old.x, old.z, old.shape,
                                           old.rot),
                             tiles, remove=True)
            tiles = self._room_tiles(active, room)
        self._apply_item(active, room, item, tiles)
        if f.get("refresh") == 1:
            tiles = self._room_tiles(active, room)
            for other in room.furniture:
                if other.furniture and other is not item:
                    self._apply_item(active, room, other, tiles)

    # ── furniture removal (RemoveObjectD) ────────────────────────

    def _remove_clicked(self, session, info, **_):
        active = self._gate_furniture(session)
        if active is None:
            return
        room = self._room_of_click(session, active)
        if room is None:
            return
        lx, lz = info["x"] & 7, info["z"] & 7
        item = self._find_item_by_click(room, info["id"], lx, lz)
        if item is None:
            return
        name = self._obj_name(FURNITURE[item.furniture]["item"])

        def picked(pick):
            if pick != 1:
                return
            act = getattr(session, "poh_active", None)
            if act is None:
                return
            r = act.house.room_at(room.grid_x, room.grid_z, room.plane)
            if r is None or item not in r.furniture:
                return
            self._remove_item(session, act, r, item)

        choice_dialog(session, f"Remove the {name}?",
                      ["Remove it.", "No, keep it."], picked)

    def _remove_item(self, session, active, room, item):
        f = FURNITURE[item.furniture]
        room.furniture.remove(item)

        if item.space in _STAIR_SPACES:
            # removeStaircase cascade: the paired half in the room
            # above/below goes too, and _DS rooms downgrade.
            above = active.house.room_at(room.grid_x, room.grid_z,
                                         room.plane + 1)
            if above is not None:
                twin = next((i for i in above.furniture
                             if i.space in _STAIR_SPACES
                             and i.furniture
                             and i.furniture.endswith("_DS")), None)
                if twin is not None:
                    above.furniture.remove(twin)
                    if above.kind in _DS_ROOM_TO_PLAIN:
                        above.kind = _DS_ROOM_TO_PLAIN[above.kind]
            below = active.house.room_at(room.grid_x, room.grid_z,
                                         room.plane - 1)
            if below is not None:
                twin = next((i for i in below.furniture
                             if i.space in _STAIR_SPACES
                             and i.furniture
                             and not i.furniture.endswith("_DS")),
                            None)
                if twin is not None:
                    below.furniture.remove(twin)
            if room.kind in _DS_ROOM_TO_PLAIN:
                room.kind = _DS_ROOM_TO_PLAIN[room.kind]
            self.enter_house(session, active.house.build_mode,
                             spawn=self._relational_spawn(session,
                                                          active))
            return

        if (item.space in ("QUEST_RUG_SPACE", "SKILL_RUG_SPACE")
                or f.get("refresh") == 2 or f.get("dyn")):
            self.enter_house(session, active.house.build_mode,
                             spawn=self._relational_spawn(session,
                                                          active))
            return

        tiles = self._room_tiles(active, room)
        self._apply_item(active, room, item, tiles, remove=True)
        if f.get("refresh") == 1:
            tiles = self._room_tiles(active, room)
            for other in room.furniture:
                if other.furniture:
                    self._apply_item(active, room, other, tiles)


# ─────────────────────────────────────────────────────────────────────
# Debug commands
# ─────────────────────────────────────────────────────────────────────

def _register_commands(context, plugin, server):

    @command("poh", usage="[enter|build|leave|status|rooms]",
             help="POH debug: enter/leave your house")
    def cmd_poh(session, server, args):
        sub = args[0].lower() if args else "status"
        if sub == "enter":
            plugin.enter_house(session, False)
        elif sub == "build":
            plugin.enter_house(session, True)
        elif sub == "leave":
            if getattr(session, "poh_active", None) is None:
                raise CommandError("You are not in a house.")
            plugin.leave_house(session)
        elif sub == "status":
            house = getattr(session, "poh_house", None)
            if house is None:
                _cmd_msg(session, "No house yet - it is created on "
                                  "first enter.")
                return
            active = getattr(session, "poh_active", None)
            where = "inside" if active is not None else "outside"
            _cmd_msg(session,
                     f"House: {house.location.title()}, style "
                     f"{house.style}, {len(house.rooms)} room(s), "
                     f"build_mode={house.build_mode}, {where}.")
        elif sub == "rooms":
            house = getattr(session, "poh_house", None)
            if house is None or not house.rooms:
                _cmd_msg(session, "No rooms.")
                return
            for r in house.rooms:
                _cmd_msg(session,
                         f"{r.kind} ({r.grid_x},{r.grid_z}) plane "
                         f"{r.plane} rot {r.rot} "
                         f"[{len(r.furniture)} furniture]")
        elif sub == "free":
            cur = getattr(session, "poh_free_build", False)
            session.poh_free_build = not cur
            state = "ON" if session.poh_free_build else "OFF"
            _cmd_msg(session, f"Free build: {state}")
        else:
            raise CommandError(
                "::poh enter | build | leave | status | rooms | free")

    def _cmd_msg(session, text):
        mes(session, text)

    from api.script.script_event_extensions import on_command
    on_command(context, cmd_poh.cheat_builder.build(cmd_poh, server))
