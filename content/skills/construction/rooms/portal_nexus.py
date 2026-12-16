"""Portal Nexus room — furniture definitions, hotspot spaces, and
object interactions (op1 Teleport / op2 Teleport Menu / op3 Configuration).

Built from the decompiled CS2 client scripts (telenexus_*) and cache
data in osrs-dumps rev-239.  No Java reference exists — the server
responsibilities are inferred from the client-side logic:

  * Client scripts handle ALL UI rendering via varbit transmits.
  * Server manages varp state, opens interfaces, and executes teleports.
  * Configuration add/remove/reorder is drag-based: the client sends
    IF_BUTTOND, and the server mirrors the same slot mutations that the
    CS2 scripts perform client-side.

Op4 (Upgrade) and op5 (Remove) are handled by the main construction
plugin via UPGRADE_LOCS / BUILT_LOCS.

Install path: content/skills/construction/rooms/portal_nexus.py
"""
import logging

from api.config import refs
from engine.game.teleport import standard_teleport, TeleportType

logger = logging.getLogger("rsprox.portal_nexus")


# ─────────────────────────────────────────────────────────────────────
# Furniture & Spaces (unchanged from R1 split)
# ─────────────────────────────────────────────────────────────────────

FURNITURE_PORTAL_NEXUS = {
    "MARBLE_PORTAL_NEXUS": dict(lvl=72, xp=2000, locs=(33408,), item=22705, row=5802, mats=((8786, 4),), ticks=1),
    "GILDED_PORTAL_NEXUS": dict(lvl=82, xp=2600, locs=(33409,), item=22706, row=5803, mats=((8786, 4), (8784, 2)), ticks=1, upg=True),
    "CRYSTALLINE_PORTAL_NEXUS": dict(lvl=92, xp=1800, locs=(33410,), item=22707, row=5804, mats=((8788, 2), (8784, 2)), ticks=1, upg=True),
    "MOUNTED_XERICS_TALISMAN": dict(lvl=72, xp=440, locs=(33419,), item=22708, row=5806, mats=((8782, 1), (8784, 1), (13391, 5000), (13392, 1)), ticks=1),
    "MOUNTED_DIGSITE_PENDANT": dict(lvl=82, xp=440, locs=(33420,), item=22709, row=5807, mats=((8782, 1), (8784, 1), (22710, 1)), ticks=1),
}

SPACES_PORTAL_NEXUS = {
    "PORTAL_NEXUS_SPACE": ((33346,),
        ("MARBLE_PORTAL_NEXUS", "GILDED_PORTAL_NEXUS", "CRYSTALLINE_PORTAL_NEXUS")),
    "NEXUS_AMULET_SPACE1": ((33352,),
        ("MOUNTED_XERICS_TALISMAN", "MOUNTED_DIGSITE_PENDANT")),
    "NEXUS_AMULET_SPACE2": ((33353,),
        ("MOUNTED_XERICS_TALISMAN", "MOUNTED_DIGSITE_PENDANT")),
    "NEXUS_RUG_SPACE": ((33347, 33349, 33350),
        ("BROWN_RUG", "RUG", "OPULENT_RUG")),
    "NEXUS_CURTAIN_SPACE": ((33351,),
        ("TORN_CURTAINS", "CURTAINS", "OPULENT_CURTAINS")),
}


# ─────────────────────────────────────────────────────────────────────
# Mounted amulet constants
# ─────────────────────────────────────────────────────────────────────
# Both varbits live in varp 1798 (poh_nexus_amulets), auto-persisted.

_VB_XERIC   = refs.varbits.poh_nexus_xeric   # poh_nexus_xeric,   bits 0–3 of varp 1798
_VB_DIGSITE = refs.varbits.poh_nexus_digsite   # poh_nexus_digsite,  bits 4–7 of varp 1798

_XERIC_BASE   = 33419   # poh_amulet_xeric   (base, no op1)
_DIGSITE_BASE = 33420   # poh_amulet_digsite  (base, no op1)

# op1 text — must match cache dump.loc for the destination locs.
_XERIC_OP1 = {
    1: "Look out", 2: "Glade", 3: "Inferno", 4: "Heart", 5: "Honour",
}
_DIGSITE_OP1 = {
    1: "Digsite", 2: "Fossil Island", 3: "Lithkren",
}

# Teleport coordinates (from RuneLite TeleportLocationData.java).
_XERIC_COORDS = {
    1: (1576, 3528, 0), 2: (1754, 3564, 0), 3: (1504, 3819, 0),
    4: (1641, 3670, 0), 5: (1254, 3559, 0),
}
_DIGSITE_COORDS = {
    1: (3339, 3445, 0), 2: (3763, 3869, 0), 3: (3547, 10456, 0),
}


# ─────────────────────────────────────────────────────────────────────
# Nexus constants
# ─────────────────────────────────────────────────────────────────────

_NEXUS_TIER = {33408: 1, 33409: 2, 33410: 3}
_NEXUS_LOCS = frozenset(_NEXUS_TIER)

# Max slots per tier (from CS2 telenexus_slotted_init / script2665).
_TIER_MAX_SLOTS = {1: 4, 2: 8, 3: 41}

_IF_CONFIG = refs.interfaces.telenexus         # telenexus — configuration
_IF_TELEPORT = refs.interfaces.telenexus_teleport       # telenexus_teleport — destination picker

_COMP_DONE_BUTTON = refs.components.telenexus_telenexus_donebutton.child  # telenexus:telenexus_donebutton
_COMP_CONFIRM = refs.components.telenexus_telenexus_confirm.child      # telenexus:telenexus_confirm

