"""Revision-243 inventory scripts, cache icons, and widget action payloads."""

from base64 import b64encode
import logging
import os
import struct
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase, skipUnless
from api.player.player import Player
from api.inv_plugin.held_op_script import HeldOpScript
from api.player.protect.protected_access_launcher import ProtectedAccessLauncher
from engine.plugin.scripts.script_context import script_context
from engine.events.event_bus import EventBus
from unittest.mock import AsyncMock, Mock, patch

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE, requires_browser

from api.combat.combat_weapon.combat_equipment import inventory_events_mask
from api.player_output.interfaces import IfEvent
from net import interface_codecs, interface_output
from net.interface_codecs import decode_if_buttond, decode_if_buttont, decode_if_subop
from api.player_output.output import _send_inv, _send_inv_partial
from engine.game.map_clock import MapClock
from api.game_process.player.player_input_process import PlayerInputProcess
from net.interaction_codecs_r243 import decode_oploct_v3
from net.native_client_r243 import NativeClientR243
from net.packet_framing import JagBuf
from net.protocol_defs_r243 import ClientProt


def packet(kind, payload):
    return {"type": kind, "bytes": b64encode(payload).decode("ascii")}


class InventoryInputTests(TestCase):
    def test_native_input_rechecks_item_after_the_packet_was_queued(self):
        inventory = [(1323, 1)]
        session = SimpleNamespace(username="test", invs={93: inventory})
        dispatcher = PlayerInputProcess(MapClock(), Mock(), Mock(handles=lambda opcode: False), None, None, None)
        dispatcher._handle_if_button = Mock()
        payload = struct.pack(">IHHB", 149 << 16, 0, 1323, 3)
        dispatcher._handle_client_packet(session, ClientProt.IF_BUTTONX[0], payload)
        dispatcher._handle_if_button.assert_called_once_with(session, 149, 0, 3, sub=0, obj=1323)
        dispatcher._handle_if_button.reset_mock()
        inventory[0] = (995, 1)
        dispatcher._handle_client_packet(session, ClientProt.IF_BUTTONX[0], payload)
        dispatcher._handle_if_button.assert_not_called()

    @patch("api.player_output.output._send_inv")
    def test_native_drag_rechecks_source_and_target_then_resends_snapshot(self, send_inv):
        inventory = [(1323, 1), (995, 700)]
        session = Player(username="test", invs={93: inventory}, varps=Mock(flush_changed=lambda: ()))
        bus = EventBus()
        HeldOpScript(bus, Mock(), ProtectedAccessLauncher()).startup(script_context(bus))
        self.enterContext(patch("api.player_output.ui_api.if_close"))
        dispatcher = PlayerInputProcess(MapClock(), None, None, bus, None, None)
        fields = {
            "sel_interface": 149, "sel_component": 0, "sel_sub": 0, "sel_obj": 1323,
            "tgt_interface": 149, "tgt_component": 0, "tgt_sub": 1, "tgt_obj": -1,
        }
        dispatcher._handle_if_buttond(session, fields)
        self.assertEqual(inventory, [(1323, 1), (995, 700)])
        send_inv.assert_called_once_with(session, 93, inventory)
        dispatcher._handle_if_buttond(session, {**fields, "tgt_obj": 995})
        self.assertEqual(inventory, [(995, 700), (1323, 1)])

    def test_native_inventory_subop_checks_the_slot_before_dispatch(self):
        inventory = [(13280, 1)]
        session = SimpleNamespace(invs={93: inventory})
        bus = Mock()
        dispatcher = PlayerInputProcess(MapClock(), None, None, bus, None, None)
        info = {"interface_id": 149, "component_id": 0, "sub": 0,
                "obj": 13280, "op": 6, "subop": 3}
        dispatcher._handle_if_subop(session, info)
        args, kwargs = bus.publish.call_args
        self.assertEqual(args[0], "if_subop")
        self.assertEqual(kwargs, {"session": session, "obj": 13280, "op": 4, "subop": 4, "sub": 0})
        bus.reset_mock()
        inventory[0] = (995, 1)
        dispatcher._handle_if_subop(session, info)
        bus.publish.assert_not_called()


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
@requires_browser
class InventoryTests(TestCase):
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
                    await client.widgetTransmitProcessor.processWidgetTransmits();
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
                    await client.widgetTransmitProcessor.processWidgetTransmits();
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
                    await client.widgetTransmitProcessor.processWidgetTransmits();
                    const rejected = [children[0].hidden, children[3].itemId, client.pendingInventoryMovePredictions.length];
                    await drag(3, 0);
                    await send("intervening");
                    await client.widgetTransmitProcessor.processWidgetTransmits();
                    const corrected = [children[0].hidden, children[2].hidden, children[3].itemId];
                    return {empty, state, sprites, sent, hiddenAfterUpdate, moves, during, after, rejected, corrected,
                        menu, selected, targetingMenu, cancelled, consumed, invalidated, shifted, shiftDisabled, indexed, stamina};
                }""", {
                    "root": packet("if_open_top", interface_output.open_top(161)[1]),
                    "inventory": packet("if_open_sub", interface_codecs.open_sub(149, 161, 79, 1)),
                    "flags": packet("if_set_events_v2", interface_codecs.set_events(149, 0, start=0, end=27, mask=inventory_events_mask(IfEvent))),
                    "shiftOn": packet("varp_large", enabled.to_bytes()),
                    "shiftOff": packet("varp_large", disabled.to_bytes()),
                    "full": full,
                    "partial": partial,
                    "firstSwap": first_swap,
                    "secondSwap": second_swap,
                    "intervening": intervening,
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
        self.assertEqual(result["sent"], [
            {"type": "widget_action", "uid": 149 << 16, "slot": 0, "op": 3, "itemId": 1323},
            {"type": "widget_action", "uid": 149 << 16, "slot": 1, "op": 7, "itemId": 995},
            {"type": "widget_action", "uid": 149 << 16, "slot": 5, "op": 6, "itemId": 13280, "subOpId": 4},
            {"type": "inventory_use_on", "payload": {
                "slot": 0, "itemId": 1323, "target": {"kind": "inv", "slot": 1, "itemId": 995},
            }},
        ])
        self.assertTrue(result["hiddenAfterUpdate"])
        self.assertEqual(result["moves"], [[1, 0, 995, -1], [0, 3, 995, -1], [3, 0, 995, -1], [3, 0, 995, -1]])
        self.assertEqual(result["during"], [True, 995, 1])
        self.assertEqual(result["after"], [True, 995, 0])
        self.assertEqual(result["rejected"], [True, 995, 0])
        self.assertEqual(result["corrected"], [True, True, 995])
