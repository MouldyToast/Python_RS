"""Revision-243 inventory scripts, cache icons, and widget action payloads."""

from base64 import b64encode
from collections import deque
import logging
import os
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase, skipUnless
from unittest.mock import AsyncMock, Mock, patch

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE

from api.combat.combat_commons.types import CombatState
from api.inv_plugin.held_op_script import INVENTORY_EVENTS, HeldOpScript
from api.player_output import dialogs
from api.player_output.interfaces import IfEvent, InterfaceState
from engine.events.event_bus import EventBus
from engine.game.inv import _get_inv
from engine.game.item import item_stack
from engine.game.player_queue import delay, has_action, weak_queue
from engine.packet_handler_registry import PacketHandlerRegistry
from engine.process.player_logout_process import PlayerLogoutProcess
from net import client_encoders
from net.messages import MoveGameClick
from net.player_info import PlayerInfoState
from net.protocol import encode_game_click, encode_inv_full, encode_varp
from net.script_codecs import run_client_script
from net import interface_codecs, interface_output
from net.interface_codecs import decode_if_buttond, decode_if_buttont, decode_if_subop
from api.player_output.output import _send_inv, _send_inv_partial
from engine.process.player_input_process import PlayerInputProcess
from net.interaction_codecs_r243 import decode_oploct_v3
from net.native_client_r243 import NativeClientR243
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ClientProt, ServerProt


def packet(kind, payload):
    return {"type": kind, "bytes": b64encode(payload).decode("ascii")}


