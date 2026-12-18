import logging
import re
from dataclasses import dataclass
from functools import partial

from api.config.refs import components, interfaces, varbits, varps
from api.music.music_system import select_mode
from api.player_output.interfaces import IfEvent
from api.player_output.output import _flush_varps
from api.player_output.ui_api import (
    current_toplevel, if_close_modals, if_open_floating_modal, if_open_main,
    if_set_events, run_client_script,
)
from content.interfaces.gameframe import GAMEFRAME_BY_MODE, move_gameframe
from engine.events.event_bus import PluginScript
from engine.game.movement import toggle_run
from api.script.script_dsl import (
    on_if_close_id, on_if_open_id, on_if_script_trigger, on_modal_button, on_overlay_button, on_player_login,
)

logger = logging.getLogger("rsprox.tabs")

IFACE = interfaces.all_settings
CHATDEFAULT_STOPINPUT_SCRIPT = 2157
CHATDEFAULT_RESTOREINPUT_SCRIPT = 2158
ALL_SETTINGS_LAST_SLOT = 511
CATEGORY_ENUM = 422
CHAT_SETTINGS_ENUM = 1561
DIALOGUE_DISPLAY_SETTING = 303
DIALOGUE_DISPLAY_STRUCT = 4452
SETTINGS_CATALOG_SOURCE = "settings:catalog"
P_CATEGORY_SETTINGS = "param_745"
P_SETTING_KEY = "param_1077"
P_WIDGET_TYPE = "param_1078"
P_LABEL = "param_1086"
WIDGET_TOGGLE = 0
WIDGET_DROPDOWN = 2

# {category_index: [(key, widget_type, label), ...]} -- index is the sub
CATEGORY_ROWS = {}
# [(category_index, local_sub), ...] -- index is the search-mode sub
GLOBAL_ROWS = []
# {setting_key: ("varp"|"varbit", id)} -- toggles, from settings_clicked_toggle
KEY_VARS = {}
# {setting_key: ("varp"|"varbit", id)} -- dropdowns, from settings_set_dropdown
DROPDOWN_VARS = {}
# {setting_key: {dropdown_index: actual_value}} -- reverse-enum transforms
# for dropdowns where the dropdown index ≠ the varbit value to write.
DROPDOWN_TRANSFORMS = {}

_RE_CASE = re.compile(r"case (\d+) :\s*\n((?:(?! *case )(?!\}).*\n)*)")
_RE_CALL = re.compile(r"~(\w+)")
_RE_FLIP = re.compile(r"%(\w+) = calc\(1 - %\1\)")
_RE_ASSIGN = re.compile(r"%(\w+) = [^;]*\$int")


def _struct_id(ref):
    """'struct_3620' -> 3620."""
    if isinstance(ref, str) and ref.startswith("struct_"):
        try:
            return int(ref[7:])
        except ValueError:
            pass
    return None


def _enum_ordered(dumps, enum_id):
    """Enum values in key order."""
    e = dumps.enums.get(enum_id)
    if not e:
        return []
    return [v for _, v in sorted(e["values"].items())]


def index_catalog(dumps, enum_overrides=None):
    categories = {}
    all_rows = []
    for category, cat_ref in enumerate(_enum_ordered(dumps, CATEGORY_ENUM)):
        definition = dumps.structs.get(_struct_id(cat_ref)) or {}
        enum_id = dumps.resolve_enum(definition.get(P_CATEGORY_SETTINGS, ""))
        if enum_id is None:
            continue
        rows = []
        refs = (enum_overrides or {}).get(enum_id, _enum_ordered(dumps, enum_id))
        for ref in refs:
            struct = dumps.structs.get(_struct_id(ref)) or {}
            try:
                setting_id = int(struct.get(P_SETTING_KEY, -1))
            except ValueError:
                setting_id = -1
            try:
                widget_type = int(struct.get(P_WIDGET_TYPE, 0))
            except ValueError:
                widget_type = 0
            rows.append((setting_id, widget_type, struct.get(P_LABEL) or ""))
        categories[category] = rows
        all_rows.extend((category, slot) for slot in range(len(rows)))
    return categories, all_rows