# Varbits.
_VB_LEFT_CLICK      = refs.varbits.poh_nexus_left_click
_VB_LEFT_CLICK_TEMP = refs.varbits.poh_nexus_left_click_temp
_VB_NEXUS_ID        = refs.varbits.poh_nexus_id
_VB_SCRY_MODE       = refs.varbits.poh_nexus_tele_scry_mode

_VB_SLOT = {
    1: refs.varbits.poh_nexus_tele_1,
    2: refs.varbits.poh_nexus_tele_2,
    3: refs.varbits.poh_nexus_tele_3,
    4: refs.varbits.poh_nexus_tele_4,
    5: refs.varbits.poh_nexus_tele_5,
    6: refs.varbits.poh_nexus_tele_6,
    7: refs.varbits.poh_nexus_tele_7,
    8: refs.varbits.poh_nexus_tele_8,
    9: refs.varbits.poh_nexus_tele_9,
    10: refs.varbits.poh_nexus_tele_10,
    11: refs.varbits.poh_nexus_tele_11,
    12: refs.varbits.poh_nexus_tele_12,
    13: refs.varbits.poh_nexus_tele_13,
    14: refs.varbits.poh_nexus_tele_14,
    15: refs.varbits.poh_nexus_tele_15,
    16: refs.varbits.poh_nexus_tele_16,
    17: refs.varbits.poh_nexus_tele_17,
    18: refs.varbits.poh_nexus_tele_18,
    19: refs.varbits.poh_nexus_tele_19,
    20: refs.varbits.poh_nexus_tele_20,
    21: refs.varbits.poh_nexus_tele_21,
    22: refs.varbits.poh_nexus_tele_22,
    23: refs.varbits.poh_nexus_tele_23,
    24: refs.varbits.poh_nexus_tele_24,
    25: refs.varbits.poh_nexus_tele_25,
    26: refs.varbits.poh_nexus_tele_26,
    27: refs.varbits.poh_nexus_tele_27,
    28: refs.varbits.poh_nexus_tele_28,
    29: refs.varbits.poh_nexus_tele_29,
    30: refs.varbits.poh_nexus_tele_30,
    31: refs.varbits.poh_nexus_tele_31,
    32: refs.varbits.poh_nexus_tele_32,
    33: refs.varbits.poh_nexus_tele_33,
    34: refs.varbits.poh_nexus_tele_34,
    35: refs.varbits.poh_nexus_tele_35,
    36: refs.varbits.poh_nexus_tele_36,
    37: refs.varbits.poh_nexus_tele_37,
    38: refs.varbits.poh_nexus_tele_38,
    39: refs.varbits.poh_nexus_tele_39,
    40: refs.varbits.poh_nexus_tele_40,
    41: refs.varbits.poh_nexus_tele_41,
    42: refs.varbits.poh_nexus_tele_42,
    43: refs.varbits.poh_nexus_tele_43,
    44: refs.varbits.poh_nexus_tele_44,
    45: refs.varbits.poh_nexus_tele_45,
}
_VB_SLOT_TEMP = {
    1: refs.varbits.poh_nexus_tele_1_temp,
    2: refs.varbits.poh_nexus_tele_2_temp,
    3: refs.varbits.poh_nexus_tele_3_temp,
    4: refs.varbits.poh_nexus_tele_4_temp,
    5: refs.varbits.poh_nexus_tele_5_temp,
    6: refs.varbits.poh_nexus_tele_6_temp,
    7: refs.varbits.poh_nexus_tele_7_temp,
    8: refs.varbits.poh_nexus_tele_8_temp,
    9: refs.varbits.poh_nexus_tele_9_temp,
    10: refs.varbits.poh_nexus_tele_10_temp,
    11: refs.varbits.poh_nexus_tele_11_temp,
    12: refs.varbits.poh_nexus_tele_12_temp,
    13: refs.varbits.poh_nexus_tele_13_temp,
    14: refs.varbits.poh_nexus_tele_14_temp,
    15: refs.varbits.poh_nexus_tele_15_temp,
    16: refs.varbits.poh_nexus_tele_16_temp,
    17: refs.varbits.poh_nexus_tele_17_temp,
    18: refs.varbits.poh_nexus_tele_18_temp,
    19: refs.varbits.poh_nexus_tele_19_temp,
    20: refs.varbits.poh_nexus_tele_20_temp,
    21: refs.varbits.poh_nexus_tele_21_temp,
    22: refs.varbits.poh_nexus_tele_22_temp,
    23: refs.varbits.poh_nexus_tele_23_temp,
    24: refs.varbits.poh_nexus_tele_24_temp,
    25: refs.varbits.poh_nexus_tele_25_temp,
    26: refs.varbits.poh_nexus_tele_26_temp,
    27: refs.varbits.poh_nexus_tele_27_temp,
    28: refs.varbits.poh_nexus_tele_28_temp,
    29: refs.varbits.poh_nexus_tele_29_temp,
    30: refs.varbits.poh_nexus_tele_30_temp,
    31: refs.varbits.poh_nexus_tele_31_temp,
    32: refs.varbits.poh_nexus_tele_32_temp,
    33: refs.varbits.poh_nexus_tele_33_temp,
    34: refs.varbits.poh_nexus_tele_34_temp,
    35: refs.varbits.poh_nexus_tele_35_temp,
    36: refs.varbits.poh_nexus_tele_36_temp,
    37: refs.varbits.poh_nexus_tele_37_temp,
    38: refs.varbits.poh_nexus_tele_38_temp,
    39: refs.varbits.poh_nexus_tele_39_temp,
    40: refs.varbits.poh_nexus_tele_40_temp,
    41: refs.varbits.poh_nexus_tele_41_temp,
    42: refs.varbits.poh_nexus_tele_42_temp,
    43: refs.varbits.poh_nexus_tele_43_temp,
    44: refs.varbits.poh_nexus_tele_44_temp,
    45: refs.varbits.poh_nexus_tele_45_temp,
}
_MAX_SLOT = 45

