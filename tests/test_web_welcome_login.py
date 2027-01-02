"""Exercise welcome login through the real WebGL and native revision-243 servers."""
import asyncio
from collections import deque
from contextlib import asynccontextmanager
from time import monotonic
from urllib.parse import urlsplit
import base64
from io import BytesIO
import json
import logging
import os
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


@asynccontextmanager
async def live_playwright():
    """On Linux leave one available core for the server and test event loop."""
    from playwright.async_api import async_playwright

    cpus = os.sched_getaffinity(0) if hasattr(os, "sched_getaffinity") else set()
    separate = len(cpus) >= 4
    try:
        if separate:
            os.sched_setaffinity(0, cpus - {min(cpus)})
        async with async_playwright() as playwright:
            if separate:
                os.sched_setaffinity(0, {min(cpus)})
            yield playwright
    finally:
        if separate:
            os.sched_setaffinity(0, cpus)


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class WelcomeLoginTests(unittest.TestCase):
    def test_live_login_play_escape_and_bypasses(self):
        asyncio.run(self.verify_login())

    # Explicit unittest targets for diagnosis. Discovery runs the complete journey once.
    def run_first(self):
        asyncio.run(self.verify_login("first"))

    def run_play(self):
        asyncio.run(self.verify_login("play"))

    def run_escape(self):
        asyncio.run(self.verify_login("escape"))

    def run_mobile(self):
        asyncio.run(self.verify_login("mobile"))

    async def verify_login(self, only=None):
        from PIL import Image

        import config
        from api.grand_exchange import ge_price_manager
        from game_server import OsrsServer
        from net import browser_server
        from net.browser_server import serve_browser
        from net.crypto import get_modulus_hex

        cache = TEST_CACHE
        logger = logging.getLogger("websockets.server")
        self.addCleanup(logger.setLevel, logger.level)
        logger.setLevel(logging.CRITICAL)
        with TemporaryDirectory(prefix="pythonrs-welcome-") as directory:
            temp = Path(directory)
            with patch.object(config, "SAVES_DIR", temp / "players"), patch.object(
                ge_price_manager, "PRICE_FILE", str(temp / "ge_prices.json"),
            ):
                server = OsrsServer(cache, host="127.0.0.1", port=0, rsa_key_path=temp / "rsa.pem")
                self.tick_times = deque(maxlen=120)
                server.game.bus.subscribe_unbound("start_cycle", self.record_tick)
                await server.start()
                try:
                    native_port = server._server.sockets[0].getsockname()[1]
                    browser_port = self.local_port()
                    self.enterContext(patch.object(browser_server, "handle_http",
                                                   instrument_http(browser_server.handle_http)))
                    async with serve_browser(
                        browser_port, native_port, int(get_modulus_hex(server.rsa_key), 16),
                        game=server.game, cache_dir=cache,
                    ), live_playwright() as playwright:
                        browser = await playwright.chromium.launch(
                            executable_path=os.environ.get("PYTHON_RS_CHROMIUM"),
                            args=["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
                        )
                        try:
                            if only in ("play", "escape", "mobile"):
                                await self.seed_returning(server, native_port, int(get_modulus_hex(server.rsa_key), 16))
                            else:
                                page, trace = await self.login(browser, browser_port)
                                await page.locator("#session:not([hidden])").wait_for(timeout=60000)
                                self.assertFalse(trace["welcome"])
                                self.assertNotIn(378, trace["roots"])
                                await self.verify_minimap(page, trace)
                                await self.verify_xp_orb(page)
                                await self.verify_world_map_open_and_escape(page, trace)
                                session = next(iter(server.game._players.values()))
                                await self.verify_side_frame(page, session)
                                await self.verify_chatbox(page)
                                self.stock(session)
                                await self.verify_equipment(page, session, trace)
                                await self.verify_fairy_ring(page, server.game, session)
                                await self.verify_logout(page, server, session, trace)
                                await self.disconnect(page, server)

                            for action, child in (("play", 72), ("escape", 3)):
                                if only and only != action:
                                    continue
                                page, trace = await self.login(browser, browser_port, hold_world=action == "play", scenario=action)
                                overlay = page.locator("canvas.widget-overlay[data-root='378']:not([hidden])")
                                if action == "play":
                                    await page.wait_for_function("""() => window.testReleaseWorld &&
                                        window.testWidgetRoot() === 378""", timeout=60000)
                                    self.assertTrue(await page.locator("#login").is_visible())
                                    self.assertEqual(await overlay.count(), 0)
                                    await page.evaluate("() => window.testReleaseWorld()")
                                await overlay.wait_for(timeout=60000)
                                self.assertEqual(await page.evaluate("() => window.testGameState()"), 30)
                                self.assertTrue(trace["welcome"])
                                self.assertEqual(trace["roots"][:2], [161, 378])
                                await page.evaluate("""() => {
                                    window.testWelcomeScene = window.testCurrentScene();
                                    const manager = window.testWidgetsOverlay().client.widgetManager;
                                    window.testPreparedGameframe = manager.loadedGroups.get(161);
                                    window.testPreparedChatbox = manager.loadedGroups.get(162);
                                    window.testLoginVisibilityChanges = [];
                                    const observer = new MutationObserver(changes => {
                                        window.testLoginVisibilityChanges.push(...changes.map(change => change.target.id));
                                    });
                                    for (const id of ["login", "session"]) {
                                        observer.observe(document.getElementById(id), {attributeFilter: ["hidden"]});
                                    }
                                }""")
                                if action == "play":
                                    self.assertTrue(await page.evaluate("""() => {
                                        const overlay = window.testWidgetsOverlay();
                                        return overlay.client.renderer.minimapView.maps.length > 0 && !overlay.minimap.clickGeometry;
                                    }"""))
                                    self.assertEqual(await page.evaluate("""() =>
                                        window.testCurrentScene().testLocAnimation(24970, 3205, 3221)?.seqId"""), 478)
                                    for _ in range(20):
                                        pixels = Image.open(BytesIO(await page.screenshot(timeout=20000))).convert("RGB")
                                        r, g, b = pixels.getpixel((590, 357))
                                        if r > g + 12 and r > b + 12:
                                            break
                                        await asyncio.sleep(0.1)
                                    self.assertEqual(pixels.getpixel((8, 550)), (0, 0, 0))
                                    # The cache's red Play button is drawn over the masked world.
                                    self.assertGreater(r, g + 12)
                                    self.assertGreater(r, b + 12)
                                    await overlay.click(position={"x": 500, "y": 330}, click_count=2)
                                else:
                                    await page.keyboard.press("Escape")
                                await page.locator("canvas.widget-overlay[data-root='161']:not([hidden])").wait_for(timeout=60000)
                                await page.wait_for_function("() => !window.testWorldImageMasked()")
                                self.assertTrue(await page.evaluate("() => window.testWelcomeScene === window.testCurrentScene()"))
                                self.assertEqual(await page.evaluate("() => window.testLoginVisibilityChanges"), [])
                                self.assertTrue(await page.evaluate("""() => {
                                    const manager = window.testWidgetsOverlay().client.widgetManager;
                                    return manager.root === window.testPreparedGameframe &&
                                        manager.groups.get(162) === window.testPreparedChatbox;
                                }"""))
                                self.assertEqual(trace["roots"], [161, 378, 161])
                                self.assertEqual(trace["actions"], [child])
                                if action == "play":
                                    await self.verify_minimap(page, trace)
                                    session = next(iter(server.game._players.values()))
                                    await page.set_viewport_size({"width": 1120, "height": 680})
                                    await self.verify_side_frame(page, session)
                                    await self.verify_chatbox(page)
                                    await self.verify_inventory_clicks(page, session, trace, server.game)
                                await self.disconnect(page, server)

                            if only in (None, "mobile"):
                                page, trace = await self.login(browser, browser_port, mobile=True, scenario="mobile")
                                await page.locator("#session:not([hidden])").wait_for(timeout=60000)
                                self.assertFalse(trace["welcome"])
                                self.assertNotIn(378, trace["roots"])
                                await self.disconnect(page, server)
                        except Exception as error:
                            if getattr(self, "page", None) and not self.page.is_closed():
                                await self.report_failure(server, error)
                            raise
                        finally:
                            await browser.close()
                finally:
                    await server.stop()

    @staticmethod
    def stock(session):
        from engine.game.inv import INV_INVENTORY, get_inv
        backpack = get_inv(session, INV_INVENTORY)
        backpack[0:6] = [(1323, 1), (946, 1), (1511, 1), (385, 1), (13280, 1), (8008, 3)]

    async def seed_returning(self, server, port, modulus):
        """Create an isolated save via the native server for a focused returning login."""
        from net.native_client_r243 import NativeClientR243
        native = await NativeClientR243.connect("127.0.0.1", port, modulus, "welcome test", "local-test-1234")
        try:
            await asyncio.wait_for(native.initial_position(), 10)
            async with asyncio.timeout(10):
                while not (session := server.game._players.get(native.player_index)) or not session.fully_ready:
                    await asyncio.sleep(0.05)
            self.stock(session)
        finally:
            await native.close()
        await self.wait_disconnected(server)

    def record_tick(self, tick, **_):
        self.tick_times.append((tick, monotonic()))

    async def report_failure(self, server, error):
        """Collect bounded diagnostics without masking the test failure or logging credentials."""
        from tempfile import mkdtemp
        try:
            path = Path(mkdtemp(prefix="welcome-", dir=os.environ.get("PYTHON_RS_TEST_LOGS")))
            error.add_note(f"Welcome diagnostics: {path}")
            state = dict(scenario=self.scenario, tick=server.game.tick, events=list(self.events),
                         elapsed=round(monotonic() - self.started, 2), error=type(error).__name__)
            state["tick_times"] = [(tick, round(t - self.started, 3))
                                   for tick, t in self.tick_times if t >= self.started]
            (path / "state.json").write_text(json.dumps(state, indent=2))
            async with asyncio.timeout(5):
                state["client"] = await self.page.evaluate("""() => {
                    const overlay = window.testWidgetsOverlay?.();
                    return {status: document.querySelector("#status")?.textContent,
                        game: window.testGameState?.(), root: window.testWidgetRoot?.(),
                        active: overlay?.canvas.dataset.activeGroup,
                        menu: overlay?.menu?.entries.map(e => e.option),
                        cape: overlay?.client.widgetManager.getWidgetByUid((387 << 16) | 16)?.actions};
                }""")
                (path / "state.json").write_text(json.dumps(state, indent=2))
                await self.page.screenshot(path=path / "failure.png", timeout=3000,
                                           mask=[self.page.locator("#password")])
        except Exception as diagnostic:
            error.add_note(f"Diagnostic capture incomplete: {diagnostic}")

    @staticmethod
    async def wait_state(predicate, label):
        try:
            async with asyncio.timeout(10):
                while not predicate():
                    await asyncio.sleep(0.05)
        except TimeoutError as error:
            raise AssertionError(f"Missing server or packet state: {label}") from error

    async def widget_point(self, page, group, child, slot=None):
        handle = await page.wait_for_function("""([group, child, slot]) => {
            const overlay = window.testWidgetsOverlay();
            const parent = overlay?.client.widgetManager.getWidgetByUid((group << 16) | child);
            const widget = slot === null ? parent : parent?.children?.[slot];
            const rect = overlay?.hitRects.find(hit => hit.widget === widget);
            if (!rect) return;
            const {left, top} = overlay.canvas.getBoundingClientRect();
            return [left + (rect.x0 + rect.x1) / 2, top + (rect.y0 + rect.y1) / 2];
        }""", arg=[group, child, slot])
        return await handle.json_value()

    async def verify_equipment(self, page, session, trace):
        await page.mouse.click(*await self.widget_point(page, 161, 63))
        await page.mouse.click(*await self.widget_point(page, 387, 1))
        await page.wait_for_function("""() => {
            const manager = window.testWidgetsOverlay().client.widgetManager;
            return manager.getWidgetByUid(85 << 16)?.children?.[0]?.itemId === 1323 &&
                manager.getWidgetByUid((84 << 16) | 24)?.text === "Stab: +0";
        }""")
        self.assertEqual(session.open_modal_ifaces, [84, 85])
        from net.player_codecs import run_weight
        from net.session_output import send
        send(session, *run_weight(-7), "UPDATE_RUNWEIGHT")
        await page.wait_for_function("""() => window.testWidgetsOverlay().client.widgetManager
            .getWidgetByUid((84 << 16) | 50)?.text === "-7 kg" """)
        send(session, *run_weight(0), "UPDATE_RUNWEIGHT")
        start = await self.widget_point(page, 85, 0, 0)
        end = await self.widget_point(page, 85, 0, 6)
        await page.mouse.move(*start)
        await page.mouse.down()
        await page.mouse.move(*end, steps=5)
        await page.wait_for_function("() => !!window.testWidgetsOverlay().drag")
        await page.mouse.up()
        async with asyncio.timeout(10):
            while session.debug_inv[6] != (1323, 1):
                await asyncio.sleep(0.05)
        await page.mouse.click(*end)
        await page.wait_for_function("""() => {
            const manager = window.testWidgetsOverlay().client.widgetManager;
            return manager.getWidgetByUid((84 << 16) | 13)?.children?.[1]?.itemId === 1323 &&
                manager.getWidgetByUid((84 << 16) | 24)?.text !== "Stab: +0";
        }""")
        self.assertEqual(session.worn[3], (1323, 1))
        await page.mouse.click(*await self.widget_point(page, 84, 13))
        await page.wait_for_function("""() => window.testWidgetsOverlay().client.widgetManager
            .getWidgetByUid(85 << 16)?.children?.[0]?.itemId === 1323""")
        self.assertIsNone(session.worn[3])
        self.assertIn(dict(type="widget_action", uid=85 << 16, slot=6, op=1, itemId=1323), trace["widgetPackets"])
        await page.mouse.click(*await self.widget_point(page, 84, 3, 11))
        await page.wait_for_function("""() => {
            const groups = window.testWidgetsOverlay().client.widgetManager.groups;
            return !groups.has(84) && !groups.has(85);
        }""")
        # IF_CLOSE removes the local groups before the server consumes CLOSE_MODAL.
        # The next loc_op2 is injected directly and must not overtake that packet.
        await self.wait_state(lambda: not session.open_modal_ifaces, "equipment closed")

    async def verify_fairy_ring(self, page, game, session):
        self.assertTrue(game.bus.publish("loc_op2", 29495, session=session))
        await page.wait_for_function("""() => {
            const {cs2Vm, widgetManager} = window.testWidgetsOverlay().client;
            return cs2Vm.varManager.getVarcInt(5) === 28 &&
                widgetManager.getWidgetByUid((381 << 16) | 14)?.text.includes("Mudskipper Point");
        }""")
        await page.mouse.click(*await self.widget_point(page, 398, 19))
        await page.wait_for_function("""() => window.testWidgetsOverlay().client.widgetManager
            .getWidgetByUid((398 << 16) | 3)?.rotationZ === 1536""")
        await self.wait_state(lambda: session.varps.get_varbit(3985) == 1, "varbit 3985 = 1")
        self.assertEqual(session.varps.get_varbit(3985), 1)
        await page.mouse.click(*await self.widget_point(page, 381, 15))
        await page.mouse.click(*await self.widget_point(page, 381, 141))
        await page.wait_for_function("""() => window.testWidgetsOverlay().client.widgetManager
            .getWidgetByUid((398 << 16) | 26)?.text === "Mudskipper Point" """)
        await self.wait_state(lambda: session.varps.get_varbit(20240) == 67, "varbit 20240 = 67")
        self.assertEqual(session.varps.get_varbit(20240), 67)
        await page.mouse.click(*await self.widget_point(page, 381, 161))
        await page.wait_for_function("""() => window.testWidgetsOverlay().client.widgetManager
            .getWidgetByUid((381 << 16) | 141)?.hidden""")
        await self.wait_state(lambda: session.varps.get_varbit(20240) == 0, "varbit 20240 = 0")
        self.assertEqual(session.varps.get_varbit(20240), 0)
        await page.mouse.click(*await self.widget_point(page, 398, 27))
        await page.wait_for_function("""() => {
            const {cs2Vm, widgetManager} = window.testWidgetsOverlay().client;
            return cs2Vm.varManager.getVarcInt(5) === 0 &&
                !widgetManager.groups.has(381) && !widgetManager.groups.has(398);
        }""")
        await self.wait_state(lambda: not session.open_modal_ifaces, "fairy ring closed")
        self.assertFalse(session.open_modal_ifaces)

    async def verify_logout(self, page, server, session, trace):
        await page.mouse.click(*(await self.widget_point(page, 161, 46)))
        logout = await self.widget_point(page, 182, 8)
        session.combat.last_combat = server.game.tick
        await page.mouse.click(*logout)
        await page.wait_for_function("""() => window.testWidgetsOverlay().client.chatHistory.getMessagesOfType(0)
            .some(line => line.text === "You can't log out until 10 seconds after the end of combat.")""")
        self.assertTrue(session.logged_in)
        self.assertNotIn("logout_response", trace)

        await page.mouse.click(*await self.widget_point(page, 182, 3))
        await page.mouse.click(*await self.widget_point(page, 69, 5))
        await page.wait_for_function("() => !window.testWidgetsOverlay().client.widgetManager.groups.has(69)")
        await page.mouse.click(*await self.widget_point(page, 182, 3))
        switcher_logout = await self.widget_point(page, 69, 25)
        self.assertEqual(session.open_modal_ifaces, [None, 69])
        available_tick = session.combat.last_combat + 16
        async with asyncio.timeout(15):
            while server.game.tick < available_tick:
                await asyncio.sleep(0.1)
        await page.mouse.click(*switcher_logout)
        await page.locator("#session").wait_for(state="hidden")
        self.assertEqual(trace["logout_response"], {"success": True})
        controls = [(msg["uid"] >> 16, msg["uid"] & 65535) for msg in trace["widgetPackets"]
                    if msg["uid"] >> 16 in (182, 69)]
        self.assertEqual(controls, [(182, 8), (182, 3), (69, 5), (182, 3), (69, 25)])
        self.assertNotIn("generic_logout", trace)
        self.assertTrue(await page.locator("#login").is_visible())
        self.assertEqual(await page.locator("#status").text_content(), "")
        self.assertEqual(await page.evaluate("() => window.testWidgetRoot()"), -1)

    async def verify_music_tab(self, page, session):
        async def displayed(row, name):
            await page.wait_for_function("""([row, name]) => {
                const client = window.testWidgetsOverlay().client;
                return client.cs2Vm.varManager.getVarp(3883) === row &&
                    client.widgetManager.getWidgetByUid((239 << 16) | 4).text === name;
            }""", arg=[row, name], polling=50)

        async with asyncio.timeout(15):
            buttons = await page.wait_for_function("""() => {
                const overlay = window.testWidgetsOverlay();
                const {left, top} = overlay.canvas.getBoundingClientRect();
                const points = [15, 17, 16].map(child => {
                    const widget = overlay.client.widgetManager.getWidgetByUid((239 << 16) | child);
                    const rect = overlay.hitRects.find(hit => hit.widget === widget);
                    if (rect) return [left + (rect.x0 + rect.x1) / 2, top + (rect.y0 + rect.y1) / 2];
                });
                return points.every(Boolean) && points;
            }""", polling=50)
            shuffle, skip, single = await buttons.json_value()
            await page.mouse.click(*shuffle)
            while session.music_mode != 1 or session.music_track is None:
                await asyncio.sleep(0.05)
            previous = session.music_track
            await page.mouse.click(*skip)
            while session.music_track is previous or session.music_track is None:
                await asyncio.sleep(0.05)
            skipped = session.music_track
            await page.mouse.click(*single)
            while session.music_mode != 2:
                await asyncio.sleep(0.05)
            # CS2 9290 recreates the jukebox children when varp 3883 changes.
            await displayed(skipped.dbrow_id, skipped.display_name)
            for slot, row, name in ((810, 7073, "All Aboard"), (3, 2513, "Adventure")):
                await page.mouse.click(*await self.widget_point(page, 239, 11, slot))
                await displayed(row, name)
                self.assertEqual(session.music_track.dbrow_id, row)

    async def verify_settings_side(self, page, session):
        async def click(child, read, expected):
            await page.mouse.click(*await self.widget_point(page, 116, child))
            async with asyncio.timeout(10):
                while read() != expected:
                    await asyncio.sleep(0.05)

        def panel():
            return session.varps.get_varbit(9683)

        def volume():
            return session.varps.get_varp(3796)

        await click(66, panel, 1)
        previous = volume()
        x, y = await self.widget_point(page, 116, 94)
        await page.mouse.click(x + (27 if previous > 90 else -27), y)
        async with asyncio.timeout(10):
            while volume() == previous:
                await asyncio.sleep(0.05)
        selected = volume()
        self.assertTrue(0 < selected < 100)
        await click(96, volume, 0)
        await click(96, volume, selected)
        await click(67, panel, 2)
        await click(58, panel, 0)

    async def verify_side_frame(self, page, session):
        from api.player_output.interfaces import IF_MODAL
        from net import interface_output, interface_codecs
        from api.player_output.ui_api import _send_now
        from net.protocol_defs_r243 import ServerProt

        groups = [593, 320, 629, 149, 387, 541, 218, 7, 109, 429, 182, 116, 216, 239]
        stones = [*range(59, 66), *range(43, 50)]
        await page.wait_for_function("""({groups, stones}) => {
            const overlay = window.testWidgetsOverlay();
            if (!overlay || overlay.canvas.hidden || overlay.canvas.dataset.activeGroup !== "149") return false;
            const manager = overlay.client.widgetManager;
            if (manager.canvasWidth !== overlay.canvas.clientWidth || manager.canvasHeight !== overlay.canvas.clientHeight) return false;
            if (!(manager.interfaceParents.get((629 << 16) | 43)?.group === 399 &&
                groups.every((group, i) => manager.interfaceParents.get((161 << 16) | (76 + i))?.group === group))) return false;
            const hits = new Map(overlay.hitRects.map(rect => [rect.widget.uid, rect.widget]));
            const graphics = [38, 39, 40, 41, 57, ...stones.map(id => id + 7), 62];
            return graphics.every(id => {
                const widget = hits.get((161 << 16) | id);
                return widget && overlay.textures.sprites.get(widget.spriteId);
            }) && stones.every(id => hits.get((161 << 16) | id)?.onOp?.[0] === 914);
        }""", arg={"groups": groups, "stones": stones}, timeout=45000)
        art = await page.evaluate("""() => {
            const overlay = window.testWidgetsOverlay();
            // The backing, columns and trim must reach the WebGL overlay.
            overlay.draw();
            const gl = overlay.renderer.gl;
            return [38, 39, 40, 41, 57].map(id => {
                const {x0, x1, y0, y1} = overlay.hitRects.find(r => r.widget.uid === ((161 << 16) | id));
                const pixel = new Uint8Array(4);
                gl.readPixels((x0 + x1) >> 1, gl.drawingBufferHeight - 1 - ((y0 + y1) >> 1),
                    1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
                return pixel[3] > 0;
            });
        }""")
        self.assertEqual(art, [True] * 5)
        points = await page.evaluate("""stones => {
            const overlay = window.testWidgetsOverlay();
            const {left, top} = overlay.canvas.getBoundingClientRect();
            return stones.map(id => {
                const {x0, x1, y0, y1} = overlay.hitRects.find(r => r.widget.uid === ((161 << 16) | id));
                return [left + (x0 + x1) / 2, top + (y0 + y1) / 2];
            });
        }""", stones)

        async def assert_selected(index):
            await page.wait_for_function("""({index, groups, stones}) => {
                const overlay = window.testWidgetsOverlay();
                const {widgetManager: manager, cs2Vm} = overlay.client;
                return overlay.canvas.dataset.activeGroup === String(groups[index]) &&
                    cs2Vm.varManager.getVarcInt(171) === index &&
                    groups.every((_, i) => manager.isEffectivelyHidden((161 << 16) | (76 + i)) === (i !== index)) &&
                    stones.every((id, i) => (manager.getWidgetByUid((161 << 16) | id).spriteId >= 0) === (i === index)) &&
                    overlay.hitRects.some(({widget}) => widget.groupId === groups[index]);
            }""", arg={"groups": groups, "stones": stones, "index": index}, timeout=10000)

        await assert_selected(3)
        for index, point in enumerate(points):
            await page.mouse.click(*point)
            await assert_selected(index)
            if index == 13:
                await self.verify_music_tab(page, session)
            if index == 11:
                await self.verify_settings_side(page, session)
            if index == 2:
                for control, group in (
                    ((629, 18), 259), ((629, 2), 712), ((712, 3, 3), 399),
                    ((629, 2), 712), ((712, 3, 4), 259), ((629, 10), 399),
                ):
                    await page.mouse.click(*await self.widget_point(page, *control))
                    await page.wait_for_function("""group => {
                        const overlay = window.testWidgetsOverlay();
                        const manager = overlay.client.widgetManager;
                        if (manager.interfaceParents.get((629 << 16) | 43)?.group !== group) return false;
                        if (group !== 712) return true;
                        // summary_sidepanel_timer_draw replaces the rows after their grants arrive.
                        const contents = manager.getWidgetByUid((712 << 16) | 2);
                        if (!contents || contents.onTimer?.length) return false;
                        const rows = manager.getWidgetByUid((712 << 16) | 3)?.children;
                        return [3, 4].every(slot => {
                            const row = rows?.[slot];
                            return row && (manager.getWidgetOpMask(row) & 1) &&
                                overlay.hitRects.some(hit => hit.widget === row);
                        });
                    }""", arg=group, timeout=10000)
                    self.assertEqual(session.ui.get_overlay_target(group), 629 << 16 | 43)
        await page.mouse.click(*points[-1])
        await assert_selected(13)
        await page.keyboard.press("Escape")
        await assert_selected(3)

        def mount(group, child, mode=1):
            _send_now(session, ServerProt.IF_OPENSUB, interface_codecs.open_sub(group, 161, child, mode), "side frame test")

        def unmount(child):
            _send_now(session, ServerProt.IF_CLOSESUB, interface_output.close_sub(161, child)[1], "side frame test")

        session.varps.set_varbit(4681, 1)  # Esc closes current interface.
        for packet_type, payload, description in session.varps.flush_changed():
            _send_now(session, packet_type, payload, description)
        mount(201, 74, IF_MODAL)
        await page.wait_for_function("""() => {
            const {hitRects, client} = window.testWidgetsOverlay();
            return hitRects.some(r => r.widget.groupId === 201) &&
                !hitRects.some(r => r.widget.uid === ((161 << 16) | 62)) &&
                client.widgetManager.isEffectivelyHidden((161 << 16) | 79);
        }""", timeout=10000)
        await page.keyboard.press("Escape")
        await page.wait_for_function("""() =>
            !window.testWidgetsOverlay().client.widgetManager.interfaceParents.has((161 << 16) | 74)
        """, timeout=10000)
        await assert_selected(3)
        await page.mouse.click(*points[1])
        await assert_selected(1)
        unmount(77)
        await page.wait_for_function("""() => {
            const {hitRects, client} = window.testWidgetsOverlay();
            return !hitRects.some(r => r.widget.groupId === 320) &&
                client.widgetManager.isEffectivelyHidden((161 << 16) | 60);
        }""", timeout=10000)
        mount(320, 77)
        await assert_selected(1)
        await page.keyboard.press("Escape")
        await assert_selected(3)

    async def verify_minimap(self, page, trace):
        await page.wait_for_function("""() => {
            const overlay = window.testWidgetsOverlay();
            const {client, minimap} = overlay;
            const view = client.renderer?.minimapView;
            if (!view || !minimap.clickGeometry) return false;
            const key = client.getMinimapFloorKey(view.x >> 6, view.z >> 6, view.level);
            const floor = client.minimapFloors.get(key);
            return !!floor && minimap.surface?.maps.some(map => map.terrain === floor.terrain);
        }""", timeout=60000)
        target = await page.evaluate("""() => {
            const overlay = window.testWidgetsOverlay();
            const geometry = overlay.minimap.clickGeometry;
            const {left, top} = overlay.canvas.getBoundingClientRect();
            const point = {x: geometry.centerX, y: geometry.centerY};
            return {screen: [left + point.x, top + point.y], tile: geometry.tileAt(point.x, point.y)};
        }""")
        await page.mouse.click(*target["screen"])
        for _ in range(50):
            if trace["walks"]:
                break
            await asyncio.sleep(0.05)
        self.assertIn(target["tile"], trace["walks"])

    async def verify_xp_orb(self, page):
        await page.wait_for_function("() => window.testWidgetsOverlay().client.widgetManager.groups.has(122)")
        for visible in (False, True):
            await page.mouse.click(*await self.widget_point(page, 160, 6))
            await page.wait_for_function("""visible => {
                const manager = window.testWidgetsOverlay().client.widgetManager;
                return manager.groups.has(122) === visible &&
                    manager.getWidgetByUid((160 << 16) | 6)?.actions[0] === (visible ? "Hide" : "Show");
            }""", arg=visible, timeout=15000)

        for child in (45, 46):
            await page.mouse.click(*await self.widget_point(page, 160, 6), button="right")
            setup = await page.wait_for_function("""() => {
                const menu = window.testWidgetsOverlay().menu;
                const row = menu?.entries.findIndex(entry => entry.option === "Setup");
                if (row >= 0) return [menu.x + menu.width / 2, menu.y + 25 + row * 15];
            }""")
            await page.mouse.click(*await setup.json_value())
            await page.mouse.click(*await self.widget_point(page, 137, 17, 0))
            await page.mouse.click(*await self.widget_point(page, 137, child))
            await page.wait_for_function("() => !window.testWidgetsOverlay().client.widgetManager.groups.has(137)")

        for running in (1, 0):
            await page.mouse.click(*await self.widget_point(page, 160, 28))
            await page.wait_for_function("""running =>
                window.testWidgetsOverlay().client.cs2Vm.varManager.getVarp(173) === running
            """, arg=running)

    async def verify_world_map_open_and_escape(self, page, trace):
        orb = await page.wait_for_function("""() => {
            const overlay = window.testWidgetsOverlay();
            const hit = overlay.hitRects.find(r => r.widget.uid === ((160 << 16) | 55));
            if (!hit) return;
            const {left, top} = overlay.canvas.getBoundingClientRect();
            return [left + (hit.x0 + hit.x1) / 2, top + (hit.y0 + hit.y1) / 2];
        }""")
        await page.mouse.click(*await orb.json_value())
        await page.wait_for_function("""() => {
            const overlay = window.testWidgetsOverlay();
            return overlay.client.worldMap.worldMapState.isLoaded() &&
                overlay.hitRects.some(r => r.widget.groupId === 595 && r.widget.contentType === 1400);
        }""", timeout=60000)
        await page.wait_for_function("""() => {
            const map = window.testWidgetsOverlay().client.worldMap;
            const size = Math.ceil(map.worldMapState.getTargetZoomScale());
            const tile = map.imageCache.worldMapImageTiles.get(`0:50:50:0:${size}`);
            if (!tile?.texture || tile.width !== size * 64 || tile.height !== size * 64) return false;
            // Cache 2777 Lumbridge geography emits element 41 at 3205,3215.
            const entries = map.worldMapState.tileIconsByAreaTile.get(0)?.values();
            return [...(entries ?? [])].some(icons => icons.some(icon =>
                icon.element === 41 && icon.spriteId === 1487 && icon.displayCoord === ((3205 << 14) | 3215)));
        }""", timeout=60000)
        self.assertTrue(any(action["uid"] == ((160 << 16) | 55) and action["op"] == 2
                            for action in trace["widgetPackets"]))
        await page.keyboard.press("Escape")
        await page.wait_for_function("() => !window.testWidgetsOverlay().client.widgetManager.groups.has(595)")
        self.assertTrue(any(action["uid"] == ((595 << 16) | 4) and action["op"] == 1
                            for action in trace["widgetPackets"]))

    async def verify_chatbox(self, page):
        # No varp packet after Welcome -> Play is required to install the cache's tab actions.
        await page.locator("canvas.widget-overlay[data-root='161']:not([hidden])").wait_for(timeout=60000)
        points = await page.evaluate("""() => {
            const overlay = window.testWidgetsOverlay();
            const {left, top} = overlay.canvas.getBoundingClientRect();
            return [7, 4, 58].map(child => {
                const rect = overlay.hitRects.find(r => r.widget.uid === ((162 << 16) | child));
                return [left + (rect.x0 + rect.x1) / 2, top + (rect.y0 + rect.y1) / 2];
            });
        }""")
        self.assertEqual(await page.evaluate("""() => {
            const {widgetManager: manager} = window.testWidgetsOverlay().client;
            return manager.getWidgetByUid((162 << 16) | 7).onOp?.[0];
        }"""), 175)
        await page.wait_for_function("""() => {
            const {client: {widgetManager: manager}, textures} = window.testWidgetsOverlay();
            const background = manager.getWidgetByUid((162 << 16) | 37).children?.[0];
            const tab = manager.getWidgetByUid((162 << 16) | 8);
            const thumb = manager.getWidgetByUid((162 << 16) | 560).children?.[1];
            return background && (background.type === 3 || textures.sprites.get(background.spriteId)) &&
                textures.sprites.get(tab.spriteId) && textures.sprites.get(thumb?.spriteId) && textures.fonts.get(495);
        }""", timeout=15000)
        await page.mouse.click(*points[0])
        await page.wait_for_function("() => window.testWidgetsOverlay().client.cs2Vm.varManager.getVarcInt(41) === 1")
        await page.mouse.click(*points[1])
        await page.wait_for_function("() => window.testWidgetsOverlay().client.cs2Vm.varManager.getVarcInt(41) === 0")
        self.assertTrue(await page.evaluate(
            "point => document.elementFromPoint(...point)?.classList.contains('widget-overlay')", points[2]))
        await page.mouse.click(*points[2])
        self.assertTrue(await page.evaluate("() => document.activeElement === window.testWidgetsOverlay().canvas"))
        await page.keyboard.type("Chat after mount")
        await page.wait_for_function("""() => {
            const client = window.testWidgetsOverlay().client;
            const input = client.widgetManager.getWidgetByUid((162 << 16) | 58);
            return input.text.includes("Chat after mount") && client.cs2Vm.varManager.getVarcString(335) === "Chat after mount";
        }""")
        await page.evaluate("""() => {
            const client = window.testWidgetsOverlay().client;
            const overlay = client.worldRenderer.overheadTextOverlay;
            const draw = overlay.draw;
            window.testLocalSpeech = false;
            overlay.draw = function(context, entries, ...args) {
                draw.call(this, context, entries, ...args);
                const chat = client.getPlayerPosition()?.overheadChat;
                if (chat?.text === "Chat after mount" && entries.some(entry =>
                    entry.text === chat.text && entry.endCycle === chat.endCycle && entry.point.every(Number.isFinite))) {
                    window.testLocalSpeech = true;
                    overlay.draw = draw;
                }
            };
        }""")
        await page.keyboard.press("Enter")
        line = await page.wait_for_function("""() => {
            const overlay = window.testWidgetsOverlay();
            const history = overlay.client.chatHistory.getMessagesOfType(2);
            if (!history.some(line => line.text === "Chat after mount")) return;
            const rect = overlay.hitRects.find(r => r.widget.parentUid === ((162 << 16) | 59) &&
                r.widget.text?.includes("Chat after mount"));
            if (!rect) return;
            const {left, top} = overlay.canvas.getBoundingClientRect();
            return {x: left + rect.x0, y: top + rect.y0, width: 100, height: rect.y1 - rect.y0};
        }""")
        from PIL import Image
        clip = await line.json_value()
        pixels = Image.open(BytesIO(await page.screenshot(clip=clip))).convert("RGB")
        self.assertTrue(any(count and blue > 240 and abs(red - 144) < 5 and abs(green - 144) < 5
                            for count, (red, green, blue) in pixels.getcolors(10_000)))

        await page.wait_for_function("() => window.testLocalSpeech")
        await page.keyboard.type("::pos")
        await page.keyboard.press("Enter")
        await page.wait_for_function("""() => {
            const {client, hitRects} = window.testWidgetsOverlay();
            return client.cs2Vm.varManager.getVarcString(335) === "" &&
                hitRects.some(({widget}) => widget.parentUid === ((162 << 16) | 59) &&
                    widget.text?.includes("Position: (")) &&
                !client.chatHistory.getMessagesOfType(2).some(line => line.text === "::pos");
        }""")

    async def verify_inventory_clicks(self, page, session, trace, game):
        loc_world = game.loc_world
        inventory = page.locator("canvas.widget-overlay[data-active-group='149']:not([hidden])")
        await inventory.wait_for(timeout=60000)
        slots = await page.wait_for_function("""() => {
            const overlay = window.testWidgetsOverlay();
            const hits = overlay.hitRects.filter(({widget}) =>
                widget.groupId === 149 && [1323, 946, 1511, 385, 13280, 8008].includes(widget.itemId));
            if (hits.length !== 6) return;
            const {left, top} = overlay.canvas.getBoundingClientRect();
            return Object.fromEntries(hits.map(({widget, x0, y0, x1, y1}) =>
                [widget.itemId, [left + (x0 + x1) / 2, top + (y0 + y1) / 2]]));
        }""")
        points = await slots.json_value()

        # Cache 2777 places pier rail 814 and floor decoration 799 on source plane 1.
        pier = await page.wait_for_function(
            "([x, z]) => window.testCurrentScene()?.testLocAnchors(x, z)",
            arg=[3231, 3261], timeout=15000)
        self.assertEqual(await pier.json_value(), {"bridgeSurface": True, "base": [[814, 192], [799, 214]]})

        # TSPS multiloc-animation-pick fixture, using the real cache 2777 records.
        self.assertEqual(await page.evaluate("""() => window.testCurrentScene().testLocRaycaster()
            .getResolvedLocType(11355, new Map()).id"""), 11355)
        session.varps.set_varbit(1766, 1)
        await page.wait_for_function("""() => window.testCurrentScene()?.testLocRaycaster()
            .getResolvedLocType(11355, new Map())?.id === 11354""")
        model = await page.evaluate("""async () => {
            const picker = window.testCurrentScene().testLocRaycaster();
            const type = picker.getResolvedLocType(11355, new Map());
            const first = await picker.getLocModelMesh(type, 10, 0);
            const posed = await picker.getLocModelMesh(type, 10, 0, {seqId: type.seqId, frame: 5});
            return {sequence: type.seqId, faces: posed?.faceCount,
                moved: !!first && posed?.verticesY.some((y, i) => y !== first.verticesY[i])};
        }""")
        self.assertEqual(model["sequence"], 3174)
        self.assertGreater(model["faces"], 0)
        self.assertTrue(model["moved"])
        session.varps.set_varbit(1766, 0)
        await page.mouse.click(*points["1323"])
        for _ in range(30):
            if session.worn[3] and session.worn[3][0] == 1323:
                break
            await asyncio.sleep(0.1)
        self.assertEqual(session.worn[3], (1323, 1), trace)
        await page.mouse.click(*points["946"], button="right")
        use = await page.evaluate("""() => {
            const menu = window.testWidgetsOverlay().menu;
            const row = menu?.entries.findIndex(entry => entry.option === "Use");
            if (!(row >= 0)) return null;
            return [menu.x + menu.width / 2, menu.y + 19 + row * 15 + 6];
        }""")
        self.assertIsNotNone(use)
        await page.mouse.click(*use)
        await page.wait_for_function("() => window.testWidgetsOverlay().client.clientState.selectedItem?.itemId === 946")
        await asyncio.sleep(0.06)  # TSPS ignores a target from the click that entered selection.
        await page.mouse.click(*points["1511"])
        for _ in range(30):
            if getattr(session, "pending_skill_menu", None):
                break
            await asyncio.sleep(0.1)
        self.assertIsNotNone(getattr(session, "pending_skill_menu", None), trace)
        self.assertEqual(
            [(option.item_id, option.recipe.materials) for option in session.pending_skill_menu.options],
            [(product, ((1511, 1),)) for product in (52, 50, 48, 9440)],
        )

        # The server can open skillmulti before the browser applies its widget updates.
        await page.wait_for_function("""() => window.testWidgetsOverlay().hitRects.some(
            ({widget}) => widget.groupId === 270 && widget.onOp?.length)""", timeout=5000)
        drop = {"uid": 149 << 16, "op": 7, "slot": 3, "itemId": 385, "type": "widget_action"}
        await page.keyboard.down("Shift")
        try:
            await page.mouse.click(*points["385"], button="right")
            await page.wait_for_function(
                "() => window.testWidgetsOverlay().menu?.entries[0]?.option === 'Drop'", timeout=5000)
            await page.keyboard.press("Escape")
            await page.mouse.click(*points["385"])
            # Releasing Shift rebuilds the actions checked by the queued onOp listener.
            for _ in range(30):
                if session.debug_inv[3] is None and drop in trace["widgetPackets"]:
                    break
                await asyncio.sleep(0.1)
            self.assertIsNone(session.debug_inv[3], trace)
            self.assertIn(drop, trace["widgetPackets"])
        finally:
            await page.keyboard.up("Shift")

        flipped = await self.click_submenu(page, points["13280"], "Features", "Search")
        self.assertTrue(flipped)
        search = {"uid": 149 << 16, "op": 6, "slot": 4, "itemId": 13280, "subOpId": 1,
                  "type": "widget_action"}
        for _ in range(30):
            if search in trace["widgetPackets"] and any(item and item[0] == 9174 for item in session.debug_inv):
                break
            await asyncio.sleep(0.1)
        self.assertTrue(any(item and item[0] == 9174 for item in session.debug_inv), trace)
        self.assertIn(search, trace["widgetPackets"])

        async def select_knife():
            await page.mouse.click(*points["946"], button="right")
            await page.wait_for_function(
                "() => window.testWidgetsOverlay().menu?.entries[0]?.option === 'Use'", timeout=5000)
            await page.mouse.click(*use)
            await page.wait_for_function("() => window.testWidgetsOverlay().client.clientState.selectedItem?.itemId === 946")

        async def use_knife_at(loc_id, x, z, timeout):
            await select_knife()
            target = await self.wait_for_scenery(page,
                "([id, x, z]) => window.testCurrentScene()?.testLocPoint(id, x, z)",
                [loc_id, x, z], timeout=timeout)
            await self.use_knife(page, trace, target["point"], loc_id, x, z)

        await select_knife()
        loc = await self.wait_for_scenery(page, """async ([playerX, playerZ]) => {
            const scene = window.testCurrentScene();
            const canvas = document.querySelector("#map");
            if (!scene) return;
            const {left, top, width, height} = canvas.getBoundingClientRect();
            for (let dy = 80; dy < height - 60; dy += 20) {
                for (let dx = 80; dx < width - 220; dx += 20) {
                    const x = left + dx, y = top + dy;
                    if (document.elementFromPoint(x, y) !== canvas) continue;
                    const [hit] = await scene.testLocsAt(x, y);
                    if (hit && hit.locLevel === 0 && Math.max(Math.abs(hit.tileX - playerX),
                                                             Math.abs(hit.tileY - playerZ)) <= 12) {
                        return {point: [x, y], hit};
                    }
                }
            }
        }""", [session.cur_x, session.cur_z], timeout=15)
        hit = loc["hit"]
        await self.use_knife(page, trace, loc["point"], hit["interactId"], hit["tileX"], hit["tileY"])
        await page.wait_for_function("() => !window.testWidgetsOverlay().client.clientState.selectedItem")

        from engine.game.teleport import telejump

        # Native loc add/delete updates replace the installed tile metadata and pickable model.
        telejump(session, 3208, 3220, 0)
        loc_world.place_loc(3208, 3219, 0, 1187, 10, 2)
        await page.wait_for_function("""() => window.testCurrentScene()?.testLocAnchors(3208, 3219)
            ?.base.some(([id, packed]) => id === 1187 && packed === 138)""", timeout=40000)
        await use_knife_at(1187, 3208, 3219, timeout=30)
        loc_world.remove_loc(3208, 3219, 0, 1187, 10, 2)
        await page.wait_for_function("""() => {
            const tile = window.testCurrentScene()?.testLocAnchors(3208, 3219);
            return !!tile && !tile.base.some(([id]) => id === 1187);
        }""", timeout=40000)

        # TSPS prepares this cache rope's sequence, then starts it on the exact wire slot.
        loc_world.place_loc(3208, 3219, 0, 23131, 10, 0)
        resting = await page.wait_for_function("""() => {
            const loc = window.testCurrentScene()?.testLocAnimation(23131, 3208, 3219);
            return loc?.prepared && loc.frame === -1 && loc;
        }""", timeout=35000)
        resting = await resting.json_value()
        game.zone_updates.queue_loc_anim(3208, 3219, 0, 10, 0, 497)
        playing = await page.wait_for_function("""() => {
            const loc = window.testCurrentScene()?.testLocAnimation(23131, 3208, 3219);
            return loc?.seqId === 497 && loc.frame > 0 && loc;
        }""", timeout=10000)
        self.assertEqual((await playing.json_value())["variantKey"], resting["variantKey"])
        await page.wait_for_function("""() => window.testCurrentScene()
            ?.testLocAnimation(23131, 3208, 3219)?.frame === -1""", timeout=15000)
        loc_world.remove_loc(3208, 3219, 0, 23131, 10, 0)

        # The ordinary cache 2777 placement, outside the instance fireplace fixture.
        telejump(session, 3208, 3220, 0)
        await use_knife_at(24970, 3205, 3221, timeout=30)
        # The normal rebuild path can stop a default animation and restore it.
        shapes = await page.evaluate("() => window.testCurrentScene().testLocAnchors(3205, 3221).base")
        packed = next(packed for loc_id, packed in shapes if loc_id == 24970)
        game.zone_updates.queue_loc_anim(3205, 3221, 0, packed & 63, packed >> 6, -1)
        await page.wait_for_function("""() => {
            const loc = window.testCurrentScene()?.testLocAnimation(24970, 3205, 3221);
            return loc?.override === -1 && loc.frame === -1;
        }""", timeout=35000)
        await page.wait_for_function("""() => {
            const loc = window.testCurrentScene()?.testLocAnimation(24970, 3205, 3221);
            return loc?.override === null && loc.seqId === 478 && loc.frame >= 0;
        }""", timeout=30000)

        region = game.instance_regions.allocate_zoned([
            (0, 0, 0, 401, 400, 0, 1),  # Flower 1187, rotated SW anchor (3, 1).
            (1, 0, 0, 400, 402, 0, 1),  # Fireplace 24970, rotated SW anchor (5, 2).
        ], 2, 1)
        # Persistent replay follows the instance rebuild in the native update batch.
        loc_world.place_loc(region.base_x + 6, region.base_z + 3, 0, 1187, 10, 2)
        telejump(session, region.base_x + 7, region.base_z + 4, 0)
        await page.wait_for_function("""([x, z]) => window.testCurrentScene()?.testLocAnchors(x, z)
            ?.base.some(([id, packed]) => id === 1187 && packed === 138)""",
            arg=[region.base_x + 6, region.base_z + 3], timeout=40000)
        # At the default zoom the distant fireplace projects under the minimap.
        # Frame both instance targets at the land limit before picking their meshes.
        await page.evaluate("() => window.testWidgetsOverlay().client.runClientScript(2234, [128, 128])")
        for loc_id, local_x, local_z in ((1187, 3, 1), (24970, 13, 2)):
            x, z = region.base_x + local_x, region.base_z + local_z
            async with asyncio.timeout(10):
                while session.interaction is not None or session.target_x >= 0:
                    await asyncio.sleep(0.05)
            await use_knife_at(loc_id, x, z, timeout=40)
        # Apply a looping sequence to the rotated destination slot in the instance.
        # Cache 2777's source rotation is rotated by the template, as in the pick index.
        x, z = region.base_x + 13, region.base_z + 2
        shapes = await page.evaluate("([x, z]) => window.testCurrentScene().testLocAnchors(x, z).base", [x, z])
        packed = next(packed for loc_id, packed in shapes if loc_id == 24970)
        game.zone_updates.queue_loc_anim(x, z, 0, packed & 63, packed >> 6, 478)
        await page.wait_for_function("""([x, z]) => {
            const loc = window.testCurrentScene()?.testLocAnimation(24970, x, z);
            return loc?.override === 478 && loc.seqId === 478 && loc.frame >= 0;
        }""", arg=[x, z], timeout=35000)
        tablet_click = {"uid": 149 << 16, "op": 2, "slot": 5, "itemId": 8008, "type": "widget_action"}
        await page.mouse.click(*points["8008"])
        async with asyncio.timeout(10):
            while not session.varps.get_varbit(12393):
                await asyncio.sleep(0.05)
            await page.mouse.click(*points["8008"])
            while session.debug_inv[5] == (8008, 3):
                await asyncio.sleep(0.05)
            await page.mouse.click(*points["8008"])
            while session.varps.get_varbit(12393) or trace["widgetPackets"].count(tablet_click) < 3:
                await asyncio.sleep(0.05)
        self.assertEqual(trace["widgetPackets"].count(tablet_click), 3)
        self.assertEqual(session.debug_inv[5], (8008, 2))
        self.assertLessEqual(max(abs(session.cur_x - 3221), abs(session.cur_z - 3218)), 1)
        self.assertEqual(session.cur_level, 0)

        # The server can finish the tablet before the client leaves the instance.
        cape_slot = await page.wait_for_function("""() => {
            const {client, canvas, hitRects} = window.testWidgetsOverlay();
            if (window.testGameState() !== 30 || window.testWorldImageMasked() ||
                !window.testCurrentScene()?.testLocAnchors(3221, 3218) ||
                client.cs2Vm.varManager.getVarbit(12393) ||
                !hitRects.some(({widget}) => widget.groupId === 149 &&
                    widget.itemId === 8008 && widget.itemQuantity === 2)) return;
            const slot = hitRects.find(({widget}) => widget.groupId === 149 && widget.itemId === 13280);
            if (!slot) return;
            const {left, top} = canvas.getBoundingClientRect();
            return [left + (slot.x0 + slot.x1) / 2, top + (slot.y0 + slot.y1) / 2];
        }""", timeout=40000)
        await page.mouse.click(*await cape_slot.json_value())
        await self.wait_state(lambda: session.worn[1] == (13342, 1), "max cape equipped")
        await page.mouse.click(*await self.widget_point(page, 161, 63))
        # The native worn slot can update before the equipment script installs the cape actions.
        await page.wait_for_function("""() => {
            const overlay = window.testWidgetsOverlay();
            const cape = overlay.client.widgetManager.getWidgetByUid((387 << 16) | 16);
            return cape?.actions?.includes("POH Portals") && overlay.hitRects.some(r => r.widget === cape);
        }""", timeout=10000)
        cape = await self.widget_point(page, 387, 16)
        await self.click_submenu(page, cape, "POH Portals", "Rimmington")
        async with asyncio.timeout(10):
            while (session.cur_x, session.cur_z) != (2954, 3224):
                await asyncio.sleep(0.1)
        self.assertIn({"type": "widget_action", "uid": 387 << 16 | 16, "op": 6,
                       "slot": -1, "subOpId": 2}, trace["widgetPackets"])
        await page.mouse.click(*await self.widget_point(page, 387, 16))
        async with asyncio.timeout(10):
            while session.worn[1] is not None:
                await asyncio.sleep(0.1)
        self.assertIn((13280, 1), session.debug_inv)

    async def use_knife(self, page, trace, point, loc_id, x, z):
        # Server logging and Playwright's WebSocket events arrive independently.
        expected = {"type": "inventory_use_on", "payload": {
            "slot": 1, "itemId": 946, "target": {"kind": "loc", "id": loc_id,
                "tile": {"x": x, "y": z}, "ctrl": False},
        }}
        start = len(trace["itemUses"])

        def logged(lines):
            return any(f"(loc {loc_id})" in line and f"@ ({x},{z})" in line for line in lines)

        with self.assertLogs("rsprox.interact", level="INFO") as logs:
            await page.mouse.click(*point)
            for _ in range(30):
                if logged(logs.output) and expected in trace["itemUses"][start:]:
                    break
                await asyncio.sleep(0.1)
        self.assertTrue(logged(logs.output), logs.output)
        self.assertIn(expected, trace["itemUses"][start:])

    async def click_submenu(self, page, point, parent, option):
        await page.mouse.click(*point, button="right")
        entry = await page.wait_for_function("""parent => {
            const menu = window.testWidgetsOverlay().menu;
            const row = menu?.entries.findIndex(entry => entry.option === parent);
            if (row >= 0) return [menu.x + menu.width / 2, menu.y + 25 + row * 15];
        }""", arg=parent, timeout=5000)
        await page.mouse.move(*await entry.json_value())
        submenu = await page.wait_for_function("""option => {
            const menu = window.testWidgetsOverlay().menu;
            const sub = menu?.submenu;
            const row = sub?.entries.findIndex(entry => entry.option === option);
            if (row >= 0) return {flipped: sub.x < menu.x, point: [sub.x + sub.width / 2, sub.y + 25 + row * 15]};
        }""", arg=option, timeout=5000)
        result = await submenu.json_value()
        await page.mouse.click(*result["point"])
        return result["flipped"]

    async def wait_for_scenery(self, page, expression, args, timeout):
        hovered = None
        async with asyncio.timeout(timeout):
            while True:
                result = await page.evaluate(expression, args)
                if result is not None:
                    # The camera and pickable meshes can change after a teleport.
                    # Confirm the live hover before committing the only click.
                    point = result["point"]
                    hit = result["hit"]
                    if point != hovered:
                        await page.mouse.move(*point)
                        hovered = point
                    elif await page.evaluate("""([id, x, z]) => {
                        const client = window.testWidgetsOverlay().client;
                        const entry = client.menuActiveSimpleEntries.find(row => row.option === "Use");
                        return client.clientState.selectedItem?.itemId === 946 && entry?.locName &&
                            entry.targetId === id && entry.tile.x === x && entry.tile.y === z;
                    }""", [hit["interactId"], hit["tileX"], hit["tileY"]]):
                        return result
                await asyncio.sleep(0.2)

    @staticmethod
    def local_port():
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            return listener.getsockname()[1]

    async def disconnect(self, page, server):
        await page.close()
        await self.wait_disconnected(server)
        print(f"Welcome {self.scenario}: {monotonic() - self.started:.1f}s", flush=True)

    async def wait_disconnected(self, server):
        for _ in range(40):
            if not server.game._players:
                return
            await asyncio.sleep(0.2)
        self.fail("Browser account did not disconnect")

    async def login(self, browser, port, *, mobile=False, hold_world=False, scenario="first"):
        self.scenario = scenario
        self.started = monotonic()
        self.events = deque(maxlen=60)

        def record(kind, value):
            self.events.append((round(monotonic() - self.started, 3), kind, value))

        page = await browser.new_page(viewport={"width": 1000, "height": 640})
        self.page = page
        page.on("crash", lambda _: record("crash", "renderer"))
        page.on("pageerror", lambda error: record("pageerror", str(error)[:300]))
        page.on("console", lambda msg: record("console", msg.text[:300]) if msg.type == "error" else None)
        page.on("requestfailed", lambda req: record("failed", urlsplit(req.url).path[:120]))
        trace = {"roots": [], "actions": [], "widgetPackets": [], "itemUses": [], "walks": []}

        def received(payload):
            message = json.loads(payload)
            record("received", message["type"])
            if message["type"] == "login_ok":
                trace["welcome"] = message["welcomeScreen"]
            elif message["type"] == "logout_response":
                trace["logout_response"] = message["payload"]
            for packet in message.get("serverPackets", []):
                if packet.get("type") == "if_open_top":
                    low, high = base64.b64decode(packet["bytes"])
                    trace["roots"].append((high << 8) | ((low - 128) & 255))

        def sent(payload):
            message = json.loads(payload)
            record("sent", [message["type"], message.get("uid"), message.get("itemId"), message.get("op")])
            if message["type"] == "widget_action":
                trace["actions"].append(message["uid"] & 65535)
                trace["widgetPackets"].append(message)
            elif message["type"] == "logout":
                trace["generic_logout"] = True
            elif message["type"] == "inventory_use_on":
                trace["itemUses"].append(message)
            elif message["type"] == "walk":
                trace["walks"].append({"x": message["x"], "y": message["z"]})

        def watch_connection(connection):
            connection.on("framereceived", received)
            connection.on("framesent", sent)

        page.on("websocket", watch_connection)

        if hold_world:
            await page.add_init_script("window.testHoldWorld = true")
        await page.goto(f"http://127.0.0.1:{port}/" + ("?mobile=1" if mobile else ""))
        await page.locator("#play").click(timeout=60000)
        await page.locator("#username").fill("welcome test")
        await page.locator("#password").fill("local-test-1234")
        await page.locator("#login-form button[type=submit]").click()
        return page, trace


def instrument_http(handle):
    """Expose test probes only in the two JS responses, without intercepting all cache requests."""
    def respond(connection, request, *args):
        response = handle(connection, request, *args)
        path = urlsplit(request.path).path
        if path not in ("/game/OsrsClientApp.js", "/scene.js") or response.status_code != 200:
            return response
        body = response.body.decode()
        if path == "/game/OsrsClientApp.js":
            body += "\nwindow.testWidgetsOverlay = () => widgetsOverlay;"
            body += "\nwindow.testCurrentScene = () => currentScene;"
            body += "\nwindow.testWidgetRoot = () => osrsClient.widgetManager?.rootInterface;"
            body += "\nwindow.testGameState = () => osrsClient.stateMachine.getState();"
            body += "\nwindow.testWorldImageMasked = () => renderer.worldImageMasked;"
        else:
            body = body.replace("        tileAt(clientX, clientY) {", """
        testLocAnchors(worldX, worldZ) {
            const square = mapManager.getMapForWorldTile(worldX, worldZ);
            if (!square) return;
            const x = worldX - square.getRenderBaseTileX(), z = worldZ - square.getRenderBaseTileY();
            const typeRots = square.getLocTypeRotsAtLocal(0, x, z);
            return {bridgeSurface: square.isBridgeSurface(0, x, z),
                base: square.getLocIdsAtLocal(0, x, z).map((id, i) => [id, typeRots[i]])};
        },
        testLocsAt(clientX, clientY) {
            const ray = renderer.screenToRay(clientX, clientY);
            return ray ? renderer.sceneRaycaster.raycast(ray, {basePlane: renderer.getPlayerRawPlane(), focalPx: ray.focalPx}) : [];
        },
        testLocAnimation(id, worldX, worldZ) {
            const square = mapManager.getMapForWorldTile(worldX, worldZ);
            if (!square) return;
            const prefix = `${id},${worldX - square.x},${worldZ - square.z},`;
            const instancePrefix = `${worldX},${worldZ},`;
            const track = square.sceneryAnimations.find(track => track.key.startsWith(prefix)) ??
                square.locTracks.find(track => track.id === id && track.key.startsWith(instancePrefix));
            const override = Array.from(square.locAnimationOverrides.values()).find(loc =>
                loc.x === worldX && loc.y === worldZ);
            return {frame: track?.frame ?? -1, seqId: track?.locsAnimated[0].seqId ?? -1,
                prepared: !!track?.preparedOrigin, override: override?.seqId ?? null, variantKey: square.variantKey};
        },
        testLocRaycaster() { return renderer.sceneRaycaster; },
        async testLocPoint(id, worldX, worldZ) {
            if (!view) return;
            const square = mapManager.getMapForWorldTile(worldX, worldZ);
            if (!square) return;
            const x = worldX - square.getRenderBaseTileX(), z = worldZ - square.getRenderBaseTileY();
            const raycaster = renderer.sceneRaycaster;
            const candidates = [];
            raycaster.collectTileHits(square, x, z, renderer.getPlayerRawPlane(),
                new Uint8Array(4 * square.getLocalTileSpan() ** 2), new Map(), candidates);
            const loc = candidates.find(({hit}) => hit.interactId === id && hit.tileX === worldX && hit.tileY === worldZ);
            if (!loc) return;
            const {left, top} = canvas.getBoundingClientRect();
            for (const {mesh, entityX, entityZ, groundY} of loc.parts) {
                const model = await mesh;
                if (!model) continue;
                const {indices1, indices2, indices3, verticesX, verticesY, verticesZ} = model;
                for (let i = 0; i < model.faceCount; i++) {
                    if (model.faceColors3?.[i] === -2) continue;
                    const indices = [indices1[i], indices2[i], indices3[i]];
                    const mean = coords => indices.reduce((sum, vertex) => sum + coords[vertex], 0) / 3;
                    const point = renderer.osrsClient.sceneGeometry?.worldToScreen(
                        (entityX + mean(verticesX)) / 128,
                        groundY - mean(verticesY) / 128,
                        (entityZ + mean(verticesZ)) / 128);
                    if (!point) continue;
                    const x = Math.round(point[0] + left), y = Math.round(point[1] + top);
                    if (document.elementFromPoint(x, y) !== canvas) continue;
                    const [hit] = await this.testLocsAt(x, y);
                    if (hit?.interactId === id && hit.tileX === worldX && hit.tileY === worldZ) return {point: [x, y], hit};
                }
            }
        },
        tileAt(clientX, clientY) {
            """, 1)
            body = body.replace("async waitForInitialWorld() {", """async waitForInitialWorld() {
                if (window.testHoldWorld) await new Promise(resolve => { window.testReleaseWorld = resolve; });""", 1)
        response.body = body.encode()
        del response.headers["Content-Length"]
        response.headers["Content-Length"] = str(len(response.body))
        return response

    return respond
