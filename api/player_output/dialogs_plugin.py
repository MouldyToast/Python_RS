"""
api/player_output/dialogs_plugin.py — registers the chatbox dialog RESUME
packet handlers at startup (Wave 5).

The dialog subsystem itself lives in api/player_output/dialogs.py;
this plugin registers its existing packet handlers during API startup.
"""
from engine.plugin.scripts.plugin_script import PluginScript
from engine.packet_handler_registry import PacketHandlerRegistry
from api.player_output.dialogs import register_dialog_packets


class DialogsPlugin(PluginScript):
    def __init__(self, packets: PacketHandlerRegistry):
        self.packets = packets

    def startup(self, context):
        register_dialog_packets(self.packets)