# Permanent ↔ temp varp pairs (for bulk copy on open / save).
_SLOT_VARP_PAIRS = (
    (refs.varps.poh_nexus_teleport1, refs.varps.poh_nexus_teleport1_temp),
    (refs.varps.poh_nexus_teleport2, refs.varps.poh_nexus_teleport2_temp),
    (refs.varps.poh_nexus_teleport3, refs.varps.poh_nexus_teleport3_temp),
    (refs.varps.poh_nexus_teleport4, refs.varps.poh_nexus_teleport4_temp),
    (refs.varps.poh_nexus_teleport5, refs.varps.poh_nexus_teleport5_temp),
    (refs.varps.poh_nexus_teleport6, refs.varps.poh_nexus_teleport6_temp),
    (refs.varps.poh_nexus_teleport7, refs.varps.poh_nexus_teleport7_temp),
    (refs.varps.poh_nexus_teleport8, refs.varps.poh_nexus_teleport8_temp),
    (refs.varps.poh_nexus_teleport9, refs.varps.poh_nexus_teleport9_temp),
)
_VARP_LEFT_CLICK = refs.varps.poh_nexus_teleport
_VARP_NEXUS_TEMP = refs.varps.poh_nexus_temp

# Config interface components (from component.sym rev-239).
# Used as IF_BUTTOND source / target anchors.
_PACK = lambda iface, child: (iface << 16) | child

_COMP_NON_SLOTTED_LIST = _PACK(*refs.components.telenexus_non_slotted_list)   # available destination rows
_COMP_SLOTTED_LIST     = _PACK(*refs.components.telenexus_slotted_list)   # assigned destination rows
_COMP_SCROLLING1       = _PACK(*refs.components.telenexus_scrolling1)   # available-side scroll area
_COMP_SCROLLING2       = _PACK(*refs.components.telenexus_scrolling2)   # slotted-side scroll area
_COMP_LIST2            = _PACK(*refs.components.telenexus_list2)    # slotted-side layer
_COMP_CLICK_LAYER      = _PACK(*refs.components.telenexus_click_layer)   # left-click assignment area

# enum_1375 (from dump.enum): ordinal index → destination ID.
# The client cc_creates available list items with subid = ordinal key.
# IF_BUTTOND sel_sub for an available-list drag is this ordinal.
_ENUM_1375 = {
     1: 1,   2: 2,   3: 3,   4: 4,   5: 11,  6: 5,   7: 31,
     8: 6,   9: 8,  10: 7,  11: 9,  12: 18, 13: 14, 14: 17,
    15: 10, 16: 12, 17: 13, 18: 16, 19: 15, 20: 19, 21: 20,
    22: 21, 23: 22, 24: 23, 25: 24, 26: 25, 27: 26, 28: 27,
    29: 28, 30: 29, 31: 30, 32: 32, 33: 33, 34: 34, 35: 35,
    36: 36, 37: 37, 38: 38, 39: 39, 40: 40, 41: 41,
}


# ─────────────────────────────────────────────────────────────────────
# Destination coordinates
# ─────────────────────────────────────────────────────────────────────

NEXUS_DESTINATIONS = {
    1:   (3212, 3428, 0),    # Varrock
    151: (3164, 3487, 0),    # Grand Exchange
    2:   (3222, 3218, 0),    # Lumbridge
    3:   (2965, 3378, 0),    # Falador
    4:   (2757, 3477, 0),    # Camelot
    154: (2725, 3472, 0),    # Seers' Village
    5:   (2662, 3305, 0),    # Ardougne
    6:   (2549, 3114, 2),    # Watchtower
    156: (2544, 3095, 0),    # Yanille
    11:  (1643, 3673, 0),    # Kourend Castle
    31:  (1680, 3134, 0),    # Civitas illa Fortis
    7:   (3362, 3389, 0),    # Senntisten
    8:   (2798, 2798, 1),    # Marim
    9:   (3493, 3472, 0),    # Kharyrll (Canifis)
    14:  (3288, 3886, 0),    # Annakarl
    17:  (2977, 3873, 0),    # Ghorrock
    18:  (3156, 3666, 0),    # Carrallanger
    33:  (3098, 9882, 0),    # Paddewwa
    34:  (3006, 3471, 0),    # Lassar
    35:  (2966, 3695, 0),    # Dareeyak
    30:  (2764, 9103, 0),    # Ape Atoll Dungeon
    10:  (2111, 3916, 0),    # Lunar Isle
    12:  (2546, 3757, 0),    # Waterbirth Island
    13:  (2614, 3383, 0),    # Fishing Guild
    16:  (2804, 3433, 0),    # Catherby
    36:  (2468, 3247, 0),    # Ourania
    37:  (2543, 3569, 0),    # Barbarian Outpost
    38:  (2655, 3157, 0),    # Port Khazard
    39:  (2972, 3873, 0),    # Ice Plateau
    20:  (1632, 3838, 0),    # Arceuus Library
    21:  (3108, 3350, 0),    # Draynor Manor
    22:  (1349, 3739, 0),    # Battlefront
    23:  (2981, 3511, 0),    # Mind Altar
    24:  (3432, 3461, 0),    # Salve Graveyard
    25:  (3548, 3528, 0),    # Fenken' Castle
    26:  (2500, 3291, 0),    # West Ardougne
    27:  (3797, 2867, 0),    # Harmony Island
    28:  (2978, 3763, 0),    # Cemetery
    29:  (3565, 3313, 0),    # Barrows
    40:  (3235, 3224, 0),    # Respawn (Lumbridge)
    15:  (2838, 3693, 0),    # Troll Stronghold
    19:  (2846, 3940, 0),    # Weiss
    32:  (2889, 3674, 0),    # Trollheim
    41:  (1735, 3087, 0),    # Boat
    157: (1735, 3087, 0),    # Last Boat
}


