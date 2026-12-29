"""Check projected depth with the production WebGL scene shader."""
import os
import unittest

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class SceneDepthTests(unittest.TestCase):
    def test_cache_face_bias_and_priority_survive_model_preparation(self):
        from playwright.sync_api import sync_playwright
        from tools.profile_terrain_draw import cache_server

        with cache_server(TEST_CACHE) as port, sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=os.environ.get("PYTHON_RS_CHROMIUM"), args=["--no-sandbox"])
            try:
                page = browser.new_page()
                page.goto(f"http://127.0.0.1:{port}/scene/manifest.json?indices")
                result = page.evaluate("""async () => {
                    const {loadClientManifest} = await import("/game/Caches.js");
                    const {Dat2CacheLoaderFactory} = await import("/rs/cache/loader/Dat2CacheLoaderFactory.js");
                    const {ModelData, renderMesh} = await import("/rs/model/ModelData.js");
                    const {Model} = await import("/rs/model/Model.js");
                    const {SceneBuffer} = await import("/render/buffer/SceneBuffer.js");
                    const cache = new Dat2CacheLoaderFactory((await loadClientManifest()).indices);
                    const loader = cache.getModelLoader();
                    const ids = [289, 30261, 30258, 31602, 31606, 31584, 37730, 30257, 15582];
                    const models = await Promise.all(ids.map(id => loader.getModel(id)));
                    const marked = models.map(m => [m.version,
                        Array.from(m.faceBias ?? []).flatMap((v,i) => v ? [[i,v]] : [])]);
                    const parts = [models[0], models[6], models[1]].map(m => ModelData.fromMesh(renderMesh(m)));
                    const merged = ModelData.merge(parts, parts.length);
                    const lit = Model.copyAnimated(merged.light(64, 768, -50, -10, -50));
                    const writer = new SceneBuffer(new Set(), new Map());
                    const frame = writer.addModelAnimFrame(lit, false);
                    const {indices,faceBias} = writer.buildLocAnimationData({frames:[frame]});
                    const {addSceneModels} = await import("/render/loader/SdMapDataLoader.js");
                    const {ModelHashBuffer} = await import("/render/buffer/ModelHashBuffer.js");
                    const {finishBuild} = await import("/common/utils/BuildSteps.js");
                    const locs = cache.getLocTypeLoader();
                    await locs.init();
                    function pack(model, copies, minimize) {
                        const buffer = new SceneBuffer(new Set(), new Map());
                        const placements = Array.from({length: copies}, (_, i) => ({
                            model, sceneX: 64 + 128 * i, sceneZ: 64, sceneHeight: 0, priority: 1,
                            level: 0, planeCullLevel: 0, chunk: [0, 0], contourGround: 0,
                        }));
                        finishBuild(addSceneModels(new ModelHashBuffer(), buffer, placements, minimize, () => [0, 0]));
                        return buffer;
                    }
                    function corners(buffer, pass) {
                        const {offset, elements, instanceCount} = buffer[pass].full[0].native;
                        const {words, faceBias} = buffer.vertexBuf;
                        const indices = buffer.indices.view(offset / 4, offset / 4 + elements);
                        return [instanceCount, Array.from(indices, i => (words[3 * i + 2] >>> 6) & 7).join(""),
                            Array.from(indices, i => faceBias?.[i] ?? 0).join("")];
                    }
                    // Kourend wall. SceneUploader.uploadStaticModel keeps opaque cache order.
                    const wall = locs.load(28870);
                    const gem = pack(models[5].light(64, 768, -50, -10, -50), 1, false);
                    // Three sarcophagi exceed the shared draw threshold on the alpha pass only.
                    const tomb = (await loader.getModel(37322)).light(64, 768, -50, -10, -50);
                    const alpha = [false, true].map(minimize => corners(pack(tomb, 3, minimize), "alpha"));
                    return [marked, Array.from(indices, i => faceBias[i]), wall.models[9],
                        gem.alpha.full.length, corners(gem, "opaque"), alpha];
                }""")
            finally:
                browser.close()
        marked, corners, wall_models, alpha_ranges, opaque, alpha = result
        expected = [[14, 15], list(range(10)), list(range(10)), [3, 4, 11, 12, 14, 15, 16, 19],
                    [48, 49, 50, 51, 61, 62, 63], [73, 74, 75, 83, 84, 85, 86, 87, 94, 95], [], [], []]
        self.assertEqual(marked, [[2 if i == 0 else 3, [[j, 2] for j in faces]] for i, faces in enumerate(expected)])
        # The middle, unbiased model still occupies its 56 faces in the merged array.
        self.assertEqual(corners, [2 if i in (14, 15) or 87 <= i < 97 else 0 for i in range(145) for _ in range(3)])

        self.assertEqual(wall_models, [31584])
        self.assertEqual(alpha_ranges, 0)
        # The nine intersections are between backing faces 61–64 and facets 94–98.
        # Only facets 94 and 95 of those five receive the cache depth adjustment.
        backing = {7, 8, 9, 48, 49, 61, 62, 63, 64, 65}
        self.assertEqual(opaque[0], 1)
        self.assertEqual(opaque[1], "".join("333" if i in backing else "444" for i in range(109)))
        self.assertEqual(opaque[2], "".join("222" if i in expected[5] else "000" for i in range(109)))
        shared, merged = alpha
        self.assertEqual([shared[0], merged[0]], [3, 1])
        self.assertEqual(shared[1], "000" * 1208 + "222" * 112)
        self.assertEqual(merged[1:], [stream * 3 for stream in shared[1:]])

    def test_view_depth_player_alpha_and_house_floors(self):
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
                capture = page.evaluate("""async () => {
                    const {makeSceneProgram} = await import("/render/render/init/shaders.js");
                    const {cameraView} = await import("/camera.js");
                    const canvas = Object.assign(document.createElement("canvas"), {width: 300, height: 150});
                    const gl = canvas.getContext("webgl2", {antialias: false});
                    const program = makeSceneProgram(gl, false);
                    gl.transformFeedbackVaryings(program, ["gl_Position", "opacity"], gl.INTERLEAVED_ATTRIBS);
                    gl.linkProgram(program);
                    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
                    gl.useProgram(program);
                    const u = name => gl.getUniformLocation(program, name);
                    const a = name => gl.getAttribLocation(program, name);
                    // Keep the original depth and screen-coverage fixtures at 45 degrees.
                    const scale = 1 / Math.tan(Math.PI / 8);
                    const view = cameraView({yaw: 0, pitch: 0, distance: 6}, [0, 0, 0], {width: 2, height: 2, scale});
                    function bindCamera(camera) {
                        gl.uniformMatrix4fv(u("viewMatrix"), false, camera.viewMatrix);
                        gl.uniformMatrix4fv(u("projectionMatrix"), false, camera.projectionMatrix);
                    }
                    bindCamera(view);
                    gl.uniform2f(u("facing"), 1, 0);
                    gl.uniform2f(u("projectilePitch"), 1, 0);
                    gl.uniform1i(u("textures"), 1);
                    gl.uniform1i(u("foliageTextures"), 1);
                    gl.uniform1i(u("u_heightMap"), 2);
                    gl.activeTexture(gl.TEXTURE2);
                    gl.bindTexture(gl.TEXTURE_2D_ARRAY, gl.createTexture());
                    gl.texStorage3D(gl.TEXTURE_2D_ARRAY, 1, gl.R16I, 1, 1, 8);
                    gl.uniform1i(u("u_modelInfoTexture"), 3);
                    gl.activeTexture(gl.TEXTURE3);
                    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
                    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA16UI, 16, 1);
                    for (const target of [gl.TEXTURE_2D, gl.TEXTURE_2D_ARRAY]) {
                        if (target === gl.TEXTURE_2D_ARRAY) gl.activeTexture(gl.TEXTURE2);
                        gl.texParameteri(target, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
                        gl.texParameteri(target, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
                    }
                    gl.activeTexture(gl.TEXTURE3);
                    const words = new Uint16Array(64);
                    words[0] = 1;
                    // Ordinary decoration, then a plane-3 instance forced visible below.
                    words.set([0, 2 << 14, 3, 65535, 3 << 14, 2 << 14, 2, 65535], 4);
                    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, 16, 1, gl.RGBA_INTEGER, gl.UNSIGNED_SHORT, words);
                    gl.enable(gl.RASTERIZER_DISCARD);
                    const target = gl.TRANSFORM_FEEDBACK_BUFFER;
                    gl.bindBufferBase(target, 0, gl.createBuffer());
                    gl.bufferData(target, 40, gl.STREAM_READ);
                    const results = [];
                    function draw(kind, layer, priority, alpha = 0, packed = false) {
                        gl.uniform1i(u("actorKind"), kind);
                        gl.uniform1f(u("sceneDepthLayer"), layer);
                        gl.uniform1ui(u("actorPlane"), 2);
                        gl.uniform1i(u("u_drawIdOffset"), Number(packed));
                        gl.vertexAttrib1f(a("texLayer"), -1 + priority / 8 + alpha / 2048);
                        const zero = 16384 << 17;
                        gl.vertexAttribI4ui(0, zero, 16384, packed ? zero | (priority << 6) | (255 << 9) : 0, 0);
                        gl.beginTransformFeedback(gl.POINTS);
                        gl.drawArraysInstanced(gl.POINTS, 0, 1, packed ? 2 : 1);
                        gl.endTransformFeedback();
                        const out = new Float32Array(packed ? 10 : 5);
                        gl.getBufferSubData(target, 0, out);
                        if (gl.getError()) throw Error("Failed to capture scene depth");
                        for (let i = 0; i < out.length; i += 5) results.push([...out.slice(i + 2, i + 5)]);
                    }
                    draw(0, 3, 0);
                    draw(0, 3, 0, 0, true);
                    draw(0, 1, 5);
                    draw(3, 1, 7);
                    draw(2, 1, 5);
                    draw(1, 1, 7, 3);
                    draw(0, 0, 0);
                    // An ordinary non-floor placement still uses the original priority shift.
                    words[6] = 1;
                    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, 16, 1, gl.RGBA_INTEGER, gl.UNSIGNED_SHORT, words);
                    draw(0, 3, 0, 0, true);

                    draw(1, 1, 0);
                    draw(1, 1, 7);
                    gl.uniform1i(u("actorKind"), 0);

                    // A signed cache byte changes only projected depth on packed and float paths.
                    words[6] = 3;
                    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, 16, 1, gl.RGBA_INTEGER, gl.UNSIGNED_SHORT, words);
                    for (const value of [2, -1, 12]) {
                        gl.vertexAttrib1f(a("faceBias"), value);
                        draw(0, 3, 1, 0, true);
                        draw(0, 3, 1);
                    }
                    for (const value of [1, 2, 255]) {
                        gl.vertexAttrib1f(a("faceBias"), value);
                        draw(1, 1, 7);
                    }
                    gl.vertexAttrib1f(a("faceBias"), 0);

                    // Basic wood POH at (6432,32), entered from the Rimmington area.
                    // Plane 1 ground and plane 0 basement caps both have layer 1.
                    // Their physical separation is just one cache unit.
                    gl.disable(gl.RASTERIZER_DISCARD);
                    gl.enable(gl.DEPTH_TEST);
                    gl.depthFunc(gl.LEQUAL);
                    gl.uniform1f(u("u_brightness"), 1);
                    gl.uniform1f(u("u_colorBanding"), 255);
                    // Intersect a blue helm with two player faces. Even the highest
                    // equipment band must fail the depth test one cache unit behind it.
                    const {drawSortedActor} = await import("/render/DrawBackend.js");
                    const contact = [];
                    gl.bindVertexArray(gl.createVertexArray());
                    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer());
                    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, Uint32Array.of(0,1,2,3,4,5), gl.STATIC_DRAW);
                    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
                    gl.vertexAttribPointer(a("point"), 3, gl.FLOAT, false, 24, 0);
                    gl.vertexAttribPointer(a("color"), 3, gl.FLOAT, false, 24, 12);
                    gl.enableVertexAttribArray(a("point"));
                    gl.enableVertexAttribArray(a("color"));
                    const triangle = (z, r, g, b) => [-1,-1,z,r,g,b, 1,-1,z,r,g,b, 0,1,z,r,g,b];
                    gl.uniform1f(u("sceneDepthLayer"), 0);
                    for (const z of [-1, 1, 3]) {
                        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
                        gl.uniform1i(u("actorKind"), 0);
                        gl.vertexAttrib1f(a("texLayer"), -1);
                        gl.bufferData(gl.ARRAY_BUFFER, Float32Array.from(triangle(0,0,0,1)), gl.STREAM_DRAW);
                        gl.drawArrays(gl.TRIANGLES, 0, 3);
                        gl.uniform1i(u("actorKind"), 1);
                        gl.vertexAttrib1f(a("texLayer"), -1 + 7/8);
                        gl.bufferData(gl.ARRAY_BUFFER, Float32Array.of(...triangle(z/128,1,0,0),
                            ...triangle((z-2)/128,0,1,0)), gl.STREAM_DRAW);
                        drawSortedActor(gl, 6, {player: true});
                        const pixel = new Uint8Array(4);
                        gl.readPixels(150, 75, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
                        contact.push([...pixel.slice(0, 3)]);
                    }
                    // Green was painted last, but red is closer. A second player
                    // between them must fail against the replayed red depth.
                    const sample = () => {
                        const pixel = new Uint8Array(4);
                        gl.readPixels(150, 75, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
                        return [...pixel.slice(0, 3)];
                    };
                    const blue = z => gl.bufferData(gl.ARRAY_BUFFER,
                        Float32Array.from(triangle(z/128,0,0,1)), gl.STREAM_DRAW);
                    blue(2);
                    drawSortedActor(gl, 3, {player: true});
                    const occluded = sample();
                    blue(3);
                    drawSortedActor(gl, 3, {player: true});
                    const equal = sample();
                    if (gl.getParameter(gl.DEPTH_FUNC) !== gl.LEQUAL) throw Error("Leaked strict depth");
                    // A low transparency byte must skip both opaque passes,
                    // then blend in front without blocking later depth tests.
                    blue(5);
                    gl.vertexAttrib1f(a("texLayer"), -1 + 3/2048);
                    gl.uniform1i(u("actorAlphaPass"), 1);
                    drawSortedActor(gl, 3, {player: true});
                    const opaque = sample();
                    gl.uniform1i(u("actorAlphaPass"), 2);
                    gl.enable(gl.BLEND);
                    gl.depthMask(false);
                    drawSortedActor(gl, 3, {player: true, alpha: true});
                    gl.depthMask(true);
                    gl.disable(gl.BLEND);
                    const blended = sample();
                    gl.uniform1i(u("actorAlphaPass"), 0);
                    gl.vertexAttrib1f(a("texLayer"), -1);
                    gl.bufferData(gl.ARRAY_BUFFER, Float32Array.from(triangle(4/128,1,0,0)), gl.STREAM_DRAW);
                    drawSortedActor(gl, 3, {player: true});
                    const afterAlpha = sample();
                    gl.activeTexture(gl.TEXTURE1);
                    gl.bindTexture(gl.TEXTURE_2D_ARRAY, gl.createTexture());
                    gl.texStorage3D(gl.TEXTURE_2D_ARRAY, 1, gl.RGBA8, 1, 1, 2);
                    gl.vertexAttrib1f(a("texLayer"), 1);
                    blue(6);
                    const cutout = [254, 255].map(coverage => {
                        gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, 0, 0, 0, 1, 1, 1, 1,
                            gl.RGBA, gl.UNSIGNED_BYTE, Uint8Array.of(255,255,255,coverage));
                        drawSortedActor(gl, 3, {player: true});
                        return sample();
                    });
                    gl.vertexAttrib1f(a("texLayer"), -1);
                    gl.activeTexture(gl.TEXTURE3);
                    gl.bindVertexArray(null);
                    gl.uniform1i(u("actorKind"), 0);
                    gl.uniform1f(u("sceneDepthLayer"), 1);
                    gl.uniform3f(u("offset"), 3488, 0, -3168);
                    words[6] = 1;
                    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, 16, 1, gl.RGBA_INTEGER, gl.UNSIGNED_SHORT, words);
                    const {VertexBuffer} = await import("/render/buffer/VertexBuffer.js");
                    const grid = new VertexBuffer(2048);
                    for (const basement of [false, true]) {
                        // Packed scenery is centred, terrain is relative to the map corner.
                        const origin = basement ? 32 : 0;
                        for (let x = 46; x < 58; x++) for (let z = 38; z < 50; z++) {
                            for (const [dx, dz] of [[0,0],[1,0],[1,1],[0,0],[1,1],[0,1]]) {
                                grid.addVertex((x + dx - origin) * 128, basement ? 192 - 479 : -480,
                                    (z + dz - origin) * 128, basement ? 12 : 110, 255, 0, 0, -1, false);
                            }
                        }
                    }
                    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
                    gl.bufferData(gl.ARRAY_BUFFER, grid.words, gl.STATIC_DRAW);
                    gl.vertexAttribIPointer(0, 3, gl.UNSIGNED_INT, 12, 0);
                    gl.enableVertexAttribArray(0);
                    function surface(basement) {
                        gl.uniform1i(u("u_drawIdOffset"), Number(basement));
                        gl.drawArrays(gl.TRIANGLES, basement ? grid.count / 2 : 0, grid.count / 2);
                    }
                    const pixels = new Uint8Array(32 * 32 * 4);
                    function darkPixels() {
                        gl.readPixels(canvas.width / 2 - 16, canvas.height / 2 - 16,
                            32, 32, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
                        if (gl.getError()) throw Error("Failed to read house floor");
                        let dark = 0;
                        for (let i = 0; i < pixels.length; i += 4) if (pixels[i] < 128) dark++;
                        return dark;
                    }
                    let leaks = 0;
                    for (let i = 0; i < 36; i++) {
                        const camera = cameraView({yaw: i * Math.PI / 18, pitch: 0.75, distance: 25},
                            [3508.5, 3, -3155.5], {width: 4, height: 2, scale});
                        bindCamera(camera);
                        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
                        surface(false);
                        if (darkPixels()) throw Error("Ground did not cover the sample");
                        surface(true);
                        leaks += darkPixels();
                    }
                    gl.clear(gl.DEPTH_BUFFER_BIT);
                    surface(true);
                    if (darkPixels() !== 1024) throw Error("Missing basement control");
                    return {results, leaks, contact, occluded, equal, opaque, blended, afterAlpha, cutout};
                }""")
            finally:
                browser.close()

        # Both behind, only red in front, then both in front with green ordered last.
        self.assertEqual(capture["contact"], [[0, 0, 255], [255, 0, 0], [0, 255, 0]])
        self.assertEqual(capture["occluded"], [0, 255, 0])
        self.assertEqual(capture["equal"], [0, 255, 0])
        self.assertEqual(capture["opaque"], [0, 255, 0])
        self.assertEqual(capture["blended"], [0, 3, 252])
        self.assertEqual(capture["afterAlpha"], [255, 0, 0])
        self.assertEqual(capture["cutout"], [[255, 0, 0], [0, 0, 255]])
        self.assertEqual(capture["leaks"], 0)
        samples = capture["results"]
        self.assertEqual(len(samples), 24)
        # GPU vert.glsl scales the 100/W term without moving player geometry.
        for (z, w, opacity), value in zip(samples[21:], (1, 2, 255), strict=True):
            self.assertEqual(w, 6)
            self.assertAlmostEqual(z / w, (160.25 - 80 * (1 + value / 12800) / w) / 159.75, places=6)
            self.assertEqual(opacity, 1)
        for i, value in enumerate((2, -1, 12)):
            for (z, w, opacity), layer, floor in zip(samples[12 + 3*i:15 + 3*i], (0, 6, 4),
                                                      (1/128 + .001, 0, 0), strict=True):
                expected_w = 6 - layer * .001
                self.assertAlmostEqual(w, expected_w, places=5)
                self.assertAlmostEqual(z / w, (160.25 - 80 / (expected_w - floor - value * 2 / 128)) / 159.75, places=6)
                self.assertEqual(opacity, 1)
        for i, (bias, (z, w, opacity)) in enumerate(zip(
                [0.003, 1/128, 0.005, 0.006, 0.115, 0.095, 0, 0, 0.001, 0.005, 0, 0], samples[:12], strict=True)):
            with self.subTest(sample=i):
                self.assertAlmostEqual(w, 6 if i in (1, 6) else 6 - bias, places=5)
                self.assertAlmostEqual(z / w, (160.25 - 80 / (6 - bias)) / 159.75, places=5)
                self.assertAlmostEqual(opacity, 252/255 if i == 6 else 1, places=6)
