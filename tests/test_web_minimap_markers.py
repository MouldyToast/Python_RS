"""Compare live widget pixels with revision 239 integer blits using revision 243 sprites."""
import os
import unittest

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class MinimapMarkerTests(unittest.TestCase):
    def test_zoom_rotation_overlaps_and_hint_cutoffs(self):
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
                    const {GroundItemStore} = await import("/game/data/ground/GroundItemStore.js");
                    const hint = await import("/game/HintArrow.js");
                    const N = 152, H = N / 2;
                    const canvas = Object.assign(document.createElement("canvas"), {width: N, height: N});
                    const renderer = new GLRenderer(canvas), gl = renderer.gl;
                    const minimapRenderer = new MinimapRenderer(renderer);
                    const sprites = new OsrsClient().getSpriteCache(await loadClientManifest()).sprites;
                    const textures = new TextureCache(renderer, {sprites}, () => {});
                    const assets = {};
                    for (const key of ["mapdots", "mapmarker", "mapedge"]) {
                        assets[key] = await SpriteLoader.loadIntoIndexedSprites(sprites, sprites.getArchiveId(key));
                        textures.getByNameToken(key + ",0");
                    }
                    for (let i = 0; i < 200; i++) {
                        if (textures.getWidgetSpriteMaskById(1178) &&
                            Object.keys(assets).every(k => textures.getByNameToken(k + ",0"))) break;
                        await new Promise(resolve => setTimeout(resolve, 5));
                    }
                    const view = {maps: [], level: 0, players: new Map(), npcs: new Map(), local: {id: 1}, hidden: true, now: 0};
                    const groundItems = new GroundItemStore();
                    const npcTypeLoader = {load: id => id === 10477 && {drawMapDot: true, isInteractable: true}};
                    const client = {renderer: {minimapView: view}, clientState: {}, groundItems, npcEcs: {npcTypeLoader}};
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
                    function put(sprite, x, y, sx, sy) {
                        sx -= sprite.x;
                        sy -= sprite.y;
                        if (sx < 0 || sy < 0 || sx >= sprite.frameWidth || sy >= sprite.frameHeight) return;
                        const i = (sy * sprite.frameWidth + sx) * 4;
                        const p = sprite.pixels;
                        if (p[i + 3]) expected[(N - y - 1) * N + x] = p[i] | p[i + 1] << 8 | p[i + 2] << 16 | 0xff000000;
                    }
                    function blit(sprite, x, y, masked = false) {
                        const left = x - (sprite.width >> 1) - (masked ? sprite.x : 0);
                        const top = y - (sprite.height >> 1) - (masked ? sprite.y : 0);
                        for (let j = 0; j < sprite.height; j++) {
                            for (let i = 0; i < sprite.width; i++) put(sprite, left + i, top + j, i, j);
                        }
                    }
                    function arrow(east, north) {
                        const angle = Math.atan2(east, north);
                        const cos = Math.trunc(65536 * Math.cos(angle)), sin = Math.trunc(65536 * Math.sin(angle));
                        const left = H + Math.trunc(51 * Math.sin(angle)) - 10;
                        const top = H - Math.trunc(51 * Math.cos(angle)) - 20;
                        // class651.method15179 walks the normalized source in 16.16 increments.
                        for (let y = -10; y < 10; y++) {
                            let sx = (15 << 16) - 10 * cos + y * sin, sy = (15 << 16) + 10 * sin + y * cos;
                            for (let x = 0; x < 20; x++, sx += cos, sy -= sin) {
                                put(assets.mapedge[0], left + x, top + y + 10, sx >> 16, sy >> 16);
                            }
                        }
                    }
                    let checks = 0;
                    function check(label) {
                        draw();
                        const bad = raw.findIndex((value, i) => value !== expected[i]);
                        if (bad !== -1) throw new Error([label, bad % N, N - 1 - (bad / N | 0), raw[bad], expected[bad]]);
                        expected.fill(0);
                        checks++;
                    }
                    const target = {x: 3204, z: 3202, level: 0, id: 7, name: "Test"};
                    const tile = {x: target.x, y: target.z, level: 0};
                    const cases = [
                        [assets.mapdots[0], () => groundItems.update([{...target, itemId: 1, count: 1, uid: 1}])],
                        [assets.mapdots[1], () => view.npcs.set(7, {...target, size: 2, type: "10477-534", modelType: 10477})],
                        [assets.mapdots[2], () => view.players.set(7, target)],
                        [assets.mapmarker[1], () => hint.setHintArrowTile(target.x, target.z, 0, 2)],
                        [assets.mapmarker[0], () => client.clientState.destination = tile],
                    ];
                    for (const [sprite, start] of cases) {
                        start();
                        for (let q = 8; q <= 32; q++) {
                            client.minimapZoom = q / 4;
                            view.angle = (q * 1379 & 16383) * Math.PI / 8192;
                            view.x = 3200.5 + q / 37;
                            view.z = 3200.5 - q / 49;
                            const offset = sprite === assets.mapdots[1] ? 128 : 64;
                            const dx = Math.trunc((target.x * 128 + offset - Math.floor(view.x * 128)) * q / 512);
                            const dz = Math.trunc((target.z * 128 + offset - Math.floor(view.z * 128)) * q / 512);
                            const c = Math.trunc(65536 * Math.cos(view.angle)), s = Math.trunc(65536 * Math.sin(view.angle));
                            blit(sprite, H + ((dx * c + dz * s) >> 16), H - ((dz * c - dx * s) >> 16));
                            check(["zoom", q, cases.findIndex(([a]) => a === sprite)]);
                        }
                        groundItems.update([]);
                        view.npcs.clear();
                        view.players.clear();
                        hint.clearHintArrow();
                        delete client.clientState.destination;
                    }
                    view.z = 3200.5;
                    client.minimapZoom = 2;
                    for (const distance of [65, 65.5, 66, 299, 300, 301]) {
                        view.x = 3200.5 - distance / 2;
                        hint.setHintArrowTile(3200, 3200, 0, 2);
                        for (let turn = 0; turn < 32; turn++) {
                            view.angle = turn * Math.PI / 16;
                            const dx = Math.trunc(distance);
                            const east = dx * Math.trunc(65536 * Math.cos(view.angle)) >> 16;
                            const north = -dx * Math.trunc(65536 * Math.sin(view.angle)) >> 16;
                            if (dx <= 65) {
                                if (turn !== 0) continue;
                                blit(assets.mapmarker[1], H + east, H - north);
                            } else if (dx < 300) arrow(east, north);
                            check(["hint", distance, turn]);
                        }
                    }
                    hint.clearHintArrow();
                    view.angle = 0;
                    for (const dx of [50, 51, 81]) {
                        view.x = 3200.5 - dx / 2;
                        client.clientState.destination = {x: 3200, y: 3200};
                        if (dx <= 80) blit(assets.mapmarker[0], H + dx, H, dx > 50);
                        check(["flag", dx]);
                    }
                    delete client.clientState.destination;
                    view.x = 3200.5;
                    const {Dat2CacheLoaderFactory} = await import("/rs/cache/loader/Dat2CacheLoaderFactory.js");
                    const factory = new Dat2CacheLoaderFactory((await loadClientManifest()).indices);
                    client.cs2Types = await factory.getCs2TypeLoaders();
                    view.local.equipment = "-1,4315,-1,-1,-1,-1,-1,-1,-1,-1,-1,-1";
                    client.cs2Vm = {context: {friendList: [{name: "friend"}], clanMembers: [{name: "chat"}],
                        clanSettings: {memberNames: ["clan", "chat"]}}};
                    groundItems.update([{...target, itemId: 1, count: 1, uid: 1}, {...target, itemId: 1, count: 1, uid: 2}]);
                    view.npcs.set(7, {...target, modelType: 10477});
                    for (const [frame, name] of [[3, "friend"], [4, "chat"], [5, "chat"], [6, "clan"], [2, "other"]]) {
                        const equipment = frame === 3 || frame === 4 ? view.local.equipment : undefined;
                        view.players.set(frame, {...target, id: frame, name, equipment});
                        blit(assets.mapdots[frame], H + 8, H - 4);
                        check(["overlap", frame]);
                    }
                    view.hidden = false;
                    hint.setHintArrowPlayer(1);
                    blit(assets.mapdots[2], H + 8, H - 4);
                    blit(assets.mapmarker[1], H, H);
                    for (let y = H - 1; y <= H + 1; y++) expected.fill(0xffffffff, (N - 1 - y) * N + H - 1, (N - 1 - y) * N + H + 2);
                    check("local");

                    // Compare every framebuffer sample against the Java-checked
                    // logical stroke, including exact fractional scale ties.
                    const {GroundMarkerMinimapOverlay} = await import("/game/plugins/groundmarkers/GroundMarkerOverlay.js");
                    const {markerStroke} = await import("/game/plugins/groundmarkers/MinimapStroke.js");
                    const plugin = new GroundMarkerMinimapOverlay({getClient: () => client, isStarted: () => true,
                        isLoggedIn: () => true, config: {drawTileOnMinimmap: () => true},
                        points: [{worldPoint: {x: 3200, y: 3200, plane: 0}, color: 0xffff0000}]});
                    hint.clearHintArrow();
                    groundItems.update([]);
                    view.players.clear();
                    view.npcs.clear();
                    view.hidden = true;
                    Object.assign(client.clientState, {baseX: 3152, baseY: 3152});
                    for (let q = 8; q <= 32; q++) for (const p of [100, 102, 104, 125, 175, 250, 400]) {
                        client.minimapZoom = q / 4;
                        view.angle = ((q * 503 + p * 137 + 601) & 16383) * Math.PI / 8192;
                        view.x = 3200 + (((p * 23 + 1) & 127) + 0.375) / 128;
                        view.z = 3200 + (((q * 13 + p * 19) & 127) + 0.625) / 128;
                        widget.x = widget.y = Math.floor(H * 100 / p) - H;
                        renderer.begin(N * 100 / p, N * 100 / p);
                        renderWidgetTreeGL(renderer, widget, opts);
                        renderer.clip(opts.clip);
                        plugin.draw({renderer});
                        const image = markerStroke([[0,0], [0,1], [1,1], [1,0]].map(([x, y]) =>
                            client.minimapGeometry.worldToMinimap(3200 + x, 3200 + y)));
                        gl.readPixels(0, 0, N, N, gl.RGBA, gl.UNSIGNED_BYTE, buf);
                        for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
                            const u = Math.floor((x + 0.5) * 100 / p) - image.x;
                            const v = Math.floor((y + 0.5) * 100 / p) - image.y;
                            const a = u >= 0 && u < image.width && v >= 0 && v < image.height
                                ? image.alpha[v * image.width + u] : 0;
                            if (raw[(N - 1 - y) * N + x] !== (a * 0x1000001 >>> 0)) {
                                throw Error("ground marker " + [q, p, x, y, a]);
                            }
                        }
                        checks++;
                    }
                    return [checks, gl.getError()];
                }""")
                self.assertEqual(result, [264 + 25 * 7, 0])
            finally:
                browser.close()