# ─────────────────────────────────────────────────────────────────────
# Slot helpers (server-side mirrors of the CS2 procs)
# ─────────────────────────────────────────────────────────────────────

def _get_tier(session):
    return session.varps.get_varbit(_VB_NEXUS_ID)


def _slot_limit(session):
    return _TIER_MAX_SLOTS.get(_get_tier(session), 4)


def _get_temp_slot(session, slot):
    vb = _VB_SLOT_TEMP.get(slot)
    return session.varps.get_varbit(vb) if vb else 0


def _set_temp_slot(session, slot, dest_id):
    vb = _VB_SLOT_TEMP.get(slot)
    if vb:
        session.varps.set_varbit(vb, dest_id)


def _is_dest_slotted(session, dest_id):
    """CS2 proc script2670: is this dest already in a temp slot?"""
    for s in range(1, _slot_limit(session) + 1):
        if _get_temp_slot(session, s) == dest_id:
            return True
    return False


def _find_empty_slot(session):
    """CS2 proc script2665: first empty temp slot within tier limit."""
    for s in range(1, _slot_limit(session) + 1):
        if _get_temp_slot(session, s) == 0:
            return s
    return -1


def _add_dest_to_slot(session, dest_id):
    """Assign dest_id to the first empty temp slot.  Returns the slot
    index (1-based), or -1 if full / already slotted."""
    if dest_id <= 0 or _is_dest_slotted(session, dest_id):
        return -1
    slot = _find_empty_slot(session)
    if slot == -1:
        return -1
    _set_temp_slot(session, slot, dest_id)
    # Vanilla auto-sets left-click to the first destination added
    # (capture tick 554: tele_1_temp and left_click_temp same tick).
    if session.varps.get_varbit(_VB_LEFT_CLICK_TEMP) == 0:
        session.varps.set_varbit(_VB_LEFT_CLICK_TEMP, dest_id)
    return slot


def _remove_dest_from_slot(session, slot):
    """CS2 proc telenexus_remove_tele: clear a slot by index.

    Also clears left_click_temp if it matched the removed dest."""
    dest_id = _get_temp_slot(session, slot)
    if dest_id == 0:
        return
    _set_temp_slot(session, slot, 0)
    if session.varps.get_varbit(_VB_LEFT_CLICK_TEMP) == dest_id:
        session.varps.set_varbit(_VB_LEFT_CLICK_TEMP, 0)


def _swap_slots(session, slot_a, slot_b):
    """CS2 script2361 reorder: swap two temp slot values.

    Also updates left_click_temp via telenexus_set_slot semantics."""
    lim = _slot_limit(session)
    if not (1 <= slot_a <= lim and 1 <= slot_b <= lim):
        return
    if slot_a == slot_b:
        return
    val_a = _get_temp_slot(session, slot_a)
    val_b = _get_temp_slot(session, slot_b)
    lc = session.varps.get_varbit(_VB_LEFT_CLICK_TEMP)
    _set_temp_slot(session, slot_a, val_b)
    _set_temp_slot(session, slot_b, val_a)
    # telenexus_set_slot updates left_click_temp when it matches the
    # old slot value (or old + 150 for sub-destinations).
    if lc == val_a or lc == val_a + 150:
        session.varps.set_varbit(_VB_LEFT_CLICK_TEMP, val_b)
    elif lc == val_b or lc == val_b + 150:
        session.varps.set_varbit(_VB_LEFT_CLICK_TEMP, val_a)


def _set_left_click(session, slot):
    """Set left_click_temp to the dest in the given slot."""
    dest_id = _get_temp_slot(session, slot)
    session.varps.set_varbit(_VB_LEFT_CLICK_TEMP, dest_id)


# Destination names (from enum_1377 → struct → param_660, rev-239 cache)
DEST_NAMES = {
    1: "Varrock", 2: "Lumbridge", 3: "Falador", 4: "Camelot",
    5: "Ardougne", 6: "Watchtower", 7: "Senntisten", 8: "Marim",
    9: "Kharyrll", 10: "Lunar Isle", 11: "Kourend Castle",
    12: "Waterbirth Island", 13: "Fishing Guild", 14: "Annakarl",
    15: "Troll Stronghold", 16: "Catherby", 17: "Ghorrock",
    18: "Carrallanger", 19: "Weiss", 20: "Arceuus Library",
    21: "Draynor Manor", 22: "Battlefront", 23: "Mind Altar",
    24: "Salve Graveyard", 25: "Fenken' Castle", 26: "West Ardougne",
    27: "Harmony Island", 28: "Cemetery", 29: "Barrows",
    30: "Ape Atoll Dungeon", 31: "Civitas illa Fortis",
    32: "Trollheim", 33: "Paddewwa", 34: "Lassar", 35: "Dareeyak",
    36: "Ourania", 37: "Barbarian Outpost", 38: "Port Khazard",
    39: "Ice Plateau", 40: "Respawn", 41: "Boat",
    151: "Grand Exchange", 154: "Seers' Village", 156: "Yanille",
    157: "Last Boat",
}


