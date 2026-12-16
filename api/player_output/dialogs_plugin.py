"""
api/player_output/dialogs_plugin.py — registers the chatbox dialog RESUME
packet handlers at startup (Wave 5).

The dialog subsystem itself lives in api/player_output/dialogs.py;
this plugin registers its existing packet handlers during API startup.
"""
from engine.plugin.scripts.plugin_script import PluginScript
from engine.packet_handler_registry import PacketHandlerRegistry
from api.player.protect.protected_access import cancel_active_coroutine
from api.script.script_dsl import on_player_logout
from api.player_output.dialogs import register_dialog_packets


class DialogsPlugin(PluginScript):
    def __init__(self, packets: PacketHandlerRegistry):
        self.packets = packets

    def startup(self, context):
        register_dialog_packets(self.packets)
        on_player_logout(context.event_bus, self.on_logout)

    @staticmethod
    def on_logout(session, **_):
        cancel_active_coroutine(session)
