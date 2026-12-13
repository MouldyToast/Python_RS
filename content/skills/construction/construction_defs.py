"""
content/skills/construction/construction_defs.py — the Construction (POH)
data tables.

PURE DATA. No logic, no engine imports. Same contract as
crafting_defs.py / fletching_defs.py: reviewable against the sources
without reading any code.

Ported from the Zenyte construction package (rsmod and OpenRune carry no
construction content):
    construction/Construction.java              (core flows)
    construction/ConstructionConstants.java     (anims, doors, nails)
    construction/constants/RoomType.java        (rooms + template zones)
    construction/constants/House.java           (house locations)
    construction/constants/FurnitureSpace.java  (hotspot -> furniture)
    construction/constants/Furniture.java       (595 entries)

Rev-239 verification (osrs-dumps):
  * Every loc / obj id below machine-checked against symbols/loc.sym +
    symbols/obj.sym — zero misses after one Zenyte typo fix
    (STAINED_GLASS 132300 -> 13230 poh_lumbridge_window_guthix2).
  * Anims (seq.sym): 3676 human_poh_build, 3683 human_poh_build_floor,
    3684 human_poh_build_wall, 2293 farming_watering.
  * Interfaces (interface.sym): 71 poh_loading, 212 poh_add_room,
    370 poh_options, 458 poh_furniture_creation.
  * Varbits (varbit.sym): 2176 poh_building_mode, 4744 poh_tele_toggle,
    6269 poh_doors_option.  Zenyte used 3983 for the doors toggle —
    at rev 239 that bit is poh_menagerie_multiform_corppet; 6269 is
    the correct doors bit.
  * FURNITURE levels + materials arbitrated against the cache
    `furniture` dbtable (525 rows, dump.dbrow table 110): CACHE WINS
    on every conflict.  4 Zenyte construction-level errors and ~45
    material errors corrected (e.g. MEDIUM/LARGE_STATUES used 8486
    adamant fire arrows for 8786 marble_block; CURTAINS used planks
    for 8790 cloth; OAK_LEVER/TEAK_LEVER had swapped planks+levels).
    XP is not in the cache — Zenyte values kept; they match the
    per-plank XP system (plank 29 / oak 60 / teak 90 / mahogany 140).
  * secondary skill requirements (reqs=) come straight from the cache
    rows — data Zenyte only had as TODO comments (barrels need
    Cooking, trophy armour needs Smithing, rune cases Runecraft...).
  * ROOM costs/levels arbitrated against the cache `poh_room` dbtable
    (table 111): one fix — ACHIEVEMENT_GALLERY costs 200000, not
    Zenyte's 250000.  slot numbers == poh_add_room menu ids
    (confirmed against [clientscript,poh_add_room_init]).
  * row= is the `furniture` dbtable row id.  At rev 239
    [clientscript,poh_furniture_creation_entry] (1404) takes
    (slot:int, row:dbrow, level:int, materials:string, built:boolean)
    and pulls the display name + model item from the row itself.

Template zone coordinates (ROOMS chunk=) are Zenyte-sourced map data
and cannot be verified from the dumps — in-game verification is a
Sitting 2 checklist item in construction_masterplan_v1.md.

Deliberately not ported (masterplan do-not-port ledger): raids storage
units + wilderness STASH units (not POH systems), LOW/MID/HIGH_LEVEL_
PLANTS placeholders (loc id 0), DISPLAYED_RUNE_CASES duplicate, and the
rev-239 League Hall / Portal Nexus rooms (no Zenyte template data).
"""


# ────────────────────────────────────────────────────────────────────
# 0. Constants
# ────────────────────────────────────────────────────────────────────

HAMMER        = 2347    # hammer
SAW           = 8794    # poh_saw
WATERING_CAN  = 5331    # watering_can_0 (charge variants 5331-5340 all valid)
COINS         = 995     # coins

WOODPLANK     = 960     # woodplank
OAK_PLANK     = 8778    # plank_oak
TEAK_PLANK    = 8780    # plank_teak
MAHOG_PLANK   = 8782    # plank_mahogany
GOLD_LEAF     = 8784    # gold_leaf
MARBLE_BLOCK  = 8786    # marble_block
MAGIC_STONE   = 8788    # poh_magic_crystal
CLOTH         = 8790    # cloth
CLOCKWORK     = 8792    # poh_clockwork_mechanism
SOFT_CLAY     = 1761    # softclay
STEEL_BAR     = 2353    # steel_bar
LIMESTONE     = 3420    # limestonebrick

