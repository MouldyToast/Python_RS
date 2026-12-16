"""Mount lifetimes and close ordering through the revision-243 input and main phases."""
import sys
from pathlib import Path
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, patch

from api.config.refs import components
from api.parsers.dumps_loader import DumpsLoader
from net.browser_widget_actions import BrowserWidgetActions
from api.player.player import Player
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from api.player.ui.interface_events import IfCloseSub
from api.player.ui.player_interface_extensions import close_subs, open_sub, set_gameframe
from api.player_output import ui_api
from api.player_output.dialogs_plugin import DialogsPlugin
from api.player_output.interfaces import IfEvent, IF_MODAL, IF_OVERLAY
from api.script.interface_script_event_extensions import (
    on_if_close, on_if_open, on_player_if_closed, on_player_if_opened,
)
from engine.game.entity.pathing_entity import delay
from engine.game.player_queue import queue_action
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.plugin.scripts.script_context import script_context
from net.client_encoders import resume_pause_button
from net.interface_codecs import pack_combined, open_sub as open_packet
from net.protocol_defs_r243 import ClientProt, ServerProt
from tests.test_entity_clocks import world


MAIN = pack_combined(*ui_api.MAINMODAL)
FLOAT = pack_combined(*ui_api.FLOATER)
CHAT = pack_combined(*components.chatbox_chatmodal)


