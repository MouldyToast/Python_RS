"""Port Sarim camera transitions against the packed 2796 terrain."""
import os
import unittest

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class CameraFollowTests(unittest.TestCase):
    def test_helm_and_release_on_each_deck(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        with cache_server(TEST_CACHE) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("PYTHON_RS_CHROMIUM"), args=["--no-sandbox"])
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{port}/scene/manifest.json?indices")
                results = page.evaluate("""async () => {
                    const {loadClientManifest} = await import("/game/Caches.js");
                    const {Dat2CacheLoaderFactory} = await import("/rs/cache/loader/Dat2CacheLoaderFactory.js");
                    const {OsrsClient} = await import("/game/OsrsClient.js");
                    const {projectDeckToWorld, sailingCameraTarget} = await import("/render/render/worldEntityMotion.js");
                    const {SceneBuilder} = await import("/rs/scene/SceneBuilder.js");
                    const {Scene} = await import("/rs/scene/Scene.js");
                    const {resolveCameraFocusHeight, updateCameraFollow} = await import("/render/render/camera2.js");
                    const {sampleCameraHeight} = await import("/game/scene/BridgeHeightSampler.js");
                    const cache = new Dat2CacheLoaderFactory((await loadClientManifest()).indices);
                    const builder = new SceneBuilder(cache.getMapFileLoader());
                    async function terrain(mx, mz) {
                        const scene = await builder.loadSquareTerrainScene(mx, mz);
                        const pad = Scene.MAP_SQUARE_BORDER_SIZE;
                        const square = {x: mx * 64, z: mz * 64,
                            heightMapTextureData: builder.packTerrainBorder(scene, {underlays: [], overlays: []}),
                            getTileRenderFlag: (level, x, z) => scene.tileRenderFlags[level][x + pad][z + pad]};
                        return new Map([[mx + "," + mz, square]]);
                    }
                    const root = await terrain(47, 49), deck = await terrain(60, 100);
                    const orbit = {pitch: 0.75, yaw: -Math.PI * 0.75, distance: 25};
                    const follow = 25 + Math.trunc(25 * 512 / 256); // cache script 42
                    const types = await cache.getWorldEntityTypeLoader();
                    // Hull fine X, rider template tile, base Z, deck size and config after routing to the helm.
                    const boats = [[390848, 3843, 6460, 6456, 1, 1], [390976, 3844, 6453, 6448, 1, 2],
                        [391040, 3844, 6442, 6432, 2, 3]];
                    return boats.map(([x, dx, dz, baseY, sizeZ, configId]) => {
                        const hull = {x, z: 408768, orientation: 0, y: 0};
                        const player = {level: 1, onWorldEntity: true};
                        const client = new OsrsClient();
                        client.worldViewManager.rootLevel = 0;
                        const id = 7;
                        client.worldViewManager.createWorldView({entityIndex: id, baseX: 3840, baseY,
                            sizeX: 1, sizeZ, configId});
                        client.handleWorldEntityInfo({oldCount: 0, oldUpdates: [],
                            newSpawns: [{entityIndex: id, drawMode: 0, position: hull}]});
                        const rider = projectDeckToWorld({osrsClient: client,
                            worldEntityAnimator: {getMovement: () => undefined},
                            worldEntityOverlays: new Map([[id, {type: types.load(configId)}]])},
                            id, dx * 128 + 64, dz * 128 + 64);
                        const position = {x: rider.x / 128 - 0.5, z: rider.z / 128 - 0.5};
                        const heights = [];
                        for (const [width, height, distance] of [[974, 640, 25], [800, 480, 5], [1200, 720, 48]]) {
                            const state = {};
                            orbit.distance = distance;
                            for (const [cycle, kind] of [0, 2, null, 0, null].entries()) {
                                if (kind !== null) client.applyServerPacket({type: "camera_target",
                                    bytes: btoa(String.fromCharCode(-kind & 255, kind ? id : 1, 0, 0, 0))});
                                const target = sailingCameraTarget(client, id);
                                const focus = resolveCameraFocusHeight({client, root, viewId: id, player,
                                    deck: {meshes: deck}, position: {x: dx, z: dz}, target}, follow);
                                const view = updateCameraFollow(state, orbit, position, -1.5 + focus / 128,
                                    3008, 3136, width / height, cycle, target);
                                heights.push(Math.round((view.ray(0, 0).eye[1] + 1.5 -
                                    Math.sin(orbit.pitch) * distance) * 128));
                            }
                        }
                        return [sampleCameraHeight(root, 1, x / 128, 3193.5), ...heights];
                    });
                }""")
            finally:
                browser.close()
        for name, samples in zip(("raft", "skiff", "sloop"), results, strict=True):
            with self.subTest(boat=name):
                self.assertEqual(samples, [240] + [115, 75, 75, 115, 115] * 3)