def _send_nexus_loc_override(session, loc_id, x, z, level, dest_id):
    """Send LOC_ADD_CHANGE_V2 to update the nexus portal's menu.

    When dest_id > 0:  op1 = destination name (left-click teleports).
                       ops 2-5 keep cache defaults (ops map omitted).
    When dest_id = 0:  op1 hidden via opFlags, op2 Teleport Menu
                       becomes left-click default.
    """
    from engine.game.loc_world import send_loc_add_ops_to
    # Cache defaults: op1=Teleport op2=Teleport Menu op3=Configuration
    # op4=Upgrade op5=Remove.  Tier-3 (33410) has no op4.
    shape, angle = 10, 1   # standard nexus centrepiece
    name = DEST_NAMES.get(dest_id, "")
    if dest_id > 0 and name:
        # Override op1 text, all ops visible.
        # When ops map is non-empty the client replaces cache ops,
        # so we must include every op we want to keep.
        has_upgrade = (loc_id != 33410)
        ops = {
            1: name,
            2: "Teleport Menu",
            3: "Configuration",
        }
        if has_upgrade:
            ops[4] = "Upgrade"
        ops[5] = "Remove"
        send_loc_add_ops_to(session, loc_id, x, z, level,
                            shape, angle, op_flags=31, ops=ops)
    else:
        # Hide op1, keep ops 2-5 from cache. opFlags = 0b11110 = 30.
        # No ops map → cache defaults used for visible ops.
        send_loc_add_ops_to(session, loc_id, x, z, level,
                            shape, angle, op_flags=30, ops=None)


# ─────────────────────────────────────────────────────────────────────
# Teleport helpers
# ─────────────────────────────────────────────────────────────────────

def _nexus_teleport(session, dest_id):
    coords = NEXUS_DESTINATIONS.get(dest_id)
    if coords is None:
        from api.player_output.ui_api import mes
        mes(session, "You haven't set a destination yet.")
        return
    x, z, level = coords
    standard_teleport(session, x, z, level,
                      tele_type=TeleportType.STANDARD)


# ─────────────────────────────────────────────────────────────────────
# Op handlers
# ─────────────────────────────────────────────────────────────────────

def _op1_teleport(session, info=None, **_):
    """Left-click → instant teleport to configured destination."""
    if info:
        session.poh_nexus_loc = (info["id"], info["x"], info["z"])
    dest_id = session.varps.get_varbit(_VB_LEFT_CLICK)
    if dest_id == 0:
        from api.player_output.ui_api import mes
        mes(session, "You need to configure the nexus first.")
        return
    _nexus_teleport(session, dest_id)


def _op2_teleport_menu(session, info=None, **_):
    """Open the teleport destination picker (interface 17)."""
    if info is None:
        return
    session.poh_nexus_loc = (info["id"], info["x"], info["z"])
    tier = _NEXUS_TIER.get(info["id"])
    if tier is None:
        return
    session.varps.set_varbit(_VB_NEXUS_ID, tier)
    session.varps.set_varbit(_VB_SCRY_MODE, 0)
    from api.player_output.ui_api import if_open_main_modal, if_set_events
    if_open_main_modal(session, _IF_TELEPORT)
    # Grant PauseButton on the background-rect layers only.  script2674
    # dispatches to script2675 with two component groups; the bg rects
    # (rows1/rows2) cover the full row width and sit behind text + icon
    # layers.  Granting on ONE layer per type avoids duplicate "Continue"
    # entries in the right-click menu (the client aggregates options from
    # every PauseButton-granted layer whose child is under the cursor).
    from api.player_output.interfaces import IfEvent
    _pb = IfEvent.PauseButton
    if_set_events(session, refs.components.telenexus_teleport_rows1, 0, 44, _pb)   # rows1 — main dest backgrounds
    if_set_events(session, refs.components.telenexus_teleport_rows2, 0, 44, _pb)   # rows2 — sub dest backgrounds


def _on_teleport_resume(session, component, sub):
    """RESUME_PAUSEBUTTON on the teleport list (interface 17).

    Fired by keyboard shortcuts (telenexus_keyinput_matched).
    Sub is the visible-row index.  Map to slot (sub + 1), read the
    destination ID from the PERMANENT varbit, and teleport.
    """
    _do_teleport_select(session, sub)


def _do_teleport_select(session, sub):
    """Shared teleport selection logic for keyboard and mouse."""
    slot = sub + 1   # sub is 0-indexed row, slot is 1-based
    if slot < 1 or slot > _MAX_SLOT:
        return
    vb = _VB_SLOT.get(slot)
    if vb is None:
        return
    dest_id = session.varps.get_varbit(vb)
    if dest_id == 0:
        return
    from api.player_output.ui_api import close_modals
    close_modals(session)
    _nexus_teleport(session, dest_id)


# ─────────────────────────────────────────────────────────────────────
# Configuration interface (op3)
# ─────────────────────────────────────────────────────────────────────

def _copy_permanent_to_temp(session):
    for perm, temp in _SLOT_VARP_PAIRS:
        session.varps.set_varp(temp, session.varps.get_varp(perm))
    lc = session.varps.get_varbit(_VB_LEFT_CLICK)
    session.varps.set_varbit(_VB_LEFT_CLICK_TEMP, lc)


def _copy_temp_to_permanent(session):
    for perm, temp in _SLOT_VARP_PAIRS:
        session.varps.set_varp(perm, session.varps.get_varp(temp))
    lc = session.varps.get_varbit(_VB_LEFT_CLICK_TEMP)
    session.varps.set_varbit(_VB_LEFT_CLICK, lc)


