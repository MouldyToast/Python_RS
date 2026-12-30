import assert from "node:assert/strict";
import { test } from "node:test";
import { MapManager } from "../web/game/MapManager.js";
import { SceneFrameHold } from "../web/render/SceneFrameHold.js";
import { beginSceneFrame, finishSceneFrame } from "../web/render/render/frame/render.js";
import { disposeFramebuffers } from "../web/render/render/init/framebuffers.js";

test("a pending neighbour does not invalidate the drawn player square", () => {
    const map = new MapManager(undefined, {});
    map.gridRevision = 1;
    map.gridTransitionPending = true;
    map.viewX = 3228;
    map.viewZ = 3232;
    map.activeSquares.set("50,50", { square: [50, 50] });
    map.terrain.set("50,50", {});
    map.targetMapKeys = new Set(["50,50", "51,50"]);

    assert.equal(map.isSceneReady(), false);
    assert.equal(map.isSquareDrawnAt(3232, 3232), true);
    assert.equal(map.isSquareDrawnAt(3240, 3232), false, "a teleport can land in the same square");
    map.viewJumped = true;
    assert.equal(map.isSquareDrawnAt(3228, 3232), false, "hold until the target near group arrives");
});

test("the pre-update frame check leaves an out-of-scene position to the rebase", () => {
    const clientState = {baseX: 3208, baseY: 3200};
    const map = new MapManager(undefined, {clientState, signal: AbortSignal.abort()});
    map.update({x: 3219, z: 3232});
    map.activeSquares.set("50,50", {square: [50, 50]});
    map.terrain.set("50,50", {});
    assert.equal(map.isSquareDrawnAt(3207, 3232), true, "the old square is drawn and the position is beyond the built base");
    assert.equal(map.isSquareDrawnAt(3208, 3232), false, "an in-scene jump next to it holds the frame");

    clientState.baseX = 3280;
    map.update({x: 3219, z: 3232});
    assert.equal(map.viewX, 3332, "the update anchors stale actor coordinates to the new scene");
    assert.equal(map.viewJumped, true, "the new near group still gates publication");
});

test("a held frame expires and a ready square starts a new hold window", () => {
    const frame = new SceneFrameHold();
    assert.equal(frame.update(false, false, 0), false);
    assert.equal(frame.update(true, false, 100), true);
    assert.equal(frame.update(true, false, 10_099), true);
    assert.equal(frame.update(true, false, 10_100), false);
    assert.equal(frame.update(true, true, 10_200), false);
    assert.equal(frame.update(true, false, 10_201), true);
});

