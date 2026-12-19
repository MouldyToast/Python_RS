from dataclasses import dataclass
from functools import partial

from api.config import refs
from api.player_output.dialogs import choice_dialog, register_pausebutton_handler
from api.player_output.interfaces import IfEvent
from api.player_output.output import _flush_varps
from api.player_output.ui_api import if_close_modals, if_open_main_modal, if_set_events, mes
from api.script.script_dsl import modal_open, on_modal_button, on_modal_drag, on_op_loc
from api.stats.stats import STAT_MAGIC, base_level
from engine.game.loc_world import send_loc_add_ops_to
from engine.game.player_queue import is_delayed
from engine.game.teleport import standard_teleport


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

_TIER_MAX_SLOTS = {1: 4, 2: 8, 3: 41}
_IF_CONFIG = refs.interfaces.telenexus
_IF_TELEPORT = refs.interfaces.telenexus_teleport
_CONFIG = (_IF_CONFIG,)
_AVAILABLE = refs.components.telenexus_non_slotted_list
_SLOTTED = refs.components.telenexus_slotted_list
_CLICK_LAYER = refs.components.telenexus_click_layer
_AVAILABLE_PANEL = refs.components.telenexus_scrolling1
_SLOT_PANELS = (refs.components.telenexus_scrolling2, refs.components.telenexus_list2)

_VB_LEFT_CLICK = refs.varbits.poh_nexus_left_click
_VB_LEFT_CLICK_TEMP = refs.varbits.poh_nexus_left_click_temp
_VB_NEXUS_ID = refs.varbits.poh_nexus_id
_VB_SCRY_MODE = refs.varbits.poh_nexus_tele_scry_mode

_VB_SLOT = {i: getattr(refs.varbits, f"poh_nexus_tele_{i}") for i in range(1, 46)}
_VB_SLOT_TEMP = {i: getattr(refs.varbits, f"poh_nexus_tele_{i}_temp") for i in _VB_SLOT}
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


@dataclass
class NexusConfig:
    placement: tuple[int, int, int, int, int, int]
    house: object
    confirming: bool = False


def _config_active(session, *, confirming=False):
    config = getattr(session, "main_modal_data", None)
    if not isinstance(config, NexusConfig) or config.confirming != confirming or is_delayed(session):
        return False
    house = getattr(session, "poh_active", None)
    return (house is config.house and session.cur_level == config.placement[2]
            and (house is None or house.nexus_tile == config.placement))


def _available_destination(session, row):
    destination = _ENUM_1375[row]
    if any(session.varps.get_varbit(bit) == destination for bit in _VB_SLOT_TEMP.values()):
        return None
    return destination


def _add_destination(session, source, target, source_obj, target_obj):
    if target != -1 and not session.varps.get_varbit(_VB_SLOT_TEMP[target]):
        return
    destination = _available_destination(session, source)
    if destination is None:
        return
    for slot in range(1, _slot_limit(session) + 1):
        if not session.varps.get_varbit(_VB_SLOT_TEMP[slot]):
            session.varps.set_varbit(_VB_SLOT_TEMP[slot], destination)
            break
    else:
        return
    if not session.varps.get_varbit(_VB_LEFT_CLICK_TEMP):
        session.varps.set_varbit(_VB_LEFT_CLICK_TEMP, destination)


def _move_destination(session, source, target, source_obj, target_obj, *, drop):
    varps = session.varps
    destination = varps.get_varbit(_VB_SLOT_TEMP[source])
    if not destination:
        return
    if drop == _AVAILABLE and _available_destination(session, target) is None:
        return
    if drop == _CLICK_LAYER:
        varps.set_varbit(_VB_LEFT_CLICK_TEMP, destination)
        return
    selected = varps.get_varbit(_VB_LEFT_CLICK_TEMP)
    other = 0
    if drop == _SLOTTED:
        other = varps.get_varbit(_VB_SLOT_TEMP[target])
        if not other:
            return
        varps.set_varbit(_VB_SLOT_TEMP[target], destination)
        if selected in (other, other + 150):
            varps.set_varbit(_VB_LEFT_CLICK_TEMP, destination)
    varps.set_varbit(_VB_SLOT_TEMP[source], other)
    if selected in (destination, destination + 150):
        varps.set_varbit(_VB_LEFT_CLICK_TEMP, other)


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


