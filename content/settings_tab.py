"""
content/settings_tab.py — settings tab: All Settings modal, panel
tabs, volume bobble sliders + mute icons, brightness, display-mode
(gameframe) switching, misc varbit toggles.

Phase 4 of the event-bus migration. Ported verbatim from
tab_content._install_settings(); settings_login moved from
LOGIN_UI_ACTIONS → on_player_login. The gameframe-switch machinery
(_switch_gameframe + _resync_varps + GAMEFRAME_BY_MODE) lives in
content/gameframe.py (batch 1, move #9).

Kept separate from content/settings_plugin.py (run toggle + doors) so
this file maps 1:1 to its OpenRune content dir.

OpenRune equivalent: content/interfaces/settings/ (SettingsSideScript,
AudioSettingsScript, ControlSettingsScript) +
content/interfaces/gameframe/ (GameframeScript — display mode).

IF_SETEVENTS ranges for the sliders, brightness and display dropdown
are declared in api/config/refs.py (_EVENT_TABLE) rather than
registered here at startup.
"""

import logging

from engine.events.event_bus import PluginScript
from api.script.script_dsl import on_if_button_id, on_if_close_id, on_player_login
from api.config.refs import build_component_events, components, interfaces, varps, varbits
from content.gameframe import _switch_gameframe
from api.player_output.interfaces import IfEvent
from api.player_output.ui_api import (
    _note_open_modal, if_close_modals, if_open_main, if_set_events, run_client_script,
)

logger = logging.getLogger("rsprox.tabs")

IFACE_ALL_SETTINGS = interfaces.all_settings