test("WebGL resolves the scene once, reuses its texture while held, and invalidates it on resize", () => {
    const calls = [];
    let resource = 0;
    const methods = [
        "bindFramebuffer", "bindRenderbuffer", "renderbufferStorageMultisample",
        "framebufferRenderbuffer", "framebufferTexture2D", "blitFramebuffer",
        "viewport", "renderbufferStorage", "activeTexture", "bindTexture", "texStorage2D", "texParameteri", "drawArrays",
        "useProgram", "disable", "bindVertexArray", "uniform1i", "deleteFramebuffer",
        "deleteTexture", "deleteRenderbuffer", "deleteProgram", "shaderSource",
        "compileShader", "attachShader", "deleteShader", "linkProgram",
    ];
    const gl = Object.fromEntries(methods.map(method => [method, (...args) => calls.push([method, ...args])]));
    for (const name of ["createFramebuffer", "createRenderbuffer", "createTexture", "createShader", "createProgram"]) {
        gl[name] = () => ++resource;
    }
    gl.getShaderParameter = gl.getProgramParameter = () => true;
    gl.getUniformLocation = () => 0;
    gl.getInternalformatParameter = () => Int32Array.of(8, 4, 2);
    gl.checkFramebufferStatus = () => gl.FRAMEBUFFER_COMPLETE;
    for (const key of [
        "BLEND", "COLOR_ATTACHMENT0", "COLOR_BUFFER_BIT", "CULL_FACE", "DEPTH_ATTACHMENT",
        "DEPTH_COMPONENT24", "DEPTH_TEST", "DRAW_FRAMEBUFFER", "FRAMEBUFFER", "FRAMEBUFFER_COMPLETE",
        "LINEAR", "NEAREST", "READ_FRAMEBUFFER", "RENDERBUFFER", "RGBA8", "SAMPLES", "SCISSOR_TEST",
        "TEXTURE_2D", "TEXTURE_MAG_FILTER", "TEXTURE_MIN_FILTER", "TRIANGLES",
    ]) gl[key] = key;
    gl.TEXTURE0 = 0;
    const host = {
        sceneFrameGL: gl,
        samples: 4,
        scale: 1,
        getRequestedMsaaSamples() { return this.samples; },
        getSceneRenderSize(canvas) {
            return {width: canvas.width * this.scale, height: canvas.height * this.scale};
        },
        sceneFrameHold: new SceneFrameHold(),
    };
    const canvas = { width: 800, height: 600 };
    const viewport = {x: 0, y: 0, width: 800, height: 600, canvasWidth: 800, canvasHeight: 600};
    assert.equal(beginSceneFrame(host, gl, canvas, "scene", true, 0, viewport), false);
    finishSceneFrame(host, gl, "scene", true, viewport);
    const { sceneFramebuffer, textureFramebuffer, colorTexture } = host.textureFramebuffer;
    assert.ok(calls.some(call => call[0] === "bindFramebuffer" && call[2] === sceneFramebuffer));
    assert.equal(calls.filter(call => call[0] === "blitFramebuffer").length, 1);
    assert.equal(calls.filter(call => call[0] === "drawArrays").length, 1);

    calls.length = 0;
    assert.equal(beginSceneFrame(host, gl, canvas, "scene", false, 20, viewport), true);
    assert.ok(calls.some(call => call[0] === "bindTexture" && call[2] === colorTexture));
    assert.equal(calls.filter(call => call[0] === "drawArrays").length, 1);
    assert.equal(calls.filter(call => call[0] === "blitFramebuffer").length, 0);

    host.samples = 0;
    assert.equal(beginSceneFrame(host, gl, canvas, "scene", false, 30, viewport), false);
    assert.equal(host.textureFramebuffer.samples, 0);
    assert.ok(calls.some(call => call[0] === "deleteFramebuffer" && call[1] === textureFramebuffer));

    const resizedTarget = host.textureFramebuffer.textureFramebuffer;
    canvas.width = 900;
    assert.equal(beginSceneFrame(host, gl, canvas, "scene", false, 40, viewport), false);
    assert.ok(calls.some(call => call[0] === "deleteFramebuffer" && call[1] === resizedTarget));
    assert.equal(host.textureFramebuffer.heldFrameValid, false);

    calls.length = 0;
    host.samples = 4;
    host.scale = 0.5;
    assert.equal(beginSceneFrame(host, gl, canvas, "scene", true, 50, viewport), false);
    finishSceneFrame(host, gl, "scene", true, viewport, () => calls.push(["overlay"]));
    const resolves = calls.filter(call => call[0] === "blitFramebuffer");
    assert.deepEqual(resolves, [
        ["blitFramebuffer", 0, 0, 450, 300, 0, 0, 450, 300, gl.COLOR_BUFFER_BIT, gl.NEAREST],
        ["blitFramebuffer", 0, 0, 450, 300, 0, 0, 900, 600, gl.COLOR_BUFFER_BIT, gl.LINEAR],
    ]);
    assert.deepEqual(calls[calls.findIndex(call => call[0] === "overlay") - 1], ["viewport", 0, 0, 900, 600]);
    const inset = {x: 30, y: 10, width: 800, height: 500, canvasWidth: 900, canvasHeight: 600};
    beginSceneFrame(host, gl, canvas, "scene", true, 60, inset);
    assert.deepEqual(calls.filter(c => c[0] === "viewport").at(-1), ["viewport", 15, 45, 400, 250]);
    finishSceneFrame(host, gl, "scene", true, inset, () => calls.push(["inset"]));
    assert.deepEqual(calls[calls.findIndex(c => c[0] === "inset") - 1], ["viewport", 30, 90, 800, 500]);
    disposeFramebuffers(gl, host.textureFramebuffer);
});