def _op3_configuration(session, info=None, **_):
    """Open nexus configuration (interface 19).

    Copies permanent → temp, sets tier, opens modal.  The client
    builds both lists from the temp varbits.  Server tracks slot
    changes via IF_BUTTOND (drag) handlers below.
    """
    if info is None:
        return
    tier = _NEXUS_TIER.get(info["id"])
    if tier is None:
        return
    # Stash the loc identity so _save_config can send LOC_ADD_CHANGE_V2
    # after saving.  The OPLOC packet carries (id, x, z).
    session.poh_nexus_loc = (info["id"], info["x"], info["z"])
    _copy_permanent_to_temp(session)
    session.varps.set_varbit(_VB_NEXUS_ID, tier)
    session.varps.set_varbit(_VB_SCRY_MODE, 0)
    from api.player_output.ui_api import if_open_main_modal, if_set_events
    if_open_main_modal(session, _IF_CONFIG)

    # Grant events on the dynamic component ranges so the client
    # sends IF_BUTTONX (clicks) and IF_BUTTOND (drags) to the server.
    # Without this the client runs cc_setonop scripts locally but
    # never sends packets.  Same pattern as bank.py's grants.
    from api.player_output.interfaces import IfEvent
    _mask_avail = IfEvent.Op1 | IfEvent.DragTarget | IfEvent.Depth1
    _mask_slot  = IfEvent.Op1 | IfEvent.DragTarget | IfEvent.Depth1
    # non_slotted_list (19:27) — available destination rows, sub 0..41
    if_set_events(session, refs.components.telenexus_non_slotted_list, 0, 41, _mask_avail)
    # slotted_list (19:44) — assigned destination rows, sub 0..45
    # Op1 needed so items are interactive drag sources for IF_BUTTOND.
    if_set_events(session, refs.components.telenexus_slotted_list, 0, 45, _mask_slot)
    # click_layer (19:14) — left-click assignment drop zone.  Runtime
    # DragTarget grant needed: the static IF3 events=1048576 isn't
    # checked by the client for IF_BUTTOND (bank.py same pattern).
    # Depth1 propagates to children (radio_button, click_text, etc.)
    # so drops on any child also fire IF_BUTTOND.
    if_set_events(session, refs.components.telenexus_click_layer, 0, 0,
                  IfEvent.DragTarget | IfEvent.Depth1)


def _save_config(session):
    """Copy temp → permanent and send loc override.

    Called by both the OK/Done button and the Save & Close confirm
    button.  Idempotent — safe to call twice.
    """
    _copy_temp_to_permanent(session)
    # Send LOC_ADD_CHANGE_V2 to update the portal's right-click menu.
    # When left_click > 0: op1 shows the destination name.
    # When left_click = 0: op1 is hidden, op2 Teleport Menu is left-click.
    loc_info = getattr(session, 'poh_nexus_loc', None)
    if loc_info:
        loc_id, lx, lz = loc_info
        _send_nexus_loc_override(session, loc_id, lx, lz,
                                 session.cur_level,
                                 session.varps.get_varbit(_VB_LEFT_CLICK))
    logger.debug(
        f"[{getattr(session, 'username', '?')}] nexus config saved "
        f"(left_click={session.varps.get_varbit(_VB_LEFT_CLICK)})")


def _on_config_confirm(session, **_):
    """Confirm button (19:35): save and close."""
    _save_config(session)
    from api.player_output.ui_api import close_modals
    close_modals(session)


def _on_config_done(session, **_):
    """OK/done button (19:15): save (no close — let client decide).

    The client's telenexus_okbutton_click compares temp vs perm.
    Saving here transmits the updated permanent varps, making them
    equal, so the client's if(temp==perm) calls if_close immediately.
    """
    _save_config(session)


# ─────────────────────────────────────────────────────────────────────
# IF_BUTTON (click) handlers — config interface slot management
# ─────────────────────────────────────────────────────────────────────
# The client's cc_setonop scripts run on click (show_cost cosmetic).
# IF_BUTTON also fires to the server — we handle it here to do the
# actual slot assignment.  The varp update flows back to the client,
# vartransmit listeners rebuild both lists, and the item moves.

def _click_available(session, op=1, sub=-1, **_):
    """IF_BUTTON on available list item (19:27[sub]).

    sub = enum_1375 ordinal key (the cc_create subid from script2271).
    Translate to dest_id and assign to first empty temp slot.
    The client concurrently shows the cost panel (cosmetic); the
    varp update we send triggers vartransmit which rebuilds the
    lists and moves the destination from Available to Slots.
    """
    dest_id = _ENUM_1375.get(sub)
    if dest_id is None:
        return
    _add_dest_to_slot(session, dest_id)


def _click_slotted(session, op=1, sub=-1, **_):
    """IF_BUTTON on slotted list item (19:44[sub]).

    sub = 1-based slot index.  Removes the destination from the slot.
    The slotted list items don't have cc_setop in the vanilla client
    (only drag), but if an IF_BUTTON arrives we handle it as remove.
    """
    if sub < 1 or sub > _MAX_SLOT:
        return
    _remove_dest_from_slot(session, sub)


# ─────────────────────────────────────────────────────────────────────
# IF_BUTTOND (drag) handlers
# ─────────────────────────────────────────────────────────────────────
# Drag operations also fire IF_BUTTOND so the server can mirror the
# same slot mutations that the CS2 scripts perform client-side.

def _drag_add(session, sel_sub=-1, **_):
    """Available list → slotted area: add destination to first empty slot.

    sel_sub = enum_1375 ordinal key.  Translate to dest_id and assign.
    """
    dest_id = _ENUM_1375.get(sel_sub)
    if dest_id is None:
        return
    _add_dest_to_slot(session, dest_id)


def _drag_remove(session, sel_sub=-1, **_):
    """Slotted list → available area: remove destination from slot.

    sel_sub = 1-based slot index within the slotted list.
    """
    if sel_sub < 1 or sel_sub > _MAX_SLOT:
        return
    _remove_dest_from_slot(session, sel_sub)


def _drag_reorder(session, sel_sub=-1, tgt_sub=-1, **_):
    """Slotted → slotted: swap two slots.

    sel_sub = source slot, tgt_sub = target slot (both 1-based).
    """
    _swap_slots(session, sel_sub, tgt_sub)


def _drag_set_left_click(session, sel_sub=-1, **_):
    """Slotted → click layer: set as the left-click destination."""
    if sel_sub < 1 or sel_sub > _MAX_SLOT:
        return
    _set_left_click(session, sel_sub)


