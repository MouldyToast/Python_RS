"""
content/settings_all.py — All Settings modal (interface 134) dispatch.

Interface 134 holds 541 settings across 10 categories, none of them
declared as components: every row is cc_create'd at runtime by
settings_init (settings:universe onload). Clicks arrive as IF_BUTTONX on
the dynamic containers, carrying only a sub index, so the server has to
replay the client's index arithmetic to know which setting was hit.

Index model (verified against live clicks, not inferred):

  134:24 sub  -> category. settings_tab_op sets %settings_category = sub
                 and %floater_is_searching = 0. Leagues is the only
                 category the tab loop skips (non-league worlds) and it
                 is last in enum_422, so sub == enum index either way.

  134:11 sub=-1 -> searchbar. searchbar_op sets %floater_is_searching = 1.
                 The op only exists while not already searching, so this
                 fires exactly once per entry into search mode.

  134:20 sub  -> a setting row. settings_populate_settings runs its outer
                 loop once over one category when not searching, and over
                 all 10 categories when searching, threading the clickzone
                 counter through without resetting it. So:
                   not searching -> ordinal within the current category
                   searching     -> global ordinal 0..540 across enum_422

Every entry consumes exactly one index. Headers, text, blocked,
dependency-gated, see-more-collapsed and search-filtered rows all funnel
through settings_create_setting:81, which cc_creates one hidden
rectangle and increments. There is no running total by widget type.

Nothing here is hand-maintained: both tables are generated at boot from
enum_422 and from the switch cases in [proc,settings_clicked_toggle].

Scope: toggles whose switch case resolves to exactly one
`%X = calc(1 - %X)`, either inline or in a proc it calls. That is 285
of the 310 toggles (91%); 293 of the 313 switch cases overall. Anything
else -- dropdowns, sliders, buttons, keybinds, multi-write or custom
procs -- is logged and ignored rather than guessed at. A wrong varbit
write is worse than no write.
"""

import logging
import re

from api.config import refs
from api.player_output.ui_api import run_client_script
from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_if_button_id, on_player_login

logger = logging.getLogger("rsprox.tabs")

IFACE = refs.interfaces.all_settings
COMP_ROWS = refs.components.settings_settings_clickzone.child        # settings:settings_clickzone
COMP_SEARCH = refs.components.settings_searchbar_image.child      # settings:searchbar_image
COMP_TABS = refs.components.settings_categories_clickzone.child        # settings:categories_clickzone

CATEGORY_ENUM = 422
P_CATEGORY_SETTINGS = "param_745"
P_SETTING_KEY = "param_1077"
P_WIDGET_TYPE = "param_1078"
P_LABEL = "param_1086"
WIDGET_TOGGLE = 0
WIDGET_DROPDOWN = 2
COMP_DROPDOWN = refs.components.settings_dropdown_buttons.child     # settings:dropdown_buttons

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


def build_index(dumps):
    """Walk enum_422 -> param_745 -> setting structs. Fills the tables."""
    CATEGORY_ROWS.clear()
    del GLOBAL_ROWS[:]

    for cat_index, cat_ref in enumerate(_enum_ordered(dumps, CATEGORY_ENUM)):
        sid = _struct_id(cat_ref)
        cat_struct = dumps.structs.get(sid) if sid is not None else None
        if not cat_struct:
            continue
        settings_enum = dumps.resolve_enum(
            cat_struct.get(P_CATEGORY_SETTINGS, ""))
        if settings_enum is None:
            continue

        rows = []
        for ref in _enum_ordered(dumps, settings_enum):
            s = dumps.structs.get(_struct_id(ref) or -1) or {}
            try:
                key = int(s.get(P_SETTING_KEY, -1))
            except ValueError:
                key = -1
            try:
                wtype = int(s.get(P_WIDGET_TYPE, 0))
            except ValueError:
                wtype = 0
            rows.append((key, wtype, s.get(P_LABEL) or ""))

        CATEGORY_ROWS[cat_index] = rows
        for local_sub in range(len(rows)):
            GLOBAL_ROWS.append((cat_index, local_sub))

    return len(GLOBAL_ROWS)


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
    if getattr(session, "settings_searching", False):
        if sub >= len(GLOBAL_ROWS):
            return None
        cat_index, local_sub = GLOBAL_ROWS[sub]
    else:
        cat_index = getattr(session, "settings_category", 0)
        local_sub = sub
    rows = CATEGORY_ROWS.get(cat_index)
    if not rows or local_sub >= len(rows):
        return None
    return rows[local_sub]