class DestroyConfirmationTests(TestCase):
    def setUp(self):
        bus = EventBus()
        server = SimpleNamespace(bus=bus, packet_registry=PacketHandlerRegistry())
        equipment = Mock()
        equipment.iops.return_value = {5: "Destroy"}
        equipment.wearpos.return_value = (None, None, None)
        ctx = SimpleNamespace(server=server, equipment=equipment)
        server.combat_system = SimpleNamespace(inv_comp=(149, 0), equip_ctx=ctx)
        HeldOpScript().startup(bus, server)
        dialogs.register_dialog_packets(bus, server.packet_registry)
        self.inputs = PlayerInputProcess(Mock(), Mock(handles=lambda opcode: False), bus, None, Mock(),
                                         packet_registry=server.packet_registry)
        self.player = SimpleNamespace(
            username="test", invs={}, hp=10, combat=CombatState(), ui=InterfaceState(bus),
            packet_writer=Mock(), writer=Mock(), player_info_state=PlayerInfoState(1),
            varps=Mock(flush_changed=lambda: ()), logged_in=True, incoming_packets=deque(),
            cur_x=3200, cur_z=3200, cur_level=0, running=False, interaction=None,
        )
        self.inv = _get_inv(self.player)
        self.inv[0] = (995, 10)
        self.open = client_encoders.if_buttonx(149 << 16, 7, 0, 995)
        self.yes = client_encoders.resume_pause_button(584 << 16, 1)

    def send(self, *packets):
        for prot, payload in packets:
            self.player.incoming_packets.append((prot[0], payload))
        self.inputs.process(self.player)
        self.inputs.logout_process.queue_logout.assert_not_called()

    def test_replaced_chat_and_stack_survive_stale_yes(self):
        for replace in (True, False):
            with self.subTest(replace_stack=replace):
                self.inv[0] = (995, 10)
                self.send(self.open)
                callback = Mock()
                dialogs.mesbox(self.player, "Replacement", callback)
                if replace:
                    self.inv[0] = (995, 20)
                item = self.inv[0]
                self.send(self.yes, client_encoders.resume_pause_button(229 << 16 | 4, -1))
                self.assertIs(self.inv[0], item)
                callback.assert_called_once_with()

    def test_changed_item_is_never_destroyed(self):
        for replacement in ((995, 20), item_stack(995, 10, {"charges": 3}), (385, 1)):
            with self.subTest(replacement=replacement):
                self.inv[0] = (995, 10)
                self.send(self.open)
                self.inv[0] = replacement
                self.send(self.yes)
                self.assertIs(self.inv[0], replacement)

    def test_only_granted_live_answer_can_consume_the_prompt(self):
        self.send(self.open)
        ui = self.player.ui
        self.assertTrue(ui.has_event(584, 0, 1, IfEvent.PauseButton))
        self.send(client_encoders.resume_pause_button(584 << 16 | 1, 1),
                  client_encoders.resume_pause_button(584 << 16, 2),
                  client_encoders.resume_pause_button(584 << 16, -1))
        ui.clear_events(584)
        self.send(self.yes)
        self.assertTrue(ui.contains_modal(584))
        self.assertEqual(self.inv[0], (995, 10))
        ui.set_events(584, 0, 0, 1, IfEvent.PauseButton)
        self.send(self.yes, self.yes)
        self.assertIsNone(self.inv[0])
        self.assertFalse(ui.contains_modal(584))
        self.assertNotIn(584, ui.events)
        output = [call.args[0] for call in self.player.packet_writer.send_raw.call_args_list]
        self.assertEqual(output.count(ServerProt.UPDATE_INV_FULL), 1)
        self.assertEqual(output.count(ServerProt.IF_CLOSESUB), 1)
        self.assertLess(output.index(ServerProt.IF_CLOSESUB), output.index(ServerProt.UPDATE_INV_FULL))

    def test_delayed_chat_consumes_only_granted_replies_and_releases_busy(self):
        player = self.player
        player.varps.get_varbit.return_value = 0
        callback = Mock()
        for group, child, sub, show in (
            (584, 0, 1, lambda: self.send(self.open)),
            (229, 4, -1, lambda: dialogs.mesbox(player, "Continue", callback)),
            (193, 0, 1, lambda: dialogs.item_statement(player, 995, "Coins", callback, busy=True)),
            (11, 4, -1, lambda: dialogs.double_item_statement(player, 995, 385, "Items", callback)),
            (219, 1, 1, lambda: dialogs.choice_dialog(player, "Choose", ["Yes"], callback, busy=True)),
        ):
            with self.subTest(group=group):
                show()
                uid = group << 16 | child
                reply = client_encoders.resume_pause_button(uid, sub)
                delay(player, 2)
                self.send(client_encoders.resume_pause_button(uid, 7))
                self.assertTrue(player.ui.contains_modal(group))
                if group in (193, 219):
                    self.assertEqual(player.busy_modal, dialogs.CHAT_MODAL)
                self.send(reply)
                self.assertFalse(player.ui.modals)
                self.assertNotIn(group, player.ui.events)
                self.assertIsNone(getattr(player, "busy_modal", None))
                delay(player, 0)
                self.send(reply)
                callback.assert_not_called()
                self.assertEqual(self.inv[0], (995, 10))

    def test_no_close_walk_and_logout_cancel(self):
        for packet in (client_encoders.resume_pause_button(584 << 16, 0), client_encoders.close_modal(),
                       encode_game_click(MoveGameClick(3201, 3200, 0))):
            with self.subTest(packet=packet[0]):
                self.send(self.open, packet, self.yes)
                self.assertEqual(self.inv[0], (995, 10))
                self.assertNotIn(584, self.player.ui.events)
        self.send(self.open)
        PlayerLogoutProcess({}, Mock()).queue_logout(self.player)
        dialogs.handle_resume_pausebutton(self.inputs.bus, self.player, (584, 0, 1), {})
        self.assertEqual(self.inv[0], (995, 10))
        self.assertFalse(self.player.ui.modals)

    def test_ordinary_destroy_requires_the_original_slot_and_metadata(self):
        self.inv[0] = item_stack(995, 10, {"charges": 1})
        self.send(self.open)
        self.inv[0].meta["charges"] = 2
        self.send(self.yes)
        self.assertEqual(self.inv[0].meta["charges"], 2)
        self.send(self.open)
        self.inv[1], self.inv[0] = self.inv[0], None
        self.inv[0] = item_stack(995, 10, {"charges": 2})
        self.send(self.yes)
        self.assertIsNotNone(self.inv[0])
        self.assertIsNotNone(self.inv[1])

    def test_message_requires_its_granted_continue_button(self):
        callback = Mock()
        dialogs.mesbox(self.player, "Continue", callback)
        self.send(client_encoders.resume_pause_button(229 << 16, 1))
        callback.assert_not_called()
        self.send(client_encoders.resume_pause_button(229 << 16 | 4, -1))
        callback.assert_called_once_with()