# Nails, best -> worst (Zenyte NAILS order).  bend% = max(index*10, 5):
# rune 5, adamant 10, mithril 20, black 30, steel 40, iron 50,
# bronze 60.  Zenyte approximation — wiki-exact rates are a later-
# sitting refinement (masterplan).
NAILS = (
    4824,   # nails_rune
    4823,   # nails_adamant
    4822,   # nails_mithril
    4821,   # nails_black
    1539,   # nails (steel)
    4820,   # nails_iron
    4819,   # nails_bronze
)

ANIM_BUILD        = 3676    # human_poh_build
ANIM_BUILD_FLOOR  = 3683    # human_poh_build_floor (loc shape 22)
ANIM_BUILD_WALL   = 3684    # human_poh_build_wall  (loc shape 5)
ANIM_WATERING     = 2293    # farming_watering
SOUND_ENTER_HOUSE = 984     # synth_984

VARBIT_BUILDING_MODE  = refs.varbits.poh_building_mode   # poh_building_mode
VARBIT_DOORS_OPTION   = refs.varbits.poh_doors_option   # poh_doors_option (render doors open)
VARBIT_TELE_INSIDE    = refs.varbits.poh_tele_toggle   # poh_tele_toggle (0 = inside, 1 = portal)
VARBIT_HOUSE_STYLE    = refs.varbits.poh_house_style   # poh_house_style
VARBIT_HOUSE_LOCATION = refs.varbits.poh_house_location   # poh_house_location

IF_LOADING       = refs.interfaces.poh_loading    # poh_loading (overlay while the map builds)
IF_ADD_ROOM      = refs.interfaces.poh_add_room   # poh_add_room
IF_HOUSE_OPTIONS = refs.interfaces.poh_options   # poh_options
IF_BUILD_MENU    = refs.interfaces.poh_furniture_creation   # poh_furniture_creation
COMPONENT_ROOM_COUNT = (370, 23)   # poh_options:roomcount text child

CS_BUILD_MENU_ENTRY  = 1404  # poh_furniture_creation_entry
                             # (slot, dbrow, level, materials_str, built)
CS_BUILD_MENU_LAYOUT = 1406  # script1406 (visible_count, is_refresh)

EXIT_PORTAL_LOC = 4525   # poh_exit_portal
WINDOW_HOTSPOT  = 13830  # poh_dynamic_window (transparent wall filler)

# Player-walkable house planes: 0 = dungeon, 1 = ground, 2 = upstairs.
# Plane 3 carries roofs only (never walked).

# Spawn centre by yard size in zones -> (tile_x, tile_z) inside the
# yard, plane 1 (Zenyte SMALL/MEDIUM/LARGE_CENTER).
CENTER_BY_YARD = {5: (18, 20), 6: (18, 20), 7: (26, 28), 8: (26, 28),
                  9: (34, 36)}

# Door hotspot positions on a room zone edge:
# (x, z, loc_angle, opposite_x, opposite_z) — Zenyte DOOR_POSITIONS.
DOOR_POSITIONS = (
    (3, 0, 3, 3, -1), (4, 0, 3, 4, -1),
    (0, 4, 0, -1, 4), (0, 3, 0, -1, 3),
    (7, 3, 2, 8, 3),  (7, 4, 2, 8, 4),
    (4, 7, 1, 4, 8),  (3, 7, 1, 3, 8),
)


