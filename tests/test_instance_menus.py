from collections import deque
from dataclasses import replace
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from api.combat.combat_commons.types import CombatState
from api.instances import instance_manager, instance_settings
from api.instances.instance_manager import InstanceManager
from api.instances.instance_region import InstanceRegion
from api.player_output import dialogs, ui_api
from api.player_output.interfaces import InterfaceState
from content.bosses.kbd.instance import KbdInstanceScript
from engine.events.event_bus import EventBus
from engine.game.inv import _get_inv
from engine.game.movement import telejump
from engine.game.player_queue import delay, is_delayed, process_queues
from engine.interact.interaction_dispatcher import InteractionDispatcher
from engine.interact.interaction_processor import process_interaction
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_input_process import PlayerInputProcess
from engine.process.player_logout_process import PlayerLogoutProcess
from game_server import PlayerSession
from net import client_encoders
from net.player_info import PlayerInfoState
from net.protocol_defs_r243 import ClientProt
from tests.fixtures import entity_definitions


class InstanceMenus(TestCase):
    def setUp(self):
        self.bus = EventBus()
        self.server = SimpleNamespace(bus=self.bus, packet_registry=PacketHandlerRegistry(), tick=100, _players={})
        self.regions = Mock()
        self.regions.allocate.return_value = InstanceRegion(1, 0, 6400, 6400, 2240, 4672, 0, 64, 64)
        self.jump = Mock()
        self.manager = InstanceManager(self.regions, self.server, do_telejump=self.jump)
        self.enterContext(patch.object(instance_manager, "_manager", self.manager))
        self.script = KbdInstanceScript()
        self.script.startup(self.bus, self.server)
        dialogs.register_dialog_packets(self.server)
        dispatcher = InteractionDispatcher(entity_definitions(), None)
        dispatcher.bus = self.bus
        self.inputs = PlayerInputProcess(Mock(), dispatcher, self.bus, None, Mock(),
                                         packet_registry=self.server.packet_registry)
        player = self.player = PlayerSession("Owner", 1, None, None, None, Mock(), fully_ready=True,
                                             packet_writer=Mock(), player_info_state=PlayerInfoState(1))
        player.incoming_packets = deque()
        player.cur_x = player.build_center_x = 3067
        player.cur_z = player.build_center_z = 10253
        player.cur_level = 0
        player.ui = InterfaceState(self.bus)
        player.combat = CombatState()
        player.varps = Mock(flush_changed=lambda: ())
        self.inv = _get_inv(player)
        self.inv[0] = (995, 100000)

    def send(self, packet):
        prot, payload = packet
        self.player.incoming_packets.append((prot[0], payload))
        self.inputs.process(self.player)
        self.inputs.logout_process.queue_logout.assert_not_called()

    def open(self):
        self.send(client_encoders.oploc(5, 1816, 3066, 10253))
        process_interaction(self.player, Mock(), self.bus, self.server.tick)
        self.assertTrue(self.player.ui.contains_modal(219))

    def pick(self, *rows):
        for row in rows:
            self.send(client_encoders.resume_pause_button(219 << 16 | 1, row))

    def string(self, text):
        self.send((ClientProt.RESUME_P_STRINGDIALOG, text.encode() + b"\0"))

    def create(self, owner, access="private", code=None):
        result, session, _ = self.manager.create(owner, "kbd", 100, access=access, code=code)
        self.assertEqual(result, "created")
        return session

    def climb_ice(self):
        from content.bosses.vorkath.instance import VorkathInstanceScript

        self.regions.allocate.return_value = InstanceRegion(1, 0, 6400, 6400, 2240, 4032, 0, 64, 64)
        self.server.persistence_registry = Mock()
        self.server.loc_world = Mock()
        self.server.ground_objs = Mock()
        VorkathInstanceScript().startup(self.bus, self.server)
        self.player.cur_x, self.player.cur_z = 2272, 4052
        self.jump.side_effect = telejump
        self.bus.publish("loc_op1", 31990, session=self.player, info={})
        self.assertTrue(is_delayed(self.player))
        self.assertEqual(self.player.cur_z, 4054)
        process_queues(self.player)
        self.jump.assert_not_called()

    def test_vorkath_interruption_releases_only_pending_entry(self):
        self.climb_ice()
        telejump(self.player, 2272, 4054)
        process_queues(self.player)
        self.assertFalse(self.manager.owner_index)
        self.assertFalse(self.manager.sessions)
        self.jump.assert_not_called()

    def test_vorkath_exit_requires_uninterrupted_climb(self):
        self.climb_ice()
        process_queues(self.player)
        player = self.player
        instance = self.manager.session_for_player(player)
        self.assertIsNotNone(instance)
        self.assertEqual((player.cur_x, player.cur_z), (6432, 6422))
        self.bus.publish("loc_op1", 31990, session=player, info={})
        telejump(player, 6432, 6423)
        process_queues(player)
        process_queues(player)
        self.assertIs(self.manager.session_for_player(player), instance)
        self.assertEqual(player.cur_z, 6423)
        self.bus.publish("loc_op1", 31990, session=player, info={})
        process_queues(player)
        process_queues(player)
        self.assertIsNone(self.manager.session_for_player(player))
        self.assertEqual((player.cur_x, player.cur_z), (2272, 4052))

    def test_edit_cannot_change_a_destroyed_session(self):
        owned = self.create(self.player)
        self.open()
        self.pick(2)
        self.manager.destroy(owned)
        self.pick(3)
        self.assertEqual((owned.access, owned.access_code), ("private", None))
        self.jump.assert_not_called()

    def test_confirm_charges_once_and_jumps_before_finalizing(self):
        def jump(player, x, z, plane):
            self.assertIsNone(self.manager.session_for_player(player))
            self.assertEqual((x, z, plane), (6431, 6408, 0))

        self.jump.side_effect = jump
        self.open()
        self.pick(1, 3)
        self.assertEqual(self.inv[0], (995, 100000))
        self.regions.allocate.assert_not_called()
        self.server.tick = 104
        self.pick(1, 1)
        self.jump.assert_called_once()
        session = self.manager.session_for_player(self.player)
        self.assertEqual((session.access, len(session.access_code), session.started_at_tick), ("code", 4, 104))
        self.assertEqual(session.occupants, {"owner"})
        self.assertEqual(self.inv[0], (995, 50000))

    def test_cancel_or_interrupt_creation_does_not_charge(self):
        for reason in ("menu", "access", "decline", "replace", "delay", "moved", "logout"):
            with self.subTest(reason=reason):
                self.open()
                if reason == "menu":
                    self.pick(4)
                elif reason == "access":
                    self.pick(1, 4)
                else:
                    self.pick(1, 2)
                    if reason == "decline":
                        self.pick(2)
                    elif reason == "replace":
                        dialogs.mesbox(self.player, "Replacement", None)
                        self.pick(1)
                        self.assertTrue(self.player.ui.contains_modal(229))
                        ui_api.clear_chat_dialog(self.player)
                    elif reason == "delay":
                        delay(self.player, 2)
                        self.pick(1)
                        delay(self.player, 0)
                    elif reason == "moved":
                        self.player.cur_x += 1
                        self.pick(1)
                        self.player.cur_x -= 1
                    else:
                        PlayerLogoutProcess({1: self.player}, Mock()).queue_logout(self.player)
                self.assertIsNone(self.player.pending_chat)
                self.assertEqual(self.inv[0], (995, 100000))
                self.regions.allocate.assert_not_called()
                self.jump.assert_not_called()

    def test_changed_fee_shortfall_and_allocation_refund(self):
        spec = replace(instance_settings.get_settings("kbd"))
        with patch.dict(instance_settings.SETTINGS, kbd=spec):
            self.open()
            self.pick(1, 1)
            spec.fee += 1
            self.pick(1)
            self.assertEqual(self.inv[0], (995, 100000))
        self.open()
        self.pick(1, 1)
        self.inv[0] = (995, 49999)
        self.pick(1)
        self.assertEqual(self.inv[0], (995, 49999))
        self.regions.allocate.assert_not_called()
        self.inv[0] = (995, 50000)
        self.regions.allocate.side_effect = RuntimeError("full")
        self.open()
        with self.assertLogs("rsprox.instances.manager", level="WARNING"):
            self.pick(1, 1, 1)
        self.assertEqual(self.inv[0], (995, 50000))
        self.assertFalse(self.manager.sessions)
        self.jump.assert_not_called()

    def test_new_owner_or_membership_invalidates_confirmation(self):
        self.open()
        self.pick(1, 1)
        owned = self.create(self.player)
        self.pick(1)
        self.assertEqual(self.inv[0], (995, 50000))
        self.manager.destroy(owned)
        self.open()
        self.pick(1, 1)
        self.manager.finalize_entry(self.player, self.friend("friends"))
        self.pick(1)
        self.assertEqual(self.inv[0], (995, 50000))
        self.jump.assert_not_called()

    def test_edit_then_rejoin_only_the_original_session(self):
        owned = self.create(self.player)
        self.open()
        self.pick(2, 3)
        self.assertEqual(len(owned.access_code), 4)
        self.open()
        self.pick(2, 2)
        self.assertEqual((owned.access, owned.access_code), ("friends", None))
        self.open()
        self.manager.destroy(owned)
        replacement = self.create(self.player)
        self.pick(1)
        self.jump.assert_not_called()
        self.open()
        self.pick(1)
        self.assertIs(self.manager.session_for_player(self.player), replacement)
        self.jump.assert_called_once()

    def friend(self, access):
        friend = SimpleNamespace(username="Friend", invs={}, packet_writer=Mock(), writer=Mock())
        _get_inv(friend)[0] = (995, 50000)
        return self.create(friend, access, "ABCD" if access == "code" else None)

    def test_join_name_checks_access_and_handles_existing_menu(self):
        friend = self.friend("private")
        self.open()
        self.pick(2)
        self.string(" Friend ")
        self.jump.assert_not_called()
        self.create(self.player)
        friend.access = "friends"
        self.open()
        self.pick(3)
        self.string(" Friend ")
        self.assertIs(self.manager.session_for_player(self.player), friend)
        self.jump.assert_called_once()

    def test_code_superseded_by_name_main_modal_and_ownership_change(self):
        friend = self.friend("code")
        self.open()
        self.pick(3)
        name = Mock()
        dialogs.name_dialog(self.player, "Player", name)
        self.string("abcd")
        self.send(client_encoders.resume_namedialog("Owner"))
        self.send(client_encoders.resume_namedialog("Owner"))
        name.assert_called_once_with("Owner")
        self.open()
        self.pick(3)
        ui_api.if_open_main(self.player, 446)
        self.string("abcd")
        ui_api.close_modals(self.player)
        self.open()
        self.pick(3)
        owned = self.create(self.player)
        self.string("abcd")
        self.assertIs(self.manager.session_for_owner("owner"), owned)
        self.jump.assert_not_called()
        self.open()
        self.pick(4)
        self.string(" abcd ")
        self.string(" abcd ")
        self.assertIs(self.manager.session_for_player(self.player), friend)
        self.jump.assert_called_once()

    def test_typed_join_cancels_on_delay_or_logout(self):
        self.friend("code")
        self.open()
        self.pick(3)
        delay(self.player, 1)
        self.string("ABCD")
        delay(self.player, 0)
        self.string("ABCD")
        self.assertIsNone(self.player.pending_input)
        self.open()
        self.pick(3)
        self.assertEqual(self.player.pending_input.kind, "string")
        PlayerLogoutProcess({1: self.player}, Mock()).queue_logout(self.player)
        self.assertIsNone(self.player.pending_input)
        self.jump.assert_not_called()