class InventoryInputTests(TestCase):
    def setUp(self):
        self.bus = EventBus()
        ctx = SimpleNamespace(server=SimpleNamespace(bus=self.bus))
        combat = SimpleNamespace(inv_comp=(149, 0), equip_ctx=ctx)
        HeldOpScript().startup(self.bus, SimpleNamespace(combat_system=combat))
        self.player = SimpleNamespace(
            username="test", invs={}, hp=10, combat=CombatState(), ui=InterfaceState(),
            packet_writer=Mock(), writer=Mock(), player_info_state=PlayerInfoState(1),
            varps=Mock(flush_changed=lambda: ()),
        )
        self.inv = _get_inv(self.player)
        self.inputs = PlayerInputProcess(Mock(), Mock(handles=lambda opcode: False), self.bus, None, None)

    def send(self, packet):
        self.player.packet_writer.reset_mock()
        (opcode, _), payload = packet
        self.inputs._handle_client_packet(self.player, opcode, payload)
        return [c.args for c in self.player.packet_writer.send_raw.call_args_list]

    def test_native_input_rechecks_item_after_the_packet_was_queued_and_on_close(self):
        self.inv[0] = (1323, 1)
        wield = Mock()
        self.bus.subscribe("held_op2", 1323, wield)
        packet = client_encoders.if_buttonx(149 << 16, 3, 0, 1323)
        self.send(packet)
        wield.assert_called_once()
        wield.reset_mock()
        action = self.player.interaction = object()
        self.inv[0] = (995, 1)
        self.assertEqual(self.send(packet), [encode_inv_full(93, self.inv)[:2]])
        self.inv[0] = (1323, 1)
        def replace_item(session):
            _get_inv(session)[0] = (995, 1)

        self.bus.subscribe_unbound("dialog_close", replace_item)
        self.assertEqual(self.send(packet), [encode_inv_full(93, self.inv)[:2]])
        wield.assert_not_called()
        self.assertIs(self.player.interaction, action)

    def test_native_drag_rechecks_both_items_and_preserves_interaction(self):
        self.inv[:2] = [(1323, 1), (995, 700)]
        weak_queue(self.player, "catch", 5, Mock())
        action = self.player.interaction = SimpleNamespace()
        for source, target in ((1323, -1), (385, 995), (1323, 995)):
            with self.subTest(source=source, target=target):
                packets = self.send(client_encoders.if_buttond(149 << 16, 0, 1, source, target))
                self.assertEqual(packets, [encode_inv_full(93, self.inv)[:2]])
                swapped = (source, target) == (1323, 995)
                self.assertEqual(self.inv[0][0], 995 if swapped else 1323)
        self.send(client_encoders.if_buttond(149 << 16, 1, 3, 1323, 6512))
        self.assertEqual(self.inv[:4], [(995, 700), None, None, (1323, 1)])
        self.assertIs(self.player.interaction, action)
        self.assertTrue(has_action(self.player, "catch"))

    def test_inventory_reorder_after_script_6013_redraws_widgets(self):
        self.inv[:2] = [(1323, 1), (995, 700)]
        for target, displayed_source in ((1, 995), (3, 6512)):
            with self.subTest(target=target):
                source = 0 if target == 1 else 1
                packets = self.send(client_encoders.if_buttond(
                    149 << 16, source, target, displayed_source, 1323))
                self.assertEqual(self.inv[target], (1323, 1))
                self.assertEqual(packets, [encode_inv_full(93, self.inv)[:2]])
        self.assertEqual(self.inv[:4], [(995, 700), None, None, (1323, 1)])

    def test_browser_sends_original_ids_and_cannot_replay_the_swap(self):
        self.player.browser_client = True
        self.inv[:2] = [(1323, 1), (995, 700)]
        drag = client_encoders.if_buttond(149 << 16, 0, 1, 1323, 995)
        self.send(drag)
        self.send(drag)
        self.assertEqual(self.inv[:2], [(995, 700), (1323, 1)])

    def test_native_inventory_subop_checks_the_slot_and_modal_before_dispatch(self):
        self.inv[0] = (13280, 1)
        handler = Mock()
        self.bus.subscribe("held_subop4", 13280, handler)
        packet = client_encoders.if_subop(149 << 16, 6, 0, 13280, 4)
        self.player.open_modal_ifaces = [12, 15]
        self.send(packet)
        self.assertEqual(self.player.open_modal_ifaces, [12, 15])
        handler.assert_not_called()
        self.player.open_modal_ifaces = []
        self.send(packet)
        handler.assert_called_once_with(session=self.player, container=self.inv, obj_id=13280, op=4, subop=4, slot=0)
        self.inv[0] = (995, 1)
        self.assertEqual(self.send(packet), [encode_inv_full(93, self.inv)[:2]])
        self.assertEqual(handler.call_count, 1)

    def test_item_use_waits_for_release_and_resolves_the_reversed_pair_once(self):
        self.inv[:2] = [(1511, 1), (946, 1)]
        use = Mock()
        self.bus.subscribe("held_u", EventBus.compose_key(946, 1511), use)
        action = self.player.interaction = object()
        self.player.player_info_state.set_face_entity(5)
        packet = client_encoders.if_buttont(149 << 16, 0, 1, 1511, 946)
        delay(self.player, 1)
        self.assertEqual(self.send(packet), [encode_inv_full(93, self.inv)[:2]])
        self.assertIs(self.player.interaction, action)
        self.assertEqual(self.player.player_info_state.pending_face_entity, 5)
        delay(self.player, 0)
        self.inv[1] = None
        self.assertEqual(self.send(packet), [encode_inv_full(93, self.inv)[:2]])
        use.assert_not_called()
        self.inv[1] = (946, 1)
        self.send(packet)
        use.assert_called_once_with(session=self.player, first_obj=946, first_slot=1, second_obj=1511, second_slot=0)
        self.assertIsNone(self.player.interaction)
        self.assertEqual(self.player.player_info_state.pending_face_entity, -1)