# ────────────────────────────────────────────────────────────────────
# 1. House styles (varbit 2188 value = index)
# ────────────────────────────────────────────────────────────────────
# src_level = template plane holding this style (style & 3).
# bank = 0 for base template chunks, 1 for the +8-zones-east bank
# (styles 4+, Zenyte "decoration >= 4").  wall/window ids drive the
# window transform + hotspot->wall stripping; door pairs are the
# ((closed_l, closed_r), (open_l, open_r)) ids spawned on room edges.
# All ids verified in loc.sym.  Zenyte reused the yanille double door
# for styles 1/2/4 — kept for now, flagged in the masterplan doors
# sitting for per-style replacement.  Zenyte's rellekka pair (13107,
# 13108) was wrong at rev 239: 13108 is the OPEN loc; the real pair is
# (13107 rellekka_poh_doubledoor, 13109 ..doubledoorl), opens (13108,
# 13110) — corrected below.
STYLES = (
    # (name,               src_level, bank, wall,  window, doors_closed,    doors_open)
    ("Basic wood",         0, 0, 13098, 13099, (13100, 13101), (13102, 13103)),  # village_wall/_window/_door_l/_r
    ("Basic stone",        1, 0,  1902, 13091, (13118, 13119), (13120, 13121)),  # brickwall / brickwall_window
    ("Whitewashed stone",  2, 0,  1415, 13005, (13118, 13119), (13120, 13121)),  # desertwall / desert_wall_window
    ("Fremennik-style wood", 3, 0, 13111, 13112, (13107, 13109), (13108, 13110)),  # viking_longhall_* / rellekka doors
    ("Tropical wood",      0, 1, 13011, 10816, (13118, 13119), (13120, 13121)),  # poh_timberwall / timberwall_with_window_2
    ("Fancy stone",        1, 1, 13116, 13117, (13118, 13119), (13120, 13121)),  # yanille_poh_wall/_window/_double_door*
    ("Deathly mansion",    2, 1, 27082, 27083, (27084, 27085), (27086, 27087)),  # deathly_poh_*
)

# Land + roof template zones use the same style plane rules:
# land src_level = 2 for style 2, 3 for style 3, else 0 (Zenyte
# createLandscape); roofs use ROOFS_A for styles 0-3, ROOFS_B for 4+.


# ────────────────────────────────────────────────────────────────────
# 2. House locations (estate-agent moves)
# ────────────────────────────────────────────────────────────────────
# key: (level, cost, portal_loc, (portal_x, portal_z))
# portal loc ids verified: poh_<place>_portal in loc.sym.
HOUSES = {
    "RIMMINGTON":   (1,  5000,  15478, (2953, 3223)),
    "TAVERLEY":     (10, 5000,  15477, (2893, 3464)),
    "POLLNIVNEACH": (20, 7500,  15479, (3341, 3003)),
    "KOUREND":      (25, 8750,  28822, (1742, 3516)),
    "RELLEKKA":     (30, 10000, 15480, (2671, 3631)),
    "BRIMHAVEN":    (40, 15000, 15481, (2757, 3177)),
    "YANILLE":      (50, 25000, 15482, (2543, 3096)),
}


