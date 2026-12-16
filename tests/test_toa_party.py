from typing import Callable
from unittest import TestCase
from unittest.mock import Mock, patch

from api.parsers.dumps_loader import DumpsLoader
from api.player.player import Player
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.player_output.dialogs_plugin import DialogsPlugin
from engine.plugin.scripts.script_context import script_context
from api.player_output.ui_api import if_close, if_open_main_modal
from content.raids.toa.party.toa_party_manager import ToaPartyManager
from content.raids.toa.party import toa_party_list_script as ui
from engine.events.event_bus import EventBus
from engine.module.injector import Injector
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.plugin.scan.plugin_classpath_scan import PluginClasspathScan
from net.client_encoders import resume_pause_button
from server.shared.loader.plugin_module_loader import PluginModuleLoader
from server.shared.loader.plugin_script_loader import load_plugins


class World:
    def __init__(self):
        self.bus = EventBus()
        self.packets = PacketHandlerRegistry()
        DialogsPlugin(self.packets, DumpsLoader(".")).startup(script_context(self.bus))
        self.players = {}
        injector = Injector()
        injector.bind_instance(dict[int, Player], self.players)
        injector.bind_instance(Callable[[], int], lambda: 3)
        injector.bind(ProtectedAccessLauncher, ProtectedAccessLauncher)
        package = "content.raids.toa.party"
        for module in PluginModuleLoader.load(PluginClasspathScan(package)):
            module.bind(injector)
        self.scripts = load_plugins(package, self.bus, None, injector=injector)
        self.manager = injector.get(ToaPartyManager)

    def login(self, index, name):
        player = Player(username=name, slot_id=index, varps=Mock())
        for stat in range(24):
            player.stat_map.set_base_level(stat, 90)
            player.stat_map.set_current_level(stat, 90)
        player.logged_in = True
        player.varps.flush_changed.return_value = []
        self.players[index] = player
        self.bus.publish_unbound("player_login", session=player)
        return player

    def logout(self, player):
        player.logged_in = False
        self.bus.publish_unbound("session_logout", session=player)
        self.players.pop(player.slot_id)

    def board(self, player):
        self.bus.publish("loc_op1", ui.LOC_GROUPING_OBELISK, session=player, info={})

    def click(self, player, component, row):
        (opcode, _), payload = resume_pause_button(component[0] << 16 | component[1], row)
        self.packets.get(opcode)(player, payload, self.players)

    def create(self, player):
        self.board(player)
        self.click(player, ui.PARTYLIST_CONTENTS, 1)
        return player.current_party

    def apply(self, player):
        self.board(player)
        self.click(player, ui.PARTYLIST_LIST, 0)
        self.click(player, ui.DETAILS_PAUSEBUTTONS, ui.DETAILS_SUB_ACTION)

    def refresh(self, player):
        self.click(player, ui.DETAILS_PAUSEBUTTONS, ui.DETAILS_SUB_REFRESH)


