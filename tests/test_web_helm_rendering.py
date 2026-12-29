"""Compare browser player poses to RuneLite 1.13.10 with cache 2796."""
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
                orders, poses, steering, shoulder, bow_sword, bandos_orders, ordinary = page.evaluate("""async () => {
                    const {loadClientManifest} = await import("/game/Caches.js");
                    const {Dat2CacheLoaderFactory} = await import("/rs/cache/loader/Dat2CacheLoaderFactory.js");
                    const {LocModelLoader} = await import("/rs/config/loctype/LocModelLoader.js");
                    const {PlayerModelLoader} = await import("/rs/config/player/PlayerModelLoader.js");
                    const {createPlayerRenderer, playerActionLift} = await import("/render/player/PlayerRenderer.js");
                    const {playerFaceOrder, playerFacing} = await import("/render/player/PlayerFaceOrder.js");
                    const {WorldEntityAnimator} = await import("/render/WorldEntityAnimator.js");
                    const {cameraDistance} = await import("/game/CameraViewport.js");
                    const {cameraView} = await import("/camera.js");
                    const cache = new Dat2CacheLoaderFactory((await loadClientManifest()).indices);
                    const seq = cache.getSeqTypeLoader(), frames = cache.getSeqFrameLoader();
                    await seq.init();
                    const loader = new PlayerModelLoader(cache.getIdkTypeLoader(), cache.getModelLoader(),
                        cache.getObjTypeLoader());
                    const female = {id: 4, worldViewId: 1, path: {queue: []}, design: "1~45,296,56,61,67,70,79~1,2,3,4,2"};
                    const bandos = {id: 5, worldViewId: 1, path: {queue: []},
                        equipment: "-1,6570,6585,-1,11832,-1,-1,11834,-1,-1,11840,-1"};
                    const meshes = new Map();
                    for (const key of ["default", "default~" + female.design, bandos.equipment])
                        meshes.set(key, [await loader.buildStaticModelFromEquipment(key)]);
                    const renderer = createPlayerRenderer({
                        seqTypeLoader: seq, cacheAnimationLoaders: {seqFrameLoader: frames},
                        worker: {queueLoad: async (_, {equipment}) => ({meshes: meshes.get(equipment), textures: [], textureScrolls: []})},
                        signal: new AbortController().signal, createBuffer: () => ({}),
                        uploadActor() {}, releaseBuffer() {}, async uploadMaterials() {}, scheduleDraw() {},
                    });
                    const players = [1, 2, 3].map(id => ({id, path: {queue: []}, worldViewId: id === 3 ? -1 : id}));
                    const [local, nearby, land] = players;
                    players.push(female, bandos);
                    const subjects = [local, female, bandos];
                    const draw = () => renderer.preparePoses(players, 0, 200, local);
                    renderer.update(local, new Map(players.slice(1).map(p => [p.id, p])));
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
                    const result = [], positions = subjects.map(() => []), steering = [];
                    // Java records original face IDs. The browser buffer omits hidden face 62.
                    const [bandosMesh] = meshes.get(bandos.equipment);
                    const sourceFaces = Array.from({length: bandosMesh.faces.length / 4}, (_, i) => i)
                        .filter(i => !bandosMesh.hiddenFaces?.[i]);
                    const bandosOrders = [];
                    const front = playerFacing(0);
                    const deck = new WorldEntityAnimator();
                    deck.setMovement(1, {x: 0, z: 0, centreX: 0, centreZ: 0, cos: Math.cos(0.38), sin: Math.sin(0.38)});
                    const views = Array.from({length: 16}, (_, i) => {
                        const pitch = i < 8 ? (i % 2 ? 0.3 : 0.54) : [0.4, 0.65, 0.82, 1.1][i % 4];
                        const distance = i < 8 ? 3.7 : [2.8, 5, 9, 16][i % 4];
                        const view = cameraView({yaw: i * Math.PI/4 + 0.07, pitch, distance}, [0, 0.75, 0],
                            {width: 240, height: 240, scale: 120 / Math.tan(Math.PI / 8)});
                        if (i < 8) return {modelView: view.viewMatrix, facing: front};
                        const rotation = [0, 512, 1024, 1536, 170, 555, 8, 1950][i - 8];
                        deck.compose(view, [0, 0, 0], 0, 0, 0);
                        return {modelView: deck.getTransform(1).modelView.slice(),
                            facing: playerFacing(-rotation * Math.PI / 1024)};
                    });
                    const idle = new WorldEntityAnimator(), skeletalSeqLoader = cache.getSkeletalSeqLoader();
                    idle.addEntity(1, {idleAnimationId: 13424}, 0, {seqTypeLoader: seq, skeletalSeqLoader});
                    await skeletalSeqLoader.load(seq.load(13424).skeletalId);
                    idle.setMovement(1, {x: 0, z: 0, centreX: 0, centreZ: -1, cos: 1, sin: 0});
                    idle.tick(17);
                    let shoulder;
                    for (const [first, id] of [[13340, 59555], [13351, 59577], [13362, 59599]]) {
                        const coords = [];
                        for (let seqId = first; seqId < first + 5; seqId++) {
                            const sequence = seq.load(seqId);
                            for (const [frame, frameId] of sequence.frameIds.entries()) {
                                await frames.load(frameId);
                                for (const p of subjects) p.path.actionPose = {seqId, sequence, frame, frameId};
                                const poses = draw();
                                subjects.forEach((p, i) => positions[i].push(...poses.get(p).faces.positions));
                                if (seqId === 13340 || seqId === 13341) {
                                    for (const {modelView, facing} of views) {
                                        const order = playerFaceOrder(poses.get(bandos).faces, modelView, facing, 0, 8/128, 0);
                                        bandosOrders.push(order.length / 3);
                                        for (let i = 0; i < order.length; i += 3) bandosOrders.push(sourceFaces[order[i] / 3]);
                                    }
                                }
                                if (seqId === 13341 && frame === 8) {
                                    const view = cameraView({yaw: 5 * Math.PI/4, pitch: 0.4, distance: cameraDistance(0.4, 320)},
                                        [0, 43/128, 0], {width: 974, height: 640, scale: 981});
                                    idle.compose(view, [0, 0, 0], 0, 0, -0.25);
                                    const {modelView} = idle.getTransform(1);
                                    // Torso model 28515 face 2, then sleeve 26632 face 47 after 54 torso faces.
                                    const order = playerFaceOrder(poses.get(local).faces, modelView, front, 0, 8/128, 0);
                                    shoulder = [order.length / 3, order.indexOf((54 + 47) * 3) / 3, order.indexOf(2 * 3) / 3];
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
                        if (!pose?.faces || pose !== models.get(nearby) || pose !== models.get(land))
                            throw Error("Unexpected pose sharing for " + seqId);
                        const lift = playerActionLift(local, local.worldViewId, 10);
                        if (lift !== 8) throw Error("Unexpected cache lift");
                        result.push(views.slice(0, 8).map(({modelView, facing}) => {
                            const indices = playerFaceOrder(pose.faces, modelView, facing, 0, lift/128, 0);
                            return Array.from(indices.filter((_, j) => j % 3 === 0), n => n / 3);
                        }));
                        for (const player of players) player.path.actionPose = undefined;
                        const released = draw();
                        if (players.some(p => !released.get(p)?.faces || released.get(p) === models.get(p) ||
                            playerActionLift(p, p.worldViewId, 10) !== 10)) throw Error("Stale steering pose");
                    }
                    // Ordinary idle and walk share uploads across root and deck
                    // views. Face order still depends on the individual draw.
                    const ordinary = subjects.map(() => []);
                    for (const p of subjects) p.worldViewId = -1;
                    for (const seqId of [808, 819]) {
                        const sequence = seq.load(seqId);
                        for (const [frame, frameId] of sequence.frameIds.entries()) {
                            await frames.load(frameId);
                            for (const p of players) p.path.movementPose = {seqId, sequence, frame, frameId};
                            const poses = renderer.preparePoses(players, 0, players.length, local);
                            if (poses.get(local) !== poses.get(nearby) || poses.get(local) !== poses.get(land))
                                throw Error("Unshared ordinary pose");
                            subjects.forEach((p, i) => {
                                const {faces} = poses.get(p);
                                ordinary[i].push(...faces.positions);
                                for (const {modelView, facing} of views) {
                                    const indices = playerFaceOrder(faces, modelView, facing, 0, 10/128, 0);
                                    ordinary[i].push(indices.length / 3);
                                    for (let j = 0; j < indices.length; j += 3) {
                                        const face = indices[j] / 3;
                                        ordinary[i].push(p === bandos ? sourceFaces[face] : face);
                                    }
                                }
                            });
                            renderer.endFrame();
                        }
                    }
                    renderer.dispose();
                    const bowSword = await loader.buildStaticModelFromEquipment("-1,-1,-1,6818~1~-1,-1,-1,-1,-1,-1,-1");
                    return [result, await Promise.all(positions.map(digest)), steering, shoulder,
                        await digest(bowSword.vertices), await digest(bandosOrders), await Promise.all(ordinary.map(digest))];
                }""")
            finally:
                browser.close()

        # Java eb/fq, injected projection and GPU uploader for 808 and 819.
        # Each frame starts with its XYZ floats, then the count and original
        # face IDs for each of the 16 views. All values are float32 LE.
        self.assertEqual(ordinary, [
            "74dcf73d2c8ae126b75205fa582f8fbf236ee29f3b6e2b5de1af838f588da81a",
            "e8b9b7b3fdf0bdbbbb2489a3f8c481800e388d40cb554e3a83d46b711cfaceef",
            "83491e02b2b277a12fd3e51a3b62dd2db77e2dc0c0a396a2ace7b519aff2333b",
        ])
        # Original injected vp.dj + GPU 1.13.10 ModelUploader. Float32 LE
        # counts followed by face IDs for every raft grab/hold frame and view.
        self.assertEqual(bandos_orders, "9199faeea7d215063a77505a10de09677989427c2c3f8b2c090b84998fe0ab1b")
        # Item 6818, raw model 46962 with female Y +6, no inventory resize (84).
        self.assertEqual(bow_sword, "e682f769ef22c7f9d04c4221b5fae89060ebfbfb5df7632001e44148c63b2721")
        # Priority 10 sleeve precedes priority 3 torso at (414, 205).
        self.assertEqual(shoulder, [256, 128, 146])
        # SHA-256 of little-endian float triples from the injected client, with
        # player Y flipped into render space. Java eb merged raw models per
        # slot, then in ld.au order for the default, female and Bandos players.
        self.assertEqual(poses, [
            "fcfe3537df15193e414075aa9b8383c4e15b5906cc729708748b734b820d824a",
            "2c8d1e21cf711da66238bab5866ac809fa3ac56389b9a85a9657c70fedb2ff74",
            "96f24e68abe9c5a1a3fa5311ae4b1b8830ad78149d0677886b16e9e14e1979e6",
        ])
        self.assertEqual(steering, [
            "a91c0d0d7df90e9ae9d25ef72a2bb14ca508816d354d4e6aa6978907d0cb3eb2",
            "00e1cea71ba798ded808c960f1e103955750c42639e2790783bc04e26d3f31fc",
            "34dbced5084ddcd8f0f18da6001c98cbcbf0099b09263752328126230881e849",
        ])
        # Java ModelUploader triangle IDs for hold frame 6, in the eight camera views above.
        for boat, expected, views in zip(("raft", "skiff", "sloop"), (
            "8b455d18b65ca9ab3c8d8c6cd8871b1d9aeec4c7269091ee47ca83728cd192a5",
            "b07ad161067e71e2a59a730c34c68d4ba5e829a87703a985f6c38f6ae6be3790",
            "bfd608937810755330ddf14a6898764787ba40d8a795aa49a3ab86ff6d0b760e",
        ), orders, strict=True):
            with self.subTest(boat=boat):
                data = json.dumps(views, separators=(",", ":")).encode()
                self.assertEqual(hashlib.sha256(data).hexdigest(), expected)
