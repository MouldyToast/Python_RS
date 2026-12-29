"""Compare browser steering poses to RuneLite 1.13.10 with cache 2796."""
import hashlib
import json
import os
import unittest

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class HelmRenderingTests(unittest.TestCase):
    def test_local_and_observed_helm_order_and_release(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        with cache_server(TEST_CACHE) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("PYTHON_RS_CHROMIUM"), args=["--no-sandbox"])
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{port}/scene/manifest.json?indices")
                orders = page.evaluate("""async () => {
                    const {loadClientManifest} = await import("/game/Caches.js");
                    const {Dat2CacheLoaderFactory} = await import("/rs/cache/loader/Dat2CacheLoaderFactory.js");
                    const {PlayerModelLoader} = await import("/rs/config/player/PlayerModelLoader.js");
                    const {createPlayerRenderer, playerActionLift} = await import("/render/player/PlayerRenderer.js");
                    const {playerFaceOrder} = await import("/render/player/PlayerFaceOrder.js");
                    const {cameraView} = await import("/camera.js");
                    const cache = new Dat2CacheLoaderFactory((await loadClientManifest()).indices);
                    const seq = cache.getSeqTypeLoader(), frames = cache.getSeqFrameLoader();
                    await seq.init();
                    const loader = new PlayerModelLoader(cache.getIdkTypeLoader(), cache.getModelLoader(),
                        cache.getObjTypeLoader());
                    const mesh = await loader.buildStaticModelFromEquipment("default");
                    const renderer = createPlayerRenderer({
                        seqTypeLoader: seq, cacheAnimationLoaders: {seqFrameLoader: frames},
                        worker: {queueLoad: async () => ({meshes: [mesh], textures: [], textureScrolls: []})},
                        signal: new AbortController().signal, createBuffer: () => ({}),
                        uploadActor() {}, releaseBuffer() {}, async uploadMaterials() {}, scheduleDraw() {},
                        poseTexture: {preparePoses: poses => new Map([...poses.keys()].map(key => [key, 0]))},
                    });
                    const players = [1, 2, 3].map(id => ({id, path: {queue: []}, worldViewId: id === 3 ? -1 : id}));
                    const [local, nearby, land] = players;
                    const draw = () => renderer.preparePoses(players, 0, 200, local);
                    renderer.update(local, new Map([[nearby.id, nearby], [land.id, land]]));
                    await new Promise(resolve => setTimeout(resolve, 0));
                    const result = [];
                    for (const seqId of [13341, 13352, 13363]) {
                        const sequence = seq.load(seqId), frame = 6, frameId = sequence.frameIds[frame];
                        await frames.load(frameId);
                        for (const player of players) player.path.actionPose = {seqId, sequence, frame, frameId};
                        const models = draw(), pose = models.get(local);
                        if (!pose?.faces || pose !== models.get(nearby) || models.get(land)?.poseRow !== 0)
                            throw Error("Unexpected pose sharing for " + seqId);
                        const lift = playerActionLift(local, local.worldViewId, 10);
                        if (lift !== 8) throw Error("Unexpected cache lift");
                        // Preserve the exact 45-degree projection of the pinned Java ordering captures.
                        const viewport = {width: 2, height: 2, scale: 1 / Math.tan(Math.PI / 8)};
                        result.push(Array.from({length: 8}, (_, i) => {
                            const view = cameraView({yaw: i * Math.PI/4 + 0.07, pitch: i%2 ? 0.3 : 0.54,
                                distance: 3.7}, [0, 0.75, 0], viewport);
                            const indices = playerFaceOrder(pose.faces, view.matrix, 0, 0, lift/128, 0);
                            return Array.from(indices.filter((_, j) => j % 3 === 0), n => n / 3);
                        }));
                        for (const player of players) player.path.actionPose = undefined;
                        const released = draw();
                        if (players.some(p => !released.has(p) || released.get(p).faces ||
                            playerActionLift(p, p.worldViewId, 10) !== 10)) throw Error("Stale steering pose");
                    }
                    renderer.dispose();
                    return result;
                }""")
            finally:
                browser.close()

        # Java ModelUploader triangle IDs for hold frame 6, in the eight camera views above.
        for boat, expected, views in zip(("raft", "skiff", "sloop"), (
            "4edaeec32c683a76cebd506c61e68e2fc0d644ad54076b7dce3771a736cbe6cf",
            "eb62bf5a30640874725fbe548f301ad5a3ad59e117f2bd341a668b4ab3a6fa65",
            "5ca8a28865a91257778ebc4f3649d1beb42751a531e6d9b916c7e5892847ab3d",
        ), orders, strict=True):
            with self.subTest(boat=boat):
                data = json.dumps(views, separators=(",", ":")).encode()
                self.assertEqual(hashlib.sha256(data).hexdigest(), expected)
