"""Exercise the first zoomed frame and moving walls in the production WebGL widget."""
import os
import unittest

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class MinimapZoomTests(unittest.TestCase):
    def test_wall_coverage_during_zoom_rotation_and_movement(self):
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
                    const {MinimapImageRenderer} = await import("/rs/map/MinimapImageRenderer.js");
                    const {loadMinimapBlob} = await import("/game/worker/MinimapData.js");
                    const canvas = Object.assign(document.createElement("canvas"), {width: 128, height: 128});
                    const renderer = new GLRenderer(canvas), gl = renderer.gl;
                    const map = new MinimapRenderer(renderer);
                    const mask = {width: 128, height: 128, x: 0, y: 0, texture: renderer.texture(new ImageData(128, 128))};
                    const raster = new MinimapImageRenderer({load: () => ({mapSceneId: -1, isInteractive: 0})},
                        async () => [], {});
                    const minimapLocs = Array.from({length: 64}, (_, x) => [1, x, 31, 0, 1]);
                    const square = {size: 64, planes: [{colors: [], minimapLocs}]};
                    const image = await createImageBitmap(await loadMinimapBlob(raster, square, 0, []));
                    const texture = renderer.texture(image);
                    image.close();
                    const client = {getMinimapImageUrl: () => "floor"};
                    const textures = {getTextureFromUrl: () => texture};
                    const view = {x: 32.5, z: 32.5, level: 0, maps: [{x: 0, z: 0}]};
                    const pixels = new Uint8Array(128 * 128 * 4);
                    function frame(zoom, angle) {
                        renderer.begin(128, 128);
                        map.begin(mask, angle, zoom / 4);
                        map.drawTerrain(client, textures, view);
                        if (gl.getParameter(gl.SAMPLER_BINDING)) throw Error("sampler leaked");
                        gl.readPixels(0, 0, 128, 128, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
                        if (gl.getError()) throw Error("WebGL error");
                    }
                    frame(4, 0.35);
                    const initial = pixels.slice();
                    let weakest = 255, worstVariation = 0;
                    for (let zoom = 2; zoom < 4; zoom += 0.25) {
                        let sum = 0, squares = 0, count = 0;
                        for (let i = 0; i <= 45; i++) {
                            const angle = i * Math.PI / 180;
                            view.z = 32.5 + (i % 16) / 16;
                            frame(zoom, angle);
                            for (let x = 24; x < 104; x++) {
                                let column = 0, peak = 0;
                                for (let y = 0; y < 128; y++) {
                                    const value = pixels[(y * 128 + x) * 4];
                                    peak = Math.max(peak, value);
                                    column += value;
                                }
                                weakest = Math.min(weakest, peak);
                                // Account for the longer intersection as the wall rotates.
                                const light = column * Math.cos(angle);
                                sum += light;
                                squares += light * light;
                                count++;
                            }
                        }
                        worstVariation = Math.max(worstVariation, Math.sqrt(count * squares / (sum * sum) - 1));
                    }
                    view.z = 32.5;
                    frame(4, 0.35);
                    return {weakest, worstVariation, restored: initial.every((v, i) => pixels[i] === v)};
                }""")
            finally:
                browser.close()
        self.assertTrue(result["restored"])
        self.assertGreater(result["weakest"], 48)
        self.assertLess(result["worstVariation"], 0.10)