class SettingsTabPlugin(PluginScript):
    def startup(self, bus, server):
        modal_events = {comp: (start, end, mask) for comp, (start, end, mask) in build_component_events().items()
                        if comp[0] == IFACE_ALL_SETTINGS}

        def open_all_settings(session, op, sub=-1, **_):
            if_open_main(session, IFACE_ALL_SETTINGS)
            _note_open_modal(session, IFACE_ALL_SETTINGS)
            # TSPS grants dynamic operations after the modal is mounted.
            for comp, (start, end, mask) in modal_events.items():
                if comp == components.settings_settings_clickzone:
                    mask |= IfEvent.IfScriptTrigger
                if_set_events(session, comp, start, end, mask)
            logger.info(f"[{session.username}] All Settings opened")

        def end_settings_search(session, **_):
            session.settings_searching = False
            session.settings_open_dropdown = None
            session.varps.set_varbit(varbits.floater_is_searching, 0)
            session.varps.set_varbit(varbits.floater_search_listen_for_keyboard, 0)
            run_client_script(session, 2158)  # chatdefault_restoreinput

        on_if_button_id(bus, *components.settings_side_settings_open, open_all_settings)
        on_if_close_id(bus, IFACE_ALL_SETTINGS, end_settings_search)

        def close_all_settings(session, op, sub=-1, **_):
            if_close_modals(session, bus)
        on_if_button_id(bus, *components.settings_close, close_all_settings)

        # --- Panel tabs (Controls / Audio / Display) → varbit 9683 ---
        vb_panel = varbits.settings_side_panel_tab
        for comp, value in ((components.settings_side_settings_tab, 0),
                            (components.settings_side_audio_tab, 1),
                            (components.settings_side_display_tab, 2)):
            def h(session, op, sub=-1, _v=value, **_):
                session.varps.set_varbit(vb_panel, _v)
            h.__name__ = f"settings_panel_{value}"
            on_if_button_id(bus, *comp, h)

        # --- Volume bobble sliders + mute icons ---
        # rsmod AudioSettingsScript: slider comsub 0..21 → volume =
        # min(100, comsub*5); icon click toggles 0 ↔ saved (saved in a
        # varbit so it survives across mutes). Server echo of the
        # volume varp is what redraws the slider
        # (settings_slider_choose_bobble's onvartransmit hook).
        audio = [
            # (bobble container, icon, volume varp, saved varbit, log name)
            (components.settings_side_master_bobble_container,
             components.settings_side_master_icon,
             varps.option_master_volume, varbits.option_master_volume_saved,
             "option_master_volume"),
            (components.settings_side_music_bobble_container,
             components.settings_side_music_icon,
             varps.option_music, varbits.option_music_saved,
             "option_music"),
            (components.settings_side_sound_bobble_container,
             components.settings_side_sound_icon,
             varps.option_sounds, varbits.option_sounds_saved,
             "option_sounds"),
            (components.settings_side_areasounds_bobble_container,
             components.settings_side_areasound_icon,
             varps.option_areasounds, varbits.option_areasounds_saved,
             "option_areasounds"),
        ]
        for bobble, icon, varp, saved, varp_name in audio:

            def slider(session, op, sub=-1, _varp=varp, _saved=saved,
                       _name=varp_name, **_):
                if sub < 0:
                    return
                volume = min(100, sub * 5)
                if volume == 0 and _saved is not None:
                    session.varps.set_varbit(
                        _saved, session.varps.get_varp(_varp))
                session.varps.set_varp(_varp, volume)
                logger.info(f"[{session.username}] {_name} → {volume}")
            slider.__name__ = f"slider_{varp_name}"
            on_if_button_id(bus, *bobble, slider)

            def mute(session, op, sub=-1, _varp=varp, _saved=saved,
                     _name=varp_name, **_):
                cur = session.varps.get_varp(_varp)
                if cur > 0:
                    session.varps.set_varbit(_saved, cur)
                    session.varps.set_varp(_varp, 0)
                else:
                    restored = session.varps.get_varbit(_saved) or 100
                    session.varps.set_varp(_varp, restored)
                logger.info(f"[{session.username}] {_name} mute "
                            f"toggled")
            mute.__name__ = f"mute_{varp_name}"
            on_if_button_id(bus, *icon, mute)

        # --- Brightness bobble: fully client-side (settings_set_slider
        #     key 15 writes deviceoption_brightness in CS2). Events are
        #     still authorized to mirror the official server; the
        #     handler is a no-op so the click isn't logged unhandled. ---
        def brightness_noop(session, op, sub=-1, **_):
            pass
        on_if_button_id(bus, *components.settings_side_brightness_bobble_container,
                        brightness_noop)

        # --- Display mode dropdown (settings key 12, enum_3509):
        #     sub 1 → value 0 Fixed             → toplevel 548
        #     sub 2 → value 1 Resizable Classic → toplevel 161 (arr 0)
        #     sub 3 → value 2 Resizable Modern  → toplevel 164 (arr 1)
        #     No varp backs this dropdown — settings_get_dropdown case
        #     12 derives it from getwindowmode +
        #     %resizable_stone_arrangement, so the server must switch
        #     the gameframe (content/gameframe._switch_gameframe). ---
        vb_arrangement = varbits.resizable_stone_arrangement

        def display_mode(session, op, sub=-1, _vb=vb_arrangement, **_):
            if sub not in (1, 2, 3):
                return
            _switch_gameframe(session, sub - 1, _vb)
        on_if_button_id(
            bus, *components.settings_side_display_dynamic_setting_1_buttons,
            display_mode)

        # --- Simple varbit toggles rsmod handles manually (skull
        #     prevention is server-authoritative there; here a plain
        #     toggle is fine). ---
        for comp, vb, vb_name in (
                (components.settings_side_skull_prevention,
                 varbits.skull_prevent_enabled, "skull_prevent_enabled"),
                (components.settings_side_acceptaid,
                 varbits.option_acceptaid, "option_acceptaid")):
            def toggle(session, op, sub=-1, _vb=vb, _n=vb_name, **_):
                cur = session.varps.get_varbit(_vb)
                session.varps.set_varbit(_vb, 0 if cur else 1)
                logger.info(f"[{session.username}] {_n} → "
                            f"{0 if cur else 1}")
            toggle.__name__ = f"toggle_{vb_name}"
            on_if_button_id(bus, *comp, toggle)

        def settings_login(session, send, **_):
            # TSPS setting 51 defaults on. Saved varps are restored after this baseline.
            session.varps.set_varbit(varbits.desktop_shiftclickdrop_enabled, 1)
            # Sensible audio defaults so the sliders start non-zero.
            # The client applies these varps to its actual mixers.
            for vid, default in ((varps.option_master_volume, 100),
                                 (varps.option_music, 50),
                                 (varps.option_sounds, 50),
                                 (varps.option_areasounds, 50)):
                session.varps.set_varp(vid, default)

        on_player_login(bus, settings_login)
