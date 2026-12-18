from functools import partial

from api.config import refs
from api.player_output.interfaces import pack_combined
from api.player_output.output import _synth_sound
from api.player_output.ui_api import if_open_main_side_pair, if_set_text, mes, run_client_script, stop_action
from api.script.script_dsl import on_if_close_id, on_modal_button, on_op_loc
from engine.events.event_bus import PluginScript
from engine.game.player_queue import is_delayed
from engine.game.teleport import TeleportType, can_teleport, standard_teleport

DIAL = refs.interfaces.fairyrings
LOG = refs.interfaces.fairyrings_log
ROTORS = (refs.varbits.fairyring_1, refs.varbits.fairyring_2, refs.varbits.fairyring_3)
LETTERS = ("ADCB", "ILKJ", "PSRQ")
FAVOURITE_SET = 64
FAVOURITES = refs.FAIRY_RING_FAVOURITE_VARBITS
SEARCH_LAYER = 28
SORT_UPDATE = 402
CONTENTS = pack_combined(LOG, 8)
SCROLLBAR = pack_combined(LOG, 166)
DIVIDER = pack_combined(LOG, 10)
FAVOURITE_LIST = pack_combined(LOG, 9)
DIAL_SOUND = 2871
TELEPORT_SOUND = 1098
VANISH = 3265
APPEAR = 3266
FLOWERS = 569

DESTINATIONS = (
    ("AIQ", 2996, 3114, 0, "Mudskipper Point", "Asgarnia: Mudskipper Point"),
    ("AIR", 2700, 3247, 0, "South-east of Ardougne", "Islands: South-east of Ardougne"),
    ("AJQ", 2735, 5221, 0, "Dorgesh-Kaan cave", "Dungeons: Dorgesh-Kaan cave"),
    ("AJR", 2780, 3613, 0, "Slayer cave near Rellekka", "Kandarin: Slayer cave near Rellekka"),
    ("AJS", 2500, 3896, 0, "Penguins near Miscellania", "Islands: Penguins"),
    ("AKQ", 2319, 3619, 0, "Piscatoris Hunter area", "Kandarin: Piscatoris Hunter area"),
    ("AKS", 2571, 2956, 0, "Feldip Hills Jungle Hunter", "Feldip Hills: Jungle Hunter area"),
    ("ALP", 2503, 3636, 0, "Lighthouse", "Islands: Lighthouse"),
    ("ALQ", 3597, 3495, 0, "Haunted Woods", "Morytania: Haunted Woods"),
    ("ALR", 3059, 4875, 0, "Abyss", "Other Realms: Abyss"),
    ("ALS", 2644, 3495, 0, "McGrubor's Wood", "Kandarin: McGrubor's Wood"),
    ("BIP", 3410, 3324, 0, "River Salve island", "Islands: River Salve"),
    ("BIQ", 3251, 3095, 0, "Kalphite Hive", "Kharidian Desert: Near the Kalphite Hive"),
    ("BIS", 2635, 3266, 0, "Ardougne Zoo", "Kandarin: Ardougne Zoo unicorns"),
    ("BJS", 2150, 3070, 0, "Zul-Andra", "Islands: Near Zul-Andra"),
    ("BJR", 2650, 4730, 0, "Fisher King Realm", "Realm of the Fisher King"),
    ("BKP", 2385, 3035, 0, "South of Castle Wars", "Feldip Hills: South of Castle Wars"),
    ("BKQ", 3041, 4532, 0, "Enchanted Valley", "Other Realms: Enchanted Valley"),
    ("BKR", 3469, 3431, 0, "Mort Myre Swamp", "Morytania: Mort Myre Swamp, south of Canifis"),
    ("BKS", 2412, 4434, 0, "Zanaris", "Other Realms: Zanaris"),
    ("BLP", 2437, 5126, 0, "TzHaar area", "Dungeons: TzHaar area"),
    ("BLR", 2740, 3351, 0, "Legends' Guild", "Kandarin: Legends' Guild"),
    ("CIP", 2513, 3884, 0, "Miscellania", "Islands: Miscellania"),
    ("CIQ", 2528, 3127, 0, "North-west of Yanille", "Kandarin: North-west of Yanille"),
    ("CIR", 1302, 3762, 0, "South of Mount Karuulm", "Kebos Lowlands: South of Mount Karuulm"),
    ("CIS", 1639, 3868, 0, "Arceuus House Library", "Zeah: Arceuus House Library"),
    ("CJR", 2705, 3576, 0, "Sinclair Mansion", "Kandarin: Sinclair Mansion"),
    ("CKP", 2075, 4848, 0, "Cosmic entity's plane", "Cosmic entity's plane"),
    ("CKR", 2801, 3003, 0, "Tai Bwo Wannai Village", "Karamja: Tai Bwo Wannai Village"),
    ("CKS", 3447, 3470, 0, "Canifis", "Morytania: Canifis"),
    ("CLP", 3082, 3206, 0, "South of Draynor Village", "Islands: South of Draynor Village"),
    ("CLR", 2740, 2738, 0, "Ape Atoll", "Islands: Ape Atoll"),
    ("CLS", 2682, 3081, 0, "Hazelmere's home", "Islands: Hazelmere's home"),
    ("DIR", 3038, 5348, 0, "Goraks' plane", "Other Realms: Goraks' plane"),
    ("DIS", 3108, 3149, 0, "Wizards' Tower", "Misthalin: Wizards' Tower"),
    ("DJP", 2658, 3230, 0, "Tower of Life", "Kandarin: Tower of Life"),
    ("DJR", 1455, 3658, 0, "Chasm of Fire", "Zeah: Chasm of Fire"),
    ("DKP", 2900, 3111, 0, "Karamja", "Karamja: Gnome Glider"),
    ("DKR", 3095, 3488, 0, "Edgeville", "Misthalin: Edgeville"),
    ("DKS", 2744, 3719, 0, "Polar Hunter area", "Kandarin: Polar Hunter area"),
    ("DLQ", 3423, 3016, 0, "North of Nardah", "Kharidian Desert: North of Nardah"),
    ("DLR", 2213, 3099, 0, "Poison Waste", "Islands: Poison Waste"),
)
_BY_CODE = {dest[0]: dest for dest in DESTINATIONS}


