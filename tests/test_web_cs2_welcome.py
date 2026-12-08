"""Run the revision-243 welcome scripts in Chromium against a local cache 2777."""
import logging
import os
from pathlib import Path
import unittest


@unittest.skipUnless(os.environ.get("PYTHON_RS_CACHE_2777"), "Set PYTHON_RS_CACHE_2777 to run the cache-backed test")
class WelcomeScriptTests(unittest.TestCase):
    def test_welcome_scripts_from_cache(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        cache = Path(os.environ["PYTHON_RS_CACHE_2777"])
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
                result = page.evaluate("""async () => {
                    const { OsrsClient } = await import("/game/OsrsClient.js");
                    const { CacheIndex } = await import("/rs/cache/CacheIndex.js");
                    const manifest = await (await fetch("/scene/manifest.json")).json();
                    const client = new OsrsClient();
                    await client.initCache(manifest, {initCache() {}, queueLoad() {}});
                    const manager = client.widgetManager;
                    manager.resize(1000, 600);
                    await manager.setRootInterface(378);
                    const widget = child => manager.getWidgetByUid((378 << 16) | child);
                    const play = widget(72);
                    const playText = widget(77).text;
                    const escapeKey = widget(3).opKeys[0].keyChars[0];
                    const spinner = widget(84).children[0].children[1];
                    const beforeZoom = spinner.modelZoom;
                    await client.widgetTransmitProcessor.processWidgetTimers();
                    const afterZoom = spinner.modelZoom;

                    client.cs2Vm.varManager.setVarp(261, -2);
                    client.cs2Vm.varManager.setVarp(1781, 1);
                    await client.widgetTransmitProcessor.processWidgetTransmits();
                    const lastLogin = widget(61).text;
                    const inbox = widget(71).text;

                    // Cache sprite 1104 is the ordinary-client banner arg for script 1207.
                    const sprite = await new CacheIndex(8, manifest.indices[8]).getArchive(1104);
                    await client.runClientScript(1207, [781, 1104, "Play", 0, 0]);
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
                    client.resetSession();
                    const staleEvent = await pending;
                    return {cache: manifest.cache, playText, escapeKey, beforeZoom, afterZoom, lastLogin, inbox,
                        hasSprite: Boolean(sprite?.size), banner, spinnerRemoved, onHover, onLeave, sounds, staleEvent};
                }""")
            finally:
                browser.close()

        self.assertEqual(result["cache"], 2777)
        self.assertEqual(result["playText"], "CLICK HERE TO PLAY")
        self.assertEqual(result["escapeKey"], 13)
        self.assertEqual((result["beforeZoom"], result["afterZoom"]), (3000, 1000))
        self.assertIn("yesterday", result["lastLogin"])
        self.assertIn("<col=00ff00>1</col>", result["inbox"])
        self.assertTrue(result["hasSprite"])
        self.assertEqual(result["banner"], ["Play", 1104, True])
        self.assertTrue(result["spinnerRemoved"])
        self.assertFalse(result["onHover"])
        self.assertTrue(result["onLeave"])
        self.assertEqual(result["sounds"], [[2266, 0, 0]])
        self.assertFalse(result["staleEvent"])