def settings_enum_entries(dumps):
    entries = [(key, _struct_id(ref))
               for key, ref in sorted(dumps.enums[CHAT_SETTINGS_ENUM]["values"].items())]
    definition = dumps.structs[DIALOGUE_DISPLAY_STRUCT]
    if int(definition[P_SETTING_KEY]) != DIALOGUE_DISPLAY_SETTING or int(definition[P_WIDGET_TYPE]) != WIDGET_TOGGLE:
        raise ValueError("Unexpected revision-243 dialogue display struct")
    matches = [struct for _, struct in entries
               if (dumps.structs.get(struct) or {}).get(P_SETTING_KEY) == str(DIALOGUE_DISPLAY_SETTING)]
    if matches and matches != [DIALOGUE_DISPLAY_STRUCT]:
        raise ValueError("Ambiguous dialogue display setting")
    if not matches:
        entries.append((max((key for key, _ in entries), default=-1) + 1, DIALOGUE_DISPLAY_STRUCT))
    return entries


browser_catalog = None
BROWSER_CATEGORY_ROWS = {}
BROWSER_GLOBAL_ROWS = []


def send_settings_catalog():
    # Browser bridge serializes the same content-data payload as TSPS.
    return browser_catalog


def build_index(dumps):
    global browser_catalog, BROWSER_CATEGORY_ROWS, BROWSER_GLOBAL_ROWS
    categories, all_rows = index_catalog(dumps)
    CATEGORY_ROWS.clear()
    CATEGORY_ROWS.update(categories)
    GLOBAL_ROWS[:] = all_rows
    entries = settings_enum_entries(dumps)
    BROWSER_CATEGORY_ROWS, BROWSER_GLOBAL_ROWS = index_catalog(
        dumps, {CHAT_SETTINGS_ENUM: [f"struct_{struct}" for _, struct in entries]})
    browser_catalog = {"type": "content_data", "payload": {"gamemodeId": SETTINGS_CATALOG_SOURCE,
        "datasets": [{"key": "enumOverrides", "rows": [{"enumId": CHAT_SETTINGS_ENUM,
            "valueType": "J", "defaultValue": -1, "entries": entries}]}]}}
    return len(GLOBAL_ROWS)


def catalog(session):
    if getattr(session, "browser_client", False):
        return BROWSER_CATEGORY_ROWS, BROWSER_GLOBAL_ROWS
    return CATEGORY_ROWS, GLOBAL_ROWS


def build_key_vars(dumps):
    """Parse settings_clicked_toggle -> {key: (kind, var_id)}.

    Only cases whose handler proc contains exactly one
    `%X = calc(1 - %X)` are taken. Multi-write and custom procs are
    left out deliberately; a wrong varbit write is worse than none.
    """
    KEY_VARS.clear()
    proc = dumps.get_proc("settings_clicked_toggle")
    if proc is None:
        logger.warning("settings_all: settings_clicked_toggle not in dumps")
        return 0

    skipped = 0
    for key_str, body in _RE_CASE.findall(proc.raw_text):
        # Some cases flip inline; others delegate to a named proc.
        flips = _RE_FLIP.findall(body)
        for name in _RE_CALL.findall(body):
            target = dumps.get_proc(name)
            if target is None:
                continue
            for var_name, rhs in target.var_writes:
                if rhs.strip() == f"calc(1 - %{var_name})":
                    flips.append(var_name)
        if len(flips) != 1:
            skipped += 1
            continue
        kind, var_id = dumps.resolve_var(flips[0])
        if kind not in ("varp", "varbit"):
            skipped += 1
            continue
        KEY_VARS[int(key_str)] = (kind, var_id)

    logger.info(f"settings_all: {len(KEY_VARS)} setting keys mapped to a "
                f"var, {skipped} left unmapped")
    return len(KEY_VARS)


