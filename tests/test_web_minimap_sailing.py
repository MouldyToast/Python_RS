"""Compare widget hulls and helm indicators to the revision 239 scanline blits."""
import os
import unittest

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class MinimapSailingTests(unittest.TestCase):
    def test_hull_sampling_mask_heading_and_fractional_scales(self):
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
                    const {loadClientManifest} = await import("/game/Caches.js");
                    const {OsrsClient} = await import("/game/OsrsClient.js");
                    const {SpriteLoader} = await import("/rs/sprite/SpriteLoader.js");
                    const N = 152, H = N / 2;
                    const canvas = Object.assign(document.createElement("canvas"), {width: N, height: N});
                    const renderer = new GLRenderer(canvas), gl = renderer.gl;
                    const minimapRenderer = new MinimapRenderer(renderer);
                    const sprites = new OsrsClient().getSpriteCache(await loadClientManifest()).sprites;
                    const textures = new TextureCache(renderer, {sprites}, () => {});
                    const view = {maps: [], level: 0, players: new Map(), npcs: new Map(), local: {id: 1},
                        hidden: true, now: 0, z: 3200.5};
                    const {Dat2CacheLoaderFactory} = await import("/rs/cache/loader/Dat2CacheLoaderFactory.js");
                    const {WorldViewManager} = await import("/game/worldview/WorldViewManager.js");
                    const worldEntityTypeLoader = await new Dat2CacheLoaderFactory((await loadClientManifest()).indices)
                        .getWorldEntityTypeLoader();
                    const worlds = new WorldViewManager(), id = 1024;
                    const client = {renderer: {minimapView: view}, clientState: {}, worldEntityTypeLoader,
                        worldViewManager: worlds, activeWorldEntityIds: [id], groundItems: {pilesByTile: new Map()}};
                    worlds.createWorldView({entityIndex: id, configId: 1, baseX: 6432, baseY: 32, sizeX: 1, sizeZ: 1});
                    worlds.rootBase = [3144, 3144];
                    const entity = worlds.getWorldEntity(id), deck = worlds.getWorldView(id);
                    entity.setPosition({x: 3200 * 128 + 64, y: 0, z: 3200 * 128 + 64, orientation: 0});
                    const ships = {};
                    for (let sid = 7288; sid <= 7292; sid++) {
                        ships[sid] = await SpriteLoader.loadIntoIndexedSprite(sprites, sid);
                        textures.peekSpriteById(sid);
                    }
                    const assets = {mapmarker: await SpriteLoader.loadIntoIndexedSprites(sprites, sprites.getArchiveId("mapmarker"))};
                    const ids = Object.keys(ships).map(Number);
                    let mask;
                    for (let i = 0; i < 250; i++) {
                        textures.warmPendingSprites();
                        mask = textures.getWidgetSpriteMaskById(1178);
                        if (mask && textures.getByNameToken("mapmarker,2") && ids.every(sid => textures.peekSpriteById(sid))) break;
                        await new Promise(resolve => setTimeout(resolve, 5));
                    }
                    const widget = {contentType: 1338, spriteId: 1178, x: 0, y: 0, width: N, height: N};
                    const manager = {isMinimapMapVisible: () => true, isMinimapClickable: () => true};
                    const opts = {manager, textures, minimapRenderer, client, hitRects: [], clip: {x0: 0, y0: 0, x1: N, y1: N}, now: 0};
                    const buf = new Uint8Array(N * N * 4), raw = new Uint32Array(buf.buffer);
                    function draw() {
                        renderer.begin(N, N);
                        renderWidgetTreeGL(renderer, widget, opts);
                        gl.readPixels(0, 0, N, N, gl.RGBA, gl.UNSIGNED_BYTE, buf);
                    }
                    const expected = new Uint32Array(N * N);
                    function reference(sprite, x, y, w, h, angle, scale) {
                        const c = Math.trunc(Math.trunc(65536 * Math.cos(angle)) * 256 / scale);
                        const s = Math.trunc(Math.trunc(65536 * Math.sin(angle)) * 256 / scale);
                        const left = x - (w >> 1), top = y - (h >> 1);
                        const pixels = new Uint32Array(sprite.pixels.buffer, sprite.pixels.byteOffset);
                        for (let j = 0; j < h; j++) {
                            const row = j + top;
                            if (row < 0 || row >= N) continue;
                            let u = ((sprite.frameWidth >> 1) << 16) - (w >> 1) * c + (j - (h >> 1)) * s;
                            let v = ((sprite.frameHeight >> 1) << 16) + (w >> 1) * s + (j - (h >> 1)) * c;
                            for (let i = 0; i < w; i++, u += c, v -= s) {
                                const column = i + left, a = u >> 16, b = v >> 16;
                                if (column < mask.xStarts[row] || column >= mask.xStarts[row] + mask.xWidths[row]) continue;
                                if (a < 0 || a >= sprite.frameWidth || b < 0 || b >= sprite.frameHeight) continue;
                                const color = pixels[a + b * sprite.frameWidth];
                                if (color >>> 24) expected[(N - row - 1) * N + column] = color;
                            }
                        }
                    }
                    let count = 0;
                    function check(label) {
                        draw();
                        const bad = raw.findIndex((value, i) => value !== expected[i]);
                        if (bad !== -1) throw Error([label, bad % N, N - 1 - (bad / N | 0), raw[bad], expected[bad]]);
                        expected.fill(0);
                        count++;
                    }
                    for (let q = 8; q <= 32; q++) {
                        client.minimapZoom = q / 4;
                        for (const config of [1, 2, 3, 5, 9]) {
                            deck.configId = config;
                            const sprite = ships[worldEntityTypeLoader.load(config).spriteId];
                            for (const distance of [0, 69, 80, 81]) {
                                const yaw = (q * 1251 + distance * 22) & 16383;
                                const orientation = entity.position.orientation = (q * 111 + config * 201) & 2047;
                                view.angle = yaw * Math.PI / 8192;
                                const delta = Math.ceil(distance * 512 / q);
                                view.x = 3200.5 - delta / 128 + 0.0001;
                                if (distance <= 80) {
                                    const east = distance * Math.trunc(65536 * Math.cos(view.angle)) >> 16;
                                    const north = -distance * Math.trunc(65536 * Math.sin(view.angle)) >> 16;
                                    const rotation = (yaw - (16383 - orientation * 8 + 8192)) & 16383;
                                    reference(sprite, H + east, H - north, sprite.width * q >> 4, sprite.height * q >> 4,
                                        rotation * Math.PI / 8192, q * 16);
                                }
                                check([config, q, distance]);
                            }
                        }
                    }
                    client.activeWorldEntityIds = [];
                    check("removed");
                    view.angle = 0;
                    client.interactionModes = {tileMode: () => 2};
                    for (let i = 0; i < 16; i++) {
                        const angle = i * Math.PI / 8;
                        const x = H - (30 * Math.trunc(65536 * Math.sin(angle)) >> 16);
                        const y = H + (30 * Math.trunc(65536 * Math.cos(angle)) >> 16);
                        client.widgetPointer = {x, y};
                        reference(assets.mapmarker[2], x, y, 11, 11, i * 128 * 0.0030679615, 256);
                        check(["pointer", i]);
                        delete client.widgetPointer;
                        client.clientState.helmHeading = {id, entity, heading: i, until: 600};
                        reference(assets.mapmarker[3], x, y, 11, 11, i * 128 * 0.0030679615, 256);
                        check(["sent", i]);
                        delete client.clientState.helmHeading;
                    }
                    // 102% and 105% put source and outer edges exactly on pixel centres.
                    const raft = ships[7288];
                    for (const percent of [102, 105, 125, 150, 199, 300, 400]) {
                        const scale = percent / 100;
                        for (let q = 8; q <= 32; q++) {
                            const yaw = q * 1297 & 16383, orientation = q * 337 & 2047;
                            const rotation = (yaw + orientation * 8 + 8193) & 16383;
                            const w = 15 * q >> 4, centre = Math.floor(H / scale);
                            renderer.begin(N / scale, N / scale);
                            renderer.clip({x0: 0, y0: 0, x1: N / scale, y1: N / scale});
                            minimapRenderer.begin({...mask, x: centre - H, y: centre - H}, yaw * Math.PI / 8192, q / 16);
                            minimapRenderer.drawShip(textures.peekSpriteById(7288), {east: 0, north: 0}, orientation);
                            gl.readPixels(0, 0, N, N, gl.RGBA, gl.UNSIGNED_BYTE, buf);
                            reference(raft, H, H, w, w, rotation * Math.PI / 8192, q * 16);
                            const offset = Math.round((centre - (w >> 1)) * percent / 100);
                            for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
                                const a = Math.floor(((x - offset) * 100 + 50) / percent);
                                const b = Math.floor(((y - offset) * 100 + 50) / percent);
                                const want = a < 0 || a >= w || b < 0 || b >= w ? 0 :
                                    expected[(N - 1 - H + (w >> 1) - b) * N + H + a - (w >> 1)];
                                if (raw[(N - 1 - y) * N + x] !== want) throw Error(["scale", percent, q, x, y]);
                            }
                            expected.fill(0);
                            count++;
                        }
                    }
                    return [count, gl.getError()];
                }""")
                self.assertEqual(result, [708, 0])
            finally:
                browser.close()
