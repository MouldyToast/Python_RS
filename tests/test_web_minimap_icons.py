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
                        minimap.drawMarker(icon, minimap.projectMarker(10, 9, {x:10+i/128, z:10}));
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

    def test_landmark_overlap_matches_one_scene_across_pandemonium_seam(self):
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
                    const {renderWidgetTreeGL} = await import("/widgets/gl/widgetsGl/renderWidgetTree.js");
                    const {TextureCache} = await import("/widgets/gl/texture-cache.js");
                    const {CacheIndex} = await import("/rs/cache/CacheIndex.js");
                    const {loadClientManifest} = await import("/game/Caches.js");
                    const {Dat2CacheLoaderFactory} = await import("/rs/cache/loader/Dat2CacheLoaderFactory.js");
                    const {SceneBuilder} = await import("/rs/scene/SceneBuilder.js");
                    const {loadFloorMaterials} = await import("/rs/config/floortype/FloorTypeLoader.js");
                    const {ArchiveMapElementTypeLoader} = await import("/rs/config/meltype/MapElementTypeLoader.js");
                    const {loadMinimapData} = await import("/render/loader/SdMapDataLoader.js");
                    const {indices} = await loadClientManifest();
                    const factory = new Dat2CacheLoaderFactory(indices), types = factory.getLocTypeLoader();
                    const builder = new SceneBuilder(factory.getMapFileLoader(), types);
                    const state = {sceneBuilder: builder, mapElementTypeLoader: new ArchiveMapElementTypeLoader(factory.configIndex)};
                    const signal = new AbortController().signal;
                    await types.init(signal);
                    const materials = await loadFloorMaterials(factory.configIndex);
                    const maps = [];
                    for (const my of [36, 37]) {
                        const scene = await builder.buildMinimapScene(49, my, materials, {}, signal);
                        const data = await loadMinimapData(state, {scene:{square:[49,my]}}, false, signal, scene);
                        maps.push({x:3136, z:my*64, icons:data.minimapIcons[0]});
                    }
                    // Independent kc scan over a single scene, including both overlapping pairs.
                    const origin = {x:3136, z:2316, size:104, icons:[]};
                    const tiles = new Map();
                    for (const map of maps) for (const icon of map.icons) {
                        tiles.set([map.x + icon.localX, map.z + icon.localY].join(), icon.spriteId);
                    }
                    for (let x=0; x<104; x++) for (let y=0; y<104; y++) {
                        const spriteId = tiles.get([origin.x+x, origin.z+y].join());
                        if (spriteId != null) origin.icons.push({localX:x, localY:y, spriteId});
                    }
                    const canvas = document.createElement("canvas");
                    const renderer = new GLRenderer(canvas), gl = renderer.gl;
                    const minimapRenderer = new MinimapRenderer(renderer);
                    const sprites = new CacheIndex(8, indices[8]);
                    const textures = new TextureCache(renderer, {sprites}, () => {});
                    textures.getWidgetSpriteMaskById(1178);
                    const ids = new Set(tiles.values());
                    for (const id of ids) textures.peekSpriteById(id);
                    const start = performance.now();
                    while (!textures.getWidgetSpriteMaskById(1178) || [...ids].some(id => !textures.peekSpriteById(id))) {
                        if (performance.now() - start > 10000) throw Error("missing minimap sprites");
                        await new Promise(requestAnimationFrame);
                        textures.warmPendingSprites();
                    }
                    const widget = {contentType:1338, spriteId:1178, x:0, y:0, width:152, height:152};
                    const manager = {isMinimapMapVisible:()=>true, isMinimapClickable:()=>false};
                    const view = {x:3186, level:0, hidden:true, players:new Map(), npcs:new Map()};
                    const client = {renderer:{minimapView:view, getMinimapIcons:(x,y) =>
                        view.maps.find(m => (m.x>>6)===x && (m.z>>6)===y)?.icons},
                        groundItems:{pilesByTile:new Map()}, clientState:{}, getMinimapFloor() {}};
                    function frame(squares) {
                        view.maps = squares;
                        renderer.begin(152,152);
                        renderWidgetTreeGL(renderer, widget, {client, manager, textures, minimapRenderer,
                            hitRects:[], clip:{x0:0,y0:0,x1:152,y1:152}});
                        const pixels = new Uint8Array(canvas.width * canvas.height * 4);
                        gl.readPixels(0,0,canvas.width,canvas.height,gl.RGBA,gl.UNSIGNED_BYTE,pixels);
                        return pixels;
                    }
                    let frames = 0;
                    for (const scale of [1,1.25,2]) for (const zoom of [2,3,4]) {
                        canvas.width = canvas.height = 152 * scale;
                        client.minimapZoom = zoom;
                        for (const [z,yaw] of [[2368,0],[2367.75,683],[2368.25,4096]]) {
                            Object.assign(view, {z,angle:yaw*Math.PI/8192});
                            const expected = frame([origin]);
                            if (!expected.some(Boolean)) throw Error("empty reference");
                            for (const split of [maps, maps.toReversed()]) {
                                if (!frame(split).every((v,i) => v === expected[i]))
                                    throw Error("landmark order " + [scale,zoom,z,yaw]);
                                frames++;
                            }
                        }
                    }
                    return [frames, gl.getError(), [tiles.get("3173,2370"), tiles.get("3175,2367"),
                        tiles.get("3184,2368"), tiles.get("3187,2367")]];
                }""")
                self.assertEqual(result, [54, 0, [7283, 7285, 7281, 1504]])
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