def build_dropdown_vars(dumps):
    """Parse settings_set_dropdown -> {key: (kind, var_id)}.

    settings_set_dropdown(key, value, -1) is the dropdown analogue of
    settings_clicked_toggle. Cases that write no var are the device
    options (framerate cap, VSync, anti-aliasing, render scaling): those
    live in the client's own device-option store and have no server
    side, so they are correctly excluded rather than missing.

    Note: a few handlers clamp the incoming value (~min(11, $int), or a
    branch pinning it to 2). Not replicated -- the client only ever
    offers in-range options, so the clamp cannot fire from a legitimate
    click. An out-of-range value would mean a malformed packet.
    """
    DROPDOWN_VARS.clear()
    proc = dumps.get_proc("settings_set_dropdown")
    if proc is None:
        logger.warning("settings_all: settings_set_dropdown not in dumps")
        return 0

    for key_str, body in _RE_CASE.findall(proc.raw_text):
        names = set(_RE_ASSIGN.findall(body))
        for name in _RE_CALL.findall(body):
            target = dumps.get_proc(name)
            if target is None:
                continue
            for var_name, rhs in target.var_writes:
                if "$int" in rhs:
                    names.add(var_name)
        found = {}
        for n in names:
            kind, var_id = dumps.resolve_var(n)
            if kind in ("varp", "varbit"):
                found[n] = (kind, var_id)
        if len(found) == 1:
            DROPDOWN_VARS[int(key_str)] = next(iter(found.values()))

    logger.info(f"settings_all: {len(DROPDOWN_VARS)} dropdown keys mapped")
    return len(DROPDOWN_VARS)


def resolve(session, sub):
    """(sub, session state) -> (key, widget_type, label) or None."""
    if sub < 0:
        return None
    categories, all_rows = catalog(session)
    if getattr(session, "settings_searching", False):
        if sub >= len(all_rows):
            return None
        cat_index, local_sub = all_rows[sub]
    else:
        cat_index = getattr(session, "settings_category", 0)
        local_sub = sub
    rows = categories.get(cat_index)
    if not rows or local_sub >= len(rows):
        return None
    return rows[local_sub]


def open_all_settings(session):
    if current_toplevel(session) in (interfaces.toplevel_osrs_stretch, interfaces.toplevel_osrs_modern):
        # Script 3831 sizes Settings from the host, so use the viewport-sized floater.
        if_open_floating_modal(session, IFACE)
    else:
        if_open_main(session, IFACE)
    if_set_events(session, components.settings_categories_clickzone, 0, 15, IfEvent.Op1)
    _, rows = catalog(session)
    if rows:
        if_set_events(session, components.settings_settings_clickzone, 0, len(rows) - 1,
                      IfEvent.Op1 | IfEvent.IfScriptTrigger)
    if_set_events(session, components.settings_dropdown_buttons, 0, ALL_SETTINGS_LAST_SLOT, IfEvent.Op1)
    session.settings_category = session.varps.get_varbit(varbits.settings_category)


def clear_search_vars(session):
    session.settings_searching = False
    session.varps.set_varbit(varbits.floater_is_searching, 0)
    session.varps.set_varbit(varbits.floater_search_listen_for_keyboard, 0)


def end_settings_search(session, **_):
    clear_search_vars(session)
    _flush_varps(session)
    run_client_script(session, CHATDEFAULT_RESTOREINPUT_SCRIPT)


def select_setting(session, setting_id):
    session.varps.set_varbit(varbits.settings_selected_setting, setting_id)


def close_dropdown(session, op, sub=-1, **_):
    select_setting(session, 0)


@dataclass(frozen=True)
class VolumeControl:
    notches: tuple
    slider: tuple
    icon: tuple
    script: int
    varp: int
    saved: int
    unmute: int

    def volume_varp(self, session):
        if self.varp == varps.option_areasounds and session.varps.get_varp(varps.areasounds_override):
            return varps.option_areasounds_override
        return self.varp

    def set_volume(self, session, volume):
        if not 0 <= volume <= 100:
            return
        target = self.volume_varp(session)
        current = session.varps.get_varp(target)
        if volume == 0 and current > 0:
            session.varps.set_varbit(self.saved, current)
        session.varps.set_varp(target, volume)

    def select(self, session, slot):
        self.set_volume(session, min(100, slot * 5))

    def release(self, session, slot, volume):
        self.set_volume(session, volume)

    def toggle(self, session):
        current = session.varps.get_varp(self.volume_varp(session))
        self.set_volume(session, 0 if current else session.varps.get_varbit(self.saved) or self.unmute)


