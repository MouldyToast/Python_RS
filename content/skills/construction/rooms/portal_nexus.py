import logging

from api.config import refs
from api.player_output.dialogs import choice_dialog, register_pausebutton_handler
from api.player_output.interfaces import IfEvent
from api.player_output.output import _flush_varps
from api.player_output.ui_api import if_close_modals, if_open_main_modal, if_set_events, mes
from api.stats.stats import STAT_MAGIC, base_level
from engine.game.loc_world import send_loc_add_ops_to
from engine.game.teleport import standard_teleport

logger = logging.getLogger("rsprox.portal_nexus")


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


_XERIC_BASE = 33419
_DIGSITE_BASE = 33420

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


_AMULETS = {
    _XERIC_BASE: ("amulet_xeric", refs.varbits.poh_nexus_xeric, _XERIC_OP1, _XERIC_COORDS),
    _DIGSITE_BASE: ("amulet_digsite", refs.varbits.poh_nexus_digsite, _DIGSITE_OP1, _DIGSITE_COORDS),
}


_NEXUS_TIER = {33408: 1, 33409: 2, 33410: 3}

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

# Used as IF_BUTTOND source / target anchors.
_PACK = lambda iface, child: (iface << 16) | child

_COMP_NON_SLOTTED_LIST = _PACK(*refs.components.telenexus_non_slotted_list)   # available destination rows
_COMP_SLOTTED_LIST     = _PACK(*refs.components.telenexus_slotted_list)   # assigned destination rows
_COMP_SCROLLING1       = _PACK(*refs.components.telenexus_scrolling1)   # available-side scroll area
_COMP_SCROLLING2       = _PACK(*refs.components.telenexus_scrolling2)   # slotted-side scroll area
_COMP_LIST2            = _PACK(*refs.components.telenexus_list2)    # slotted-side layer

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
    157: (1735, 3087, 0),
    191: (1735, 3087, 0),    # Last Boat
}


def _slot_limit(session):
    return _TIER_MAX_SLOTS.get(session.varps.get_varbit(_VB_NEXUS_ID), 4)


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
    157: "Last Boat", 191: "Last Boat",
}


def _send_nexus_loc_override(session, loc_id, x, z, level, dest_id, shape=10, angle=1):
    amulet = _AMULETS.get(loc_id)
    names = amulet[2] if amulet else DEST_NAMES
    name = names.get(dest_id)
    ops = None
    if name:
        ops = {1: name, 2: "Teleport menu" if amulet else "Teleport Menu", 3: "Configuration"}
        if loc_id in _NEXUS_TIER and _NEXUS_TIER[loc_id] < 3:
            ops[4] = "Upgrade"
        ops[5] = "Remove"
    send_loc_add_ops_to(session, loc_id, x, z, level, shape, angle,
                        op_flags=31 if name else 30, ops=ops)


_MAIN_ROWS = refs.components.telenexus_teleport_rows1.child
_EXTRA_ROWS = refs.components.telenexus_teleport_rows2.child
_MAIN_KEYS = 8
_EXTRA_KEYS = 7
_LAST_BOAT = 191
_SAILING_INTRO_PRIMARY = 4959
_ALTERNATES = {
    1: (151, 25, (4520, 4521, 4522)),
    4: (154, 45, (4517, 4518)),
    6: (156, 58, (4501, 4502)),
    41: (_LAST_BOAT, 67, ()),
}


def _alternate_unlocked(session, destination, level, rewards):
    if base_level(session.stats, STAT_MAGIC) < level:
        return False
    if destination == _LAST_BOAT:
        return session.varps.get_varp(_SAILING_INTRO_PRIMARY) >= 50
    return any(session.varps.get_varbit(bit) for bit in rewards)


def _nexus_teleport(session, dest_id):
    coords = NEXUS_DESTINATIONS.get(dest_id)
    if coords is None:
        mes(session, "You haven't set a destination yet.")
        return
    standard_teleport(session, *coords)


def _op1_teleport(session, **_):
    dest_id = session.varps.get_varbit(_VB_LEFT_CLICK)
    if dest_id == 0:
        mes(session, "You need to configure the nexus first.")
        return
    _nexus_teleport(session, dest_id)


def _open_nexus(session, info, interface_id):
    _copy_permanent_to_temp(session)
    session.varps.set_varbit(_VB_NEXUS_ID, _NEXUS_TIER[info["id"]])
    session.varps.set_varbit(_VB_SCRY_MODE, 0)
    _flush_varps(session)
    if_open_main_modal(session, interface_id)


def _op2_teleport_menu(session, info, **_):
    _open_nexus(session, info, _IF_TELEPORT)
    last_row = _slot_limit(session) - 1
    for child in (_MAIN_ROWS, _EXTRA_ROWS, _MAIN_KEYS, _EXTRA_KEYS):
        if_set_events(session, (_IF_TELEPORT, child), 0, last_row, IfEvent.PauseButton)