class UserInterfaceTests(IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        cls.dumps = DumpsLoader(Path(__file__).resolve().parents[1] / "data/osrs-dumps").load()

    def setUp(self):
        self.game, self.p, _ = world(20)
        self.context = script_context(self.game.bus)
        self.p.varps.store.defs[10670] = (100, 0, 0)
        self.p.player_info_state.active_face_entity = None
        packets = PacketHandlerRegistry()
        DialogsPlugin(packets, self.dumps).startup(self.context)
        self.game.input_process.packet_registry = packets
        self.game.input_process._players_dict = self.game._players
        self.send = self.enterContext(patch("api.player_output.output._send"))
        self.enterContext(patch("api.player_output.ui_api._send_now", self.send))
        self.launcher = ProtectedAccessLauncher()

    def reply(self, uid, sub=-1):
        (opcode, _), payload = resume_pause_button(uid, sub)
        self.p.incoming_packets.append((opcode, payload))

    async def test_static_permission_only_applies_to_null_slot(self):
        # Cache 2796 archive 3, messagebox:continue. CS2 55 -> 57 -> 2153 uses sub -1.
        p = self.p
        seen = []
        def action(access):
            ui_api.if_open_chat(p, 229, 0)
            seen.append((yield from access.pause_button()).component)
        self.launcher.launch(p, action)
        browser = BrowserWidgetActions(self.dumps)
        browser.record("if_open_sub", self.send.call_args.args[2])
        uid = pack_combined(229, 4)
        self.assertNotIn(229, p.ui.events)
        self.assertTrue(browser.allows_resume(uid, -1))
        self.assertFalse(browser.allows_resume(uid, 0))
        self.reply(uid, 0)
        await self.game.tick()
        self.assertFalse(seen)
        self.reply(uid)
        await self.game.tick()
        self.assertEqual(seen, [(229, 4)])
        self.assertFalse(p.ui.modals)

    def test_transient_player_ownership_and_protection(self):
        p = self.p
        self.assertIs(p.ui, p.player.ui)
        self.assertNotIn("ui", vars(p))
        self.assertNotIn("ui", p.player.to_save_dict())
        other = Player()
        ui_api.if_open_overlay(p, 595)
        self.assertFalse(p.is_busy)
        self.assertTrue(self.launcher.launch(p, lambda access: None))
        ui_api.if_open_floating_modal(p, 134)
        self.assertTrue(p.is_busy)
        self.assertFalse(p.is_modal_button_protected)
        self.assertFalse(self.launcher.launch(p, lambda access: None))
        self.assertFalse(other.is_busy)
        delay(p, 3)
        self.assertTrue(p.is_modal_button_protected)
        p.pending_shutdown = True
        self.assertTrue(p.is_busy)
        self.assertFalse(p.is_modal_button_protected)
        self.assertFalse(p.is_access_protected)
        self.assertTrue(self.launcher.launch(p, lambda access: access.pause_button()))
        self.assertTrue(p.is_modal_button_protected)
        self.assertFalse(p.is_access_protected)
        p.pending_shutdown = False
        ui_api.if_close(p)
        self.assertTrue(p.is_busy)
        self.assertFalse(p.ui.modals)

    def test_launch_beside_keeps_paused_access_and_deadline(self):
        p = self.p
        self.launcher.launch(p, lambda access: access.pause_button())
        original = p.active_coroutine
        delay(p, 2)
        deadline = p.delay
        seen = []
        self.assertTrue(p.is_busy)

        def side(access):
            seen.append((p.is_access_protected, p.is_modal_button_protected))
            yield from access.coroutine.pause(str)
        self.launcher.launch_beside(p, side)
        self.assertEqual(seen, [(True, True)])
        self.assertEqual(p.delay, deadline)
        self.assertIs(p.active_coroutine, original)
        self.assertTrue(original.is_suspended)
        self.launcher.launch_lenient(p, lambda access: seen.append('new'))
        self.assertEqual(seen[-1], 'new')
        self.assertIsNone(p.active_coroutine)
        self.assertFalse(original.is_suspended)

    def test_interface_hooks_unload_in_only_the_owning_world(self):
        game, other, _ = world(20)
        seen = []
        for ctx in (self.context, script_context(game.bus)):
            on_if_open(ctx, 12, lambda e: seen.append(("open", e.player)))
            on_player_if_opened(ctx, 12, lambda e: seen.append(("opened", e.player)))
            on_if_close(ctx, 12, lambda e: seen.append(("close", e.player)))
            on_player_if_closed(ctx, 12, lambda e: seen.append(("closed", e.player)))
        self.assertEqual(self.game.bus.remove_by_loader(sys.modules[__name__]), 4)
        for player, bus in ((self.p, self.game.bus), (other, game.bus)):
            open_sub(player, 12, MAIN, IF_MODAL, "bank", bus)
            close_subs(player, MAIN, bus)
        self.assertEqual([kind for kind, _ in seen], ["open", "opened", "close", "closed"])
        self.assertTrue(all(player is other for _, player in seen))

    def test_canonical_replacement_clears_descendants_without_close_packets(self):
        p, bus = self.p, self.game.bus
        set_gameframe(p, 548)
        events = []
        on_if_open(self.context, 12, lambda e: events.append(("open", e.target)))
        on_player_if_opened(self.context, 12, lambda e: events.append(("opened", e.target)))
        on_if_close(self.context, 12, lambda e: events.append(("close", e.from_component)))
        on_player_if_closed(self.context, 12, lambda e: events.append(("closed", e.from_component)))
        on_player_if_closed(self.context, 664, lambda e: events.append(("child", e.from_component)))
        with self.assertRaises(ValueError):
            on_if_close(self.context, 12, Mock())
        parent = pack_combined(12, 108)
        open_sub(p, 12, MAIN, IF_MODAL, "main", bus)
        self.assertEqual(self.send.call_args.args[2], open_packet(12, 548, 41, IF_MODAL))
        self.assertIn(MAIN, p.ui.modals)
        open_sub(p, 664, parent, IF_OVERLAY, "child", bus)
        open_sub(p, 42, pack_combined(664, 1), IF_OVERLAY, "nested", bus)
        p.ui.events.add(664, 9, 1, -1, IfEvent.PauseButton)
        p.ui.events.add(664, 9, 2, 3, 0)
        self.assertFalse(p.ui.has_event(664, 9, 2, IfEvent.PauseButton))
        self.assertTrue(p.ui.has_event(664, 9, 40000, IfEvent.PauseButton))
        p.ui.queue_close(MAIN)
        open_sub(p, 312, MAIN, IF_MODAL, "replacement", bus)
        self.assertEqual(events, [("open", MAIN), ("opened", MAIN), ("close", MAIN),
                                  ("closed", MAIN), ("child", parent)])
        self.assertFalse(p.ui.overlays)
        self.assertFalse(p.ui.close_queue)
        self.assertNotIn(664, p.ui.events)
        self.assertEqual([c.args[1] for c in self.send.call_args_list], [ServerProt.IF_OPENSUB] * 4)
        close_subs(p, MAIN, bus)
        close_subs(p, MAIN, bus)
        self.assertEqual(self.send.call_count, 5)

    async def test_encoded_overlay_resume_queues_before_resume_then_closes_before_modal(self):
        p = self.p
        trace = []
        def action(access):
            ui_api.if_open_main(p, 12)
            ui_api.if_open_overlay(p, 664, (12, 108))
            reply = yield from access.pause_button()
            trace.append((reply.component, tuple(p.ui.close_queue)))
        self.launcher.launch(p, action)
        self.reply(pack_combined(664, 9))
        await self.game.tick()
        self.assertTrue(p.active_coroutine.is_suspended)
        self.assertFalse(trace)
        ui_api.if_set_events(p, (664, 9), -1, -1, IfEvent.PauseButton)
        for group in (664, 12):
            self.game.bus.subscribe_keyed(IfCloseSub, group, lambda e: trace.append(e.interf))
        self.reply(pack_combined(664, 9))
        self.reply(pack_combined(664, 9))
        p.incoming_packets.extend([(ClientProt.CLOSE_MODAL[0], b"")] * 2)
        queue_action(p, 1, lambda _: trace.append("queue"))
        await self.game.tick()
        self.game.logout_process.queue_logout.assert_not_called()
        self.assertEqual(trace, [((664, 9), (pack_combined(12, 108),)), 664, 12, "queue"])
        self.assertFalse(p.ui.modals or p.ui.overlays or p.ui.close_queue or p.ui.close_modal)

    async def test_modal_reopened_during_close_all_disconnects_before_callbacks(self):
        p = self.p
        ui_api.if_open_main(p, 212)
        on_if_close(self.context, 212, lambda event: ui_api.if_open_main(event.player, 312))
        p.incoming_packets.append((ClientProt.CLOSE_MODAL[0], b""))
        callback = Mock()
        queue_action(p, 1, callback)
        with self.assertLogs(level="ERROR") as log:
            await self.game.tick()
        self.assertIn("Could not close all modals", str(log.output))
        self.game.logout_process.queue_logout.assert_called_once_with(p, reason="main_error")
        callback.assert_not_called()

    async def test_delay_face_refresh_and_duplicate_closes_before_callbacks(self):
        p = self.p
        trace = []
        def delayed(access):
            yield from access.delay()
            trace.append("resume")
        p.current_map_clock = p.processed_map_clock = 19
        self.launcher.launch(p, delayed)
        ui_api.if_open_overlay(p, 595)
        p.ui.queue_close(FLOAT)
        p.ui.queue_close(FLOAT)
        p.player_info_state.active_face_entity = 4
        p.player_info_state.set_face_entity.side_effect = lambda value: trace.append(value)
        on_if_close(self.context, 595, lambda e: trace.append("close"))
        queue_action(p, 1, lambda _: trace.append("callback"))
        await self.game.tick()
        self.game.logout_process.queue_logout.assert_not_called()
        self.assertEqual(trace, ["resume", -1, "close", "callback"])

    async def test_chat_replacement_cancels_old_close_until_final_reply(self):
        p = self.p
        trace = []
        def pages(access):
            yield from access.mesbox("First")
            trace.append(tuple(p.ui.close_queue))
            yield from access.mesbox("Second")
            trace.append(tuple(p.ui.close_queue))
        self.launcher.launch(p, pages)
        for page in (1, 2):
            self.reply(pack_combined(*components.messagebox_continue))
            await self.game.tick()
            self.game.logout_process.queue_logout.assert_not_called()
            self.assertEqual(trace, [(CHAT,)] * page)
            self.assertEqual(CHAT in p.ui.modals, page == 1)
            self.assertFalse(p.ui.close_queue)
        self.assertEqual(sum(c.args[1] == ServerProt.IF_CLOSESUB for c in self.send.call_args_list), 1)
