"""Check projected depth with the production WebGL scene shader."""
import os
import unittest

from tools.browser_test_config import CACHE_REQUIRED, TEST_CACHE


@unittest.skipUnless(TEST_CACHE, CACHE_REQUIRED)
class SceneDepthTests(unittest.TestCase):
    def test_view_depth_and_player_decals(self):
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
                samples = page.evaluate("""async () => {
                    const {makeSceneProgram} = await import("/render/render/init/shaders.js");
                    const {cameraView} = await import("/camera.js");
                    const gl = document.createElement("canvas").getContext("webgl2");
                    const program = makeSceneProgram(gl, false);
                    gl.transformFeedbackVaryings(program, ["gl_Position", "opacity"], gl.INTERLEAVED_ATTRIBS);
                    gl.linkProgram(program);
                    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw Error(gl.getProgramInfoLog(program));
                    gl.useProgram(program);
                    const u = name => gl.getUniformLocation(program, name);
                    const a = name => gl.getAttribLocation(program, name);
                    const view = cameraView({yaw: 0, pitch: 0, distance: 6}, [0, 0, 0], 1);
                    gl.uniformMatrix4fv(u("viewProjection"), false, view.matrix);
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
                    function draw(kind, layer, priority, rank = 0, packed = false) {
                        gl.uniform1i(u("actorKind"), kind);
                        gl.uniform1f(u("sceneDepthLayer"), layer);
                        gl.uniform1ui(u("actorPlane"), 2);
                        gl.uniform1i(u("u_drawIdOffset"), Number(packed));
                        gl.vertexAttrib1f(a("texLayer"), -1 + priority / 8 + rank / 2048);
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
                    // A complete covering keeps W and the same projected depth bias.
                    words[6] |= 32;
                    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, 16, 1, gl.RGBA_INTEGER, gl.UNSIGNED_SHORT, words);
                    draw(0, 3, 0, 0, true);
                    return results;
                }""")
            finally:
                browser.close()

        # Player equipment and complete floor covers change depth alone.
        self.assertEqual(len(samples), 10)
        for i, (bias, (z, w, opacity)) in enumerate(zip(
                [0.003, 0.003, 0.005, 0.006, 0.115, 0.095, 0.160, 0, 0.003, 0.005], samples, strict=True)):
            with self.subTest(sample=i):
                self.assertAlmostEqual(w, 6 if i in (6, 8) else 6 - bias, places=5)
                self.assertAlmostEqual(z / w, (160.25 - 80 / (6 - bias)) / 159.75, places=5)
                self.assertEqual(opacity, 1)
