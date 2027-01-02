"""Synthetic 243 fixtures from RsProt e780c51 IfOpenSub/IfSetEventsV2 encoders."""
from collections import deque
from pathlib import Path
import json
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from api.account.character.character_applier import CharacterApplier
from api.account.character.character_repository import CharacterRepository
from api.account.saver.account_saving_service import AccountSavingService
from api.combat.combat_commons.types import CombatState
from api.config import refs
from api.config.gameframe_loader import GameframeLoader
from api.music.music_defs import MusicDefs
from api.music.music_system import MusicSystem
from api.inv_plugin.held_op_script import INVENTORY_EVENTS, HeldOpScript
from api.player_output import ui_api
from api.stats.stats import init_stats
from content.bosses.toa import toa_party
from content.interfaces.logout_tab import LogoutTabPlugin
from content.interfaces.music_plugin import MusicPlugin
from content.interfaces.combat_tab import CombatTabPlugin
from content.interfaces.xp_orb import XpOrbPlugin
from content.interfaces.emotes import EmotesPlugin
from content.interfaces.gameframe import move_gameframe
from content.interfaces.settings_plugin import SettingsPlugin
from content.interfaces.journal_tab import JournalTabPlugin
from content.interfaces.prayer_plugin import PrayerTabScript
from content.interfaces.spellbook_filter import SpellbookFilterPlugin
from content.skills.sailing import sailing_spyglass as spy
from engine.process.player_logout_process import PlayerLogoutProcess
from content.transports import fairy_ring
from engine.game.player_queue import delay, is_delayed, process_queues
from net.messages import MoveGameClick
from net.protocol import encode_game_click
from net.player_info import PlayerInfoState
from net.script_codecs import run_client_script
from tests.bank_fixture import BankPacketTestCase
from api.player_output.interfaces import IfEvent, InterfaceState
from engine.events.event_bus import EventBus
from net import client_encoders, interface_codecs, interface_output, player_codecs
from content.interfaces import welcome_screen
from net.session_codecs import LoginDisplay
from api.sailing.cargo import INV_CARGO_HOLD, SailingCargoWhitelist
from content.skills.sailing.sailing_cargo_hold import register_cargo_hold
from engine.game.inv import INV_INVENTORY, Inv
from engine.process.player_login_process import send_login_packets
from net.browser_server import relay_input, relay_ticks
from net.browser_widget_actions import BrowserWidgetActions
from net.protocol_defs_r243 import ClientProt, ServerProt
from tests.fixtures import DUMPS, loaded_dumps, offline_music, packed_database
from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE

OPEN = bytes.fromhex("12 ab 23 45 01 89 7f")
MASK = 0x89ABCDEF12345678
FLAGS = bytes.fromhex("56 78 12 34 01 03 89 01 45 23 56 04 ef cd ab 89")


