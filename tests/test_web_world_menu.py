"""Verify the browser bridge encodes world menu actions for revision 243."""

import os
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase, TestCase, skipUnless
from unittest.mock import AsyncMock, Mock

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE, requires_browser

from net.interaction_codecs_r243 import INTERACTION_PACKETS
from net.native_client_r243 import NativeClientR243
from net.protocol_defs_r243 import ClientProt


class WorldMenuWireTests(IsolatedAsyncioTestCase):
    async def test_scenery_options_preserve_slot_and_full_placed_id(self):
        client = SimpleNamespace(_writer=Mock(drain=AsyncMock()), _outbound=Mock())
        for slot in range(1, 6):
            with self.subTest(slot=slot):
                await NativeClientR243.oploc(client, slot, 70000, 3226, 3223, ctrl=True)
                opcode, payload = client._outbound.send_raw.call_args.args
                self.assertEqual(opcode, getattr(ClientProt, f"OPLOC{slot}_V3"))
                self.assertEqual(len(payload), opcode[1])
                name, decode = INTERACTION_PACKETS[opcode[0]]
                self.assertEqual(name, f"OPLOC{slot}_V3")
                self.assertEqual(decode(payload), {"x": 3226, "z": 3223, "id": 70000, "subop": 0, "ctrl": True})

    async def test_examine_uses_the_revision_243_type_id_packet(self):
        client = SimpleNamespace(_writer=Mock(drain=AsyncMock()), _outbound=Mock())
        await NativeClientR243.examine_loc(client, 70000)
        opcode, payload = client._outbound.send_raw.call_args.args
        self.assertEqual(opcode, ClientProt.EXAMINE_LOC_V2)
        self.assertEqual(payload.hex(), "017011")
        self.assertEqual(INTERACTION_PACKETS[opcode[0]][1](payload), {"type_id": 70000})

    async def test_npc_packets_distinguish_slot_index_from_examine_type(self):
        client = SimpleNamespace(_writer=Mock(drain=AsyncMock()), _outbound=Mock())
        for slot in range(1, 6):
            for ctrl in (False, True):
                with self.subTest(slot=slot, ctrl=ctrl):
                    await NativeClientR243.opnpc(client, slot, 0x1234, ctrl=ctrl)
                    opcode, payload = client._outbound.send_raw.call_args.args
                    self.assertEqual(opcode, getattr(ClientProt, f"OPNPC{slot}_V2"))
                    self.assertEqual(len(payload), opcode[1])
                    self.assertEqual(INTERACTION_PACKETS[opcode[0]][1](payload),
                                     {"index": 0x1234, "subop": 0, "ctrl": ctrl})
        await NativeClientR243.examine_npc(client, 3106)
        opcode, payload = client._outbound.send_raw.call_args.args
        self.assertEqual(opcode, ClientProt.EXAMINE_NPC)
        self.assertEqual(payload.hex(), "a20c")
        self.assertEqual(INTERACTION_PACKETS[opcode[0]][1](payload), {"type_id": 3106})
        await NativeClientR243.opnpct(client, 149 << 16, 7, 946, 0x1234, ctrl=True)
        opcode, payload = client._outbound.send_raw.call_args.args
        self.assertEqual(opcode, ClientProt.OPNPCT_V2)
        self.assertEqual(len(payload), opcode[1])
        self.assertEqual(INTERACTION_PACKETS[opcode[0]][1](payload),
                         {"index": 0x1234, "sub": 7, "obj": 946, "component": 149 << 16, "ctrl": True})


    async def test_revision_243_ground_and_player_option_wire(self):
        client = SimpleNamespace(_writer=Mock(drain=AsyncMock()), _outbound=Mock())
        for op in range(1, 6):
            await NativeClientR243.opobj(client, op, 995, 3225, 3224, ctrl=True)
            packet, payload = client._outbound.send_raw.call_args.args
            self.assertEqual(packet, getattr(ClientProt, f"OPOBJ{op}_V2"))
            self.assertEqual(len(payload), packet[1])
            self.assertEqual(INTERACTION_PACKETS[packet[0]][1](payload),
                             {"id": 995, "x": 3225, "z": 3224, "subop": 0, "ctrl": True})
        await NativeClientR243.examine_obj(client, 995, 3225, 3224)
        packet, payload = client._outbound.send_raw.call_args.args
        self.assertEqual(packet, ClientProt.EXAMINE_OBJ_V2)
        self.assertEqual(INTERACTION_PACKETS[packet[0]][1](payload),
                         {"type_id": 995, "x": 3225, "z": 3224})
        for op, encoded in enumerate(("01a301", "7fa301", "a30181", "01a3ff",
                                       "a30101", "a30181", "7fa301", "0101a3"), start=1):
            await NativeClientR243.opplayer(client, op, 0x123, ctrl=True)
            packet, payload = client._outbound.send_raw.call_args.args
            self.assertEqual(packet, getattr(ClientProt, f"OPPLAYER{op}"))
            self.assertEqual(payload.hex(), encoded)
            self.assertEqual(INTERACTION_PACKETS[packet[0]][1](payload), {"index": 0x123, "ctrl": True})


