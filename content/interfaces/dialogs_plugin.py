"""
content/interfaces/dialogs_plugin.py — registers the chatbox dialog RESUME
packet handlers at startup (Wave 5).

The dialog subsystem itself lives in api/player_output/dialogs.py;
this shim exists because content/ is where PluginScript subclasses are
scanned from (engine/events/event_bus.py load_plugins).
"""
from engine.events.event_bus import PluginScript
from api.player_output.dialogs import register_dialog_packets


class DialogsPlugin(PluginScript):
    def startup(self, bus, server):
        register_dialog_packets(server)
