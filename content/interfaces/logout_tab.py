from api.config.refs import components, interfaces
from api.player_output.ui_api import SIDEMODAL, if_close_sub, if_open_side
from api.script.script_dsl import on_overlay_button, on_side_button
from engine.events.event_bus import PluginScript


def open_switcher(session):
    if_open_side(session, interfaces.worldswitcher)


def close_switcher(session):
    if_close_sub(session, SIDEMODAL)


class LogoutTabPlugin(PluginScript):
    def startup(self, bus, server):
        def request_logout(session):
            server.logout_process.request_logout(session, server.tick)

        on_overlay_button(bus, components.logout_logout, request_logout)
        on_overlay_button(bus, components.logout_world_switcher, open_switcher)
        on_side_button(bus, components.worldswitcher_logout, request_logout)
        on_side_button(bus, components.worldswitcher_close, close_switcher)
