"""Exercise the widget framebuffer with an odd-width icon moving across pixel edges."""
import os
import unittest

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class MinimapIconTests(unittest.TestCase):
    def test_moving_sprite_has_no_partially_covered_edges(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        with cache_server(TEST_CACHE) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("PYTHON_RS_CHROMIUM"),
                args=["--no-sandbox", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
            )
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{port}/scene/manifest.json?indices")
                result = page.evaluate("""async () => {
                    const {GLRenderer} = await import("/widgets/gl/renderer.js");
                    const {MinimapRenderer} = await import("/widgets/gl/MinimapRenderer.js");
                    const canvas = Object.assign(document.createElement("canvas"), {width: 64, height: 64});
                    const renderer = new GLRenderer(canvas), gl = renderer.gl;
                    const minimap = new MinimapRenderer(renderer);
                    const mask = {x: 0, y: 0, width: 64, height: 64, texture: renderer.texture(new ImageData(64, 64))};
                    const image = new ImageData(15, 15);
                    image.data.fill(255);
                    const icon = {texture: renderer.texture(image), width: 15, height: 15};
                    const frame = new Uint8Array(64 * 64 * 4);
                    const coverage = new Set();
                    for (let i = 0; i <= 128; i++) {
                        renderer.begin(64, 64);
                        renderer.clip({x0: 0, y0: 0, x1: 64, y1: 64});
                        minimap.begin(mask, Math.PI / 4, 1);
                        const p = minimap.relativeToScreen(-i / 32, 4);
                        minimap.drawOverlay(icon, p.x, p.y);
                        gl.readPixels(0, 0, 64, 64, gl.RGBA, gl.UNSIGNED_BYTE, frame);
                        let count = 0;
                        for (let j = 3; j < frame.length; j += 4) {
                            if (frame[j] > 0 && frame[j] < 255) throw Error("partially covered sprite edge");
                            if (frame[j]) count++;
                        }
                        coverage.add(count);
                    }
                    return [[...coverage], gl.getError()];
                }""")
                self.assertEqual(result, [[225], 0])
            finally:
                browser.close()
