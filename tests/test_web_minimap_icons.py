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

    def test_landmark_pixels_survive_movement_zoom_rotation_and_ui_scaling(self):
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
                    const {TextureCache} = await import("/widgets/gl/texture-cache.js");
                    const {CacheIndex} = await import("/rs/cache/CacheIndex.js");
                    const {loadClientManifest} = await import("/game/Caches.js");
                    const {SpriteLoader} = await import("/rs/sprite/SpriteLoader.js");
                    const sprites = new CacheIndex(8, (await loadClientManifest()).indices[8]);
                    const canvas = Object.assign(document.createElement("canvas"), {width: 677, height: 643});
                    const renderer = new GLRenderer(canvas), gl = renderer.gl;
                    const map = new MinimapRenderer(renderer);
                    const ready = Promise.withResolvers();
                    const textures = new TextureCache(renderer, {sprites}, ready.resolve);
                    textures.peekSpriteById(1488);
                    await ready.promise;
                    textures.warmPendingSprites();
                    const icon = textures.peekSpriteById(1488);
                    const source = await SpriteLoader.loadIntoIndexedSprite(sprites, 1488);
                    const mask = {width: 152, height: 152, texture: renderer.texture(new ImageData(152, 152))};
                    const pixels = new Uint8Array(64 * 64 * 4);
                    let frames = 0;
                    for (const percent of [100, 125, 126, 150, 165, 175, 200, 300, 400]) {
                        const scale = percent / 100;
                        let baseline;
                        for (let i = 0; i < 25; i++) {
                            const zoom = 2 + i / 4;
                            const view = {x: 3223.5 + (i % 9) / 13, z: 3217.5 + (i % 13) / 17};
                            const yaw = i * 655 & 16383;
                            const angle = yaw * Math.PI / 8192;
                            const sin = Math.trunc(65536 * Math.sin(angle)), cos = Math.trunc(65536 * Math.cos(angle));
                            const dx = Math.trunc((3222.5 * 128 - Math.floor(view.x * 128)) * zoom / 128);
                            const dz = Math.trunc((3218.5 * 128 - Math.floor(view.z * 128)) * zoom / 128);
                            mask.x = i % 12;
                            mask.y = i % 7;
                            const x = mask.x + 69 + ((dz * sin + dx * cos) >> 16);
                            const y = mask.y + 69 - ((dz * cos - dx * sin) >> 16);
                            renderer.begin(canvas.width / scale, canvas.height / scale);
                            renderer.clip({x0: 0, y0: 0, x1: 168, y1: 168});
                            map.begin(mask, angle, zoom / 4);
                            map.drawLandmark(icon, 3222, 3218, view);
                            gl.readPixels(Math.round(x * percent / 100) - 2,
                                canvas.height - Math.round(y * percent / 100) - 62, 64, 64,
                                gl.RGBA, gl.UNSIGNED_BYTE, pixels);
                            if (!baseline) {
                                baseline = pixels.slice();
                                if (!baseline.some(Boolean)) throw Error("missing landmark");
                                if (percent === 100) {
                                    for (let row = 0; row < 15; row++) for (let col = 0; col < 15 * 4; col++) {
                                        if (pixels[((61 - row) * 64 + 2) * 4 + col] !== source.pixels[row * 60 + col])
                                            throw Error("landmark differs from cache");
                                    }
                                }
                            }
                            if (!pixels.every((value, j) => value === baseline[j]))
                                throw Error("landmark changed at " + percent + "% zoom " + zoom);
                            frames++;
                        }
                    }
                    return [frames, gl.getError()];
                }""")
                self.assertEqual(result, [225, 0])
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
                    const walls = Uint8Array.from(Array.from({length:64}, (_,x) => [x,31,0,1]).flat());
                    const floor = {layer:{walls,sprites:new Int16Array()}};
                    const view = {x:32.5,z:31.5,level:0};
                    const frame = new Uint8Array(128 * 128 * 4);
                    function draw(i, zoom, scale = 1) {
                        renderer.begin(192 / scale, 160 / scale);
                        renderer.clip({x0: 0, y0: 0, x1: 192 / scale, y1: 160 / scale});
                        map.begin({...mask, x: 96 / scale - 64, y: 80 / scale - 64}, i * Math.PI / 720, zoom / 4);
                        view.z = 31.5 + (i % 16) / 16;
                        map.queueLayer(floor, {x:0,z:0});
                        map.flushLayers(view);
                        gl.readPixels(32, 16, 128, 128, gl.RGBA, gl.UNSIGNED_BYTE, frame);
                    }
                    draw(0, 2);
                    const texture = map.sceneryTexture, buffer = map.surface.bytes;
                    const table = Uint32Array.from({length:256}, (_,v) => {
                        for(let i=0;i<8;i++) v = (v>>>1) ^ (v&1 ? 0xedb88320 : 0);
                        return v;
                    });
                    let crc = -1;
                    let gaps = 0, samples = 0, worstVariation = 0;
                    for (let zoom=2;zoom<=8;zoom+=.25) {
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
                                // Reference CRC over per-column logical pixel counts.
                                if (brightness % 238) throw Error("partial wall sample");
                                crc = (crc>>>8)^table[(crc^(brightness/238))&255];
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
                        // The top edge is two logical pixels above centre.
                        const rows = Math.ceil(-scale-.5) - Math.ceil(-2*scale-.5);
                        if (coverage !== rows*238) throw Error("scaled width " + [scale,coverage]);
                    }
                    if (gl.getParameter(gl.CURRENT_PROGRAM) !== renderer.program ||
                        gl.getParameter(gl.VERTEX_ARRAY_BINDING) || map.surface.bytes !== buffer ||
                        map.sceneryTexture !== texture)
                        throw Error("widget state or raster reuse");
                    map.clearScenery();
                    return {gaps, samples, worstVariation, crc: ~crc>>>0, live: gl.isTexture(texture), error: gl.getError()};
                }""")
                self.assertEqual(result["samples"], 362000)
                self.assertEqual(result["gaps"], 0)
                self.assertEqual(result["crc"], 0x2B02E053)
                self.assertAlmostEqual(result["worstVariation"], 0.25890697389370876)
                self.assertFalse(result["live"])
                self.assertEqual(result["error"], 0)
            finally:
                browser.close()