class InventoryWireTests(IsolatedAsyncioTestCase):
    async def test_if_buttond_revision_243_field_order(self):
        client = SimpleNamespace(_writer=Mock(drain=AsyncMock()), _outbound=Mock())
        await NativeClientR243.if_buttond(client, 149 << 16, 2, 7, 1323, -1)
        opcode, payload = client._outbound.send_raw.call_args.args
        self.assertEqual(opcode, ClientProt.IF_BUTTOND)
        self.assertEqual(len(payload), 16)
        self.assertEqual(decode_if_buttond(payload), {
            "sel_interface": 149, "sel_component": 0, "sel_sub": 2, "sel_obj": 1323,
            "tgt_interface": 149, "tgt_component": 0, "tgt_sub": 7, "tgt_obj": -1,
        })

    async def test_if_buttont_revision_243_field_order(self):
        client = SimpleNamespace(_writer=Mock(drain=AsyncMock()), _outbound=Mock())
        await NativeClientR243.if_buttont(client, 149 << 16, 2, 7, 946, 1511)
        opcode, payload = client._outbound.send_raw.call_args.args
        self.assertEqual(opcode, ClientProt.IF_BUTTONT)
        self.assertEqual(payload.hex(), "87000000950002000095000005e703b2")
        self.assertEqual(decode_if_buttont(payload), {
            "sel_interface": 149, "sel_component": 0, "sel_sub": 2, "sel_obj": 946,
            "tgt_interface": 149, "tgt_component": 0, "tgt_sub": 7, "tgt_obj": 1511,
        })

    async def test_if_subop_revision_243_field_order(self):
        client = SimpleNamespace(_writer=Mock(drain=AsyncMock()), _outbound=Mock())
        await NativeClientR243.if_subop(client, 149 << 16, 6, 4, 13280, 4)
        opcode, payload = client._outbound.send_raw.call_args.args
        self.assertEqual(opcode, ClientProt.IF_SUBOP)
        self.assertEqual(payload.hex(), "00950000000433e00603")
        self.assertEqual(decode_if_subop(payload), {
            "interface_id": 149, "component_id": 0, "sub": 4, "obj": 13280, "op": 6, "subop": 3,
        })

    async def test_oploct_v3_keeps_placement_id_and_inventory_slot(self):
        client = SimpleNamespace(_writer=Mock(drain=AsyncMock()), _outbound=Mock())
        await NativeClientR243.oploct(client, 149 << 16, 1, 946, 70000, 3222, 3218, ctrl=True)
        opcode, payload = client._outbound.send_raw.call_args.args
        self.assertEqual(opcode, ClientProt.OPLOCT_V3)
        self.assertEqual(len(payload), 16)
        self.assertEqual(decode_oploct_v3(payload), {
            "component": 149 << 16, "sub": 1, "obj": 946, "id": 70000,
            "x": 3222, "z": 3218, "ctrl": True,
        })


