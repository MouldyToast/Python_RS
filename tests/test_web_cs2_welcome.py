"""Run the revision-243 welcome scripts in Chromium against a local cache 2796."""
from config import GAME_CACHE

from base64 import b64encode
import logging
import os
from pathlib import Path
import unittest

from api.player_output.interfaces import build_if_open_top, build_if_set_events_v2, build_if_set_text
from api.player_output.output import _build_runclientscript
from net.packet_framing import JagBuf


def packet(kind, payload):
    return {"type": kind, "bytes": b64encode(payload).decode("ascii")}


def varp_small(id, value):
    payload = JagBuf()
    payload.p1_alt1(value)
    payload.p2_alt3(id)
    return packet("varp_small", payload.to_bytes())


@unittest.skipUnless(os.environ.get("PYTHON_RS_TEST_CACHE"), "Set PYTHON_RS_TEST_CACHE to run the cache-backed test")
class WelcomeScriptTests(unittest.TestCase):
    def test_welcome_scripts_from_cache(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        cache = Path(os.environ["PYTHON_RS_TEST_CACHE"])
        chromium = os.environ.get("PYTHON_RS_CHROMIUM")
        logger = logging.getLogger("websockets.server")
        previous_level = logger.level
        # Chromium can close speculative HTTP connections before sending a request.
        logger.setLevel(logging.CRITICAL)
        self.addCleanup(logger.setLevel, previous_level)
        with cache_server(cache) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=chromium,
                args=["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
            )
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{port}/")
                result = page.evaluate("""async packets => {
                    const { OsrsClient } = await import("/game/OsrsClient.js");
                    const { CacheIndex } = await import("/rs/cache/CacheIndex.js");
                    const { loadClientManifest } = await import("/game/Caches.js");
                    const manifest = await loadClientManifest();
                    const client = new OsrsClient();
                    await client.initCache(manifest, {initCache() {}, queueLoad() {}});
                    const manager = client.widgetManager;
                    manager.resize(1000, 600);
                    const send = name => client.applyServerPacket(packets[name], performance.now(), 1);
                    const widget = child => manager.getWidgetByUid((378 << 16) | child);
                    const loadGroup = manager.loader.loadWidgetGroup.bind(manager.loader);
                    let allowRoot;
                    const waitForRoot = new Promise(resolve => { allowRoot = resolve; });
                    manager.loader.loadWidgetGroup = async id => {
                        await waitForRoot;
                        return loadGroup(id);
                    };
                    const initialVarp = send("initialVarp");
                    const opened = send("open");
                    const textApplied = send("text");
                    const flagsApplied = send("flags");
                    await Promise.resolve();
                    const pendingRoot = !manager.root && !widget(6);
                    allowRoot();
                    await Promise.all([initialVarp, opened, textApplied, flagsApplied]);
                    const initialLastLogin = widget(61).text;
                    const play = widget(72);
                    const playText = widget(77).text;
                    const motw = widget(6).text;
                    const opMask = manager.getWidgetOpMask(play);
                    const escapeKey = widget(3).opKeys[0].keyChars[0];
                    const spinner = widget(84).children[0].children[1];
                    const beforeZoom = spinner.modelZoom;
                    await send("lastLogin");
                    await send("inbox");
                    const deadline = performance.now() + 5000;
                    while (spinner.modelZoom === beforeZoom || !widget(61).text.includes("yesterday")) {
                        if (performance.now() > deadline) throw Error("Welcome client tick did not apply timer and varps");
                        await new Promise(resolve => setTimeout(resolve, 20));
                    }
                    const afterZoom = spinner.modelZoom;
                    const lastLogin = widget(61).text;
                    const inbox = widget(71).text;

                    // Cache sprite 1104 is the ordinary-client banner arg for script 1207.
                    const sprite = await new CacheIndex(8, manifest.indices[8]).getArchive(1104);
                    await send("banner");
                    const banner = [widget(76).actions[0], widget(79).spriteId, widget(82).hidden];
                    const spinnerRemoved = !manager.getWidgetByUid(spinner.uid);

                    await client.executeScriptListener(play, play.onMouseOver);
                    const onHover = widget(74).hidden;
                    await client.executeScriptListener(play, play.onMouseLeave);
                    const onLeave = widget(74).hidden;
                    const sounds = [];
                    client.cs2Vm.context.playSoundEffect = (...args) => sounds.push(args);
                    await client.executeScriptListener(play, play.onOp, {opIndex: 1});

                    const pending = client.executeScriptListener(play, play.onMouseOver);
                    const queued = send("open");
                    client.resetSession();
                    const staleEvent = await pending;
                    await queued;
                    const staleRoot = manager.root;
                    await send("normalRoot");
                    const normalRoot = client.serverRootInterface;
                    return {cache: manifest.cache, playText, escapeKey, beforeZoom, afterZoom, lastLogin, inbox,
                        initialLastLogin, motw, opMask, hasSprite: Boolean(sprite?.size), banner, spinnerRemoved, onHover, onLeave,
                        sounds, staleEvent, pendingRoot, staleRoot: Boolean(staleRoot), normalRoot, running: Boolean(client.widgetTickLoop)};
                }""", {
                    "open": packet("if_open_top", build_if_open_top(378)),
                    "initialVarp": varp_small(261, -1),
                    "text": packet("if_set_text", build_if_set_text(378, 6, "Message of the week")),
                    "flags": packet("if_set_events_v2", build_if_set_events_v2(378, 72, -1, -1, 0, 1)),
                    "lastLogin": varp_small(261, -2),
                    "inbox": varp_small(1781, 1),
                    "banner": packet("run_client_script", _build_runclientscript(1207, 781, 1104, "Play", 0, 0)),
                    "normalRoot": packet("if_open_top", build_if_open_top(161)),
                })
            finally:
                browser.close()

        self.assertEqual(result["cache"], GAME_CACHE["cache"])
        self.assertEqual(result["playText"], "CLICK HERE TO PLAY")
        self.assertEqual(result["motw"], "Message of the week")
        self.assertEqual(result["opMask"], 1)
        self.assertEqual(result["escapeKey"], 13)
        self.assertEqual(result["beforeZoom"], 3000)
        self.assertNotEqual(result["afterZoom"], result["beforeZoom"])
        self.assertIn("earlier today", result["initialLastLogin"])
        self.assertIn("yesterday", result["lastLogin"])
        self.assertIn("<col=00ff00>1</col>", result["inbox"])
        self.assertTrue(result["hasSprite"])
        self.assertEqual(result["banner"], ["Play", 1104, True])
        self.assertTrue(result["spinnerRemoved"])
        self.assertFalse(result["onHover"])
        self.assertTrue(result["onLeave"])
        self.assertEqual(result["sounds"], [[2266, 0, 0]])
        self.assertFalse(result["staleEvent"])
        self.assertTrue(result["pendingRoot"])
        self.assertFalse(result["staleRoot"])
        self.assertEqual(result["normalRoot"], 161)
        self.assertFalse(result["running"])