def _on_teleport_resume(session, component, sub):
    if _IF_TELEPORT not in getattr(session, "open_modal_ifaces", ()):
        return
    slots = (session.varps.get_varbit(_VB_SLOT[i]) for i in range(1, _slot_limit(session) + 1))
    rows = [dest for dest in slots if dest in NEXUS_DESTINATIONS]
    extra = component in (_EXTRA_ROWS, _EXTRA_KEYS)
    if extra:
        rows = [dest for dest in rows if dest in _ALTERNATES]
    elif component not in (_MAIN_ROWS, _MAIN_KEYS):
        return
    if not 0 <= sub < len(rows):
        return
    dest = rows[sub]
    if extra:
        dest, level, rewards = _ALTERNATES[dest]
        if not _alternate_unlocked(session, dest, level, rewards):
            return
    if_close_modals(session)
    _nexus_teleport(session, dest)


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


def _op3_configuration(session, info, **_):
    session.poh_nexus_loc = (info["id"], info["x"], info["z"])
    _open_nexus(session, info, _IF_CONFIG)
    drag = IfEvent.DragTarget | IfEvent.Depth1
    if_set_events(session, refs.components.telenexus_non_slotted_list, 0, 41, IfEvent.Op1 | drag)
    if_set_events(session, refs.components.telenexus_slotted_list, 0, _MAX_SLOT, IfEvent.Op1 | drag)
    if_set_events(session, refs.components.telenexus_click_layer, 0, 0, drag)


def _save_config(session):
    _copy_temp_to_permanent(session)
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
    _save_config(session)
    if_close_modals(session)


def _on_config_done(session, **_):
    """OK/done button (19:15): save (no close — let client decide).

    The client's telenexus_okbutton_click compares temp vs perm.
    Saving here transmits the updated permanent varps, making them
    equal, so the client's if(temp==perm) calls if_close immediately.
    """
    _save_config(session)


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


def _amulet_op(session, info, **_):
    loc = info["id"]
    attr, varbit, names, destinations = _AMULETS[loc]

    def teleport(pick):
        coords = destinations.get(pick)
        if coords is None:
            mes(session, "You need to configure the amulet first.")
            return
        standard_teleport(session, *coords)

    def configure(pick):
        dest = pick if pick in destinations else 0
        session.varps.set_varbit(varbit, dest)
        placement = getattr(getattr(session, "poh_active", None), attr, None)
        shape, angle = placement[4:6] if placement else (10, 0)
        _send_nexus_loc_override(session, loc, info["x"], info["z"], session.cur_level,
                                 dest, shape, angle)

    if info["op"] == 1:
        teleport(session.varps.get_varbit(varbit))
    elif info["op"] == 2:
        choice_dialog(session, "Where would you like to teleport?", list(names.values()), teleport)
    else:
        choice_dialog(session, "Set left-click destination:", [*names.values(), "None"], configure)


def apply_amulet_overrides(session, active):
    for loc, (attr, varbit, _, _) in _AMULETS.items():
        placement = getattr(active, attr, None)
        if placement is not None:
            x, z, level, _, shape, angle = placement
            _send_nexus_loc_override(session, loc, x, z, level, session.varps.get_varbit(varbit),
                                     shape, angle)


def register_interactions(bus):
    from api.script.script_dsl import on_if_button_id, on_if_drag_id, on_op_loc

    for loc_id in _NEXUS_TIER:
        on_op_loc(bus, 1, loc_id, _op1_teleport)
        on_op_loc(bus, 2, loc_id, _op2_teleport_menu)
        on_op_loc(bus, 3, loc_id, _op3_configuration)
    for loc_id in _AMULETS:
        for op in (1, 2, 3):
            on_op_loc(bus, op, loc_id, _amulet_op)

    register_pausebutton_handler(_IF_TELEPORT, _on_teleport_resume)
    on_if_button_id(bus, _IF_CONFIG, _COMP_CONFIRM, _on_config_confirm)
    on_if_button_id(bus, _IF_CONFIG, _COMP_DONE_BUTTON, _on_config_done)
    on_if_button_id(bus, _IF_CONFIG, 27, _click_available)
    on_if_button_id(bus, _IF_CONFIG, 44, _click_slotted)
    on_if_button_id(bus, _IF_CONFIG, 17, _click_checkbox)

    for target in (_COMP_SCROLLING2, _COMP_SLOTTED_LIST, _COMP_LIST2):
        on_if_drag_id(bus, _COMP_NON_SLOTTED_LIST, target, _drag_add)
        on_if_drag_id(bus, _COMP_SLOTTED_LIST, target, _drag_reorder)
    for target in (_COMP_SCROLLING1, _COMP_NON_SLOTTED_LIST):
        on_if_drag_id(bus, _COMP_SLOTTED_LIST, target, _drag_remove)
    for child in (14, 16, 17, 18, 19, 20, 21, 22):
        on_if_drag_id(bus, _COMP_SLOTTED_LIST, _PACK(_IF_CONFIG, child), _drag_set_left_click)
