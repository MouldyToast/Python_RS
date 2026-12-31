"""Post-login display, input and restoration on the shared revision 243 server."""
from types import SimpleNamespace
from unittest.mock import Mock

from api.player_output import ui_api
from api.player_output.interfaces import IfEvent
from content.interfaces import welcome_screen as welcome
from engine.process.player_logout_process import PlayerLogoutProcess
from net import client_encoders, interface_output
from net.protocol import encode_if_open_sub, encode_if_set_events
from net.protocol_defs_r243 import ClientProt
from net.script_codecs import run_client_script
from net.session_codecs import LoginDisplay
from tests.bank_fixture import BankPacketTestCase


class WelcomePackets(BankPacketTestCase):
    def setUp(self):
        super().setUp()
        self.player.login_display = LoginDisplay.NATIVE
        self.player.login_is_new = False
        self.player.logged_in = True
        self.player.ui.set_top_level(161)
        self.ready = Mock()
        self.bus.subscribe_unbound("gameframe_ready", self.ready)

    def test_login_eligibility_uses_restored_tile_and_plane(self):
        p = self.player
        for display in LoginDisplay:
            p.login_display = display
            p.cur_x, p.cur_z, p.cur_level = 3222, 3218, 0
            p.login_is_new = True
            self.assertFalse(welcome.should_show(p))
            p.login_is_new = False
            p.fight_cave = SimpleNamespace(wave=23)
            self.assertFalse(welcome.should_show(p))
            p.fight_cave = None
            interactive = display in (LoginDisplay.NATIVE, LoginDisplay.WEB)
            self.assertEqual(welcome.should_show(p), interactive)
            for x0, x1, z0, z1, plane in welcome.WILDERNESS:
                for p.cur_x, p.cur_z in ((x0, z0), (x1, z1)):
                    p.cur_level = plane
                    self.assertFalse(welcome.should_show(p))
            p.cur_x, p.cur_z, p.cur_level = 2944, 3525, 1
            self.assertEqual(welcome.should_show(p), interactive)

    def test_native_modal_moves_existing_mounts_and_restores_once(self):
        p = self.player
        ui_api.if_open_overlay(p, 162, (161, 96))
        ui_api.if_open_overlay(p, 629, (161, 78))
        ui_api.if_open_overlay(p, 259, (629, 43))
        ui_api.if_set_events(p, (259, 5), 1, 4, IfEvent.Op1)
        mounts = p.ui.overlays.copy()
        for child in (72, 3, 76, None):
            with self.subTest(child=child):
                self.output.clear()
                self.ready.reset_mock()
                welcome.show_welcome_screen(p)
                welcome.show_welcome_screen(p)
                self.assertEqual(self.output, [
                    interface_output.open_top(165),
                    interface_output.move_sub(161, 96, 165, 2),
                    interface_output.move_sub(161, 78, 165, 19),
                    encode_if_open_sub(378, 165, 40, 0),
                    encode_if_set_events(378, 72, -1, -1, IfEvent.Op1),
                    interface_output.set_text(378, 6, "Welcome to Python_RS!"),
                    encode_if_set_events(378, 76, -1, -1, IfEvent.Op1),
                    run_client_script(1207, 781, 1104, "Play", 0, 0),
                ])
                self.assertTrue(welcome.native_modal_open(p))
                self.output.clear()
                if child is None:
                    self.packet(client_encoders.close_modal())
                else:
                    self.button((378, child), 1)
                self.button((378, 72), 1)
                self.ready.assert_called_once_with(session=p)
                self.assertEqual(self.output, [
                    interface_output.close_sub(165, 40),
                    interface_output.open_top(161),
                    interface_output.move_sub(165, 2, 161, 96),
                    interface_output.move_sub(165, 19, 161, 78),
                ])
                self.assertFalse(welcome.awaiting_play(p))
                self.assertEqual(p.ui.overlays, mounts)
                self.assertTrue(p.ui.has_event(259, 5, 4, IfEvent.Op1))
                self.assertFalse(p.ui.modals)
                self.assertNotIn(378, p.ui.events)

    def test_only_welcome_and_session_control_reach_dispatch_until_play(self):
        p = self.player
        p.login_display = LoginDisplay.WEB
        welcome.show_welcome_screen(p)
        self.output.clear()
        complete = Mock()
        self.bus.subscribe_unbound("map_build_complete", complete)
        self.inputs.interactions = Mock(handles=lambda op: op == ClientProt.OPNPC1_V2[0])
        self.inputs._handle_move_click = Mock()
        self.inputs.packet_registry = Mock()
        self.packet(client_encoders.close_modal())
        self.packet(client_encoders.opnpc(1, 1))
        self.packet(client_encoders.resume_pause_button(378 << 16 | 72, -1))
        self.packet((ClientProt.MOVE_GAMECLICK, bytes(5)))
        self.packet((ClientProt.MAP_BUILD_COMPLETE, b""))
        self.packet((ClientProt.NO_TIMEOUT, b""))
        self.packet((ClientProt.WINDOW_STATUS, bytes(5)))
        for target, op, slot, item in (
            ((182, 8), 1, -1, -1), ((378, 6), 1, -1, -1), ((378, 72), 2, -1, -1),
            ((378, 72), 1, 0, -1), ((378, 72), 1, -1, 995),
        ):
            self.button(target, op, slot, item)
        self.inputs.interactions.handle.assert_not_called()
        self.inputs.packet_registry.get.assert_not_called()
        self.inputs._handle_move_click.assert_not_called()
        complete.assert_called_once_with(session=p)
        self.assertFalse(self.output)
        self.assertTrue(welcome.awaiting_play(p))
        self.packet((ClientProt.IF_BUTTON, (378 << 16 | 72).to_bytes(4, "big")))
        self.ready.assert_called_once_with(session=p)
        self.packet((ClientProt.MOVE_GAMECLICK, bytes(5)))
        self.inputs._handle_move_click.assert_called_once()

    def test_stale_modal_and_disconnect_do_not_reopen_the_frame(self):
        p = self.player
        welcome.show_welcome_screen(p)
        p.ui.open_modal(595, 165, 40)
        self.output.clear()
        self.button((378, 72), 1)
        self.assertFalse(welcome.awaiting_play(p))
        self.ready.assert_not_called()
        self.assertFalse(self.output)
        PlayerLogoutProcess({}, Mock()).queue_logout(p)
        self.assertIsNone(p.welcome_return_root)
        self.assertFalse(p.ui.modals)
        self.assertFalse(welcome.play(p, 72, 1, -1))