AUDIO = {
    319: VolumeControl(components.settings_side_master_bobble_container, components.settings_side_master_slider_bobble,
                       components.settings_side_master_icon, 3081216314, varps.option_master_volume,
                       varbits.option_master_volume_saved, 100),
    30: VolumeControl(components.settings_side_music_bobble_container, components.settings_side_music_slider_bobble,
                      components.settings_side_music_icon, 406545006, varps.option_music, varbits.option_music_saved, 20),
    31: VolumeControl(components.settings_side_sound_bobble_container, components.settings_side_sound_slider_bobble,
                      components.settings_side_sound_icon, 3225222424, varps.option_sounds, varbits.option_sounds_saved, 45),
    32: VolumeControl(components.settings_side_areasounds_bobble_container, components.settings_side_areasounds_slider_bobble,
                      components.settings_side_areasound_icon, 2493361579, varps.option_areasounds,
                      varbits.option_areasounds_saved, 25),
}

PRIORITIES = {
    55: (components.settings_side_attack_priority_player_buttons, varps.option_attackpriority, 5),
    56: (components.settings_side_attack_priority_npc_buttons, varps.option_attackpriority_npc, 4),
}


def _settings_volume(session, slot, key, volume):
    control = AUDIO.get(key)
    entry = resolve(session, slot)
    if control and entry and entry[0] == key:
        control.set_volume(session, volume)


def _grant_settings(session, send):
    for control in AUDIO.values():
        if_set_events(session, control.notches, 0, 21, IfEvent.Op1, send=send)
        if_set_events(session, control.slider, -1, -1, IfEvent.IfScriptTrigger, send=send)
    for component, _, count in PRIORITIES.values():
        if_set_events(session, component, 1, count, IfEvent.Op1, send=send)
    if_set_events(session, components.settings_side_brightness_bobble_container, 0, 21, IfEvent.Op1, send=send)
    if_set_events(session, components.settings_side_display_dynamic_setting_1_buttons, 1, 3, IfEvent.Op1, send=send)


def _select_panel(panel, session):
    session.varps.set_varbit(varbits.settings_side_panel_tab, panel)


def _select_priority(varp, session, slot):
    session.varps.set_varp(varp, slot - 1)


def _toggle(varbit, session):
    session.varps.set_varbit(varbit, 0 if session.varps.get_varbit(varbit) else 1)


def _display_mode(session, slot):
    mode = slot - 1
    move_gameframe(session, GAMEFRAME_BY_MODE[mode], display_mode=mode)


def _client_brightness(session, slot):
    # Revision 243 applies brightness locally.
    pass