class PartySelectionPackets(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        from api.player_output.dialogs import register_dialog_packets
        from engine.packet_handler_registry import PacketHandlerRegistry

        self.server._players = {}
        self.server.packet_registry = self.inputs.packet_registry = PacketHandlerRegistry()
        register_dialog_packets(self.bus, self.server.packet_registry)
        self.parties = toa_party.PartyHandlers(self.bus, self.server)
        self.player.logged_in = True

    def pause(self, sub, *, group=774, child=1, player=None):
        (opcode, _), payload = client_encoders.resume_pause_button(group << 16 | child, sub)
        self.inputs._handle_client_packet(player or self.player, opcode, payload)

    def online(self, name):
        player, _ = self.new_player(name)
        player.logged_in = True
        player.stats = init_stats()
        player.player_index = len(self.server._players) + 1
        self.server._players[player.player_index] = player
        return player

    def test_second_server_cannot_claim_party_input_or_logout_for_the_same_name(self):
        leader = self.online("leader")
        self.parties.on_obelisk_click(leader)
        other_bus = EventBus()
        other_leader, _ = self.new_player("leader")
        other_leader.logged_in = True
        other = toa_party.PartyHandlers(other_bus, SimpleNamespace(_players={1: other_leader}))
        self.pause(1, group=772, player=leader)
        party = self.parties.get_party("leader")
        self.assertIsNotNone(party)
        self.assertIsNone(other.get_party("leader"))
        self.assertEqual(leader.varps.get_varp(toa_party.VARP_MYCONTROLLER), party.id)
        self.assertNotEqual(other_leader.varps.get_varp(toa_party.VARP_MYCONTROLLER), party.id)
        second = other.create_party(other_leader)
        self.assertEqual(second.id, party.id)
        other_bus.publish_unbound("session_logout", session=other_leader)
        self.assertIsNone(other.get_party("leader"))
        self.assertIs(self.parties.get_party("leader"), party)

    def test_list_uses_rendered_parties_and_details_keep_tab_only_while_open(self):
        first = self.parties.create_party(self.online("first"))
        second = self.parties.create_party(self.online("second"))
        self.parties.on_obelisk_click(self.player)
        self.parties.disband_party(first)
        self.pause(0, group=772, child=16)
        self.assertEqual(self.player.open_modal_ifaces, [772])
        self.pause(0, group=772)
        self.pause(0, group=772, child=16)
        self.assertIs(self.player.main_modal_data.party, second)
        self.pause(10)
        self.pause(1)
        self.assertEqual(self.player.main_modal_data.tab, 2)
        self.pause(0)
        self.assertEqual(self.player.open_modal_ifaces, [772])
        self.pause(0, group=772, child=16)
        self.assertEqual(self.player.main_modal_data.tab, 0)
        self.parties.disband_party(second)
        self.pause(4)
        self.assertFalse(second.applicants)
        self.assertEqual(self.player.open_modal_ifaces, [772])

    def test_apply_withdraw_decline_accept_and_leave(self):
        party = self.parties.create_party(self.player)
        guest = self.online("Guest")
        self.parties.open_party_details(guest, party)
        self.pause(4, player=guest)
        self.assertEqual(party.applicants, ["guest"])
        self.pause(4, player=guest)
        self.assertEqual(party.applicants, [])
        self.pause(4, player=guest)
        self.parties.on_obelisk_click(self.player)
        self.pause(44)
        self.assertEqual(party.applicants, [])
        self.assertEqual(guest.main_modal_data.role, 0)
        self.pause(4, player=guest)
        self.pause(1)
        self.pause(36)
        self.assertIs(self.parties.get_party("guest"), party)
        self.assertEqual(guest.main_modal_data.role, 1)
        self.pause(4, player=guest)
        self.assertEqual(guest.open_modal_ifaces, [772])
        self.assertIsNone(self.parties.get_party("guest"))

    def test_accept_rechecks_capacity_and_raid_start_before_joining(self):
        party = self.parties.create_party(self.player)
        guest = self.online("guest")
        self.parties.open_party_details(guest, party)
        self.pause(4, player=guest)
        self.parties.on_obelisk_click(self.player)
        party.entered = True
        self.pause(36)
        self.assertIsNone(self.parties.get_party("guest"))
        self.assertEqual(party.applicants, ["guest"])
        party.entered = False
        party.members.extend(f"member{i}" for i in range(toa_party.MAX_PARTY - 1))
        self.pause(36)
        self.assertIsNone(self.parties.get_party("guest"))
        self.assertEqual(party.applicants, ["guest"])
        party.members.pop()
        guest.ui.clear_events(774)
        self.pause(36)
        self.assertIs(self.parties.get_party("guest"), party)
        self.assertNotIn(774, guest.ui.events)

    def test_accept_does_not_replace_an_applicants_new_panel(self):
        party = self.parties.create_party(self.player)
        guest = self.online("Guest")
        self.parties.open_party_details(guest, party)
        self.pause(4, player=guest)
        self.parties.on_obelisk_click(self.player)
        replacement = object()
        ui_api.if_open_main_modal(guest, 212, data=replacement)
        self.pause(36)
        self.assertIs(self.parties.get_party("guest"), party)
        self.assertEqual(guest.open_modal_ifaces, [212])
        self.assertIs(guest.main_modal_data, replacement)

    def test_leader_reorders_kicks_and_edits_own_invocations(self):
        party = self.parties.create_party(self.player)
        for name in ("first", "second"):
            self.assertTrue(self.parties.join_party(self.online(name), party))
        self.parties.on_obelisk_click(self.player)
        self.pause(29)
        self.assertEqual(party.members[1:], ["second", "first"])
        self.pause(22)
        self.assertEqual(party.members[1:], ["first", "second"])
        self.pause(13)
        self.assertEqual(party.members, [party.leader, "second"])
        self.assertIsNone(self.parties.get_party("first"))
        self.pause(52)
        self.assertEqual(party.raid_level, 5)
        self.button((774, 98), 1, 0)
        self.pause(7)
        self.pause(5)
        self.assertEqual(party.raid_level, 0)
        self.pause(6)
        self.assertEqual(party.raid_level, 5)
        self.pause(12)
        self.assertFalse(self.player.open_modal_ifaces)
        self.assertIsNone(self.parties.get_party("second"))

    def test_role_change_requires_refresh_before_reinterpreting_action(self):
        party = self.parties.create_party(self.online("leader"))
        self.parties.open_party_details(self.player, party)
        self.assertTrue(self.parties.join_party(self.player, party))
        self.pause(4)
        self.assertIs(self.parties.get_party(self.player.username), party)
        self.assertEqual(self.player.main_modal_data.role, 1)

    def test_walk_clears_view_and_logout_ends_membership(self):
        self.player.hp = 10
        self.player.combat = CombatState()
        self.player.player_index = 1
        self.player.player_info_state = PlayerInfoState(1)
        party = self.parties.create_party(self.player)
        self.parties.on_obelisk_click(self.player)
        self.packet(encode_game_click(MoveGameClick(3223, 3218, 0)))
        self.assertIsNone(self.player.main_modal_data)
        self.pause(4)
        self.assertIs(self.parties.get_party(self.player.username), party)
        self.parties.on_obelisk_click(self.player)
        logout = PlayerLogoutProcess({1: self.player}, Mock(), bus=self.bus)
        logout.queue_logout(self.player)
        self.assertIsNone(self.player.main_modal_data)
        self.assertNotIn(774, self.player.ui.events)
        logout.process()
        self.assertIsNone(self.parties.get_party(self.player.username))

    def test_leader_cannot_edit_own_party_from_another_partys_panel(self):
        own = self.parties.create_party(self.player)
        other = toa_party.ToaParty(100, "other")
        self.parties._parties[other.id] = other
        other.invocations = [4, 0, 0]
        own.members.extend(["second", "third"])
        own.applicants.append("guest")
        for sub in (5, 6, 7, 52, 13, 29, 36, 44, 12):
            with self.subTest(sub=sub):
                own.invocations = [1, 0, 0]
                self.player.varps.set_varbit(toa_party.VB_PRESET_SELECTED, 1)
                preset = refs.TOA_INVOCATION_PRESETS[0]
                self.player.varps.set_varp(preset[0], 2)
                self.parties.open_party_details(self.player, other)
                panel = self.player.main_modal_data
                self.pause(sub)
                self.assertEqual(own.invocations, [1, 0, 0])
                self.assertEqual(other.invocations, [4, 0, 0])
                self.assertEqual(self.player.varps.get_varp(preset[0]), 2)
                self.assertEqual(own.members, [own.leader, "second", "third"])
                self.assertEqual(own.applicants, ["guest"])
                self.assertIs(self.parties.get_party(self.player.username), own)
                self.assertIs(self.player.main_modal_data, panel)

    def test_changed_member_and_applicant_rows_cannot_target_replacements(self):
        party = self.parties.create_party(self.player)
        for sub in (13, 21, 29, 36, 44):
            with self.subTest(sub=sub):
                party.members = [party.leader, "first", "second", "third"]
                party.applicants = ["alice", "bob"]
                self.parties.open_party_details(self.player, party)
                party.members.pop(1)
                party.applicants.pop(0)
                self.pause(sub)
                self.assertEqual(party.members, [party.leader, "second", "third"])
                self.assertEqual(party.applicants, ["bob"])

    def test_sort_checks_both_rows_and_unrelated_applications_do_not_block_decline(self):
        party = self.parties.create_party(self.player)
        party.members.extend(["first", "second", "third"])
        party.applicants.append("alice")
        self.parties.on_obelisk_click(self.player)
        party.members.pop(2)
        party.applicants.append("bob")
        self.pause(29)
        self.assertEqual(party.members, [party.leader, "first", "third"])
        self.pause(44)
        self.assertEqual(party.applicants, ["bob"])

    def test_reused_party_id_cannot_redirect_leader_controls(self):
        original = self.parties.create_party(self.player)
        self.parties.on_obelisk_click(self.player)
        replacement = toa_party.ToaParty(original.id, original.leader)
        self.parties._parties[original.id] = replacement
        replacement.invocations = [1, 0, 0]
        self.button((774, 98), 1, 0)
        self.assertEqual(self.player.varps.get_varbit(toa_party.VB_PRESET_SELECTED), 0)
        self.pause(5)
        self.assertEqual(replacement.invocations, [1, 0, 0])
        self.assertEqual(self.player.open_modal_ifaces, [772])

    def test_presets_require_live_grants_and_the_leaders_own_party(self):
        preset = refs.TOA_INVOCATION_PRESETS[4]
        click = (774, 98)
        for reason in ("closed", "revoked", "delayed", "other_party", "member", "replaced"):
            with self.subTest(reason=reason):
                self.player, self.output = self.new_player(reason)
                self.player.logged_in = True
                party = self.parties.create_party(self.player)
                for varp in preset:
                    self.player.varps.set_varp(varp, 1)
                viewed = toa_party.ToaParty(100, "other") if reason == "other_party" else party
                self.parties.open_party_details(self.player, viewed)
                if reason == "closed":
                    self.packet(client_encoders.close_modal())
                elif reason == "revoked":
                    self.player.ui.clear_events(774)
                elif reason == "delayed":
                    delay(self.player, 1)
                elif reason == "member":
                    party.leader = "other"
                elif reason == "replaced":
                    ui_api.if_open_main_modal(self.player, 212)
                before = list(self.player.open_modal_ifaces)
                self.button(click, 1, 0)
                self.button(click, 2, 4)
                self.assertEqual(self.player.open_modal_ifaces, before)
                self.assertEqual(self.player.varps.get_varbit(toa_party.VB_PRESET_SELECTED), 0)
                self.assertEqual([self.player.varps.get_varp(v) for v in preset], [1, 1, 1])

    def test_preset_select_and_clear_use_the_five_granted_rows(self):
        party = self.parties.create_party(self.player)
        preset = refs.TOA_INVOCATION_PRESETS[4]
        for varp in preset:
            self.player.varps.set_varp(varp, 1)
        click = (774, 98)
        self.parties.open_party_details(self.player, party)
        for op, slot in ((3, 0), (1, -1), (1, 5)):
            self.button(click, op, slot)
        self.assertEqual(self.player.varps.get_varbit(toa_party.VB_PRESET_SELECTED), 0)
        self.button(click, 1, 0)
        self.assertEqual(self.player.varps.get_varbit(toa_party.VB_PRESET_SELECTED), 1)
        self.button(click, 2, 4)
        self.assertEqual([self.player.varps.get_varp(v) for v in preset], [0, 0, 0])
        self.assertEqual(self.player.open_modal_ifaces, [774])

    def test_delayed_party_controls_remain_available_after_delay(self):
        name = self.player.username.lower()
        self.parties.on_obelisk_click(self.player)
        for group, sub in ((772, 1), (774, 4)):
            with self.subTest(group=group):
                party = self.parties.get_party(name)
                packet = client_encoders.resume_pause_button(group << 16 | 1, sub)
                delay(self.player, 1)
                self.packet(packet)
                self.assertEqual(self.player.open_modal_ifaces, [group])
                self.assertIs(self.parties.get_party(name), party)
                process_queues(self.player)
                self.packet(packet)
                self.assertIsNot(self.parties.get_party(name), party)

    def test_party_actions_require_the_current_granted_modal(self):
        name = self.player.username.lower()
        create = client_encoders.resume_pause_button(772 << 16 | 1, 1)
        disband = client_encoders.resume_pause_button(774 << 16 | 1, 4)
        self.packet(create)
        self.assertIsNone(self.parties.get_party(name))
        self.parties.on_obelisk_click(self.player)
        self.player.ui.clear_events(772)
        self.packet(create)
        self.assertIsNone(self.parties.get_party(name))
        self.parties.on_obelisk_click(self.player)
        self.packet(create)
        self.assertEqual(self.player.open_modal_ifaces, [774])
        party = self.parties.get_party(name)
        self.assertIsNotNone(party)
        self.packet(client_encoders.close_modal())
        self.packet(disband)
        self.assertIs(self.parties.get_party(name), party)
        self.parties.on_obelisk_click(self.player)
        self.packet(disband)
        self.assertIsNone(self.parties.get_party(name))


class FairyRingPackets(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        self.player.logged_in = True
        self.player.hp = 10
        self.player.combat = CombatState()
        self.player.player_index = 1
        self.player.player_info_state = PlayerInfoState(1)
        self.player.ui.set_top_level(161)
        self.player.ui.bus = self.bus
        fairy_ring.FairyRingScript().startup(self.bus, self.server)

    def configure(self, hub=29495):
        self.assertTrue(self.bus.publish("loc_op2", hub, session=self.player, tick=1))
        self.assertEqual(self.player.open_modal_ifaces, [398, 381])

    def test_either_panel_ends_search_once_and_invalidates_both_panels(self):
        for target, remaining in ((ui_api.SIDEMODAL, [398]), (ui_api.MAINMODAL, [])):
            with self.subTest(target=target):
                self.configure()
                self.output.clear()
                ui_api.if_close_sub(self.player, target)
                self.assertEqual(self.player.open_modal_ifaces, remaining)
                self.assertEqual(self.output.count(run_client_script(101, 28)), 1)
                self.button((398, 19), 1)
                self.button((381, 14), 1)
                self.button((381, 15), 1)
                self.button((398, 26), 1)
                self.assertEqual(fairy_ring._current_code(self.player), "AIP")
                self.assertEqual(self.player.varps.get_varbit(20240), 0)
                self.assertFalse(is_delayed(self.player))
                self.packet(client_encoders.close_modal())
                self.assertEqual(self.output.count(run_client_script(101, 28)), 1)

    def test_replacement_without_bus_and_logout(self):
        self.configure()
        self.player.ui.bus = None
        self.output.clear()
        ui_api.if_open_main(self.player, 100)
        self.assertEqual(self.output.count(run_client_script(101, 28)), 1)
        self.configure()
        self.output.clear()
        PlayerLogoutProcess({}, Mock(), bus=self.bus).queue_logout(self.player)
        self.assertFalse(self.output)
        self.assertFalse(self.player.open_modal_ifaces)

    def test_closed_dial_and_log_cannot_change_the_selection(self):
        self.button((398, 19), 2, 0)
        self.button((398, 19), 1)
        self.button((381, 14), 1)
        self.button((381, 15), 1)
        self.button((398, 26), 1)
        self.assertEqual(fairy_ring._current_code(self.player), "AIP")
        self.assertEqual(self.player.varps.get_varbit(20240), 0)
        self.assertFalse(self.output)

    def test_rotors_require_the_first_static_operation_and_live_pair(self):
        self.configure()
        for op, sub in ((2, -1), (1, 0)):
            with self.subTest(op=op, sub=sub):
                self.button((398, 19), op, sub)
                self.assertEqual(self.player.varps.get_varbit(3985), 0)
        for child, code in enumerate(("DIP", "AIP", "ALP", "AIP", "AIS", "AIP"), 19):
            self.button((398, child), 1)
            self.assertEqual(fairy_ring._current_code(self.player), code)
        ui_api.if_close_sub(self.player, ui_api.SIDEMODAL)
        self.button((398, 19), 1)
        self.assertEqual(fairy_ring._current_code(self.player), "AIP")

    def test_log_order_favourites_and_reopen(self):
        self.configure(29560)
        label = interface_output.set_text(381, 14, "<br>Asgarnia: Mudskipper Point")
        self.assertLess(self.output.index(label), next(i for i, (packet, _) in enumerate(self.output)
                                                      if packet == ServerProt.IF_OPENSUB))
        get = self.player.varps.get_varbit
        self.button((381, 14), 2)
        self.button((381, 15), 1)
        self.assertEqual((get(20240), get(20241)), (67, 0))
        self.button((381, 17), 1)
        self.assertEqual(get(20241), 66)
        self.button((381, 141), 1)
        self.assertEqual(fairy_ring._current_code(self.player), "AIQ")
        self.button((381, 141), 2)
        self.assertEqual((get(20240), get(20241), get(20239)), (66, 0, 1))
        self.assertNotIn(run_client_script(101, 28), self.output)
        self.packet(client_encoders.close_modal())
        self.assertIn(run_client_script(101, 28), self.output)
        self.configure()
        self.assertEqual(fairy_ring._current_code(self.player), "AIP")
        self.button((381, 141), 1)
        self.assertEqual(fairy_ring._current_code(self.player), "AIR")
        self.button((381, 161), 1)
        self.assertEqual((get(20240), get(20239)), (0, 0))

    def test_invalid_log_actions_and_stale_confirmation(self):
        self.configure()
        self.button((381, 14), 1)
        for component, op, sub in (((381, 16), 3, -1), ((381, 17), 2, -1),
                                   ((381, 17), 1, 0), ((398, 26), 2, -1), ((398, 26), 1, 0)):
            self.button(component, op, sub)
        delay(self.player, 1)
        self.button((381, 16), 1)
        self.button((381, 15), 1)
        self.button((398, 26), 1)
        delay(self.player, 0)
        self.assertEqual(self.player.open_modal_ifaces, [398, 381])
        ui_api.if_open_main_side_pair(self.player, 84, 85)
        self.assertEqual(self.output.count(run_client_script(101, 28)), 1)
        self.button((381, 16), 1)
        self.button((381, 15), 1)
        self.button((398, 26), 1)
        self.assertEqual(self.player.open_modal_ifaces, [84, 85])
        self.assertEqual(fairy_ring._current_code(self.player), "AIQ")
        self.assertEqual(self.player.varps.get_varbit(20240), 0)
        self.assertFalse(getattr(self.player, "_action_queue", None))

    def test_confirmation_moves_once_then_last_destination_reuses_travel(self):
        self.configure()
        move_gameframe(self.player, 548)
        self.button((381, 14), 1)
        self.button((398, 26), 1)
        self.assertFalse(self.player.open_modal_ifaces)
        self.assertTrue(is_delayed(self.player))
        self.assertEqual(self.output.count(run_client_script(101, 28)), 1)
        self.button((398, 26), 1)
        self.bus.publish("loc_op1", 29495, session=self.player)
        self.assertEqual(len(self.player._action_queue), 1)
        for _ in range(2):
            process_queues(self.player)
            self.assertEqual(self.player.varps.get_varbit(20250), 0)
        process_queues(self.player)
        self.assertEqual((self.player.cur_x, self.player.cur_z), (2996, 3114))
        self.assertEqual(self.player.player_info_state.pending_seq, (3266, 0))
        self.assertEqual(self.player.varps.get_varbit(5374), 3)
        self.assertEqual(self.player.varps.get_varbit(20250), 1)
        self.assertFalse(self.player._action_queue)
        self.player.cur_x = 3200
        self.bus.publish("loc_op3", 29560, session=self.player)
        for _ in range(3):
            process_queues(self.player)
        self.assertEqual(self.player.cur_x, 2996)

    def test_walk_interrupts_selection_and_late_confirm_cannot_cancel_the_route(self):
        self.configure()
        self.button((381, 14), 1)
        self.packet(encode_game_click(MoveGameClick(3223, 3218, 0)))
        self.assertFalse(self.player.open_modal_ifaces)
        self.assertIn(run_client_script(101, 28), self.output)
        self.button((398, 26), 1)
        self.assertEqual(self.player.target_x, 3223)
        self.assertFalse(is_delayed(self.player))

    def test_unknown_combination_and_empty_favourites_do_not_start_travel(self):
        self.configure()
        self.button((381, 141), 1)
        self.button((381, 141), 2)
        self.button((381, 161), 1)
        self.button((398, 26), 1)
        self.assertEqual(self.player.open_modal_ifaces, [398, 381])
        self.assertFalse(is_delayed(self.player))
        self.assertEqual(self.player.varps.get_varbit(20250), 0)

    def test_full_favourites_use_the_icon_after_the_scrollbar(self):
        self.configure()
        for child in (14, 16, 22, 24, 26, 30, 34, 36, 38, 40):
            self.button((381, child), 2)
        get = self.player.varps.get_varbit
        self.assertEqual(get(20239), 1023)
        before = [get(var) for var in range(20240, 20250)]
        self.button((381, 42), 2)
        self.button((381, 166), 1)
        self.assertEqual([get(var) for var in range(20240, 20250)], before)
        self.button((381, 167), 1)
        self.assertEqual([get(var) for var in range(20240, 20250)], before[:5] + before[6:] + [0])

    def test_death_during_departure_prevents_arrival_and_history_update(self):
        self.bus.publish("loc_op1", 29495, session=self.player)
        self.assertTrue(is_delayed(self.player))
        self.player.hp = 0
        self.player.combat.dying_ticks = 1
        for _ in range(3):
            process_queues(self.player)
        self.assertEqual((self.player.cur_x, self.player.cur_z), (3222, 3218))
        self.assertEqual(self.player.varps.get_varbit(20250), 0)
        self.assertFalse(self.player._action_queue)

    def test_logout_cancels_pending_travel_and_rejects_late_input(self):
        self.configure()
        self.button((381, 14), 1)
        self.button((398, 26), 1)
        PlayerLogoutProcess({}, Mock(), bus=self.bus).queue_logout(self.player)
        before = self.player.cur_x, self.player.cur_z
        self.button((398, 26), 1)
        for _ in range(5):
            process_queues(self.player)
        self.assertEqual((self.player.cur_x, self.player.cur_z), before)
        self.assertEqual(self.player.varps.get_varbit(20250), 0)
        self.assertFalse(self.player._action_queue)


class LogoutPackets(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        player = self.player
        player.logged_in = player.fully_ready = True
        player.player_index = 1
        player.combat = CombatState()
        player.ui.set_top_level(161)
        self.players = {1: player}
        self.registry = Mock()
        self.saver = Mock()
        self.logout = PlayerLogoutProcess(self.players, self.registry, self.saver, self.bus)
        self.server.logout_process = self.inputs.logout_process = self.logout
        self.server.dumps_loader = self.loader
        self.server.tick = 25
        LogoutTabPlugin().startup(self.bus, self.server)
        ui_api.if_open_overlay(player, 182, (161, 86))
        self.output.clear()

    def test_closed_switcher_cannot_log_out(self):
        self.button((69, 25), 1)
        self.assertTrue(self.player.logged_in)
        self.assertFalse(self.output)

    def test_open_requires_static_first_operation(self):
        for op, slot in ((2, 0), (2, -1), (1, 0)):
            with self.subTest(op=op, slot=slot):
                self.button((182, 3), op, slot)
                self.assertFalse(self.output)
        self.button((182, 3), 1)
        self.assertEqual(self.player.open_modal_ifaces, [None, 69])

    def test_only_standalone_switcher_can_close_or_log_out(self):
        player = self.player
        self.button((182, 3), 1)
        for child in (5, 25):
            for op, slot in ((2, -1), (1, 0)):
                with self.subTest(child=child, op=op, slot=slot):
                    self.button((69, child), op, slot)
                    self.assertTrue(player.logged_in)
                    self.assertEqual(player.open_modal_ifaces, [None, 69])
        self.button((69, 5), 1)
        self.assertEqual(player.open_modal_ifaces, [])
        for mounted in ([69], [12, 69], [None, 370], [12, 15]):
            with self.subTest(mounted=mounted):
                ui_api.if_open_side(player, 69)
                if len(mounted) == 1:
                    ui_api.if_open_main(player, 69)
                elif mounted[0] is None:
                    ui_api.if_open_side(player, mounted[1])
                else:
                    ui_api.if_open_main_side_pair(player, *mounted)
                self.output.clear()
                self.button((69, 5), 1)
                self.button((69, 25), 1)
                self.assertFalse(self.output)
                self.assertTrue(player.logged_in)
                self.assertEqual(player.open_modal_ifaces, mounted)

    def test_welcome_replay_native_moves_and_replaced_tab(self):
        player = self.player
        player.login_display = LoginDisplay.WEB
        welcome_screen.show_welcome_screen(player)
        self.assertTrue(welcome_screen.play(player, welcome_screen.PLAY, 1, -1))
        for frame in (548, 164, 161):
            self.button((182, 3), 1)
            source = ui_api.translate_target(player, *ui_api.SIDEMODAL)
            move_gameframe(player, frame)
            target = ui_api.translate_target(player, *ui_api.SIDEMODAL)
            self.assertIn(interface_output.move_sub(*source, *target), self.output)
            self.button((69, 5), 1)
            self.assertEqual(self.output[-1], interface_output.close_sub(*target))
        ui_api.if_open_overlay(player, 320, (161, 86))
        self.output.clear()
        for child in (3, 8):
            self.button((182, child), 1)
        self.assertTrue(player.logged_in)
        self.assertFalse(self.output)

    def test_tab_logout(self):
        self.check_logout((182, 8))

    def test_switcher_logout(self):
        self.button((182, 3), 1)
        self.check_logout((69, 25))

    def check_logout(self, component):
        player = self.player
        player.combat.last_combat = 10
        self.output.clear()
        self.button(component, 1)
        self.assertTrue(player.logged_in)
        self.assertEqual([packet for packet, _ in self.output], [ServerProt.MESSAGE_GAME])
        self.output.clear()
        self.server.tick = 26
        self.button(component, 2)
        self.button(component, 1, 0)
        self.assertFalse(self.output)
        (opcode, _), payload = client_encoders.if_buttonx(component[0] << 16 | component[1], 1)
        player.incoming_packets = deque([(opcode, payload)] * 2)
        self.inputs.process(player)
        self.assertFalse(player.logged_in)
        self.assertFalse(player.incoming_packets)
        self.assertEqual(self.output, [(ServerProt.LOGOUT, b"")])
        self.logout.process()
        self.logout.queue_logout(player, reason="empty_read")
        self.logout.process()
        self.saver.save.assert_called_once_with(player)
        self.registry.unregister.assert_called_once_with(1)
        player.writer.close.assert_called_once()
        self.assertFalse(self.players)


class MusicPackets(BankPacketTestCase):
    @classmethod
    def setUpClass(cls):
        cls.tracks = (MusicDefs(DUMPS).load(packed_database(TEST_CACHE))
                      if TEST_CACHE else offline_music())

    def setUp(self):
        super().setUp()
        self.server.music = MusicSystem(self.tracks, {12850: [3]})
        MusicPlugin().startup(self.bus, self.server)
        player = self.player
        player.logged_in = True
        player.ui.bus = self.bus
        player.ui.set_top_level(161)
        player.music_mode = 2
        player.varps.set_varp(3796, 100)
        player.varps.set_varp(168, 50)
        ui_api.if_open_overlay(player, 239, (161, 89))

    def test_modes_require_mounted_static_action(self):
        player = self.player
        for op, slot in ((2, 0), (2, -1), (1, 0)):
            with self.subTest(op=op, slot=slot):
                player.music_mode = 2
                self.button((239, 15), op, slot)
                self.assertEqual(player.music_mode, 2)
        self.button((239, 15), 1)
        self.assertEqual(player.music_mode, 1)
        self.assertEqual(player.varps.get_varp(18), 1)
        ui_api.if_open_overlay(player, 320, (161, 89))
        self.button((239, 16), 1)
        self.assertEqual(player.music_mode, 1)

    @unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
    def test_jukebox_matches_packed_music_table_and_midi_archives(self):
        from api.cache.cache_store import ArchiveIndex, CacheStore
        from api.cache.db_repository import DbRepository

        cache = CacheStore(TEST_CACHE)
        self.addCleanup(cache.close)
        db = DbRepository(cache)
        midi = ArchiveIndex.parse(cache, 6).group_file_ids
        rows = [(row.id, db.require_scalar(row, 4, 11)) for row in db.get_rows(44)
                if not db.require_scalar(row, 9, 1)]
        self.assertEqual([(track.dbrow_id, track.midi_id) for track in self.tracks.jukebox], rows)
        self.assertTrue(all(track_id in midi for _, track_id in rows))

    def test_play_uses_visible_cache_index_and_live_grant(self):
        player = self.player
        self.assertEqual(len(self.tracks.jukebox), 868)
        for op, slot in ((2, 810), (1, -1), (1, 868)):
            with self.subTest(op=op, slot=slot):
                self.button((239, 11), op, slot)
                self.assertIsNone(player.music_track)
        self.button((239, 11), 1, 810)
        self.assertEqual(player.music_track.display_name, "All Aboard")
        self.assertEqual(player.varps.get_varp(3883), 7073)
        player.ui.set_events(239, 11, 1, 1, 0)
        self.button((239, 11), 1, 1)
        self.assertEqual(player.music_track.dbrow_id, 7073)
        self.button((239, 11), 1, 3)
        self.assertEqual(player.music_track.midi_id, 177)
        self.assertEqual(player.varps.get_varp(3883), 2513)
        self.assertEqual(sum(packet == ServerProt.MIDI_SONG_V2 for packet, _ in self.output), 2)

    def test_area_manual_selection_and_playlist_preference(self):
        player = self.player
        for keep in (0, 1):
            with self.subTest(keep=keep):
                player.varps.set_varbit(19731, 2)
                player.varps.set_varbit(19736, keep)
                player.varps.set_varbit(19737, keep)
                self.button((239, 14), 1)
                self.assertEqual(player.varps.get_varbit(19731), 2 if keep else 0)
                self.server.music.tick(player)
                self.assertEqual(player.music_track.midi_id, 177)
                self.button((239, 17), 1)
                self.assertEqual(player.music_track.midi_id, 177)
                self.button((239, 11), 1, 1)
                self.assertEqual(player.music_mode, 1 if keep else 2)
                self.assertEqual(player.music_track.midi_id, 363)
                self.server.music.stop(player)

    def test_shuffle_skip_mute_and_completion(self):
        player = self.player
        music = self.server.music
        self.button((239, 11), 1, 3)
        self.button((239, 17), 1)
        self.assertEqual(player.music_track.midi_id, 177)
        self.button((239, 15), 1)
        for key in (168, 3796):
            with self.subTest(key=key):
                player.varps.set_varp(key, 0)
                self.button((239, 17), 1)
                music.tick(player)
                self.assertEqual(player.music_track.midi_id, 177)
                self.assertEqual(player.music_ticks, 0)
                player.varps.set_varp(key, 50)
        self.button((239, 17), 1)
        self.assertNotEqual(player.music_track.midi_id, 177)
        player.music_ticks = player.music_track.duration
        music.tick(player)
        self.assertIsNone(player.music_track)
        music.tick(player)
        self.assertIsNotNone(player.music_track)
        self.button((239, 16), 1)
        player.music_ticks = player.music_track.duration
        music.tick(player)
        music.tick(player)
        self.assertIsNone(player.music_track)

    def test_settings_and_json_restore_one_mode_without_a_stale_track(self):
        player = self.player
        self.server.dumps_loader = self.loader
        SettingsPlugin().startup(self.bus, self.server)
        ui_api.if_open_overlay(player, 116, (161, 87))
        self.button((116, 32), 1)
        self.button((134, 24), 1, 1)
        self.button((134, 20), 1, 7)
        self.button((134, 29), 1, 5)
        self.assertEqual((player.music_mode, player.varps.get_varp(18)), (1, 1))
        self.button((239, 11), 1, 810)
        repository = CharacterRepository(self.enterContext(TemporaryDirectory()))
        self.assertTrue(AccountSavingService(repository).save(player))
        saved = repository.load(player.username)
        self.assertEqual(saved["music_mode"], 1)
        self.assertNotIn(3883, saved["varps"])
        saved["varps"].update({18: 2, 3883: 7073})
        restored, _ = self.new_player(player.username)
        CharacterApplier().apply(restored, saved, varps=False)
        self.login(restored)
        CharacterApplier().apply_varps(restored, saved)
        self.assertEqual((restored.music_mode, restored.varps.get_varp(18)), (1, 1))
        self.assertEqual(restored.varps.get_varp(3883), 0)

    def login(self, player):
        player.ui = InterfaceState(self.bus)
        player._gameframe = GameframeLoader()
        player.packet_writer.byte_offset = 0
        player.stats = init_stats()
        player.hp = 10
        player.combat = CombatState()
        send_login_packets(player, self.bus)

    def test_one_grant_on_login_and_welcome_survives_moves_and_spyglass(self):
        player = self.player
        self.output.clear()
        self.login(player)
        grant = (ServerProt.IF_SETEVENTS_V2, interface_codecs.set_events(239, 11, 0, 867, 31 << 32))
        self.assertEqual(self.output.count(grant), 1)
        player.login_display = LoginDisplay.WEB
        welcome_screen.show_welcome_screen(player)
        self.output.clear()
        self.assertTrue(welcome_screen.play(player, welcome_screen.PLAY, 1, -1))
        self.assertEqual(self.output.count(grant), 1)
        for frame in (548, 164, 161):
            move_gameframe(player, frame)
            spy._close_cutscene_tabs(player)
            self.assertTrue(player.ui.contains_overlay(239))
            spy._reopen_all_tabs(player)
            self.assertTrue(player.ui.has_event(239, 11, 867, IfEvent.Op1))
        self.button((239, 11), 1, 3)
        self.assertEqual(player.music_track.midi_id, 177)
        PlayerLogoutProcess({}, Mock(), None, self.bus).queue_logout(player)
        self.button((239, 11), 1, 1)
        self.assertEqual(player.music_track.midi_id, 177)


class SettingsSidePackets(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        self.server.dumps_loader = self.loader
        SettingsPlugin().startup(self.bus, self.server)
        player = self.player
        player.logged_in = True
        player.ui.bus = self.bus
        player.ui.set_top_level(161)
        ui_api.if_open_overlay(player, 116, (161, 87))
        self.output.clear()

    def open_search(self, frame):
        self.player.ui.bus = None
        move_gameframe(self.player, frame)
        self.button((116, 32), 1)
        self.output.clear()
        self.button((134, 11), 1)
        self.button((134, 11), 1)
        self.assertEqual(self.output.count(run_client_script(2157)), 1)
        self.check_search(1)
        self.output.clear()

    def check_search(self, expected):
        for bit in (16073, 16074):
            self.assertEqual(self.player.varps.get_varbit(bit), expected)

    def test_search_ends_once_on_close_replacement_and_escape(self):
        for frame, target in ((548, ui_api.MAINMODAL), (161, ui_api.FLOATER)):
            for action in ("direct", "replace", "escape", "reopen", "category"):
                with self.subTest(frame=frame, action=action):
                    self.open_search(frame)
                    if action == "direct":
                        ui_api.if_close_sub(self.player, target)
                    elif action == "replace":
                        if frame == 548:
                            ui_api.if_open_main(self.player, 100)
                        else:
                            ui_api.if_open_overlay(self.player, 860)
                    elif action == "escape":
                        self.packet(client_encoders.close_modal())
                    elif action == "reopen":
                        self.button((116, 32), 1)
                    else:
                        self.button((134, 24), 1, 3)
                    self.check_search(0)
                    self.packet(client_encoders.close_modal())
                    self.button((134, 11), 1)
                    self.check_search(0)
                    self.assertEqual(self.output.count(run_client_script(2158)), 1)
                    self.assertNotIn(134, self.player.ui.events)

    def test_cache_keyboard_onload_main_and_floater(self):
        for group in (17, 72, 156, 558, 608, 879, 888, 952, 953):
            for target in (ui_api.MAINMODAL, ui_api.FLOATER):
                with self.subTest(group=group, target=target):
                    self.output.clear()
                    if target == ui_api.MAINMODAL:
                        ui_api.if_open_main_modal(self.player, group)
                    else:
                        ui_api.if_open_floater(self.player, group)
                    self.assertEqual(self.player.ui.keyboard_owners, {group})
                    ui_api.if_close_sub(self.player, target)
                    ui_api.if_close_sub(self.player, target)
                    self.assertEqual(self.output.count(run_client_script(2158)), 1)
                    self.assertFalse(self.player.ui.keyboard_owners)

    def test_settings_and_main_modal_release_only_the_last_owner(self):
        for first, last in ((ui_api.FLOATER, ui_api.MAINMODAL), (ui_api.MAINMODAL, ui_api.FLOATER)):
            with self.subTest(first=first):
                self.open_search(161)
                ui_api.if_open_main_modal(self.player, 458, keyboard=True)
                self.assertEqual(self.player.ui.keyboard_owners, {134, 458})
                ui_api.if_close_sub(self.player, first)
                self.assertNotIn(run_client_script(2158), self.output)
                ui_api.if_close_sub(self.player, last)
                self.assertEqual(self.output.count(run_client_script(2158)), 1)
                self.assertFalse(self.player.ui.keyboard_owners)

    def test_settings_close_during_quantity_dialog_waits_for_prompt(self):
        self.open_search(161)
        callback = Mock()
        ui_api.count_dialog(self.player, "How many?", callback)
        ui_api.if_close_sub(self.player, ui_api.FLOATER)
        self.assertNotIn(run_client_script(2158), self.output)
        ui_api.resume_input(self.player, "count", 27)
        callback.assert_called_once_with(27)
        self.assertEqual(self.output.count(run_client_script(2158)), 1)
        self.assertFalse(self.player.ui.chat_restore_pending)

    def test_reopen_after_frame_change_leaves_only_one_settings_panel(self):
        self.open_search(548)
        self.button((116, 40), 1, 2)
        self.assertEqual(self.player.current_toplevel, 161)
        self.button((116, 32), 1)
        self.assertFalse(self.player.open_modal_ifaces)
        self.assertTrue(self.player.ui.contains_modal(134))
        self.check_search(0)
        self.assertEqual(self.output.count(run_client_script(2158)), 1)

    def test_floating_search_logout_clears_flags_silently(self):
        self.open_search(161)
        PlayerLogoutProcess({}, Mock(), bus=self.bus).queue_logout(self.player)
        self.check_search(0)
        self.assertFalse(self.output)

    def test_fixed_search_logout_clears_flags_silently(self):
        self.open_search(548)
        PlayerLogoutProcess({}, Mock(), bus=self.bus).queue_logout(self.player)
        self.check_search(0)
        self.assertFalse(self.output)

    def test_panel_tabs_require_a_mounted_static_action(self):
        player = self.player
        for op, slot in ((2, -1), (1, 0), (2, 0)):
            with self.subTest(op=op, slot=slot):
                player.varps.set_varbit(9683, 0)
                self.button((116, 66), op, slot)
                self.assertEqual(player.varps.get_varbit(9683), 0)
        for child, tab in ((66, 1), (67, 2), (58, 0)):
            self.button((116, child), 1)
            self.assertEqual(player.varps.get_varbit(9683), tab)
        ui_api.if_open_overlay(player, 320, (161, 87))
        self.button((116, 66), 1)
        self.assertEqual(player.varps.get_varbit(9683), 0)

    def test_volume_requires_live_notch_grant(self):
        player = self.player
        self.button((116, 94), 1, 7)
        self.assertEqual(player.varps.get_varp(3796), 35)
        player.ui.set_events(116, 94, 8, 8, 0)
        for op, slot in ((1, -1), (1, 22), (2, 4), (1, 8)):
            with self.subTest(op=op, slot=slot):
                self.button((116, 94), op, slot)
                self.assertEqual(player.varps.get_varp(3796), 35)
        self.button((116, 94), 1, 0)
        self.button((116, 94), 1, 0)
        self.button((116, 96), 1)
        self.assertEqual(player.varps.get_varp(3796), 35)

    def test_slider_releases_require_exact_script_arguments_and_live_grants(self):
        player = self.player
        for child, crc, varp in ((95, 3081216314, 3796), (109, 406545006, 168),
                                 (123, 3225222424, 169), (137, 2493361579, 872)):
            with self.subTest(child=child):
                uid = 116 << 16 | child
                self.packet(client_encoders.if_script_trigger(uid, -1, crc, [67]))
                self.assertEqual(player.varps.get_varp(varp), 67)
                for args in ([], [-1], [101], [0, 1]):
                    self.packet(client_encoders.if_script_trigger(uid, -1, crc, args))
                self.packet(client_encoders.if_script_trigger(uid, 0, crc, [35]))
                self.packet(client_encoders.if_script_trigger(uid, -1, crc + 1, [30]))
                player.ui.set_events(116, child, -1, -1, 0)
                self.packet(client_encoders.if_script_trigger(uid, -1, crc, [25]))
                self.assertEqual(player.varps.get_varp(varp), 67)

    def test_area_volume_respects_temporary_override(self):
        varps = self.player.varps
        varps.set_varp(872, 49)
        varps.set_varp(5588, 1)
        self.packet(client_encoders.if_script_trigger(116 << 16 | 137, -1, 2493361579, [72]))
        self.assertEqual(varps.get_varp(5589), 72)
        self.button((116, 138), 1)
        self.assertEqual(varps.get_varp(5589), 0)
        self.button((116, 138), 1)
        self.assertEqual(varps.get_varp(5589), 72)
        self.assertEqual(varps.get_varp(872), 49)

    def test_all_settings_slider_must_match_the_current_row(self):
        player = self.player
        self.button((116, 32), 1)
        self.button((134, 24), 1, 1)
        uid = 134 << 16 | 20
        self.packet(client_encoders.if_script_trigger(uid, 1, 3416078959, [319, 71]))
        self.assertEqual(player.varps.get_varp(3796), 71)
        self.packet(client_encoders.if_script_trigger(uid, 2, 3416078959, [319, 35]))
        ui_api.if_close_modals(player)
        self.packet(client_encoders.if_script_trigger(uid, 1, 3416078959, [319, 10]))
        self.assertEqual(player.varps.get_varp(3796), 71)

    def test_muted_volume_survives_json_and_login(self):
        player = self.player
        repository = CharacterRepository(self.enterContext(TemporaryDirectory()))
        player.varps.set_varp(3796, 100)
        player._login_varp_baseline = dict(player.varps.varps)
        self.packet(client_encoders.if_script_trigger(116 << 16 | 95, -1, 3081216314, [63]))
        self.button((116, 96), 1)
        self.assertTrue(AccountSavingService(repository).save(player))
        player.varps.reset()
        player.varps.set_varp(3796, 100)
        CharacterApplier().apply_varps(player, repository.load(player.username))
        self.assertEqual(player.varps.get_varp(3796), 0)
        self.button((116, 96), 1)
        self.assertEqual(player.varps.get_varp(3796), 63)

    def test_login_welcome_display_spyglass_and_logout(self):
        player = self.player
        player._gameframe = GameframeLoader()
        player.packet_writer.byte_offset = 0
        player.stats = init_stats()
        player.hp = 10
        player.combat = CombatState()
        send_login_packets(player, self.bus)
        self.assertTrue(player.ui.has_event(116, 95, -1, IfEvent.IfScriptTrigger))
        player.login_display = LoginDisplay.WEB
        welcome_screen.show_welcome_screen(player)
        self.assertTrue(welcome_screen.play(player, welcome_screen.PLAY, 1, -1))
        for slot, frame in ((1, 548), (3, 164), (2, 161)):
            self.button((116, 40), 1, slot)
            self.assertEqual(ui_api.current_toplevel(player), frame)
            spy._close_cutscene_tabs(player)
            volume = player.varps.get_varp(3796)
            self.button((116, 96), 1)
            self.assertEqual(player.varps.get_varp(3796), volume)
            spy._reopen_all_tabs(player)
            self.button((116, 94), 1, slot)
            self.assertEqual(player.varps.get_varp(3796), slot * 5)
        PlayerLogoutProcess({}, Mock(), None, self.bus).queue_logout(player)
        self.packet(client_encoders.if_script_trigger(116 << 16 | 95, -1, 3081216314, [77]))
        self.button((116, 96), 1)
        self.assertEqual(player.varps.get_varp(3796), 10)

    def test_static_toggles_ignore_other_operations_and_slots(self):
        for child, bit in ((43, 6357), (5, 13131), (29, 4180)):
            self.button((116, child), 2)
            self.button((116, child), 1, 0)
            self.assertEqual(self.player.varps.get_varbit(bit), 0)
            self.button((116, child), 1)
            self.assertEqual(self.player.varps.get_varbit(bit), 1)

    def test_all_settings_uses_the_same_priority_limits(self):
        self.button((116, 32), 1)
        self.button((134, 24), 1, 3)
        for row, varp, count in ((3, 1107, 5), (4, 1306, 4)):
            with self.subTest(row=row):
                self.button((134, 20), 1, row)
                self.button((134, 29), 1, count * 3 + 2)
                self.assertEqual(self.player.varps.get_varp(varp), 0)
                self.button((134, 29), 1, (count - 1) * 3 + 2)
                self.assertEqual(self.player.varps.get_varp(varp), count - 1)

    def test_priority_rows_use_one_based_live_grants(self):
        for child, varp, last in ((38, 1107, 5), (39, 1306, 4)):
            with self.subTest(child=child):
                self.button((116, child), 1, last)
                self.assertEqual(self.player.varps.get_varp(varp), last - 1)
                self.player.ui.set_events(116, child, 1, 1, 0)
                for op, slot in ((1, 0), (1, last + 1), (1, 1), (2, 2)):
                    self.button((116, child), op, slot)
                    self.assertEqual(self.player.varps.get_varp(varp), last - 1)


class OrbPackets(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        player = self.player
        player.logged_in = True
        player.ui.bus = self.bus
        player.ui.set_top_level(161)
        self.server.dumps_loader = self.loader
        XpOrbPlugin().startup(self.bus, self.server)
        SettingsPlugin().startup(self.bus, self.server)

    def test_replaced_orbs_ignore_toggle_and_setup(self):
        self.player.ui.open_overlay(895, 161, 33)
        self.button((160, 6), 1)
        self.button((160, 6), 2)
        self.assertEqual(self.player.varps.get_varbit(4702), 0)
        self.assertFalse(self.output)

    def test_stale_setup_buttons_leave_settings_open(self):
        ui_api.if_open_main_modal(self.player, 134)
        self.output.clear()
        for child in (45, 46):
            self.button((137, child), 1)
            self.assertEqual(self.player.open_modal_ifaces, [134])
            self.assertFalse(self.output)

    def test_orb_layouts_validate_operations_and_setup_lifetime(self):
        player = self.player
        for group, xp, run, close in ((160, 6, 28, 45), (895, 4, 26, 46)):
            with self.subTest(group=group):
                player.ui.open_overlay(group, 161, 33)
                self.output.clear()
                self.button((group, xp), 3)
                self.button((group, xp), 2, 0)
                self.button((group, run), 2)
                self.assertFalse(self.output)
                self.button((group, xp), 1)
                self.assertEqual(player.ui.get_overlay_target(122), 161 << 16 | 9)
                self.button((group, xp), 2)
                self.assertEqual(player.open_modal_ifaces, [137])
                self.button((137, close), 2)
                self.button((137, close), 1, 0)
                self.assertEqual(player.open_modal_ifaces, [137])
                self.button((137, close), 1)
                self.assertFalse(player.open_modal_ifaces)
                self.output.clear()
                self.button((137, close), 1)
                self.assertFalse(self.output)
                self.button((group, xp), 1)
                self.assertFalse(player.ui.contains_overlay(122))

    def test_run_controls_follow_mounted_layout_and_logout(self):
        player = self.player
        player.player_info_state = Mock()
        player.running = False
        for group, child, target in ((160, 28, 33), (895, 26, 33), (116, 30, 87)):
            with self.subTest(group=group):
                self.button((group, child), 1)
                self.assertFalse(player.running)
                player.ui.open_overlay(group, 161, target)
                self.button((group, child), 1, 0)
                self.assertFalse(player.running)
                self.button((group, child), 1)
                self.assertEqual(player.varps.get_varp(173), 1)
                player.player_info_state.set_move_speed.assert_called_with(2)
                self.button((group, child), 1)
                self.assertEqual(player.varps.get_varp(173), 0)
                player.player_info_state.set_move_speed.assert_called_with(1)
        self.button((895, 4), 2)
        PlayerLogoutProcess({}, Mock(), None, self.bus).queue_logout(player)
        self.output.clear()
        for component in ((895, 26), (895, 4), (137, 46), (116, 30)):
            self.button(component, 1)
        self.assertFalse(self.output)

    def test_special_orb_routes_each_hand_only_while_mounted(self):
        CombatTabPlugin().startup(self.bus, self.server)
        player = self.player
        player.worn = self.worn
        self.worn[5] = (34719, 1)
        for group, child in ((160, 36), (895, 34), (897, 32), (898, 33)):
            with self.subTest(group=group):
                self.worn[3] = (1215, 1)
                orb = group, child
                self.output.clear()
                self.button(orb, 1)
                player.ui.open_overlay(group, 161, 33)
                self.button(orb, 3)
                self.button(orb, 1, 0)
                self.assertFalse(self.output)
                self.button(orb, 1)
                self.assertEqual(player.varps.get_varp(301), 1)
                self.output.clear()
                self.button(orb, 2)
                self.assertEqual(player.varps.get_varp(301), 1)
                self.assertEqual([prot for prot, _ in self.output], [ServerProt.MESSAGE_GAME, ServerProt.VARP_SMALL])
                self.button(orb, 1)
                self.worn[3] = None
                self.output.clear()
                self.button(orb, 2)
                self.assertFalse(self.output)
                self.button(orb, 1)
                self.assertEqual(player.varps.get_varp(301), 0)
                self.assertEqual(self.output[0][0], ServerProt.MESSAGE_GAME)

    def test_xp_toggle_round_trips_through_json_and_login_defaults(self):
        repository = CharacterRepository(self.enterContext(TemporaryDirectory()))
        saver = AccountSavingService(repository)
        player = self.player
        player.ui.open_overlay(160, 161, 33)
        player.varps.set_varbit(4702, 1)
        baseline = dict(player.varps.varps)
        player._login_varp_baseline = baseline
        for enabled in (False, True):
            with self.subTest(enabled=enabled):
                self.button((160, 6), 1)
                self.assertTrue(saver.save(player))
                saved = repository.load(player.username)
                self.assertEqual(1055 in saved["varps"], not enabled)
                restored, _ = self.new_player(player.username)
                restored.varps.set_varbit(4702, 1)
                CharacterApplier().apply_varps(restored, saved)
                self.bus.publish_unbound("session_engine_login", session=restored, players={})
                self.assertEqual(restored.ui.contains_overlay(122), enabled)

    def test_saved_visibility_welcome_frame_moves_and_spyglass(self):
        player = self.player
        player._gameframe = GameframeLoader()
        player.packet_writer.byte_offset = 0
        player.stats = init_stats()
        player.hp = 10
        player.combat = CombatState()
        send_login_packets(player, self.bus)
        self.assertEqual(player.varps.get_varbit(4702), 1)
        self.assertFalse(player.ui.contains_overlay(122))
        for enabled in (0, 1):
            with self.subTest(enabled=enabled):
                saved = 3 | (enabled << 13)
                CharacterApplier().apply_varps(player, {"varps": {1055: saved}})
                self.bus.publish_unbound("session_engine_login", session=player, players={})
                self.assertEqual(player.varps.get_varp(1055), saved)
                player.login_display = LoginDisplay.WEB
                welcome_screen.show_welcome_screen(player)
                self.output.clear()
                self.assertTrue(welcome_screen.play(player, welcome_screen.PLAY, 1, -1))
                self.assertEqual(self.output.count((ServerProt.IF_OPENSUB,
                                                    interface_codecs.open_sub(122, 161, 9, 1))), enabled)
                for frame, child in ((548, 34), (164, 9), (161, 9)):
                    move_gameframe(player, frame)
                    target = frame << 16 | child if enabled else None
                    self.assertEqual(player.ui.get_overlay_target(122), target)
                    spy._close_cutscene_tabs(player)
                    self.assertFalse(player.ui.contains_overlay(122))
                    spy._reopen_all_tabs(player)
                    self.assertEqual(player.ui.get_overlay_target(122), target)

    def test_replacement_survives_toggle_and_spyglass(self):
        player = self.player
        player.ui.open_overlay(160, 161, 33)
        player.ui.open_overlay(481, 161, 9)
        self.button((160, 6), 1)
        spy._close_cutscene_tabs(player)
        spy._reopen_all_tabs(player)
        self.button((160, 6), 1)
        self.assertEqual(player.ui.get_overlay_target(481), 161 << 16 | 9)


class JournalPackets(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        player = self.player
        player.logged_in = True
        player.ui.bus = self.bus
        player.ui.set_top_level(161)
        player.hp = 10
        player.combat = CombatState()
        self.server.combat_system = SimpleNamespace(equipment=Mock())
        self.server.dumps_loader = self.loader
        SettingsPlugin().startup(self.bus, self.server)
        EmotesPlugin().startup(self.bus, self.server)
        HeldOpScript().startup(self.bus, self.server)
        PrayerTabScript().startup(self.bus, self.server)
        SpellbookFilterPlugin().startup(self.bus, self.server)
        player._gameframe = GameframeLoader()
        player.packet_writer.byte_offset = 0
        player.stats = init_stats()
        JournalTabPlugin().startup(self.bus, self.server)
        send_login_packets(player, self.bus)
        self.assertEqual(player.ui.get_overlay_target(629), 161 << 16 | 78)
        self.assertEqual(player.ui.get_overlay_target(399), 629 << 16 | 43)
        self.output.clear()

    def test_tasks_replace_nested_quests(self):
        self.button((629, 18), 1)
        self.assertEqual(self.player.varps.get_varbit(8168), 2)
        self.assertEqual(self.player.ui.get_overlay_target(259), 629 << 16 | 43)
        self.assertFalse(self.player.ui.contains_overlay(399))

    def test_summary_scripts_navigation_and_stale_input(self):
        self.button((629, 2), 1)
        self.assertEqual([prot for prot, _ in self.output], [
            ServerProt.IF_CLOSESUB, ServerProt.VARP_SMALL, ServerProt.IF_OPENSUB,
            ServerProt.RUNCLIENTSCRIPT, ServerProt.RUNCLIENTSCRIPT, ServerProt.IF_SETEVENTS_V2,
        ])
        self.assertEqual(self.player.ui.get_overlay_target(712), 629 << 16 | 43)
        self.output.clear()
        for child, op, slot in ((2, 2, -1), (10, 1, 0), (18, 3, -1)):
            with self.subTest(child=child):
                self.button((629, child), op, slot)
                self.assertFalse(self.output)
        self.button((712, 3), 1, 5)
        self.assertFalse(self.output)
        self.button((712, 3), 1, 4)
        self.button((712, 3), 1, 3)
        self.assertTrue(self.player.ui.contains_overlay(259))
        self.assertNotIn(712, self.player.ui.events)
        self.button((629, 2), 1)
        self.button((712, 3), 1, 3)
        self.assertTrue(self.player.ui.has_event(399, 7, 214, IfEvent.Op5))

    def test_welcome_replays_current_page_and_logout_invalidates_it(self):
        player = self.player
        self.button((629, 18), 1)
        player.login_display = LoginDisplay.WEB
        welcome_screen.show_welcome_screen(player)
        self.output.clear()
        self.assertTrue(welcome_screen.play(player, welcome_screen.PLAY, 1, -1))
        opens = [payload for prot, payload in self.output if prot == ServerProt.IF_OPENSUB]
        self.assertLess(opens.index(interface_codecs.open_sub(629, 161, 78, 1)),
                        opens.index(interface_codecs.open_sub(259, 629, 43, 1)))
        self.assertNotIn(interface_codecs.open_sub(399, 629, 43, 1), opens)
        PlayerLogoutProcess({}, Mock(), None, self.bus).queue_logout(player)
        self.button((629, 10), 1)
        self.assertFalse(player.ui.overlays)
        self.assertEqual(player.varps.get_varbit(8168), 2)

    def test_saved_page_reconciles_after_login_template(self):
        for page, group in ((2, 259), (0, 712), (1, 399), (15, 399)):
            with self.subTest(page=page):
                CharacterApplier().apply_varps(self.player, {"varps": {1141: (page << 4) | 3}})
                self.bus.publish_unbound("session_engine_login", session=self.player, players={})
                self.assertEqual(self.player.ui.get_overlay_target(group), 629 << 16 | 43)
                self.assertEqual(self.player.varps.get_varp(1141), ((page if page < 3 else 1) << 4) | 3)

    def test_cutscene_abort_restores_summary_without_clobbering_another_overlay(self):
        player = self.player
        self.button((629, 2), 1)
        sequence = player._spyglass_sequence = spy.SpyglassSequence(
            None, 1, None, None, None, {}, {}, faded=True, entered=True)
        ui_api.if_open_overlay(player, spy.IF_SPYGLASS_BORDER, spy.COMP_OVERLAY_ATMO)
        spy._close_cutscene_tabs(player)
        move_gameframe(player, 548)
        self.assertEqual(player.ui.get_overlay_target(spy.IF_SPYGLASS_BORDER), 548 << 16 | 27)
        ui_api.if_open_overlay(player, 481, spy.COMP_OVERLAY_ATMO)
        spy._finish_spyglass(player, sequence)
        self.assertTrue(player.ui.contains_overlay(481))
        self.assertFalse(player.ui.contains_overlay(122))
        self.assertTrue(player.ui.has_event(712, 3, 4, IfEvent.Op1))
        self.assertEqual(player.ui.get_overlay_target(629), 548 << 16 | 83)

    def test_spyglass_revokes_input_and_restores_the_active_page_and_grants(self):
        player = self.player
        player.varps.set_varbit(4702, 1)
        self.button((629, 18), 1)
        self.backpack[0] = (995, 1)
        for frame, side2, stone in ((548, 83, 64), (164, 75, 52), (161, 78, 59)):
            with self.subTest(frame=frame):
                move_gameframe(player, frame)
                self.assertEqual(player.ui.get_overlay_target(629), frame << 16 | side2)
                self.assertTrue(player.ui.contains_overlay(259))
                self.output.clear()
                spy._close_cutscene_tabs(player)
                for group in (593, 320, 629, 259, 149, 387, 541, 218, 116, 216, 122):
                    self.assertFalse(player.ui.contains_overlay(group))
                    self.assertNotIn(group, player.ui.events)
                for index, ops in ((8, 15), (9, 3), (13, 1)):
                    self.assertIn(interface_codecs.set_events(frame, side2 + index - 2, 0, 0, ops << 32),
                                  [data for _, data in self.output])
                for group in (109, 429, 239):
                    self.assertTrue(player.ui.contains_overlay(group))
                for child in range(stone, stone + 7):
                    self.assertIn(interface_codecs.set_events(frame, child, -1, -1, 0),
                                  [data for _, data in self.output])
                packets = [client_encoders.if_buttonx(629 << 16 | 10, 1),
                           client_encoders.if_buttond(149 << 16, 0, 1, 995, 6512)]
                player.incoming_packets = deque((op, data) for (op, _), data in packets)
                self.inputs.process(player)
                self.assertEqual(player.varps.get_varbit(8168), 2)
                self.assertEqual(self.backpack[0], (995, 1))
                self.output.clear()
                spy._reopen_all_tabs(player)
                self.assertEqual(player.ui.get_overlay_target(259), 629 << 16 | 43)
                self.assertTrue(player.ui.contains_overlay(122))
                self.assertTrue(player.ui.has_event(116, 40, 3, IfEvent.Op1))
                self.assertTrue(player.ui.has_event(216, 2, 55, IfEvent.Op3))
                self.assertTrue(player.ui.has_event(541, 42, 4, IfEvent.Op1))
                self.assertTrue(player.ui.has_event(218, 206, 6, IfEvent.Op1))
                self.assertEqual(len(player.ui.events[149]), 28)
                self.assertEqual(set(player.ui.events[149].values()), {INVENTORY_EVENTS})
                for index in (8, 9, 13):
                    self.assertIn(interface_codecs.set_events(frame, side2 + index - 2, 0, 0, 0),
                                  [data for _, data in self.output])
                for index in range(7):
                    mask = IfEvent.Op1 | IfEvent.Op2 if index in (5, 6) else IfEvent.Op1
                    self.assertIn(interface_codecs.set_events(frame, stone + index, -1, -1, mask),
                                  [data for _, data in self.output])


class InterfacePackets(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.packets = []

        def record(packet, payload, context):
            self.packets.append((packet, payload))
            return b""

        self.session = SimpleNamespace(ui=InterfaceState(), writer=Mock(),
                                       packet_writer=SimpleNamespace(send_raw=record, byte_offset=0))

    def test_payload_helpers(self):
        self.assertEqual(interface_codecs.open_sub(0x12ab, 0x2345, 0x189, 1), OPEN)
        self.assertEqual(interface_codecs.set_events(0x2345, 0x189, 0x183, 0x456, MASK), FLAGS)
        self.assertEqual(interface_codecs.set_events(0xffff, -1, -1, -1, -1),
                         bytes.fromhex("ffffffff ff7f ffffffff ffff ffffffff"))

    def test_browser_chat_resume_requires_the_current_modal_grant_and_handler(self):
        ui = BrowserWidgetActions()
        bus = EventBus()
        for group, child, slot in [(270, 15, 1), (229, 4, -1), (231, 5, -1)]:
            uid = group << 16 | child
            ui.record("if_open_sub", interface_codecs.open_sub(group, 162, 568, 0))
            ui.record("if_set_events_v2", interface_codecs.set_events(group, child, slot, slot, IfEvent.PauseButton))
            self.assertFalse(ui.allows_resume(uid, slot, bus))
            bus.subscribe("pause_button", group, Mock())
            self.assertTrue(ui.allows_resume(uid, slot, bus))
            self.assertFalse(ui.allows_resume(uid, slot + 1, bus))
            self.assertFalse(ui.allows_resume(uid + 1, slot, bus))
            ui.record("if_open_sub", interface_codecs.open_sub(219, 162, 568, 0))
            self.assertFalse(ui.allows_resume(uid, slot, bus))
            ui.record("if_open_sub", interface_codecs.open_sub(group, 162, 568, 0))
            self.assertFalse(ui.allows_resume(uid, slot, bus))

    def test_chatmenu_only_resumes_enabled_choices_while_mounted(self):
        ui = BrowserWidgetActions()
        bus = EventBus()
        bus.subscribe("pause_button", 219, Mock())
        options = 219 << 16 | 1
        ui.record("if_open_sub", interface_codecs.open_sub(219, 162, 568, 0))
        self.assertFalse(ui.allows_resume(options, 1, bus))
        ui.record("if_set_events_v2", interface_codecs.set_events(219, 1, 1, 2, IfEvent.PauseButton))
        self.assertTrue(ui.allows_resume(options, 1, bus))
        self.assertTrue(ui.allows_resume(options, 2, bus))
        self.assertFalse(ui.allows_resume(options, 0, bus))
        self.assertFalse(ui.allows_resume(options, 3, bus))
        self.assertFalse(ui.allows_resume(options - 1, 1, bus))
        ui.record("if_close_sub", interface_output.close_sub(162, 568)[1])
        self.assertFalse(ui.allows_resume(options, 1, bus))

    async def test_browser_ring_controls_require_mounted_pair_and_registered_operations(self):
        game = SimpleNamespace(bus=EventBus())
        fairy_ring.FairyRingScript().startup(game.bus, game)
        ui = BrowserWidgetActions()
        native = SimpleNamespace(if_buttonx=AsyncMock())
        dial = 398 << 16 | 19
        label = 381 << 16 | 14
        click = dict(type="widget_action", uid=dial, op=1)

        async def stream():
            ui.record("if_open_sub", interface_codecs.open_sub(398, 161, 16, 0))
            yield json.dumps(click)
            ui.record("if_open_sub", interface_codecs.open_sub(381, 161, 74, 0))
            for invalid in (dict(slot=0), dict(op=2), dict(uid=label + 1, op=2), dict(uid=label - 2)):
                yield json.dumps(click | invalid)
            yield json.dumps(click)
            yield json.dumps(click | dict(uid=label, op=2))
            ui.record("if_open_sub", interface_codecs.open_sub(85, 161, 74, 0))
            yield json.dumps(click)

        await relay_input(stream(), native, self.session, game, ui)
        self.assertEqual([call.args for call in native.if_buttonx.await_args_list],
                         [(dial, 1, -1, -1), (label, 2, -1, -1)])

    async def test_browser_equipment_grid_requires_both_panels_and_live_grants(self):
        game = SimpleNamespace(bus=EventBus())
        uid = 85 << 16
        game.bus.subscribe("if_buttonx", uid, Mock())
        ui = BrowserWidgetActions()
        native = SimpleNamespace(if_buttonx=AsyncMock(), if_buttond=AsyncMock())
        click = json.dumps(dict(type="widget_action", uid=uid, op=1, slot=4, itemId=1323))
        drag = json.dumps({"type": "inventory_move", "uid": uid, "from": 4, "to": 6,
                           "sourceItem": 1323, "targetItem": -1})

        async def stream():
            ui.record("if_open_sub", interface_codecs.open_sub(85, 161, 74, 0))
            flags = IfEvent.Op1 | IfEvent.DragTarget
            ui.record("if_set_events_v2", interface_codecs.set_events(85, 0, 0, 27, flags))
            yield click
            yield drag
            ui.record("if_open_sub", interface_codecs.open_sub(84, 161, 16, 0))
            yield click
            yield drag
            ui.record("if_set_events_v2", interface_codecs.set_events(85, 0, 6, 6, 0))
            yield drag
            ui.record("if_set_events_v2", interface_codecs.set_events(85, 0, 4, 4, 0))
            yield click
            ui.record("if_set_events_v2", interface_codecs.set_events(85, 0, 0, 27, flags))
            ui.record("if_open_sub", interface_codecs.open_sub(464, 161, 16, 0))
            yield click
            yield drag

        await relay_input(stream(), native, self.session, game, ui)
        native.if_buttonx.assert_awaited_once_with(uid, 1, 4, 1323)
        native.if_buttond.assert_awaited_once_with(uid, 4, 6, 1323, -1)

    async def test_browser_logout_preserves_the_control_and_rejects_stale_clicks(self):
        game = SimpleNamespace(bus=EventBus())
        LogoutTabPlugin().startup(game.bus, game)
        ui = BrowserWidgetActions()
        native = SimpleNamespace(if_buttonx=AsyncMock())
        tab = 182 << 16 | 8
        switcher = 69 << 16 | 25
        click = dict(type="widget_action", uid=switcher, op=1)

        async def stream():
            self.session.ui.open_overlay(182, 161, 86)
            yield json.dumps(dict(type="logout"))
            ui.record("if_open_sub", interface_codecs.open_sub(69, 161, 16, 0))
            yield json.dumps(click)
            ui.record("if_open_sub", interface_codecs.open_sub(69, 161, 74, 0))
            for invalid in (dict(slot=0), dict(op=2), dict(subOpId=1), dict(uid=69 << 16 | 18)):
                yield json.dumps(click | invalid)
            yield json.dumps(click)
            ui.record("if_open_sub", interface_codecs.open_sub(370, 161, 74, 0))
            yield json.dumps(click)
            self.session.ui.close_overlay(182)
            yield json.dumps(dict(type="logout"))

        await relay_input(stream(), native, self.session, game, ui)
        self.assertEqual([call.args for call in native.if_buttonx.await_args_list],
                         [(tab, 1), (switcher, 1, -1, -1)])

    async def test_browser_jukebox_requires_a_current_play_grant(self):
        game = SimpleNamespace(bus=EventBus(), music=Mock())
        MusicPlugin().startup(game.bus, game)
        ui = BrowserWidgetActions()
        native = SimpleNamespace(if_buttonx=AsyncMock())
        uid = 239 << 16 | 11
        play = dict(type="widget_action", uid=uid, op=1, slot=810)

        async def stream():
            ui.record("if_open_sub", interface_codecs.open_sub(239, 161, 89, 1))
            yield json.dumps(play)
            ui.record("if_set_events_v2", interface_codecs.set_events(239, 11, 0, 867, 31 << 32))
            for invalid in (dict(slot=-1), dict(slot=868), dict(op=2), dict(subOpId=1)):
                yield json.dumps(play | invalid)
            yield json.dumps(play)
            ui.record("if_set_events_v2", interface_codecs.set_events(239, 11, 810, 810, 0))
            yield json.dumps(play)
            ui.record("if_open_sub", interface_codecs.open_sub(320, 161, 89, 1))
            yield json.dumps(play | dict(slot=3))

        await relay_input(stream(), native, self.session, game, ui)
        native.if_buttonx.assert_awaited_once_with(uid, 1, 810, -1)

    async def test_browser_orb_and_setup_actions_follow_mounts(self):
        ui = BrowserWidgetActions()
        bus = EventBus()
        XpOrbPlugin().startup(bus, None)
        native = SimpleNamespace(if_buttonx=AsyncMock())

        async def stream():
            for group, child, target, mode, op in (
                (160, 6, 33, 1, 2), (895, 4, 33, 1, 1),
                (137, 45, 16, 0, 1), (137, 46, 16, 0, 1),
            ):
                uid = group << 16 | child
                action = {"type": "widget_action", "uid": uid, "op": op}
                yield json.dumps(action)
                ui.record("if_open_sub", interface_codecs.open_sub(group, 161, target, mode))
                for invalid in ({"op": 3}, {"slot": 0}, {"subOpId": 1}):
                    yield json.dumps(action | invalid)
                yield json.dumps(action)
                ui.record("if_open_sub", interface_codecs.open_sub(481, 161, target, mode))
                yield json.dumps(action)
                native.if_buttonx.assert_awaited_once_with(uid, op, -1, -1)
                native.if_buttonx.reset_mock()

        await relay_input(stream(), native, self.session, SimpleNamespace(bus=bus), ui)

    async def test_self_cast_requires_mounted_spellbook_and_registered_static_cast(self):
        for child in (6, 26, 60, 71, 108, 109, 118, 122, 130, 133, 147, 148, 153, 175, *range(179, 187), 188):
            with self.subTest(child=child):
                await self.check_static_cast(218 << 16 | child)

    async def check_static_cast(self, uid):
        ui = BrowserWidgetActions()
        bus = EventBus()
        native = SimpleNamespace(if_buttonx=AsyncMock())
        cast = {"type": "widget_action", "uid": uid, "op": 1}

        async def stream():
            yield json.dumps(cast)
            ui.record("if_open_sub", interface_codecs.open_sub(218, 161, 82, 1))
            yield json.dumps(cast)
            bus.subscribe("if_button", uid, Mock())
            for invalid in ({"op": 2}, {"slot": 0}, {"subOpId": 1}):
                yield json.dumps(cast | invalid)
            native.if_buttonx.assert_not_awaited()
            yield json.dumps(cast)
            ui.record("if_close_sub", interface_output.close_sub(161, 82)[1])
            yield json.dumps(cast)

        await relay_input(stream(), native, self.session, SimpleNamespace(bus=bus), ui)
        native.if_buttonx.assert_awaited_once_with(uid, 1, -1, -1)

    async def test_sailing_widgets_follow_mount_event_ranges_and_native_pause_packet(self):
        ui = BrowserWidgetActions()
        bus = EventBus()
        cargo = (943 << 16) | 10
        boat = (934 << 16) | 5
        bus.subscribe("if_buttonx", cargo, Mock())
        native = SimpleNamespace(if_buttonx=AsyncMock(), resume_pause_button=AsyncMock())
        ui.record("if_open_sub", interface_codecs.open_sub(943, 161, 18, 0))
        ui.record("if_set_events_v2", interface_codecs.set_events(943, 10, 0, 239, IfEvent.Op3))

        async def click(*messages):
            async def stream():
                for message in messages:
                    yield json.dumps(message)
            await relay_input(stream(), native, self.session, SimpleNamespace(bus=bus), ui)

        action = {"type": "widget_action", "uid": cargo, "op": 3, "slot": 239, "itemId": 995}
        await click(action, {**action, "slot": 240}, {**action, "op": 2})
        native.if_buttonx.assert_awaited_once_with(cargo, 3, 239, 995)
        ui.record("if_open_sub", interface_codecs.open_sub(934, 161, 18, 0))
        ui.record("if_set_events_v2", interface_codecs.set_events(934, 5, 1, 5, IfEvent.PauseButton))
        await click({"type": "resume_pause_button", "uid": boat, "slot": 4})
        native.resume_pause_button.assert_not_awaited()
        bus.subscribe("pause_button", 934, Mock())
        await click(action, {"type": "resume_pause_button", "uid": boat, "slot": 4})
        ui.record("if_close_sub", interface_output.close_sub(161, 18)[1])
        await click({"type": "resume_pause_button", "uid": boat, "slot": 4})
        native.if_buttonx.assert_awaited_once()
        native.resume_pause_button.assert_awaited_once_with(boat, 4)
        self.assertEqual(client_encoders.resume_pause_button(boat, 4),
                         (ClientProt.RESUME_PAUSEBUTTON, bytes.fromhex("0500a6038400")))
        self.assertEqual(interface_codecs.decode_pause_button(bytes.fromhex("0500a6038400")), (934, 5, 4))

    def test_pause_button_static_slot_sentinel(self):
        for sub, payload in ((-1, "610046017fff"), (65534, "610046017eff")):
            with self.subTest(sub=sub):
                raw = bytes.fromhex(payload)
                self.assertEqual(client_encoders.resume_pause_button(326 << 16 | 97, sub)[1], raw)
                self.assertEqual(interface_codecs.decode_pause_button(raw), (326, 97, sub))

    async def test_browser_settings_grants_and_native_only_layout(self):
        game = SimpleNamespace(bus=EventBus(), dumps_loader=loaded_dumps())
        SettingsPlugin().startup(game.bus, game)
        ui = BrowserWidgetActions()
        ui.record("if_open_sub", interface_codecs.open_sub(116, 161, 87, 1))
        ui.record("if_set_events_v2", interface_codecs.set_events(116, 40, 1, 3, IfEvent.Op1))
        uid = 116 << 16 | 95
        trigger = dict(type="if_script_trigger", uid=uid, slot=-1, itemId=-1, crc=3081216314, args=[57])
        native = SimpleNamespace(if_script_trigger=AsyncMock(), if_buttonx=AsyncMock())

        async def stream():
            yield json.dumps(trigger)
            ui.record("if_set_events_v2", interface_codecs.set_events(116, 95, -1, -1, IfEvent.IfScriptTrigger))
            for invalid in (dict(slot=0), dict(args=[True]), dict(itemId=1), dict(crc=-1)):
                yield json.dumps(trigger | invalid)
            yield json.dumps(trigger)
            yield json.dumps(dict(type="widget_action", uid=116 << 16 | 40, op=1, slot=3))
            ui.record("if_open_sub", interface_codecs.open_sub(320, 161, 87, 1))
            yield json.dumps(trigger)

        await relay_input(stream(), native, self.session, game, ui)
        native.if_script_trigger.assert_awaited_once_with(uid, -1, 3081216314, [57])
        native.if_buttonx.assert_not_awaited()

    async def test_all_settings_button_mounts_native_modal_and_applies_a_setting(self):
        from api.config.refs import varbits
        from content.interfaces.settings_plugin import SettingsPlugin
        from engine.game.varbits import PlayerVarps, VarbitStore

        dumps = loaded_dumps()
        bus = EventBus()
        game = SimpleNamespace(bus=bus, dumps_loader=dumps)
        SettingsPlugin().startup(bus, game)
        store = VarbitStore()
        store.defs.update(dumps.varbit_defs)
        session = self.session
        session.ui = InterfaceState(bus)
        session.ui.open_overlay(116, 161, 87)
        session.username = "Settings"
        session.varps = PlayerVarps(store)
        session.varps.set_varbit(varbits.desktop_shiftclickdrop_enabled, 1)

        ui = BrowserWidgetActions()
        ui.record("if_open_sub", interface_codecs.open_sub(116, 161, 87, 1))

        async def dispatch(uid, op, slot, item_id):
            bus.publish("if_button", uid, session=session, op=op, sub=slot)
            types = {ServerProt.IF_OPENSUB[0]: "if_open_sub", ServerProt.IF_CLOSESUB[0]: "if_close_sub",
                     ServerProt.IF_SETEVENTS_V2[0]: "if_set_events_v2"}
            for packet, payload in self.packets:
                if packet[0] in types:
                    ui.record(types[packet[0]], payload)

        native = SimpleNamespace(if_buttonx=AsyncMock(side_effect=dispatch))
        async def click(group, child, slot=-1):
            self.packets.clear()
            async def stream():
                yield json.dumps(dict(type="widget_action", uid=(group << 16) | child, op=1, slot=slot))
            await relay_input(stream(), native, session, game, ui)

        await click(134, 24, 3)
        native.if_buttonx.assert_not_awaited()
        await click(116, 32)
        self.assertEqual(self.packets[0][1], interface_codecs.open_sub(134, 161, 18, 0))
        self.assertTrue(ui.contains_modal(134))
        self.assertTrue(ui.has_event(134, 20, 540, IfEvent.Op1))
        self.assertTrue(ui.has_event(134, 20, 540, IfEvent.IfScriptTrigger))
        self.assertFalse(ui.has_event(134, 20, 540, IfEvent.Op2))
        self.assertEqual([payload for _, payload in self.packets[1:]], [
            interface_codecs.set_events(134, 24, 0, 15, IfEvent.Op1),
            interface_codecs.set_events(134, 20, 0, 540, IfEvent.Op1 | IfEvent.IfScriptTrigger),
            interface_codecs.set_events(134, 29, 0, 511, IfEvent.Op1),
        ])
        await click(134, 24, 3)  # Controls
        await click(134, 20, 8)  # Shift click to drop items
        self.assertEqual(session.varps.get_varbit(varbits.desktop_shiftclickdrop_enabled), 0)
        await click(134, 11)
        self.assertEqual(session.varps.get_varbit(varbits.floater_search_listen_for_keyboard), 1)
        self.assertEqual(self.packets[-1][0], ServerProt.RUNCLIENTSCRIPT)
        await click(134, 4)
        self.assertFalse(ui.is_open(134))
        self.assertFalse(session.varps.get_varbit(16073))
        self.assertEqual(session.varps.get_varbit(varbits.floater_search_listen_for_keyboard), 0)
        await click(116, 32)
        self.assertTrue(ui.has_event(134, 24, 3, IfEvent.Op1))
        self.packets.clear()
        ui_api.if_close_modals(session)  # Escape and world interaction use this path.
        self.assertIn(interface_output.close_sub(161, 18), self.packets)
        self.assertFalse(session.ui.contains_modal(134))
        ui_api.if_open_overlay(session, 595)
        await click(116, 32)
        self.assertEqual(self.packets[0], interface_output.close_sub(161, 18))
        self.assertFalse(session.ui.contains_overlay(595))
        self.assertEqual(self.packets[1][1], interface_codecs.open_sub(134, 161, 18, 0))
        await click(134, 4)

        session.current_toplevel = 548
        await click(116, 32)
        self.assertEqual(self.packets[0][1], interface_codecs.open_sub(134, 548, 41, 0))

    def test_browser_settings_catalog_adds_dialogue_row_without_shifting_native_rows(self):
        from content.interfaces.settings_plugin import build_index, catalog, send_settings_catalog

        dumps = loaded_dumps()
        self.assertEqual(build_index(dumps), 541)
        self.assertEqual(len(catalog(self.session)[1]), 541)
        browser = SimpleNamespace(browser_client=True)
        categories, all_rows = catalog(browser)
        self.assertEqual(len(all_rows), 542)
        self.assertEqual(categories[2][-1], (303, 0, "Show dialogue in the chatbox"))
        payload = send_settings_catalog()["payload"]
        self.assertEqual(payload["gamemodeId"], "settings:catalog")
        row = payload["datasets"][0]["rows"][0]
        self.assertEqual(row["enumId"], 1561)
        self.assertEqual(row["entries"][-1], (62, 4452))

    def test_cargo_withdraw_uses_the_clicked_slot_and_updates_the_other_inventory(self):
        self.session.sailing_data_slot = 2
        self.session.sailing_boat = object()
        self.session.open_modal_ifaces = [943, 944]
        self.session.ui.set_events(943, 10, 0, 239, IfEvent.Op3)
        cargo_id = INV_CARGO_HOLD[2]
        legacy = Inv(INV_CARGO_HOLD[1], 240)
        legacy[1] = (995, 90)
        cargo = Inv(cargo_id, 240)
        cargo[0], cargo[1] = (995, 8), (995, 17)
        cargo.clear_modified()
        backpack = Inv(INV_INVENTORY, 28, stack="always")
        self.session.invs = {legacy.inv_id: legacy, cargo_id: cargo, INV_INVENTORY: backpack}
        self.session.inv_transmitted = {cargo_id}
        self.session.varps = SimpleNamespace(get_varbit=lambda _: 0, get_varp=lambda _: cargo_id, set_varp=Mock())
        self.session.username = "rider"
        whitelist = SailingCargoWhitelist(frozenset(), frozenset())
        server = SimpleNamespace(obj_types={}, sailing_content=SimpleNamespace(
            cargo_hold_loc_ids=(), cargo_whitelist=whitelist,
            port_tasks=SimpleNamespace(cargo_item_ids=frozenset()),
        ))
        bus = EventBus()
        register_cargo_hold(bus, server)
        with patch("content.skills.sailing.sailing_cargo_hold._flush_varps"):
            bus.publish_claimable("if_buttonx", (943 << 16) | 10, session=self.session, op=3, sub=1, obj=995)
        self.assertEqual(legacy[1], (995, 90))
        self.assertEqual(cargo[0], (995, 8))
        self.assertEqual(cargo[1], (995, 12))
        self.assertEqual(backpack[0], (995, 5))
        packet, payload = self.packets[0]
        self.assertEqual(packet[0], ServerProt.UPDATE_INV_PARTIAL[0])
        self.assertLess(int.from_bytes(payload[:4], "big", signed=True), -70000)
        self.assertEqual(int.from_bytes(payload[4:6], "big"), cargo_id)

    async def test_immediate_send_and_browser(self):
        target = (0x2345, 0x189)
        ui_api.if_open_overlay(self.session, 0x12ab, target)
        ui_api.if_set_events(self.session, target, 0x183, 0x456, MASK)
        ui_api.if_close_sub(self.session, target)
        self.packets.append(player_codecs.run_energy(4575))
        self.assertEqual(self.packets[:2], [((1, 7), OPEN), ((46, 16), FLAGS)])
        socket = SimpleNamespace(send=AsyncMock())
        native = SimpleNamespace(receive=AsyncMock(side_effect=[
            *((packet[0], data) for packet, data in self.packets),
            (ServerProt.SERVER_TICK_END[0], b""), (ServerProt.LOGOUT[0], b""),
        ]))
        await relay_ticks(socket, native)
        packets = json.loads(socket.send.await_args.args[0])["serverPackets"]
        script = """
import assert from "node:assert/strict";
import {decodeServerPacket} from "./web/network/packet/ServerBinaryDecoder.js";
const decoded = JSON.parse(process.argv[1]).map(({type, bytes}) =>
    decodeServerPacket(type, Buffer.from(bytes, "base64")).payload);
assert.deepEqual(decoded, [
    {action:"open_sub", groupId:0x12ab, targetUid:0x23450189, mode:1},
    {action:"set_flags_range", uid:0x23450189, fromSlot:0x183, toSlot:0x456,
     flags:0x12345678, opMask:0x89abcdef | 0},
    {action:"close_sub", targetUid:0x23450189},
    {units:4575}
]);
"""
        subprocess.run(["node", "--input-type=module", "-e", script, json.dumps(packets)],
                       cwd=Path(__file__).resolve().parents[1], check=True)

    def test_login_sends_saved_health_in_the_stat_batch(self):
        from api.stats.stats import STAT_HITPOINTS, init_stats

        from engine.game.inv import get_inv
        from engine.game.obj_type_decoder import ObjTypeData
        from engine.world import WorldState, world_scope
        from net.player_session import PlayerSession

        world = WorldState()
        world.obj_types = {1127: ObjTypeData(1127, weight=9979)}
        self.enterContext(world_scope(world))
        session = PlayerSession("tester", 1, None, None, None, self.session.writer,
                                ui=self.session.ui, packet_writer=self.session.packet_writer)
        get_inv(session, INV_INVENTORY)[0] = (1127, 1)
        session.varps = Mock(varps={}, dirty=set(), flush_changed=lambda: ())
        session._gameframe = SimpleNamespace(toplevel_id=161, overlays=[])
        session.stats = init_stats()
        session.hp = 4
        session.run_energy = 36.41
        send_login_packets(session)
        self.assertEqual(self.packets.count(player_codecs.run_energy(3641)), 1)
        self.assertEqual(self.packets.count(player_codecs.run_weight(9)), 1)
        self.assertIn(player_codecs.update_stat(STAT_HITPOINTS, 4, 1154), self.packets)
        session.writer.write.assert_not_called()

    @patch("api.config.refs.build_component_events", return_value={(0x2345, 0x189): (0x183, 0x456, MASK)})
    def test_login_then_welcome_restore(self, grants):
        session = self.session
        session.varps = Mock(varps={}, dirty=set())
        session.varps.flush_changed.return_value = []
        session._gameframe = SimpleNamespace(toplevel_id=0x2345, overlays=[(0x12ab, 0x189, "test")])

        class MountsSent(Exception):
            pass

        def stop_after_mounts(event, **kwargs):
            if event == "player_login":
                raise MountsSent

        with self.assertRaises(MountsSent):
            send_login_packets(session, SimpleNamespace(publish_unbound=stop_after_mounts))
        self.assertEqual(self.packets[-2:], [((1, 7), OPEN), ((46, 16), FLAGS)])
        self.assertEqual(session.ui.overlays, {0x23450189: 0x12ab})
        session.ui.open_modal(0x1234, 0x2345, 0x190)
        session.ui.set_events(0x2345, 0x189, 0x183, 0x183, MASK)
        session.login_display = LoginDisplay.WEB
        welcome_screen.show_welcome_screen(session)
        self.packets.clear()
        self.assertTrue(welcome_screen.play(session, welcome_screen.PLAY, 1, -1))
        self.assertEqual(session.ui.top_level, 0x2345)
        self.assertEqual(session.ui.modals, {0x23450190: 0x1234})
        self.assertEqual(self.packets[0][0], ServerProt.IF_OPENTOP)
        self.assertEqual(self.packets[1:], [
            ((1, 7), OPEN), ((1, 7), bytes.fromhex("12 34 23 45 01 90 80")),
            ((46, 16), FLAGS), ((46, 16), FLAGS[:10] + b"\x83\x01" + FLAGS[12:]),
        ])
        self.assertFalse(welcome_screen.play(session, welcome_screen.PLAY, 1, -1))

    def test_side_close_keeps_the_main_window_and_its_count_prompt(self):
        session = self.session
        ui_api.if_open_main(session, 446)
        ui_api.count_dialog(session, "How many?", Mock())
        prompt = session.pending_input
        ui_api.if_close_sub(session, ui_api.SIDEMODAL)
        self.assertEqual(session.open_modal_ifaces, [446])
        self.assertIs(session.pending_input, prompt)
        ui_api.if_open_main_side_pair(session, 12, 15)
        self.assertIsNone(session.pending_input)
        ui_api.if_close_sub(session, ui_api.SIDEMODAL)
        self.assertEqual(session.open_modal_ifaces, [12])
        ui_api.close_modals(session)
        ui_api.if_open_side(session, 69)
        ui_api.if_close_modals(session)
        self.assertEqual(session.open_modal_ifaces, [])

    def test_modal_tracking_and_close_order(self):
        session = self.session
        cleanup = Mock()
        ui_api.if_open_main_side_pair(session, 0x1234, 0x5678, on_close=cleanup)
        self.assertEqual(session.open_modal_ifaces, [0x1234, 0x5678])
        self.assertEqual(self.packets[0][0], ServerProt.RUNCLIENTSCRIPT)
        self.assertEqual(self.packets[1:], [
            ((1, 7), bytes.fromhex("12 34 00 a1 00 10 80")),
            ((1, 7), bytes.fromhex("56 78 00 a1 00 4a 80")),
        ])
        ui_api.if_close_modals(session)
        self.assertEqual(session.open_modal_ifaces, [])
        cleanup.assert_called_once_with(session)
        self.assertEqual(self.packets[-2:], [
            (ServerProt.IF_CLOSESUB, bytes.fromhex("00 a1 00 10")),
            (ServerProt.IF_CLOSESUB, bytes.fromhex("00 a1 00 4a")),
        ])