def _click_checkbox(session, **_):
    """click_text (19:17) Op1 'Select' — mirrors CS2 telenexus_tick_op.

    The CS2 sets left_click_temp = 0 when it's > 0 (untick).
    Sync the server so _save_config sees the cleared value.
    """
    if session.varps.get_varbit(_VB_LEFT_CLICK_TEMP) > 0:
        session.varps.set_varbit(_VB_LEFT_CLICK_TEMP, 0)
        logger.debug(f"[{getattr(session, 'username', '?')}] nexus "
                     f"left-click checkbox unticked (server synced)")


# ─────────────────────────────────────────────────────────────────────
# Mounted amulet handlers
# ─────────────────────────────────────────────────────────────────────

def _send_amulet_override(session, base_loc, x, z, level,
                          shape, angle, dest_val, op1_table):
    """LOC_ADD_CHANGE_V2 for a mounted amulet — same pattern as
    _send_nexus_loc_override.

    dest_val > 0 and in op1_table → op1 visible with dest name.
    dest_val == 0                 → op1 hidden (opFlags bit 0 = 0).

    When the ops map is non-empty the client replaces ALL cache ops,
    so every visible op must be included.
    """
    from engine.game.loc_world import send_loc_add_ops_to
    name = op1_table.get(dest_val, "")
    if dest_val > 0 and name:
        ops = {
            1: name,
            2: "Teleport menu",
            3: "Configuration",
            5: "Remove",
        }
        send_loc_add_ops_to(session, base_loc, x, z, level,
                            shape, angle, op_flags=31, ops=ops)
    else:
        send_loc_add_ops_to(session, base_loc, x, z, level,
                            shape, angle, op_flags=30, ops=None)


def _amulet_shape_angle(session, active_attr):
    """Get shape/angle from the ActiveHouse stash (set by _apply_item).

    Falls back to (10, 0) if the stash is missing.
    """
    active = getattr(session, "poh_active", None)
    if active is not None:
        stash = getattr(active, active_attr, None)
        if stash is not None:
            return stash[4], stash[5]
    return 10, 0


# ── Op1 — quick teleport ────────────────────────────────────────────

def _xeric_op1(session, **_):
    coords = _XERIC_COORDS.get(session.varps.get_varbit(_VB_XERIC))
    if coords is None:
        from api.player_output.ui_api import mes
        mes(session, "You need to configure the amulet first.")
        return
    standard_teleport(session, *coords, tele_type=TeleportType.STANDARD)


def _digsite_op1(session, **_):
    coords = _DIGSITE_COORDS.get(session.varps.get_varbit(_VB_DIGSITE))
    if coords is None:
        from api.player_output.ui_api import mes
        mes(session, "You need to configure the amulet first.")
        return
    standard_teleport(session, *coords, tele_type=TeleportType.STANDARD)


# ── Op2 — teleport menu ─────────────────────────────────────────────

def _xeric_op2(session, **_):
    options = [_XERIC_OP1[k] for k in sorted(_XERIC_OP1)]
    from api.player_output.dialogs import choice_dialog
    choice_dialog(session, "Where would you like to teleport?",
                  options, lambda pick: _xeric_tele_pick(session, pick))

def _xeric_tele_pick(session, pick):
    coords = _XERIC_COORDS.get(pick)
    if coords:
        standard_teleport(session, *coords, tele_type=TeleportType.STANDARD)


def _digsite_op2(session, **_):
    options = [_DIGSITE_OP1[k] for k in sorted(_DIGSITE_OP1)]
    from api.player_output.dialogs import choice_dialog
    choice_dialog(session, "Where would you like to teleport?",
                  options, lambda pick: _digsite_tele_pick(session, pick))

def _digsite_tele_pick(session, pick):
    coords = _DIGSITE_COORDS.get(pick)
    if coords:
        standard_teleport(session, *coords, tele_type=TeleportType.STANDARD)


# ── Op3 — configuration (set left-click destination) ─────────────────

def _xeric_op3(session, info=None, **_):
    if info:
        session._amulet_cfg = (info["x"], info["z"], session.cur_level)
    options = [_XERIC_OP1[k] for k in sorted(_XERIC_OP1)] + ["None"]
    from api.player_output.dialogs import choice_dialog
    choice_dialog(session, "Set left-click destination:",
                  options, lambda pick: _xeric_config_pick(session, pick))

def _xeric_config_pick(session, pick):
    n = len(_XERIC_OP1)
    new_val = 0 if pick == n + 1 else (pick if 1 <= pick <= n else -1)
    if new_val == -1:
        return
    session.varps.set_varbit(_VB_XERIC, new_val)
    pos = getattr(session, '_amulet_cfg', None)
    if pos:
        x, z, level = pos
        shape, angle = _amulet_shape_angle(session, 'amulet_xeric')
        _send_amulet_override(session, _XERIC_BASE, x, z, level,
                              shape, angle, new_val, _XERIC_OP1)
    logger.debug(f"[{getattr(session, 'username', '?')}] "
                 f"Xeric config → {_XERIC_OP1.get(new_val, 'None')}")


def _digsite_op3(session, info=None, **_):
    if info:
        session._amulet_cfg = (info["x"], info["z"], session.cur_level)
    options = [_DIGSITE_OP1[k] for k in sorted(_DIGSITE_OP1)] + ["None"]
    from api.player_output.dialogs import choice_dialog
    choice_dialog(session, "Set left-click destination:",
                  options, lambda pick: _digsite_config_pick(session, pick))

def _digsite_config_pick(session, pick):
    n = len(_DIGSITE_OP1)
    new_val = 0 if pick == n + 1 else (pick if 1 <= pick <= n else -1)
    if new_val == -1:
        return
    session.varps.set_varbit(_VB_DIGSITE, new_val)
    pos = getattr(session, '_amulet_cfg', None)
    if pos:
        x, z, level = pos
        shape, angle = _amulet_shape_angle(session, 'amulet_digsite')
        _send_amulet_override(session, _DIGSITE_BASE, x, z, level,
                              shape, angle, new_val, _DIGSITE_OP1)
    logger.debug(f"[{getattr(session, 'username', '?')}] "
                 f"Digsite config → {_DIGSITE_OP1.get(new_val, 'None')}")