@skipUnless(TEST_CACHE, CACHE_REQUIRED)
@requires_browser
class CacheMouseoverTests(TestCase):
    def test_mouseover_script_builds_both_labels_and_respects_menu_and_settings(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        with cache_server(TEST_CACHE) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=os.environ.get("PYTHON_RS_CHROMIUM"))
            try:
                page = browser.new_page()
                url = f"http://127.0.0.1:{port}/"
                page.route(url, lambda route: route.fulfill(content_type="text/html", body="<main></main>"))
                page.goto(url)
                result = page.evaluate("""async () => {
                    const {OsrsClient, MOUSEOVER_COMPONENT} = await import("/game/OsrsClient.js");
                    const manifest = await (await fetch("/scene/manifest.json")).json();
                    let open;
                    const client = new OsrsClient(undefined, {getOpenMenu: () => open});
                    await client.initCache(manifest, {initCache() {}, queueLoad() {}});
                    client.widgetManager.resize(1000, 640);
                    await client.handleWidgetPayload({action:"set_root", groupId:161});
                    client.widgetPointer = {x: 400, y: 280};
                    client.menuActiveSimpleEntries = [
                        {option:"Open", target:"<col=00ffff>Door</col>", targetType:3},
                        {option:"Walk here"}, {option:"Examine"}, {option:"Cancel"},
                    ];
                    const widget = client.widgetManager.getWidgetByUid(MOUSEOVER_COMPONENT);
                    const text = () => (widget.children ?? []).filter(w => w.type === 4).map(w => [w.fontId, w.text, w.width]);
                    await client.prepareMouseOverFonts();
                    await client.runClientScript(4725, []);
                    client.widgetManager.ensureLayout();
                    const labels = text();
                    client.cs2Vm.varManager.setVarbit(10035, 1);
                    await client.widgetTransmitProcessor.runMouseFollowingTimers(widget);
                    client.widgetManager.ensureLayout();
                    const withoutCorner = text();
                    open = {};
                    await client.widgetTransmitProcessor.runMouseFollowingTimers(widget);
                    return {timer: widget.onTimer, labels, withoutCorner, whileOpen: text()};
                }""")
            finally:
                browser.close()
        self.assertEqual(result["timer"], [4725])
        self.assertEqual([label[:2] for label in result["labels"]], [
            [496, "Open <col=00ffff>Door</col></col> / 2 more options"],
            [495, "Open <col=00ffff>Door</col>"],
            [494, "+2 options"],
        ])
        self.assertTrue(all(width > 0 for _, _, width in result["labels"]))
        self.assertEqual(result["withoutCorner"], result["labels"][1:])
        self.assertEqual(result["whileOpen"], [])
