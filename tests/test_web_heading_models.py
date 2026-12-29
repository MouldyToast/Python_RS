"""Exercise the rev243 sailing models through the browser's actual cache loader."""
import os
import unittest

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class HeadingModelTests(unittest.TestCase):
    def test_indicator_models_and_passes(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        with cache_server(TEST_CACHE) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("PYTHON_RS_CHROMIUM"), args=["--no-sandbox"])
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{port}/scene/manifest.json?indices")
                result = page.evaluate("""async () => {
                    const {loadClientManifest} = await import("/game/Caches.js");
                    const {Dat2CacheLoaderFactory} = await import("/rs/cache/loader/Dat2CacheLoaderFactory.js");
                    const {GraphicsDefaults} = await import("/rs/config/defaults/GraphicsDefaults.js");
                    const {HeadingIndicators} = await import("/render/HeadingIndicators.js");
                    const cache = new Dat2CacheLoaderFactory((await loadClientManifest()).indices);
                    const defaults = await GraphicsDefaults.load(cache.createIndex(17));
                    const loader = cache.getModelLoader(), requests = [], buffers = [], released = [];
                    const boat = {worldViewId: 7, hasPosition: true, position: {x: 4096, z: 4096}};
                    const client = {
                        graphicsDefaults: defaults,
                        modelLoader: {getModel(id) {
                            const pending = loader.getModel(id);
                            requests.push(pending);
                            return pending;
                        }},
                        clientState: {cameraTarget: boat, helmHeading: {entity: boat, id: 7, heading: 4, until: 600}},
                        worldRenderer: {getControlledPlayerWorldViewId: () => 7},
                        worldViewManager: {getWorldEntity: () => boat},
                        interactionModes: {tileMode: () => 2},
                        menuActiveSimpleEntries: [{opcode: 60, entity: boat, heading: 8}],
                    };
                    const renderer = new HeadingIndicators(client, {
                        createBuffer(data) { buffers.push(data); return data; },
                        releaseBuffer(data) { released.push(buffers.indexOf(data)); },
                        scheduleDraw() {},
                    });
                    function frame(time) {
                        const queue = [], draws = [];
                        renderer.draw(time, boat.position, -1.5, 0, 0, {matrix: new Float32Array(16), viewport: {scale: 640, height: 640}},
                            queue, (_, model, pose, offset, start, end, pass) => {
                                const span = model.buffer.subarray(start, end);
                                const values = i => new Set(span.filter((_, j) => j % 9 === i));
                                draws.push([pass, offset, span.length / 27, [...values(1)], [...values(8)],
                                    Math.max(...values(3)) * -1 - 1, Math.min(...values(3)) * -1 - 1]);
                            });
                        queue.forEach(entry => entry.draw());
                        return draws;
                    }
                    frame(0);
                    await Promise.all(requests);
                    const both = frame(599), expired = frame(600);
                    renderer.dispose();
                    return [Array.from(defaults.headingIndicatorModels), requests.length, both, expired, released.sort()];
                }""")
            finally:
                browser.close()

        ids, loads, both, expired, released = result
        self.assertEqual(ids, [57378, 57379])
        self.assertEqual(loads, 2)
        self.assertEqual(released, [0, 1])
        self.assertEqual([draw[0] for draw in both], [0, 0, 3, 3])
        self.assertEqual(expired, both[1::2])
        for index, offset in enumerate(([-4, -1.5, 0], [0, -1.5, 4])):
            rim, fill = both[index::2]
            self.assertEqual(rim[1], offset)
            self.assertEqual(fill[1], offset)
            self.assertEqual(rim[2] + fill[2], 61)
            self.assertEqual(rim[3:], [[22 / 128], [-1], 2, 2])
            self.assertEqual(fill[3:5], [[22 / 128], [-1 + 49 / 2048]])
            self.assertEqual(fill[5:], [10153, 10198] if index == 0 else [82, 126])