@skipUnless(TEST_CACHE, CACHE_REQUIRED)
class InventoryTests(TestCase):
    def test_destroy_prompt_cache_buttons_and_keyboard(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server
        from net.browser_server import _UI_PACKET_TYPES
        from net.browser_widget_actions import BrowserWidgetActions

        player = SimpleNamespace(ui=InterfaceState(), writer=Mock(), packet_writer=Mock(),
                                 varps=Mock(flush_changed=lambda: ()))
        dialogs.confirm_destroy(player, (995, 10), "Destroy coins?", "Test warning", Mock())
        ui = BrowserWidgetActions()
        packets = []
        for call in player.packet_writer.send_raw.call_args_list:
            prot, payload = call.args
            kind = _UI_PACKET_TYPES[prot[0]]
            ui.record(kind, payload)
            packets.append(packet(kind, payload))
        with cache_server(TEST_CACHE) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=os.environ.get("PYTHON_RS_CHROMIUM"))
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{port}/")
                result = page.evaluate("""async packets => {
                    const { OsrsClient } = await import("/game/OsrsClient.js");
                    const { WidgetActionRouter } = await import("/game/widgets/WidgetActionRouter.js");
                    const { sendResumePauseButton } = await import("/network/serverConnection/outgoing/widgets.js");
                    const { InputManager } = await import("/game/InputManager.js");
                    const { processWidgetKeyboardInput } = await import("/game/widgets/input/widgetKeyboardInput.js");
                    const client = new OsrsClient();
                    const manifest = await (await fetch("/scene/manifest.json")).json();
                    await client.initCache(manifest, {initCache() {}, queueLoad() {}});
                    const manager = client.widgetManager;
                    manager.resize(1000, 640);
                    await client.handleWidgetPayload({action:"set_root", groupId:161});
                    await client.handleWidgetPayload({action:"open_sub", targetUid:(161 << 16) | 96, groupId:162, mode:1});
                    const sent = [];
                    const socket = {readyState:WebSocket.OPEN, send:msg => sent.push(JSON.parse(msg))};
                    client.sendResumePauseButton = (...args) => sendResumePauseButton(socket, ...args);
                    const router = new WidgetActionRouter(client, () => socket);
                    const input = new InputManager(document.createElement("canvas"));
                    for (const action of [1, 3, "y", "n"]) {
                        for (const p of packets) await client.applyServerPacket(p, performance.now(), 1);
                        client.stopClientTickLoop();
                        const item = manager.getWidgetByUid((584 << 16) | 5);
                        if (item.itemId !== 995 || item.itemQuantity !== 10) throw Error("Wrong confirmation item");
                        if (typeof action === "number") {
                            await router.handleWidgetAction(manager.getWidgetByUid((584 << 16) | action), 1);
                        } else {
                            await processWidgetKeyboardInput(client, input.keyDown(new KeyboardEvent("keydown",
                                {key:action, keyCode:action.toUpperCase().charCodeAt(0), cancelable:true})));
                        }
                        await client.handleWidgetPayload({action:"close_sub", targetUid:(162 << 16) | 568});
                    }
                    return sent;
                }""", packets)
            finally:
                browser.close()
        uid = 584 << 16
        self.assertEqual(result, [dict(type="resume_pause_button", uid=uid, slot=i) for i in (1, 0, 1, 0)])
        bus = EventBus()
        dialogs.register_dialog_packets(bus, PacketHandlerRegistry())
        for reply in result:
            self.assertTrue(ui.allows_resume(reply["uid"], reply["slot"], bus))
        self.assertFalse(ui.allows_resume(uid, 2, bus))
        ui.record("if_open_sub", interface_codecs.open_sub(229, 162, 568, 0))
        self.assertFalse(ui.allows_resume(uid, 1, bus))

    def test_inventory_cache_grid_transmits_and_item_sprites(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        cache = TEST_CACHE
        logger = logging.getLogger("websockets.server")
        self.addCleanup(logger.setLevel, logger.level)
        logger.setLevel(logging.CRITICAL)

        # Native inv 93 feeds 149:0 at 161:79. Script 6007 creates the slots;
        # 6010 and 6011 update them, with ops enabled per child by IF_SETEVENTS.
        items = [(1323, 1), (995, 1500), (1324, 1), None, (2957, 1), (13280, 1)] + [None] * 22
        enabled = JagBuf()
        enabled.p4_alt3(1 << 17)
        enabled.p2_alt2(1055)
        disabled = JagBuf()
        disabled.p4_alt3(0)
        disabled.p2_alt2(1055)
        with patch("api.player_output.output._send") as capture:
            _send_inv(None, 93, items)
            full = packet("update_inv_full", capture.call_args.args[2])
            items[0] = None
            _send_inv_partial(None, 93, items, [0])
            partial = packet("update_inv_partial", capture.call_args.args[2])
            items[0], items[1] = items[1], items[0]
            _send_inv(None, 93, items)
            first_swap = packet("update_inv_full", capture.call_args.args[2])
            items[3], items[0] = items[0], items[3]
            _send_inv(None, 93, items)
            second_swap = packet("update_inv_full", capture.call_args.args[2])
            items[2] = None
            _send_inv_partial(None, 93, items, [2])
            intervening = packet("update_inv_partial", capture.call_args.args[2])
        with cache_server(cache) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("PYTHON_RS_CHROMIUM"),
                args=["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
            )
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{port}/")
                result = page.evaluate("""async packets => {
                    const { OsrsClient } = await import("/game/OsrsClient.js");
                    const { WidgetActionRouter } = await import("/game/widgets/WidgetActionRouter.js");
                    const { ItemIconRenderer } = await import("/ui/item/ItemIconRenderer.js");
                    const { completeInventoryDrag } = await import("/game/widgets/input/widgetReleaseInput.js");
                    const { getPrimaryWidgetAction } = await import("/game/widgets/input/widgetPrimaryAction.js");
                    const { widgetEntriesToSimple } = await import("/ui/menu/MenuBridge.js");
                    const { deriveMenuEntriesForWidget } = await import("/widgets/menu/utils.js");
                    const manifest = await (await fetch("/scene/manifest.json")).json();
                    const client = new OsrsClient();
                    await client.initCache(manifest, {initCache() {}, queueLoad() {}});
                    const manager = client.widgetManager;
                    manager.resize(1000, 640);
                    const send = key => client.applyServerPacket(packets[key], performance.now(), 1);

                    await Promise.all([send("root"), send("inventory"), send("flags")]);
                    client.stopClientTickLoop();
                    const grid = manager.getWidgetByUid(149 << 16);
                    const children = grid.children;
                    const empty = children.length === 28 && children.every(widget => widget.hidden);
                    client.cs2Vm.varManager.setVarbit(11556, 1);
                    await send("full");
                    client.widgetTransmitProcessor.processWidgetTransmits();
                    await client.processScriptEvents();
                    const [weapon, coins, note] = children;
                    const state = [weapon.x, weapon.y, weapon.actions[2], coins.itemQuantity, note.itemId];
                    const icons = new ItemIconRenderer(client.cs2Factory.getModelLoader(), client.cs2Factory.getTextureLoader());
                    const renders = await Promise.all([weapon, coins, note].map(widget => icons.renderToCanvas(
                        client.cs2Types.objTypeLoader, widget.itemId, widget.itemQuantity,
                        {outline: widget.borderType, shadow: widget.graphicShadow, quantityMode: widget.itemQuantityMode},
                    )));
                    const sprites = renders.map(({canvas, showQuantity}) => {
                        const pixels = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height).data;
                        return [canvas.width, canvas.height, pixels.some((value, index) => index % 4 === 3 && value), showQuantity];
                    });
                    const sent = [];
                    const router = new WidgetActionRouter(client, () => ({
                        readyState: WebSocket.OPEN,
                        send: payload => sent.push(JSON.parse(payload)),
                    }));
                    await router.handleWidgetAction(weapon, 3);
                    await router.handleWidgetAction(coins, 7);
                    const cape = children[5];
                    const capeEntries = widgetEntriesToSimple(deriveMenuEntriesForWidget(manager, cape));
                    const features = capeEntries.find(entry => entry.option === "Features").subEntries;
                    const indexed = widgetEntriesToSimple([{op: 6, subOptions: ["First", "", "Third"]}])[0].subEntries;
                    const stamina = features.find(entry => entry.option === "Stamina Boost");
                    await router.handleWidgetAction(cape, stamina.op, stamina.opSubIndex);
                    const menu = deriveMenuEntriesForWidget(manager, weapon).map(entry => entry.option);
                    const shiftAction = widget => getPrimaryWidgetAction(deriveMenuEntriesForWidget(
                        manager, widget, client.clientState.selectedItem,
                        client.clientState.shiftClickDrop ? client.cs2Types.objTypeLoader.load(widget.itemId) : undefined));
                    await send("shiftOn");
                    const shifted = [shiftAction(weapon).option, shiftAction(weapon).op,
                        shiftAction(children[4]).option, shiftAction(children[4]).op];
                    await send("shiftOff");
                    const shiftDisabled = shiftAction(weapon).option;
                    await router.handleWidgetAction(weapon, 0);
                    const selected = client.clientState.selectedItem?.itemId;
                    const targetingMenu = deriveMenuEntriesForWidget(manager, coins, client.clientState.selectedItem);
                    client.clientState.selectedItem.enteredAt -= 50;
                    await router.handleWidgetAction(weapon, 0);
                    const cancelled = !client.clientState.selectedItem;
                    await router.handleWidgetAction(weapon, 0);
                    client.clientState.selectedItem.enteredAt -= 50;
                    await router.handleWidgetAction(coins, 0);
                    const consumed = !client.clientState.selectedItem;
                    await router.handleWidgetAction(weapon, 0);
                    await send("partial");
                    const invalidated = !client.clientState.selectedItem;
                    client.widgetTransmitProcessor.processWidgetTransmits();
                    await client.processScriptEvents();
                    const hiddenAfterUpdate = weapon.hidden;
                    const parent = {x: 0, y: 0, widget: grid};
                    const moves = [];
                    const drag = async (from, to) => {
                        const widget = children[from];
                        await client.executeScriptListener(widget, widget.onDrag);
                        const item = children[to];
                        await completeInventoryDrag(client, {
                            parent, widget, itemId: widget.itemId, count: widget.itemQuantity,
                        }, {x: 0, y: 0}, {x: item.x + 5, y: item.y + 5}, parent,
                        (...args) => { moves.push(args); return true; });
                    };
                    await drag(1, 0);
                    await drag(0, 3);
                    await send("firstSwap");
                    const during = [children[0].hidden, children[3].itemId, client.pendingInventoryMovePredictions.length];
                    await send("secondSwap");
                    const after = [children[0].hidden, children[3].itemId, client.pendingInventoryMovePredictions.length];
                    await drag(3, 0);
                    await send("secondSwap");
                    client.widgetTransmitProcessor.processWidgetTransmits();
                    await client.processScriptEvents();
                    const rejected = [children[0].hidden, children[3].itemId, client.pendingInventoryMovePredictions.length];
                    await drag(3, 0);
                    await send("intervening");
                    client.widgetTransmitProcessor.processWidgetTransmits();
                    await client.processScriptEvents();
                    const corrected = [children[0].hidden, children[2].hidden, children[3].itemId];
                    for (const key of ["fee", "locked", "chest", "retrieval", "chestFlags"]) await send(key);
                    const chest = manager.getWidgetByUid(602 << 16 | 3).children;
                    const button = manager.getWidgetByUid(602 << 16 | 6);
                    const locked = button.actions[0];
                    await router.handleWidgetAction(button, 1);
                    await send("paid");
                    await send("unlocked");
                    client.widgetTransmitProcessor.processWidgetTransmits();
                    await client.processScriptEvents();
                    const retrieval = [locked, button.actions[0], chest.length, chest[0].itemId,
                        deriveMenuEntriesForWidget(manager, chest[0]).map(entry => entry.option)];
                    await router.handleWidgetAction(chest[0], 2);
                    return {retrieval, empty, state, sprites, sent, hiddenAfterUpdate, moves, during, after, rejected, corrected,
                        menu, selected, targetingMenu, cancelled, consumed, invalidated, shifted, shiftDisabled, indexed, stamina};
                }""", {
                    "root": packet("if_open_top", interface_output.open_top(161)[1]),
                    "inventory": packet("if_open_sub", interface_codecs.open_sub(149, 161, 79, 1)),
                    "flags": packet("if_set_events_v2", interface_codecs.set_events(149, 0, start=0, end=27, mask=INVENTORY_EVENTS)),
                    "shiftOn": packet("varp_large", enabled.to_bytes()),
                    "shiftOff": packet("varp_large", disabled.to_bytes()),
                    "full": full,
                    "partial": partial,
                    "firstSwap": first_swap,
                    "secondSwap": second_swap,
                    "intervening": intervening,
                    "fee": packet("run_client_script", run_client_script(3478, 1000, 0)[1]),
                    "locked": packet("varp_small", encode_varp(261, 39, "")[1]),
                    "chest": packet("update_inv_full", encode_inv_full(525, [(385, 1)] + [None] * 119)[1]),
                    "retrieval": packet("if_open_sub", interface_codecs.open_sub(602, 161, 16, 0)),
                    "chestFlags": packet("if_set_events_v2", interface_codecs.set_events(
                        602, 3, start=0, end=119, mask=IfEvent.Op2 | IfEvent.Op9 | IfEvent.Op10)),
                    "paid": packet("run_client_script", run_client_script(3478, 0, 0)[1]),
                    "unlocked": packet("varp_small", encode_varp(261, 38, "")[1]),
                })
            finally:
                browser.close()
        self.assertTrue(result["empty"])
        self.assertEqual(result["state"], [16, 8, "Wield", 1500, 1324])
        self.assertEqual(result["sprites"], [[36, 32, True, False], [36, 32, True, True], [36, 32, True, True]])
        self.assertLess(result["menu"].index("Wield"), result["menu"].index("Use"))
        self.assertLess(result["menu"].index("Use"), result["menu"].index("Drop"))
        self.assertEqual([entry["opSubIndex"] for entry in result["indexed"]], [1, 3])
        self.assertEqual(result["stamina"], {"option": "Stamina Boost", "target": "", "op": 6, "opSubIndex": 4})
        self.assertEqual(result["shifted"], ["Drop", 7, "Fill", 6])
        self.assertEqual(result["shiftDisabled"], "Wield")
        self.assertEqual(result["selected"], 1323)
        self.assertEqual(result["targetingMenu"], [{"option": "Use", "op": 0, "target": "Iron scimitar -> Coins"}])
        self.assertTrue(result["cancelled"])
        self.assertTrue(result["consumed"])
        self.assertTrue(result["invalidated"])
        self.assertEqual(result["retrieval"][:4], ["Unlock", "Take-All", 120, 385])
        self.assertCountEqual(result["retrieval"][4], ["Take-All", "Value", "Examine"])
        self.assertEqual(result["sent"], [
            {"type": "widget_action", "uid": 149 << 16, "slot": 0, "op": 3, "itemId": 1323},
            {"type": "widget_action", "uid": 149 << 16, "slot": 1, "op": 7, "itemId": 995},
            {"type": "widget_action", "uid": 149 << 16, "slot": 5, "op": 6, "itemId": 13280, "subOpId": 4},
            {"type": "inventory_use_on", "payload": {
                "slot": 0, "itemId": 1323, "target": {"kind": "inv", "slot": 1, "itemId": 995},
            }},
            {"type": "widget_action", "uid": 602 << 16 | 6, "slot": -1, "op": 1},
            {"type": "widget_action", "uid": 602 << 16 | 3, "slot": 0, "op": 2, "itemId": 385},
        ])
        self.assertTrue(result["hiddenAfterUpdate"])
        self.assertEqual(result["moves"], [[source, target, 995, -1, 149 << 16]
                                           for source, target in ((1, 0), (0, 3), (3, 0), (3, 0))])
        self.assertEqual(result["during"], [True, 995, 1])
        self.assertEqual(result["after"], [True, 995, 0])
        self.assertEqual(result["rejected"], [True, 995, 0])
        self.assertEqual(result["corrected"], [True, True, 995])
