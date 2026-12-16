"""Isolated world with the revision-243 dialog packet path."""
from types import SimpleNamespace as NS

from api.config import refs
from api.parsers.dumps_loader import DumpsLoader
from api.player.player import Player
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.player_output.dialogs_plugin import DialogsPlugin
from engine.events.event_bus import EventBus
from engine.game.varbits import PlayerVarps, VarbitStore
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.plugin.scripts.script_context import script_context
from engine.game.map_clock import MapClock
from api.game_process.player.player_input_process import PlayerInputProcess
from api.game_process.player.player_main_process import PlayerMainProcess
from net.client_encoders import resume_pause_button


class World:
    def __init__(self):
        self.bus = EventBus()
        self.packets = PacketHandlerRegistry()
        self.players = {}
        self.launcher = ProtectedAccessLauncher()
        self.input = PlayerInputProcess(MapClock(), None, NS(handles=lambda _: False), self.bus,
                                        None, None, self.players, self.packets)
        self.main = PlayerMainProcess(self.input.map_clock, self.bus, None, None, None)
        DialogsPlugin(self.packets, DumpsLoader(".")).startup(script_context(self.bus))

    def login(self, index):
        store = VarbitStore()
        store.defs[10670] = (100, 0, 0)
        player = Player(username=f"test{index}", slot_id=index, varps=PlayerVarps(store))
        player.logged_in = True
        player.invs = {}
        player.player_info_state = NS()
        self.players[index] = player
        return player

    def reply(self, player, slot=0, quantity=1, component=None):
        group, child = component or refs.SKILLMULTI_ITEMS[slot]
        (opcode, _), payload = resume_pause_button(group << 16 | child, quantity)
        self.input._handle_client_packet(player, opcode, payload)
        self.main._process_if_close_queue(player)