# ── Zone-load hook ───────────────────────────────────────────────────

def apply_amulet_overrides(session, active):
    """Send loc overrides for mounted amulets on zone load."""
    for attr, varbit, base, op1_table in (
        ('amulet_xeric',   _VB_XERIC,   _XERIC_BASE,   _XERIC_OP1),
        ('amulet_digsite', _VB_DIGSITE,  _DIGSITE_BASE, _DIGSITE_OP1),
    ):
        stash = getattr(active, attr, None)
        if stash is None:
            continue
        x, z, level, _base, shape, angle = stash
        val = session.varps.get_varbit(varbit)
        _send_amulet_override(session, base, x, z, level,
                              shape, angle, val, op1_table)


# ─────────────────────────────────────────────────────────────────────
# Registration
# ─────────────────────────────────────────────────────────────────────

def register_interactions(bus):
    """Wire all portal nexus interaction handlers.

    Called by ConstructionPlugin.startup().
    """
    from api.script.script_dsl import (
        on_op_loc, on_if_button_id, on_if_drag_id,
    )

    # ── Loc ops ──────────────────────────────────────────────────
    for loc_id in _NEXUS_LOCS:
        on_op_loc(bus, 1, loc_id, _op1_teleport)
        on_op_loc(bus, 2, loc_id, _op2_teleport_menu)
        on_op_loc(bus, 3, loc_id, _op3_configuration)

    # ── Teleport interface (17) ──────────────────────────────────
    # Keyboard: destinations fire cc_resume_pausebutton.
    from api.player_output.dialogs import register_pausebutton_handler
    register_pausebutton_handler(_IF_TELEPORT, _on_teleport_resume)

    # ── Config interface (19) buttons ────────────────────────────
    on_if_button_id(bus, _IF_CONFIG, _COMP_CONFIRM, _on_config_confirm)
    on_if_button_id(bus, _IF_CONFIG, _COMP_DONE_BUTTON, _on_config_done)

    # Click available list item → ADD to first empty slot.
    # Trace-verified: CC_OP fires IF_BUTTON on 19:27[sub].
    on_if_button_id(bus, _IF_CONFIG, 27, _click_available)

    # Click slotted list item → REMOVE from slot.
    # Slotted items lack cc_setop in vanilla, so this only fires
    # if the client sends IF_BUTTON for drag-initiated clicks or
    # future op additions.  Wired defensively.
    on_if_button_id(bus, _IF_CONFIG, 44, _click_slotted)

    # click_text (19:17) — left-click checkbox toggle.  Static IF3
    # events=2 + op1=Select fires IF_BUTTON.  Mirrors CS2
    # telenexus_tick_op: clears left_click_temp on the server.
    on_if_button_id(bus, _IF_CONFIG, 17, _click_checkbox)

    # ── Config interface (19) drags (IF_BUTTOND) ─────────────────
    # Each drag fires with (sel_component, tgt_component).  Register
    # every plausible source → target pair to cover wherever the
    # cursor may land within each logical zone.

    # ADD: available (non_slotted_list 19:27) → slotted zone
    for tgt in (_COMP_SCROLLING2, _COMP_SLOTTED_LIST, _COMP_LIST2):
        on_if_drag_id(bus, _COMP_NON_SLOTTED_LIST, tgt, _drag_add)

    # REMOVE: slotted (slotted_list 19:44) → available zone
    for tgt in (_COMP_SCROLLING1, _COMP_NON_SLOTTED_LIST):
        on_if_drag_id(bus, _COMP_SLOTTED_LIST, tgt, _drag_remove)

    # REORDER: slotted → slotted (swap)
    for tgt in (_COMP_SLOTTED_LIST, _COMP_LIST2, _COMP_SCROLLING2):
        on_if_drag_id(bus, _COMP_SLOTTED_LIST, tgt, _drag_reorder)

    # SET LEFT-CLICK: slotted → click layer (or any child thereof).
    # Children: radio_button(16), click_text(17), click_set(18),
    # portal_model(19), radio_button_options(20), button_gfx(21),
    # button_text(22).  The drop lands on whichever is topmost.
    for child in (14, 16, 17, 18, 19, 20, 21, 22):
        on_if_drag_id(bus, _COMP_SLOTTED_LIST, _PACK(19, child),
                      _drag_set_left_click)

    logger.info(
        f"Portal Nexus: {len(NEXUS_DESTINATIONS)} destinations, "
        f"{len(_NEXUS_LOCS)} tiers, "
        f"{len(_ENUM_1375)} enum entries wired")

    # ── Mounted amulets — ops on base locs only ──────────────────
    # LOC_ADD_CHANGE_V2 keeps the base loc; OPLOC always sends the
    # base loc ID.  Op1 only fires when opFlags has bit 0 set.
    for base in (_XERIC_BASE, _DIGSITE_BASE):
        on_op_loc(bus, 2, base,
                  _xeric_op2 if base == _XERIC_BASE else _digsite_op2)
        on_op_loc(bus, 3, base,
                  _xeric_op3 if base == _XERIC_BASE else _digsite_op3)
    on_op_loc(bus, 1, _XERIC_BASE, _xeric_op1)
    on_op_loc(bus, 1, _DIGSITE_BASE, _digsite_op1)

    logger.info(f"Mounted amulets: Xeric ({len(_XERIC_OP1)} dests), "
                f"Digsite ({len(_DIGSITE_OP1)} dests) wired")