# ---------------------------------------------------------------------------
# Plugin
# ---------------------------------------------------------------------------

class SettingsAllPlugin(PluginScript):
    def startup(self, bus, server):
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

        # Manual dropdown entries for keys that settings_set_dropdown
        # doesn't handle — the live client writes these client-side
        # without going through the server proc, so build_dropdown_vars
        # never discovers them.  The server still needs to write the
        # varbit when the IF_BUTTON click arrives.
        from api.config.refs import varbits as _vb, varps as _vp
        _MANUAL_DROPDOWNS = {
            # --- simple varbit writes (dropdown index = value) ---
            1:   ("varbit", _vb.chatbox_scrollbarside),
            81:  ("varbit", _vb.br_custom_fog_colour),
            86:  ("varbit", _vb.side_container_steel),
            110: ("varbit", _vb.music_area_mode),
            119: ("varbit", _vb.settings_chat_timestamps),
            150: ("varbit", _vb.stat_boosts_hud_num_displays),
            165: ("varbit", _vb.agility_helper_highlight_shortcuts),
            207: ("varbit", _vb.runinvert_mode),
            301: ("varbit", _vb.hpbar_hud_boss_percentage_enabled),
            55:  ("varp",   _vp.option_attackpriority),
            56:  ("varp",   _vp.option_attackpriority_npc),
            237: ("varbit", _vb.antidrag_key),
            238: ("varbit", _vb.antidrag_disablekey),
        }
        for _k, _v in _MANUAL_DROPDOWNS.items():
            DROPDOWN_VARS.setdefault(_k, _v)
        # enum_4302 reverse: dropdown idx → varbit value
        _ANTIDRAG_REVERSE = {0: 0, 1: 81, 2: 82}
        DROPDOWN_TRANSFORMS[237] = _ANTIDRAG_REVERSE
        DROPDOWN_TRANSFORMS[238] = _ANTIDRAG_REVERSE
        DROPDOWN_TRANSFORMS[340] = {0: 81, 1: 82}
        logger.info(f"settings_all: {len(_MANUAL_DROPDOWNS)} manual "
                    f"dropdown entries added "
                    f"({len(DROPDOWN_TRANSFORMS)} with transforms)")

        # Login: VARP_RESET zeroes %settings_category (9656) and
        # %floater_is_searching (15662), so the client starts on
        # category 0 with search off. Mirror that.
        def settings_login(session, **_):
            session.settings_category = 0
            session.settings_searching = False
            session.settings_open_dropdown = None
            # Chatbox scrollbar defaults to Left (1) — VARP_RESET
            # leaves it at 0 (Right).
            session.varps.set_varbit(_vb.chatbox_scrollbarside, 1)
        on_player_login(bus, settings_login)

        # 134:24 — settings_tab_op sets the category AND clears search.
        def clear_search_vars(session):
            session.varps.set_varbit(_vb.floater_is_searching, 0)
            session.varps.set_varbit(_vb.floater_search_listen_for_keyboard, 0)

        def on_tab(session, op, sub=-1, **_):
            if sub < 0 or sub not in CATEGORY_ROWS:
                return
            if session.settings_searching:
                clear_search_vars(session)
                run_client_script(session, 2158)  # chatdefault_restoreinput
            session.settings_category = sub
            session.settings_searching = False
            session.settings_open_dropdown = None
            session.varps.set_varbit(_vb.settings_category, sub)
            session.varps.set_varbit(_vb.settings_selected_setting, 0)
        on_if_button_id(bus, IFACE, COMP_TABS, on_tab)

        # 134:11 — searchbar_op sets %floater_is_searching = 1. The op is
        # only bound while not already searching. As in TSPS, mirror the
        # two cache varbits and let CS2 release the chat keyboard.
        def on_search(session, op, sub=-1, **_):
            session.settings_searching = True
            session.varps.set_varbit(_vb.floater_is_searching, 1)
            session.varps.set_varbit(_vb.floater_search_listen_for_keyboard, 1)
            run_client_script(session, 2157)  # chatdefault_stopinput
        on_if_button_id(bus, IFACE, COMP_SEARCH, on_search)

        # 134:20 — a setting row.
        def on_row(session, op, sub=-1, **_):
            entry = resolve(session, sub)
            if entry is None:
                logger.debug(f"[{session.username}] settings row sub={sub} "
                             f"did not resolve "
                             f"(cat={getattr(session, 'settings_category', 0)} "
                             f"search={getattr(session, 'settings_searching', False)})")
                return
            key, wtype, label = entry
            session.varps.set_varbit(_vb.settings_selected_setting, key)
            if session.settings_searching:
                category, _ = GLOBAL_ROWS[sub]
                session.settings_category = category
                session.varps.set_varbit(_vb.settings_category, category)
            if wtype == WIDGET_DROPDOWN:
                # Opens the panel; the value arrives later on 134:29.
                # 134:29 is shared by every dropdown, so the only way to
                # know which one is open is to remember this click.
                session.settings_open_dropdown = key
                logger.debug(f"[{session.username}] dropdown {label!r} "
                             f"(key {key}) opened")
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
                cur = session.varps.get_varbit(var_id)
                session.varps.set_varbit(var_id, 1 - (1 if cur else 0))
            else:
                cur = session.varps.get_varp(var_id)
                session.varps.set_varp(var_id, 1 - (1 if cur else 0))
            logger.info(f"[{session.username}] setting {label!r} "
                        f"(key {key}) → {kind} {var_id} = "
                        f"{1 - (1 if cur else 0)}")
        on_if_button_id(bus, IFACE, COMP_ROWS, on_row)

        # 134:29 — an option inside an open dropdown panel.
        # setting_show_dropdown creates three children per option
        # (rect, text, rect) and puts cc_setop(1,"Select") on the third,
        # so a click always lands on 3n+2 and the value handed to
        # settings_set_dropdown is that n.
        def on_dropdown_option(session, op, sub=-1, **_):
            key = getattr(session, "settings_open_dropdown", None)
            session.settings_open_dropdown = None
            if sub < 0 or key is None:
                return
            if sub % 3 != 2:
                logger.debug(f"[{session.username}] dropdown sub={sub} is "
                             f"not an option row (expected 3n+2)")
                return
            value = (sub - 2) // 3
            xform = DROPDOWN_TRANSFORMS.get(key)
            if xform is not None:
                value = xform.get(value, value)
            var = DROPDOWN_VARS.get(key)
            if var is None:
                logger.debug(f"[{session.username}] dropdown key {key} has "
                             f"no mapped var (device option?) — ignored")
                return
            session.varps.set_varbit(_vb.settings_selected_setting, 0)
            kind, var_id = var
            if kind == "varbit":
                session.varps.set_varbit(var_id, value)
            else:
                session.varps.set_varp(var_id, value)
            logger.info(f"[{session.username}] dropdown key {key} option "
                        f"{value} → {kind} {var_id} = {value}")
        on_if_button_id(bus, IFACE, COMP_DROPDOWN, on_dropdown_option)