# ────────────────────────────────────────────────────────────────────
# 3. Rooms
# ────────────────────────────────────────────────────────────────────
# key: dict(lvl, cost, chunk=(zone_x, zone_z) template source, slot =
# poh_add_room menu id == poh_room:room_type, viewer_enum = house-
# viewer layout enum).  Costs + levels cache-verified (table 111).
# LAND / DUNGEON_LAND / ROOFS_A / ROOFS_B are template-only rows
# (lvl -1): never buildable, used by the map composer.
# room offsets (224, 712) to (232, 880) as the gamecache has moved the template zones to a new chunk.  Zenyte's chunk offsets were (224, 712) to (232, 880) — corrected below.
ROOMS = {
    "LAND": dict(lvl=-1, cost=-1, chunk=(233, 880), slot=-1, viewer_enum=None),
    "PARLOUR": dict(lvl=1, cost=1000, chunk=(232, 887), slot=1, viewer_enum=1433),
    "GARDEN": dict(lvl=1, cost=1000, chunk=(232, 881), slot=2, viewer_enum=1453),
    "KITCHEN": dict(lvl=5, cost=5000, chunk=(234, 887), slot=3, viewer_enum=1434),
    "DINING_ROOM": dict(lvl=10, cost=5000, chunk=(236, 887), slot=4, viewer_enum=1435),
    "WORKSHOP": dict(lvl=15, cost=10000, chunk=(232, 885), slot=12, viewer_enum=1444),
    "BEDROOM": dict(lvl=20, cost=10000, chunk=(238, 887), slot=5, viewer_enum=1436),
    "SKILL_HALL": dict(lvl=25, cost=15000, chunk=(233, 886), slot=7, viewer_enum=1439),
    "GAMES_ROOM": dict(lvl=30, cost=25000, chunk=(237, 884), slot=6, viewer_enum=1437),
    "COMBAT_ROOM": dict(lvl=32, cost=25000, chunk=(235, 884), slot=22, viewer_enum=1438),
    "QUEST_HALL": dict(lvl=35, cost=25000, chunk=(237, 886), slot=9, viewer_enum=1441),
    "MENAGERIE_OUTDOORS": dict(lvl=37, cost=30000, chunk=(239, 880), slot=25, viewer_enum=1457),
    "MENAGERIE_INDOORS": dict(lvl=37, cost=30000, chunk=(239, 882), slot=24, viewer_enum=1456),
    "STUDY": dict(lvl=40, cost=50000, chunk=(236, 885), slot=13, viewer_enum=1445),
    "COSTUME_ROOM": dict(lvl=42, cost=50000, chunk=(238, 881), slot=23, viewer_enum=1455),
    "CHAPEL": dict(lvl=45, cost=50000, chunk=(234, 885), slot=11, viewer_enum=1443),
    "PORTAL_CHAMBER": dict(lvl=50, cost=100000, chunk=(233, 884), slot=14, viewer_enum=1446),
    "FORMAL_GARDEN": dict(lvl=55, cost=75000, chunk=(234, 881), slot=21, viewer_enum=1454),
    "THRONE_ROOM": dict(lvl=60, cost=150000, chunk=(238, 885), slot=15, viewer_enum=1447),
    "OUBLIETTE": dict(lvl=65, cost=150000, chunk=(238, 883), slot=16, viewer_enum=1448),
    "SUPERIOR_GARDEN": dict(lvl=65, cost=75000, chunk=(237, 880), slot=26, viewer_enum=1458),
    "DUNGEON_CORRIDOR": dict(lvl=70, cost=7500, chunk=(232, 883), slot=17, viewer_enum=1450),
    "DUNGEON_JUNCTION": dict(lvl=70, cost=7500, chunk=(236, 883), slot=18, viewer_enum=1449),
    "DUNGEON_STAIRS_ROOM": dict(lvl=70, cost=7500, chunk=(234, 883), slot=19, viewer_enum=1451),
    "TREASURE_ROOM": dict(lvl=75, cost=250000, chunk=(239, 884), slot=20, viewer_enum=1452),
    "ACHIEVEMENT_GALLERY": dict(lvl=80, cost=200000, chunk=(233, 888), slot=27, viewer_enum=1459),  # cost cache-corrected (Zenyte had 250000)
    "PORTAL_NEXUS": dict(lvl=72, cost=200000, chunk=(235, 888), slot=28, viewer_enum=None),  # poh_dummy_portalnexus (dbrow 4193), offset (24,64)
    "LEAGUE_HALL": dict(lvl=27, cost=15000, chunk=(237, 888), slot=29, viewer_enum=None),  # poh_dummy_leaguehall (dbrow 4194), offset (40,64)
    "DUNGEON_LAND": dict(lvl=-1, cost=-1, chunk=(235, 880), slot=-1, viewer_enum=None),
    "ROOFS_A": dict(lvl=-1, cost=-1, chunk=(233, 882), slot=-1, viewer_enum=None),
    "ROOFS_B": dict(lvl=-1, cost=-1, chunk=(241, 882), slot=-1, viewer_enum=None),
    "QUEST_HALL_DS": dict(lvl=35, cost=25000, chunk=(239, 886), slot=10, viewer_enum=1441),
    "SKILL_HALL_DS": dict(lvl=25, cost=15000, chunk=(235, 886), slot=8, viewer_enum=1439),
}

# Rooms that never take doors / roofs (open-air).
OPEN_AIR_ROOMS = ("GARDEN", "FORMAL_GARDEN", "SUPERIOR_GARDEN",
                  "MENAGERIE_OUTDOORS")
# Ground-only rooms (plane 1) / dungeon-only rooms (plane 0).
GROUND_ONLY_ROOMS = OPEN_AIR_ROOMS
DUNGEON_ONLY_ROOMS = ("DUNGEON_CORRIDOR", "DUNGEON_JUNCTION",
                      "DUNGEON_STAIRS_ROOM", "OUBLIETTE",
                      "TREASURE_ROOM")