def _positions(code):
    return tuple(row.index(letter) for row, letter in zip(LETTERS, code))


def _code_index(code):
    a, b, c = _positions(code)
    return 16 * a + 4 * b + c


def _code_from_index(index):
    return LETTERS[0][index // 16] + LETTERS[1][index // 4 % 4] + LETTERS[2][index % 4]


def _current_code(session):
    return "".join(row[session.varps.get_varbit(var)] for row, var in zip(LETTERS, ROTORS))


def _log_child(code):
    a, b, c = (ord(letter) - ord(row[0]) for row, letter in zip(LETTERS, code))
    return 12 + 2 * (16 * a + 4 * b + c)


def _confirm_text(session):
    dest = _BY_CODE.get(_current_code(session))
    if_set_text(session, refs.components.fairyrings_confirm,
                dest[4] if dest else "Teleport to unknown location")


def _rotate(session, op, *, rotor, step):
    session.varps.set_varbit(rotor, (session.varps.get_varbit(rotor) + step) % 4)
    _confirm_text(session)


def _select(session, code):
    for var, position in zip(ROTORS, _positions(code)):
        session.varps.set_varbit(var, position)
    _confirm_text(session)
    _synth_sound(session, DIAL_SOUND)


def _favourites(session):
    values = (session.varps.get_varbit(var) for var in FAVOURITES)
    return [_code_from_index(value - FAVOURITE_SET) for value in values if value >= FAVOURITE_SET]


def _show_favourites(session, codes):
    for slot, label in enumerate(refs.FAIRY_RING_FAVOURITE_LABELS):
        code = codes[slot] if slot < len(codes) else ""
        dest = _BY_CODE.get(code)
        if_set_text(session, label, "<br>" + dest[5] if dest else code)
        if_set_text(session, refs.FAIRY_RING_FAVOURITE_CODES[slot], code)


def _store_favourites(session, codes):
    for slot, var in enumerate(FAVOURITES):
        value = FAVOURITE_SET + _code_index(codes[slot]) if slot < len(codes) else 0
        session.varps.set_varbit(var, value)
    session.varps.set_varbit(refs.varbits.fairyrings_favourite_opvis, (1 << len(codes)) - 1)
    _show_favourites(session, codes)
    run_client_script(session, SORT_UPDATE, CONTENTS, SCROLLBAR, 0, 1, DIVIDER, FAVOURITE_LIST)


def _log_entry(session, op, *, code, icon=False):
    if op == 1 and not icon:
        _select(session, code)
        return
    codes = _favourites(session)
    if code in codes:
        return
    if len(codes) == len(FAVOURITES):
        mes(session, "All favourite slots are full.")
        return
    _store_favourites(session, [*codes, code])
    mes(session, f"Added {code} to favourites.")


def _favourite(session, op, *, slot, icon=False):
    codes = _favourites(session)
    if slot >= len(codes):
        return
    if op == 2 or icon:
        codes.pop(slot)
        _store_favourites(session, codes)
    elif codes[slot] in _BY_CODE:
        _select(session, codes[slot])


def _available(session):
    return not is_delayed(session) and can_teleport(session, TeleportType.EXEMPT)


class FairyRingScript(PluginScript):
    def startup(self, bus, server):
        self.bus = bus
        on_op_loc(bus, 1, 29495, self.zanaris)
        for hub in (29495, 29560):
            on_op_loc(bus, 2, hub, self.configure)
            on_op_loc(bus, 3, hub, self.last_destination)

        button = partial(on_modal_button, bus, modal=(DIAL, LOG), guard=_available)
        for i, rotor in enumerate(ROTORS):
            button((DIAL, 19 + 2 * i), handler=partial(_rotate, rotor=rotor, step=1))
            button((DIAL, 20 + 2 * i), handler=partial(_rotate, rotor=rotor, step=-1))
        button(refs.components.fairyrings_confirm, handler=self.confirm)
        on_if_close_id(bus, DIAL, self.close)
        for code in _BY_CODE:
            child = _log_child(code)
            button((LOG, child), handler=partial(_log_entry, code=code), ops=(1, 2))
            button((LOG, child + 1), handler=partial(_log_entry, code=code, icon=True))
        for slot, label in enumerate(refs.FAIRY_RING_FAVOURITE_LABELS):
            button(label, handler=partial(_favourite, slot=slot), ops=(1, 2))
            button(refs.FAIRY_RING_FAVOURITE_ICONS[slot], handler=partial(_favourite, slot=slot, icon=True))

    def configure(self, session, **_):
        if not _available(session):
            return
        stop_action(session, self.bus)
        if not _available(session):
            return
        for var in ROTORS:
            session.varps.set_varbit(var, 0)
        for code, dest in _BY_CODE.items():
            if_set_text(session, (LOG, _log_child(code)), "<br>" + dest[5])
        _show_favourites(session, _favourites(session))
        if_open_main_side_pair(session, DIAL, LOG, colour=4212288, transparency=50)
        _confirm_text(session)
        if_set_text(session, (LOG, 6), "Travel log")

    @staticmethod
    def close(session):
        run_client_script(session, refs.client_scripts.meslayer_close, SEARCH_LAYER)

    def confirm(self, session, op):
        self.travel(session, _current_code(session))

    def zanaris(self, session, **_):
        self.travel(session, "BKS")

    def last_destination(self, session, **_):
        if session.varps.get_varbit(refs.varbits.fairyring_lastloc_set):
            self.travel(session, _code_from_index(session.varps.get_varbit(refs.varbits.fairyring_lastloc)))
        elif _available(session):
            mes(session, "You haven't used the fairy ring teleportation system yet.")

    def travel(self, session, code):
        if not _available(session):
            return
        dest = _BY_CODE.get(code)
        if dest is None:
            mes(session, "The fairy ring doesn't seem to respond to that combination.")
            return

        def arrive(player):
            player.varps.set_varbit(refs.varbits.fairyring_lastloc, _code_index(code))
            player.varps.set_varbit(refs.varbits.fairyring_lastloc_set, 1)

        stop_action(session, self.bus)
        if standard_teleport(session, *dest[1:4], tele_type=TeleportType.EXEMPT, start_anim=VANISH,
                             anim_delay=30, end_anim=APPEAR, gfx=FLOWERS, gfx_height=0, on_land=arrive):
            _synth_sound(session, TELEPORT_SOUND)
