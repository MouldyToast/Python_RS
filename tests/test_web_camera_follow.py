"""Port Sarim camera transitions with packed 2796 scripts, widgets and terrain."""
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
                    const orbit = {pitch: 0.75, yaw: -Math.PI * 0.75};
                    const {processWidgetScrollWheelInput} = await import("/game/widgets/input/widgetScrollWheelInput.js");
                    const client = new OsrsClient();
                    await client.initCache(await (await fetch("/scene/manifest.json")).json(),
                        {initCache() {}, queueLoad() {}});
                    const manager = client.widgetManager;
                    await client.runClientScript(626, []); // login sets the camera zoom limits
                    manager.resize(974, 640);
                    await client.handleWidgetPayload({action:"set_root", groupId:161});
                    client.stopClientTickLoop();
                    const {installOrbit} = await import("/camera.js");
                    const {terrainRise} = await import("/render/CameraPitchFloor.js");
                    const controls = client.renderer = installOrbit(document.createElement("canvas"), () => {});
                    const angles = [];
                    const captureAngles = () => angles.push(Object.values(controls.getCameraAngles()));
                    captureAngles();
                    await client.runClientScript(143, [225, 1024]);
                    captureAngles();
                    client.cs2Vm.varManager.setVarbit(15323, 0);
                    await client.runClientScript(1050, [2]);
                    captureAngles();
                    const random = Math.random;
                    try {
                        for (const roll of [0, 0.999999]) {
                            Math.random = () => roll;
                            await client.runClientScript(2734, [3]);
                            captureAngles();
                        }
                    } finally {
                        Math.random = random;
                    }
                    controls.dispose();
                    client.renderer = undefined;
                    const rises = [];
                    // Flat centres with independently decoded surrounding corners.
                    for (const [x,z] of [[3240,3224], [3205,3236], [3022,3416], [3013,3449]]) {
                        const meshes = await terrain(x >> 6, z >> 6);
                        rises.push(terrainRise({root:meshes, plane:0, baseX:x-48, baseZ:z-48}, x*128+64, z*128+64));
                    }
                    const thickness = client.locTypeLoader.load(107).thickness;
                    const camera = client.cameraViewport;
                    const listener = [...manager.root.widgets.values()].find(w => w.onScroll?.[0] === 39);
                    const settings = [];
                    function capture() {
                        const v = camera.scene(manager);
                        settings.push([v.width, v.height, v.scale, camera.followHeight, v.zoom]);
                    }
                    await client.runClientScript(2234, [512, 512]);
                    capture();
                    const wheel = steps => processWidgetScrollWheelInput(client, [{widget:listener, mouseX:10}], steps);
                    await wheel(1);
                    capture();
                    client.cs2Vm.varManager.setVarbit(6357, 1);
                    await wheel(-1);
                    capture();
                    client.cs2Vm.varManager.setVarbit(6357, 0);
                    await wheel(100);
                    capture(); // ordinary minimum
                    await client.runClientScript(603, [-100, 896, -100, 896]); // sailing
                    const views = [];
                    for (const [width,height] of [[974,640],[800,334],[1200,720]]) {
                        await manager.resize(width, height);
                        await manager.triggerResize();
                        for (const zoom of [512, -100, 896]) {
                            await client.runClientScript(2234, [zoom, zoom]);
                            capture();
                            views.push([camera.scene(manager), camera.followHeight]);
                        }
                    }
                    await wheel(100);
                    await client.runClientScript(603, [128, 896, 128, 896]); // disembark
                    capture();
                    await client.runClientScript(2234, [512, 384]);
                    await manager.resize(800, 400);
                    await manager.triggerResize();
                    capture(); // intermediate height, different small and large settings
                    const types = await cache.getWorldEntityTypeLoader();
                    // Hull fine X, rider template tile, base Z, deck size and config after routing to the helm.
                    const boats = [[390848, 3843, 6460, 6456, 1, 1], [390976, 3844, 6453, 6448, 1, 2],
                        [391040, 3844, 6442, 6432, 2, 3]];
                    const samples = boats.map(([x, dx, dz, baseY, sizeZ, configId]) => {
                        const hull = {x, z: 408768, orientation: 0, y: 0};
                        const player = {level: 1, onWorldEntity: true};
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
                        for (const [viewport, follow] of views) {
                            const state = {};
                            for (const [cycle, kind] of [0, 2, null, 0, null].entries()) {
                                if (kind !== null) client.applyServerPacket({type: "camera_target",
                                    bytes: btoa(String.fromCharCode(-kind & 255, kind ? id : 1, 0, 0, 0))});
                                const target = sailingCameraTarget(client, id);
                                const focus = resolveCameraFocusHeight({client, root, viewId: id, player,
                                    deck: {meshes: deck}, position: {x: dx, z: dz}, target}, follow);
                                const view = updateCameraFollow(state, orbit, position, -1.5 + focus / 128,
                                    3008, 3136, viewport, cycle, target, {
                                        root, plane: target ? 0 : player.level, baseX: 3000, baseZ: 3144,
                                    });
                                if (view.pitch !== orbit.pitch) throw new Error("Unexpected harbour pitch");
                                heights.push(Math.round((view.ray(0, 0).eye[1] + 1.5 -
                                    Math.sin(view.pitch) * view.distance) * 128));
                            }
                        }
                        client.worldViewManager.removeWorldView(id);
                        return [sampleCameraHeight(root, 1, x / 128, 3193.5), ...heights];
                    });
                    return {samples, settings, angles, rises, thickness};
                }""")
            finally:
                browser.close()
        self.assertEqual(results["angles"][:3], [[244, 256], [225, 1024], [225, 1536]])
        # 2734 increments a repeated 225, and RANDOMINC can reach 225 + 5.
        self.assertEqual(results["angles"][3:], [[226, 512], [230, 512]])
        self.assertEqual(results["rises"], [80, 224, 520, 0])
        self.assertEqual(results["thickness"], 5)
        self.assertEqual(results["settings"], [
            [974, 640, 981, 75, 320], [974, 640, 915, 72, 320], [974, 640, 915, 72, 320],
            [974, 640, 346, 37, 320],
            [974, 640, 981, 75, 320], [974, 640, 185, 16, 320], [974, 640, 2774, 112, 320],
            [800, 334, 512, 75, 256], [800, 334, 97, 16, 256], [800, 334, 1448, 112, 256],
            [1200, 720, 1103, 75, 320], [1200, 720, 209, 16, 320], [1200, 720, 3121, 112, 320],
            [1200, 720, 390, 37, 320], [800, 400, 494, 66, 298],
        ])
        for name, samples in zip(("raft", "skiff", "sloop"), results["samples"], strict=True):
            with self.subTest(boat=name):
                self.assertEqual(samples, [240] + [
                    115, 75, 75, 115, 115, 56, 16, 16, 56, 56, 152, 112, 112, 152, 152,
                ] * 3)