# ────────────────────────────────────────────────────────────────────
# 4. Furniture & Spaces (per-room modules)
# ────────────────────────────────────────────────────────────────────
# Buildable furniture definitions and hotspot spaces now live in
# per-room files under rooms/.  Each room file exports FURNITURE_<ROOM>
# and SPACES_<ROOM>; the __init__ aggregator merges them here.
#
# Furniture field reference:
#   lvl    Construction level (cache-arbitrated)
#   xp     build XP (Zenyte; matches the per-plank XP system)
#   locs   built loc id(s) — multi-id entries are per-corner rug sets,
#          per-god icon sets, or per-style window sets, index-aligned
#          with the hotspot spot list of their space
#   item   display/model obj (== furniture:model_obj of the row)
#   row    cache `furniture` dbtable row id, for clientscript 1404
#   mats   consumed materials, nails excluded: ((obj_id, amount), ...)
#   nails  any_nails count (-1 = unnailed build)
#   ticks  hammer-loop length seed (Zenyte rule, capped at 10)
#   reqs   secondary skill requirements from the cache row
#   water  True = watering-can tool build (shares XP into Farming)
#   dyn    True = loc id varies with room state (icons/statues/windows
#          etc.) — construction.py routes these through a dynamic
#          resolver in a later sitting
#   refresh 1 = rebuild room objects after build, 2 = rebuild house
#   hidden  True = furniture:hidden_in_build_menu
#   upg     True = member of a sequential-upgrade group (cache
#          upgrade_source_relative) — tiers build on the previous
#          tier; construction.py enforces in the build-menu sitting
from api.config import refs
from content.skills.construction.rooms import ALL_FURNITURE, ALL_SPACES

FURNITURE = {
    **ALL_FURNITURE,
    # Entries not referenced by any hotspot space — upgrade-only or
    # alternate-form furniture that's accessed via other systems.
    "TRAPDOOR": dict(lvl=74, xp=770, locs=(13675,), item=8372, row=5817, mats=((8782, 5), (8792, 10)), ticks=5),  # poh_throne_room_cage_3
    "MARBLE_WALL2": dict(lvl=79, xp=4000, locs=(5907, 5907, 5907), item=8202, row=5910, mats=((8786, 8),), ticks=2),  # poh_fencing7
    "OCCULT_ALTAR_LUNAR": dict(lvl=90, xp=3445, locs=(29150,), item=20621, row=5995, mats=((20611, 1), (26945, 1), (20615, 1), (565, 5000), (566, 5000)), ticks=10, hidden=True),  # poh_achievementgallery_altar_ecumenical_fromlunar
    "OCCULT_ALTAR_DARK": dict(lvl=90, xp=3445, locs=(29150,), item=20622, row=5996, mats=((20613, 1), (9075, 10000), (20611, 1), (26945, 1)), ticks=10, hidden=True),  # poh_achievementgallery_altar_ecumenical_fromarceuus
}

# Space field reference:
#   (spot_loc_ids, furniture_keys) — furniture order == build-menu
#   slot order (slot 1 = first entry).  Multi-id spot tuples are
#   grouped hotspots (rug corners, per-style windows).  -1 spots are
#   Zenyte sentinel padding.  All positive ids verified in loc.sym.
SPACES = ALL_SPACES


# ────────────────────────────────────────────────────────────────────
# 7. Derived indexes (pure transforms of the tables above)
# ────────────────────────────────────────────────────────────────────

# hotspot loc id -> space key (spot ids are unique across spaces)
HOTSPOT_TO_SPACE = {
    spot: key
    for key, (spots, _furn) in SPACES.items()
    for spot in spots if spot > 0
}

# built loc id -> furniture key (first claim wins; a handful of locs
# repeat across styles/sets — lookups that care disambiguate via the
# owning space)
LOC_TO_FURNITURE = {}
for _k, _v in FURNITURE.items():
    for _loc in _v["locs"]:
        LOC_TO_FURNITURE.setdefault(_loc, _k)

ROOM_BY_SLOT = {v["slot"]: k for k, v in ROOMS.items() if v["slot"] > 0}