class SettingsPlugin(PluginScript):
    def startup(self, bus, server):
        for button in (components.orbs_runbutton, components.orbs_nomap_runbutton, components.settings_side_runmode):
            on_overlay_button(bus, button, toggle_run)

        def close_all_settings(session, op, sub=-1, **_):
            if_close_modals(session, bus)

        on_overlay_button(bus, components.settings_side_settings_open, open_all_settings)
        on_modal_button(bus, components.settings_close, (IFACE,), close_all_settings, ops=(1, 2))
        on_if_close_id(bus, IFACE, end_settings_search)
        self.register_all_settings(bus, server)
        self.register_settings_side(bus)

        def settings_login(session, send):
            session.settings_category = 0
            session.settings_searching = False
            session.varps.set_varbit(varbits.chatbox_scrollbarside, 1)
            session.varps.set_varbit(varbits.desktop_shiftclickdrop_enabled, 1)
            for control in AUDIO.values():
                session.varps.set_varp(control.varp, 100 if control.varp == varps.option_master_volume else 50)

        on_player_login(bus, settings_login)

    def register_all_settings(self, bus, server):
        dumps = getattr(server, "dumps_loader", None)
        if dumps is None:
            logger.warning("settings_all: no dumps_loader — interface 134 "
                           "dispatch disabled")
            return
        rows = build_index(dumps)
        keys = build_key_vars(dumps)
        drops = build_dropdown_vars(dumps)
        logger.info(f"settings_all: {rows} rows across "
                    f"{len(CATEGORY_ROWS)} categories, {keys} toggles + "
                    f"{drops} dropdowns mapped")

        # Client-side dropdowns absent from settings_set_dropdown.
        manual_dropdowns = {
            1:   ("varbit", varbits.chatbox_scrollbarside),
            81:  ("varbit", varbits.br_custom_fog_colour),
            86:  ("varbit", varbits.side_container_steel),
            110: ("varbit", varbits.music_area_mode),
            119: ("varbit", varbits.settings_chat_timestamps),
            150: ("varbit", varbits.stat_boosts_hud_num_displays),
            165: ("varbit", varbits.agility_helper_highlight_shortcuts),
            207: ("varbit", varbits.runinvert_mode),
            301: ("varbit", varbits.hpbar_hud_boss_percentage_enabled),
            **{key: ("varp", varp) for key, (_, varp, _) in PRIORITIES.items()},
            237: ("varbit", varbits.antidrag_key),
            238: ("varbit", varbits.antidrag_disablekey),
        }
        for key, target in manual_dropdowns.items():
            DROPDOWN_VARS.setdefault(key, target)
        # enum_4302 reverse: dropdown idx → varbit value
        _ANTIDRAG_REVERSE = {0: 0, 1: 81, 2: 82}
        DROPDOWN_TRANSFORMS[237] = _ANTIDRAG_REVERSE
        DROPDOWN_TRANSFORMS[238] = _ANTIDRAG_REVERSE
        DROPDOWN_TRANSFORMS[340] = {0: 81, 1: 82}
        logger.info(f"settings_all: {len(manual_dropdowns)} manual "
                    f"dropdown entries added "
                    f"({len(DROPDOWN_TRANSFORMS)} with transforms)")

        on_if_script_trigger(bus, components.settings_settings_clickzone, 3416078959,
                             _settings_volume, arguments=2, modal=True)

        def show_category(session, op, sub=-1, **_):
            if sub not in CATEGORY_ROWS:
                return
            searching = session.settings_searching
            if searching:
                clear_search_vars(session)
            session.settings_category = sub
            session.varps.set_varbit(varbits.settings_category, sub)
            select_setting(session, 0)
            if searching:
                _flush_varps(session)
                run_client_script(session, CHATDEFAULT_RESTOREINPUT_SCRIPT)
        on_modal_button(bus, components.settings_categories_clickzone, (IFACE,), show_category, dynamic=True)

        # 134:11 — searchbar_op sets %floater_is_searching = 1. The op is
        # only bound while not already searching. As in TSPS, mirror the
        # two cache varbits and let CS2 release the chat keyboard.
        def start_settings_search(session, op, sub=-1, **_):
            session.settings_searching = True
            session.varps.set_varbit(varbits.floater_is_searching, 1)
            session.varps.set_varbit(varbits.floater_search_listen_for_keyboard, 1)
            _flush_varps(session)
            run_client_script(session, CHATDEFAULT_STOPINPUT_SCRIPT)
        on_modal_button(bus, components.settings_searchbar_image, (IFACE,), start_settings_search)

        # 134:20 — a setting row.
        def click_setting(session, op, sub=-1, **_):
            entry = resolve(session, sub)
            if entry is None:
                logger.debug(f"[{session.username}] settings row sub={sub} "
                             f"did not resolve "
                             f"(cat={getattr(session, 'settings_category', 0)} "
                             f"search={getattr(session, 'settings_searching', False)})")
                return
            key, wtype, label = entry
            select_setting(session, key)
            if session.settings_searching:
                _, rows = catalog(session)
                category, _ = rows[sub]
                session.settings_category = category
                session.varps.set_varbit(varbits.settings_category, category)
            if wtype == WIDGET_DROPDOWN:
                return
            if wtype != WIDGET_TOGGLE:
                logger.debug(f"[{session.username}] settings {label!r} "
                             f"(key {key}) is widget type {wtype} — not a "
                             f"toggle, ignored")
                return
            var = KEY_VARS.get(key)
            if var is None:
                logger.debug(f"[{session.username}] settings {label!r} "
                             f"(key {key}) has no mapped var — ignored")
                return
            kind, var_id = var
            if kind == "varbit":
                _toggle(var_id, session)
            else:
                session.varps.set_varp(var_id, 0 if session.varps.get_varp(var_id) else 1)
        on_modal_button(bus, components.settings_settings_clickzone, (IFACE,), click_setting, dynamic=True)

        # 134:29 — an option inside an open dropdown panel.
        # setting_show_dropdown creates three children per option
        # (rect, text, rect) and puts cc_setop(1,"Select") on the third,
        # so a click always lands on 3n+2 and the value handed to
        # settings_set_dropdown is that n.
        def click_dropdown_option(session, op, sub=-1, **_):
            key = session.varps.get_varbit(varbits.settings_selected_setting)
            if sub < 0 or key == 0:
                return
            if sub % 3 != 2:
                logger.debug(f"[{session.username}] dropdown sub={sub} is "
                             f"not an option row (expected 3n+2)")
                return
            value = (sub - 2) // 3
            if key in PRIORITIES and value >= PRIORITIES[key][2]:
                return
            xform = DROPDOWN_TRANSFORMS.get(key)
            if xform is not None:
                value = xform.get(value, value)
            var = DROPDOWN_VARS.get(key)
            if var is None:
                logger.debug(f"[{session.username}] dropdown key {key} has "
                             f"no mapped var (device option?) — ignored")
                return
            kind, var_id = var
            if key == 477:
                select_mode(session, value)
            elif kind == "varbit":
                session.varps.set_varbit(var_id, value)
            else:
                session.varps.set_varp(var_id, value)
            select_setting(session, 0)
            logger.info(f"[{session.username}] dropdown key {key} option "
                        f"{value} → {kind} {var_id} = {value}")
        on_modal_button(bus, components.settings_dropdown_buttons, (IFACE,), click_dropdown_option, dynamic=True)
        on_modal_button(bus, components.settings_dropdown_close, (IFACE,), close_dropdown)

    def register_settings_side(self, bus):
        on_if_open_id(bus, interfaces.settings_side, _grant_settings)
        for panel, button in enumerate((components.settings_side_settings_tab, components.settings_side_audio_tab,
                                        components.settings_side_display_tab)):
            on_overlay_button(bus, button, partial(_select_panel, panel))

        for control in AUDIO.values():
            on_overlay_button(bus, control.notches, control.select, dynamic=True)
            on_overlay_button(bus, control.icon, control.toggle)
            on_if_script_trigger(bus, control.slider, control.script, control.release, arguments=1)
        for button, varp, _ in PRIORITIES.values():
            on_overlay_button(bus, button, partial(_select_priority, varp), dynamic=True)
        for button, varbit in (
            (components.settings_side_skull_prevention, varbits.skull_prevent_enabled),
            (components.settings_side_acceptaid, varbits.option_acceptaid),
            (components.settings_side_display_dynamic_setting_2, varbits.settings_hd_new_renderer_toggle),
            (components.settings_side_zoom_toggle, varbits.camera_zoom_mouse_disabled),
        ):
            on_overlay_button(bus, button, partial(_toggle, varbit))
        on_overlay_button(bus, components.settings_side_brightness_bobble_container, _client_brightness, dynamic=True)
        on_overlay_button(bus, components.settings_side_display_dynamic_setting_1_buttons, _display_mode, dynamic=True)