def _open_nexus(session, info, interface_id, data=None):
    _copy_permanent_to_temp(session)
    session.varps.set_varbit(_VB_NEXUS_ID, _NEXUS_TIER[info["id"]])
    session.varps.set_varbit(_VB_SCRY_MODE, 0)
    _flush_varps(session)
    if_open_main_modal(session, interface_id, data=data)


def _op2_teleport_menu(session, info, **_):
    _open_nexus(session, info, _IF_TELEPORT)
    last_row = _slot_limit(session) - 1
    for child in (_MAIN_ROWS, _EXTRA_ROWS, _MAIN_KEYS, _EXTRA_KEYS):
        if_set_events(session, (_IF_TELEPORT, child), 0, last_row, IfEvent.PauseButton)


def _on_teleport_resume(session, component, sub):
    if not modal_open(session, (_IF_TELEPORT,)) or is_delayed(session):
        return
    if not session.ui.has_event(_IF_TELEPORT, component, sub, IfEvent.PauseButton):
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
    tile = (info["x"], info["z"], session.cur_level, info["id"])
    house = getattr(session, "poh_active", None)
    placement = house.nexus_tile if house is not None else (*tile, 10, 1)
    if not placement or placement[:4] != tile:
        return
    _open_nexus(session, info, _IF_CONFIG, NexusConfig(placement, house))
    drag = IfEvent.DragTarget | IfEvent.Depth5
    if_set_events(session, _AVAILABLE, 1, len(_ENUM_1375), drag)
    if_set_events(session, _SLOTTED, 1, _slot_limit(session), drag)
    for target in (_AVAILABLE_PANEL, *_SLOT_PANELS, _CLICK_LAYER):
        if_set_events(session, target, -1, -1, IfEvent.DragTarget)


def _apply_portal_override(session, placement):
    x, z, level, loc, shape, angle = placement
    destination = session.varps.get_varbit(_VB_LEFT_CLICK)
    _send_nexus_loc_override(session, loc, x, z, level, destination, shape, angle)


def _save_config(session, op):
    _copy_temp_to_permanent(session)
    _apply_portal_override(session, session.main_modal_data.placement)
    if_close_modals(session)


def _done(session, op):
    read = session.varps.get_varbit
    if sum(map(read, _VB_SLOT_TEMP.values())) == sum(map(read, _VB_SLOT.values())):
        _save_config(session, op)
    else:
        session.main_modal_data.confirming = True


def _cancel(session, op):
    session.main_modal_data.confirming = False


def _click_checkbox(session, op):
    session.varps.set_varbit(_VB_LEFT_CLICK_TEMP, 0)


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


def apply_nexus_overrides(session, active):
    if active.nexus_tile:
        _apply_portal_override(session, active.nexus_tile)
    for loc, (attr, varbit, _, _) in _AMULETS.items():
        placement = getattr(active, attr, None)
        if placement is not None:
            x, z, level, _, shape, angle = placement
            _send_nexus_loc_override(session, loc, x, z, level, session.varps.get_varbit(varbit),
                                     shape, angle)


def register_interactions(bus):
    for loc_id in _NEXUS_TIER:
        on_op_loc(bus, 1, loc_id, _op1_teleport)
        on_op_loc(bus, 2, loc_id, _op2_teleport_menu)
        on_op_loc(bus, 3, loc_id, _op3_configuration)
    for loc_id in _AMULETS:
        for op in (1, 2, 3):
            on_op_loc(bus, op, loc_id, _amulet_op)

    register_pausebutton_handler(_IF_TELEPORT, _on_teleport_resume)
    button = partial(on_modal_button, bus, modal=_CONFIG)
    confirming = partial(_config_active, confirming=True)
    button(refs.components.telenexus_telenexus_donebutton, handler=_done, guard=_config_active)
    button((_IF_CONFIG, 17), handler=_click_checkbox, guard=_config_active)
    button(refs.components.telenexus_telenexus_confirm, handler=_save_config, guard=confirming)
    button((_IF_CONFIG, 36), handler=_cancel, guard=confirming)

    for target in (*_SLOT_PANELS, _SLOTTED):
        on_modal_drag(bus, _AVAILABLE, target, _CONFIG, _add_destination, guard=_config_active)
    for target in (_AVAILABLE_PANEL, _AVAILABLE, _SLOTTED, _CLICK_LAYER):
        on_modal_drag(bus, _SLOTTED, target, _CONFIG,
                      partial(_move_destination, drop=target), guard=_config_active)
