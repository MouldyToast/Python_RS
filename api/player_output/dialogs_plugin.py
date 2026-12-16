"""
api/player_output/dialogs_plugin.py — registers the chatbox dialog RESUME
packet handlers at startup (Wave 5).

The dialog subsystem itself lives in api/player_output/dialogs.py;
this plugin registers its existing packet handlers during API startup.
"""
from engine.plugin.scripts.plugin_script import PluginScript
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.game.entity.pathing_entity import cancel_active_coroutine
from api.parsers.dumps_loader import DumpsLoader
from api.script.script_dsl import on_player_logout
from api.player_output.dialogs import register_dialog_packets


class DialogsPlugin(PluginScript):
    def __init__(self, packets: PacketHandlerRegistry, dumps: DumpsLoader):
        self.dumps = dumps
        self.packets = packets

    def startup(self, context):
        register_dialog_packets(self.packets, self.dumps)
        on_player_logout(context.event_bus, self.on_logout)

    @staticmethod
    def on_logout(session, **_):
        cancel_active_coroutine(session)
        # The disconnected session will not reach the player-main close phase.
        session.ui.clear()
