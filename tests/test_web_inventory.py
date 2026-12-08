"""Revision-243 inventory scripts, cache icons, and widget action payloads."""

from base64 import b64encode
import logging
import os
from pathlib import Path
import struct
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

from api.combat.combat_weapon.combat_equipment import inventory_events_mask
from api.player_output.interfaces import IfEvent, build_if_open_sub, build_if_open_top, build_if_set_events_from_mask
from api.player_output.output import _send_inv, _send_inv_partial
from engine.process.player_input_process import PlayerInputProcess
from net.protocol_defs_r243 import ClientProt


def packet(kind, payload):
    return {"type": kind, "bytes": b64encode(payload).decode("ascii")}


class InventoryInputTests(TestCase):
    def test_native_input_rechecks_item_after_the_packet_was_queued(self):
        inventory = [(1323, 1)]
        session = SimpleNamespace(username="test", invs={93: inventory})
        dispatcher = PlayerInputProcess(Mock(), Mock(handles=lambda opcode: False), None, None, None)
        dispatcher._handle_if_button = Mock()
        payload = struct.pack(">IHHB", 149 << 16, 0, 1323, 3)
        dispatcher._handle_client_packet(session, ClientProt.IF_BUTTONX[0], payload)
        dispatcher._handle_if_button.assert_called_once_with(session, 149, 0, 3, sub=0)
        dispatcher._handle_if_button.reset_mock()
        inventory[0] = (995, 1)
        dispatcher._handle_client_packet(session, ClientProt.IF_BUTTONX[0], payload)
        dispatcher._handle_if_button.assert_not_called()


@skipUnless(os.environ.get("PYTHON_RS_CACHE_2777"), "Set PYTHON_RS_CACHE_2777 for cache-backed verification")
class InventoryTests(TestCase):
    def test_inventory_cache_grid_transmits_and_item_sprites(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        cache = Path(os.environ["PYTHON_RS_CACHE_2777"])
        logger = logging.getLogger("websockets.server")
        self.addCleanup(logger.setLevel, logger.level)
        logger.setLevel(logging.CRITICAL)

        # Native inv 93 feeds 149:0 at 161:79. Script 6007 creates the slots;
        # 6010 and 6011 update them, with ops enabled per child by IF_SETEVENTS.
        items = [(1323, 1), (995, 1500), (1324, 1)] + [None] * 25
        with patch("api.player_output.output._send") as capture:
            _send_inv(None, 93, items)
            full = packet("update_inv_full", capture.call_args.args[2])
            items[0] = None
            _send_inv_partial(None, 93, items, [0])
            partial = packet("update_inv_partial", capture.call_args.args[2])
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
                    await send("partial");
                    await client.widgetTransmitProcessor.processWidgetTransmits();
                    return {empty, state, sprites, sent, hiddenAfterUpdate: weapon.hidden};
                }""", {
                    "root": packet("if_open_top", build_if_open_top(161)),
                    "inventory": packet("if_open_sub", build_if_open_sub(149, 161, 79)),
                    "flags": packet("if_set_events_v2", build_if_set_events_from_mask(
                        149, 0, start=0, end=27, mask=inventory_events_mask(IfEvent))),
                    "full": full,
                    "partial": partial,
                })
            finally:
                browser.close()
        self.assertTrue(result["empty"])
        self.assertEqual(result["state"], [16, 8, "Wield", 1500, 1324])
        self.assertEqual(result["sprites"], [[36, 32, True, False], [36, 32, True, True], [36, 32, True, True]])
        self.assertEqual(result["sent"], [
            {"type": "widget_action", "uid": 149 << 16, "slot": 0, "op": 3, "itemId": 1323},
            {"type": "widget_action", "uid": 149 << 16, "slot": 1, "op": 7, "itemId": 995},
        ])
        self.assertTrue(result["hiddenAfterUpdate"])
