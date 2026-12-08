"""Exercise the TSPS widget mount and transmit path with revision-243 cache 2777."""

from base64 import b64encode
import logging
import os
from pathlib import Path
from unittest import TestCase, skipUnless
from unittest.mock import patch

from api.player_output.interfaces import build_if_close_sub, build_if_open_sub, build_if_open_top
from api.player_output.output import _build_update_stat, _send_inv, _send_inv_partial
from net.packet_framing import JagBuf


def packet(kind, payload):
    return {"type": kind, "bytes": b64encode(payload).decode("ascii")}


def varp(id, value):
    payload = JagBuf()
    payload.p1_alt1(value)
    payload.p2_alt3(id)
    return packet("varp_small", payload.to_bytes())


@skipUnless(os.environ.get("PYTHON_RS_CACHE_2777"), "Set PYTHON_RS_CACHE_2777 to run the cache-backed test")
class CombatOptionsTests(TestCase):
    def test_resizable_combat_mount_and_weapon_changes(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        cache = Path(os.environ["PYTHON_RS_CACHE_2777"])
        logger = logging.getLogger("websockets.server")
        self.addCleanup(logger.setLevel, logger.level)
        logger.setLevel(logging.CRITICAL)

        # Native gameframe mounts group 593 at 161:76. Cache scripts 7592,
        # 7593 and 7603 use worn inv 94 and DB table 78 for names and stances.
        worn = [None] * 14
        with patch("api.player_output.output._send") as capture:
            worn[3] = (1323, 1)
            _send_inv(None, 94, worn)
            scimitar = packet("update_inv_full", capture.call_args.args[2])
            worn[3] = (841, 1)
            _send_inv_partial(None, 94, worn, [3])
            shortbow = packet("update_inv_partial", capture.call_args.args[2])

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
                    const manifest = await (await fetch("/scene/manifest.json")).json();
                    const client = new OsrsClient();
                    await client.initCache(manifest, {initCache() {}, queueLoad() {}});
                    const manager = client.widgetManager;
                    manager.resize(1000, 640);
                    const send = key => client.applyServerPacket(packets[key], performance.now(), 1);
                    const widget = child => manager.getWidgetByUid((593 << 16) | child);
                    const pane = (161 << 16) | 76;
                    const stone = manager.getWidgetByUid.bind(manager, (161 << 16) | 59);
                    const active = () => [client.cs2Vm.varManager.getVarcInt(171),
                        manager.isEffectivelyHidden(pane), stone().spriteId, stone().actions[0]];
                    const read = () => [
                        widget(3).text,
                        [6, 10, 14, 18].flatMap(id => widget(id).hidden ? [] : [widget(id + 3).text]),
                        widget(36).text,
                    ];
                    await Promise.all([send("root"), send("mount")]);
                    client.stopClientTickLoop();
                    const tabs = [active()];
                    const router = new WidgetActionRouter(client, () => undefined);
                    const clickTab = () => router.handleWidgetAction(stone(), 1);
                    await clickTab();
                    tabs.push(active());
                    await clickTab();
                    tabs.push(active());
                    const states = [read()];
                    const transmit = () => client.widgetTransmitProcessor.processWidgetTransmits();
                    await Promise.all([send("scimitar"), send("swordCategory")]);
                    await transmit();
                    states.push(read());
                    client.handleSidePanelHotkey({key: "Escape", preventDefault() {}});
                    await client.widgetPacketQueue;
                    tabs.push(active());
                    await Promise.all([send("shortbow"), send("bowCategory"), send("stat")]);
                    await transmit();
                    const hiddenState = read();
                    await clickTab();
                    await transmit();
                    tabs.push(active());
                    states.push(read());
                    await send("retaliateOff");
                    await transmit();
                    states.push(read());
                    client.widgetPointer = {x: 850, y: 350};
                    const retaliate = widget(32);
                    await client.executeScriptListener(retaliate, retaliate.onMouseRepeat);
                    await client.widgetTransmitProcessor.processWidgetTimers();
                    await send("close");
                    return {
                        states,
                        tabs,
                        hiddenState,
                        stat: client.widgetStats.get(0),
                        closed: !widget(3) && !manager.interfaceParents.has((161 << 16) | 76),
                    };
                }""", {
                    "root": packet("if_open_top", build_if_open_top(161)),
                    "mount": packet("if_open_sub", build_if_open_sub(593, 161, 76)),
                    "close": packet("if_close_sub", build_if_close_sub(161, 76)),
                    "scimitar": scimitar,
                    "shortbow": shortbow,
                    "swordCategory": varp(843, 9),
                    "bowCategory": varp(843, 3),
                    "retaliateOff": varp(172, 1),
                    "stat": packet("update_stat", _build_update_stat(0, 15, 1154, 3)),
                })
            finally:
                browser.close()
        self.assertEqual(result["states"], [
            ["Unarmed", ["Punch", "Kick", "Block"], "Auto Retaliate<br>(On)"],
            ["Iron scimitar", ["Chop", "Slash", "Lunge", "Block"], "Auto Retaliate<br>(On)"],
            ["Shortbow", ["Accurate", "Rapid", "Longrange"], "Auto Retaliate<br>(On)"],
            ["Shortbow", ["Accurate", "Rapid", "Longrange"], "Auto Retaliate<br>(Off)"],
        ])
        self.assertEqual(result["tabs"], [
            [3, True, -1, "Combat Options"],
            [0, False, 1026, "Combat Options"],
            [0, False, 1026, "Combat Options"],
            [3, True, -1, "Combat Options"],
            [0, False, 1026, "Combat Options"],
        ])
        self.assertEqual(result["hiddenState"], result["states"][1])
        self.assertEqual(result["stat"], {"id": 0, "xp": 1154, "level": 15, "baseLevel": 10, "invisibleBoost": 3})
        self.assertTrue(result["closed"])
