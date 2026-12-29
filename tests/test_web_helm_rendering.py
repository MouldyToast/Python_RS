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
                orders, poses, steering, shoulder = page.evaluate("""async () => {
                    const {loadClientManifest} = await import("/game/Caches.js");
                    const {Dat2CacheLoaderFactory} = await import("/rs/cache/loader/Dat2CacheLoaderFactory.js");
                    const {LocModelLoader} = await import("/rs/config/loctype/LocModelLoader.js");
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
                    // Cache 2796, injected fq.dc with NO_VERTEX_SNAPPING. Compare
                    // every authored pose, independently of the playback clocks.
                    async function digest(values) {
                        const bytes = Float32Array.from(values, x => x === 0 ? 0 : x);
                        const hash = await crypto.subtle.digest("SHA-256", bytes);
                        return Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
                    }
                    const locs = cache.getLocTypeLoader();
                    await locs.init();
                    const gear = new LocModelLoader(cache.getModelLoader(), {seqTypeLoader: seq, seqFrameLoader: frames});
                    const result = [], positions = [], steering = [];
                    let shoulder;
                    for (const [first, id] of [[13340, 59555], [13351, 59577], [13362, 59599]]) {
                        const coords = [];
                        for (let seqId = first; seqId < first + 5; seqId++) {
                            const sequence = seq.load(seqId);
                            for (const [frame, frameId] of sequence.frameIds.entries()) {
                                await frames.load(frameId);
                                local.path.actionPose = {seqId, sequence, frame, frameId};
                                const {faces} = draw().get(local);
                                positions.push(...faces.positions);
                                if (seqId === 13341 && frame === 8) {
                                    // Raft idle 13424 cycle 17, yaw 225°, pitch 0.4, 974 × 640.
                                    const deck = [
                                        1.4257495403289795, 0.8758774399757385, 0.6480919718742371, 0.6460698843002319,
                                        0.0046049547381699085, 2.800851821899414, -0.40780898928642273, -0.40653660893440247,
                                        -1.422996163368225, 0.8866360187530518, 0.6480262875556946, 0.6460043787956238,
                                        -1.4218449592590332, -0.09665574878454208, 9.968489646911621, 10.436607360839844,
                                    ];
                                    const order = playerFaceOrder(faces, deck, 0, 0, 8/128, 0);
                                    shoulder = [order.length / 3, order.indexOf(242 * 3) / 3, order.indexOf(143 * 3) / 3];
                                }
                            }
                            const action = seqId - 5;
                            for (const frame of seq.load(action).frameIds.keys()) {
                                const model = await gear.getModelAnimated(locs.load(id), 10, 0, action, frame,
                                    undefined, {fractional: true});
                                for (let i = 0; i < model.verticesCount; i++)
                                    coords.push(model.verticesX[i], model.verticesY[i], model.verticesZ[i]);
                            }
                        }
                        steering.push(await digest(coords));
                    }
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
                    return [result, await digest(positions), steering, shoulder];
                }""")
            finally:
                browser.close()

        # Priority 10 sleeve precedes priority 3 torso at (414, 205).
        self.assertEqual(shoulder, [256, 128, 146])
        # SHA-256 of little-endian float triples from the injected client, with
        # player Y flipped into render space and current slot order held fixed.
        self.assertEqual(poses, "75dbb5b1df8c0b49a0885c96ef4bca04a0ae0ebad53932b0e13795948bfd7824")
        self.assertEqual(steering, [
            "a91c0d0d7df90e9ae9d25ef72a2bb14ca508816d354d4e6aa6978907d0cb3eb2",
            "00e1cea71ba798ded808c960f1e103955750c42639e2790783bc04e26d3f31fc",
            "34dbced5084ddcd8f0f18da6001c98cbcbf0099b09263752328126230881e849",
        ])
        # Java ModelUploader triangle IDs for hold frame 6, in the eight camera views above.
        for boat, expected, views in zip(("raft", "skiff", "sloop"), (
            "8269d1992cba16366121bd007deec2d3b738a19ce80dec321eb861bc8b5b57c1",
            "e4a50871c9e686f6bcc8a7e12db35caf3c622117a3a6969244708155290e7d4f",
            "58a2e36f4a5a1af00ede96814784e1575675b2e9077e403c5da74943760287a3",
        ), orders, strict=True):
            with self.subTest(boat=boat):
                data = json.dumps(views, separators=(",", ":")).encode()
                self.assertEqual(hashlib.sha256(data).hexdigest(), expected)
