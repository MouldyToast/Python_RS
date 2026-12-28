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

    def test_wall_coverage_mask_and_buffer_lifetime(self):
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
                    const canvas = Object.assign(document.createElement("canvas"), {width: 192, height: 160});
                    const renderer = new GLRenderer(canvas), gl = renderer.gl;
                    const map = new MinimapRenderer(renderer);
                    const mask = {x: 32, y: 16, width: 128, height: 128, texture: renderer.texture(new ImageData(128, 128))};
                    const walls = Uint8Array.of(0, 32, 1, 78);
                    const frame = new Uint8Array(128 * 128 * 4);
                    function draw(i, zoom, scale = 1) {
                        renderer.begin(192 / scale, 160 / scale);
                        renderer.clip({x0: 0, y0: 0, x1: 192 / scale, y1: 160 / scale});
                        map.begin({...mask, x: 96 / scale - 64, y: 80 / scale - 64}, i * Math.PI / 720, zoom / 4);
                        map.queueWalls("wall", walls, -32.5, -32.5 + (i % 16) / 16);
                        map.flushWalls();
                        gl.readPixels(32, 16, 128, 128, gl.RGBA, gl.UNSIGNED_BYTE, frame);
                    }
                    draw(0, 2);
                    const {vao, buffer} = map.wallBatches.get("wall");
                    let gaps = 0, samples = 0, worstVariation = 0;
                    for (const zoom of [2, 2.25, 2.5, 2.75, 3, 3.25, 3.5, 3.75, 4, 6, 8]) {
                        let sum = 0, squared = 0;
                        for (let i = 0; i <= 180; i++) {
                            draw(i, zoom);
                            for (let x = 24; x < 104; x++) {
                                let peak = 0, brightness = 0;
                                for (let j = x * 4; j < frame.length; j += 512) {
                                    peak = Math.max(peak, frame[j]);
                                    brightness += frame[j];
                                }
                                if (peak < 16) gaps++;
                                samples++;
                                const value = brightness / 238 * Math.cos(i * Math.PI / 720);
                                sum += value;
                                squared += value * value;
                            }
                        }
                        const mean = sum / 14480;
                        if (Math.abs(mean - 1) > .02) throw Error("wall brightness " + mean);
                        worstVariation = Math.max(worstVariation, Math.sqrt(Math.max(0, squared / 14480 - mean ** 2)) / mean);
                    }
                    const half = new ImageData(128, 128);
                    for (let i = 0; i < 128 * 128; i++) if (i % 128 < 64) half.data[i * 4 + 3] = 255;
                    mask.texture = renderer.texture(half);
                    for (const scale of [1, 1.25, 2]) {
                        draw(0, 4, scale);
                        let coverage = 0;
                        for (let i = 0; i < frame.length; i += 512) {
                            if (frame[i + 48 * 4]) throw Error("escaped mask");
                            coverage += frame[i + 80 * 4];
                        }
                        if (Math.abs(coverage - 238) > 1) throw Error("scaled width " + coverage);
                    }
                    if (gl.getParameter(gl.CURRENT_PROGRAM) !== renderer.program ||
                        gl.getParameter(gl.VERTEX_ARRAY_BINDING) || map.wallBatches.get("wall").buffer !== buffer)
                        throw Error("widget state or batch reuse");
                    map.releaseWalls("wall");
                    return {gaps, samples, worstVariation, live: gl.isBuffer(buffer) || gl.isVertexArray(vao), error: gl.getError()};
                }""")
                self.assertEqual(result["samples"], 159280)
                self.assertEqual(result["gaps"], 0)
                self.assertLess(result["worstVariation"], 0.08)
                self.assertFalse(result["live"])
                self.assertEqual(result["error"], 0)
            finally:
                browser.close()
