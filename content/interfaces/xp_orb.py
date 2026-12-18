from api.config.refs import components, interfaces, varbits
from api.player_output.ui_api import (
    MAINMODAL, if_close_overlay, if_close_sub, if_open_main_modal, if_open_overlay, overlay_at,
)
from api.script.script_dsl import on_main_button, on_overlay_button, on_player_login
from engine.events.event_bus import PluginScript


TARGET = components.toplevel_osrs_stretch_xp_drops


def sync_xp_drops(session, *, suspended=False, **_):
    if suspended or not session.varps.get_varbit(varbits.xpdrops_enabled):
        if_close_overlay(session, interfaces.xp_drops, TARGET)
    elif overlay_at(session, TARGET) is None:
        if_open_overlay(session, interfaces.xp_drops, TARGET)


def _toggle(session):
    enabled = session.varps.get_varbit(varbits.xpdrops_enabled)
    session.varps.set_varbit(varbits.xpdrops_enabled, 1 - enabled)
    sync_xp_drops(session)


def _setup(session):
    if_open_main_modal(session, interfaces.xpdrops_setup)


def _close_setup(session):
    if_close_sub(session, MAINMODAL)


class XpOrbPlugin(PluginScript):
    def startup(self, bus, server):
        def login(session, send):
            session.varps.set_varbit(varbits.xpdrops_enabled, 1)

        on_player_login(bus, login)
        bus.subscribe_unbound("session_engine_login", sync_xp_drops)
        for orb in (components.orbs_xp_drops, components.orbs_nomap_xp_drops):
            on_overlay_button(bus, orb, {1: _toggle, 2: _setup})
        for button in (components.xpdrops_setup_cancel, components.xpdrops_setup_save):
            on_main_button(bus, *button, _close_setup)