class ToaPartyTests(TestCase):
    def setUp(self):
        self.enterContext(patch("api.player_output.ui_api._send_now"))
        self.enterContext(patch("api.player_output.output._send"))
        self.enterContext(patch("api.player_output.ui_api._message"))
        self.world = World()
        self.leader = self.world.login(1, "Leader")
        self.member = self.world.login(2, "Member")

    def test_discovered_worlds_do_not_share_membership_or_dispatch(self):
        a = self.world
        b = World()
        self.assertEqual((a.scripts, b.scripts), (1, 1))
        other = b.login(1, "Leader")
        b.board(other)
        a.click(other, ui.PARTYLIST_CONTENTS, 1)
        self.assertIsNone(other.current_party)
        first = a.create(self.leader)
        b.click(other, ui.PARTYLIST_CONTENTS, 1)
        self.assertIsNot(first, other.current_party)
        self.assertEqual(first.creation_cycle, other.current_party.creation_cycle)
        a.apply(self.member)
        a.refresh(self.leader)
        a.click(self.leader, ui.DETAILS_PAUSEBUTTONS, ui.DETAILS_ACCEPT_BASE)
        self.assertIs(self.member.current_party, first)
        self.assertEqual(other.current_party.members, [other])
        a.logout(self.leader)
        self.assertIs(first.leader, self.member)
        # An old role action cannot disband a party after promotion.
        a.click(self.member, ui.DETAILS_PAUSEBUTTONS, ui.DETAILS_SUB_ACTION)
        self.assertIs(first.leader, self.member)
        self.assertIsNone(self.leader.active_coroutine)
        a.logout(self.member)
        self.assertFalse(a.manager.lobby_parties)
        self.assertIs(other.current_party.leader, other)

    def test_disabled_component_close_and_replacement_cancel_input(self):
        a, p = self.world, self.leader
        a.board(p)
        for component, sub in [((772, 666), 1), (ui.PARTYLIST_CONTENTS, 3), (ui.DETAILS_PAUSEBUTTONS, 1)]:
            a.click(p, component, sub)
        self.assertIsNone(p.current_party)
        if_close(p, a.bus)
        a.click(p, ui.PARTYLIST_CONTENTS, 1)
        self.assertFalse(a.manager.lobby_parties)
        a.board(p)
        if_open_main_modal(p, 12)
        self.assertIsNone(p.active_coroutine)
        a.click(p, ui.PARTYLIST_CONTENTS, 1)
        self.assertIsNone(p.current_party)

    def test_applicant_row_does_not_follow_reused_slot(self):
        a, leader = self.world, self.leader
        party = a.create(leader)
        a.apply(self.member)
        a.refresh(leader)
        a.logout(self.member)
        new = a.login(2, "Member")
        a.apply(new)
        a.click(leader, ui.DETAILS_PAUSEBUTTONS, ui.DETAILS_ACCEPT_BASE)
        self.assertIsNone(new.current_party)
        self.assertEqual(party.applicants, [new])
        a.click(leader, ui.DETAILS_PAUSEBUTTONS, ui.DETAILS_DECLINE_BASE)
        self.assertFalse(party.applicants)
        self.assertIn(new, party.blocked_players)
        a.logout(new)
        self.assertFalse(party.blocked_players)

    def test_withdraw_kick_disband_and_raid_lock(self):
        a, leader, member = self.world, self.leader, self.member
        party = a.create(leader)
        a.apply(member)
        a.click(member, ui.DETAILS_PAUSEBUTTONS, ui.DETAILS_SUB_ACTION)
        self.assertFalse(party.applicants)
        a.click(member, ui.DETAILS_PAUSEBUTTONS, ui.DETAILS_SUB_ACTION)
        a.refresh(leader)
        a.click(leader, ui.DETAILS_PAUSEBUTTONS, ui.DETAILS_ACCEPT_BASE)
        a.click(leader, ui.DETAILS_PAUSEBUTTONS, ui.DETAILS_KICK_BASE + 1)
        self.assertIsNone(member.current_party)
        a.manager.set_party_entered(party, 7)
        a.click(member, ui.DETAILS_PAUSEBUTTONS, ui.DETAILS_SUB_ACTION)
        self.assertFalse(party.applicants)
        self.assertIsNone(leader.active_coroutine)
        a.manager.reset_party_entered(7)
        a.create(leader)
        a.click(leader, ui.DETAILS_PAUSEBUTTONS, ui.DETAILS_SUB_ACTION)
        self.assertIsNone(leader.current_party)
        self.assertFalse(a.manager.lobby_parties)

    def test_invocation_ladder_and_disband_cleanup(self):
        a, leader = self.world, self.leader
        party = a.create(leader)
        a.click(leader, ui.DETAILS_PAUSEBUTTONS, ui.DETAILS_INVOC_BASE)
        self.assertEqual(party.settings.raid_level, 5)
        a.click(leader, ui.DETAILS_PAUSEBUTTONS, ui.DETAILS_INVOC_BASE + 1)
        self.assertEqual((party.settings.active_invocations, party.settings.raid_level), (1, 10))
        a.apply(self.member)
        a.click(leader, ui.DETAILS_PAUSEBUTTONS, ui.DETAILS_KICK_BASE)
        self.assertFalse(a.manager.lobby_parties)
        self.assertIsNone(self.member.viewing_party)
        self.assertIsNone(self.member.applied_party)
        self.assertIsNone(self.member.active_coroutine)
        self.assertFalse(self.member.ui.contains_modal(ui.IF_PARTYDETAILS))
