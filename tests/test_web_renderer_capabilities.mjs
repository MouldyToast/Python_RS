import assert from "node:assert/strict";
import { test } from "node:test";

test("client startup selects a supported renderer and gives it ownership of scene loading", async t => {
    const context = {};
    const document = {
        createElement(tag) {
            assert.equal(tag, "canvas");
            return {style: {}, getContext: type => type === "webgl2" ? context : null};
        },
    };
    Object.defineProperty(globalThis, "document", {value: document, configurable: true});
    t.after(() => Reflect.deleteProperty(globalThis, "document"));

    const { WEBGL, pickRendererType } = await import("../web/game/GameRenderers.js");
    const { OsrsClient } = await import("../web/game/OsrsClient.js");
    const { WebGLOsrsRenderer } = await import("../web/render/WebGLOsrsRenderer.js");

    const rendererType = await pickRendererType();
    assert.equal(rendererType, WEBGL);
    const client = new OsrsClient(undefined, { rendererType });
    assert.ok(client.worldRenderer instanceof WebGLOsrsRenderer);
    assert.equal(client.worldRenderer.osrsClient, client);
    assert.equal(new OsrsClient().worldRenderer, undefined);

    const position = { x: 3212, z: 3204, level: 0 };
    await assert.rejects(client.worldRenderer.loadScene(position, AbortSignal.abort(), {}),
        { name: "AbortError" });

    const controller = new AbortController();
    client.manifest = { source: "cache" };
    client.mapFileIndex = {
        getTerrainArchiveId(x, z) {
            assert.deepEqual([x, z], [50, 50]);
            return 12850;
        },
    };
    const queueLoad = t.mock.fn(async (operation, payload, signal) => {
        assert.equal(operation, "square");
        assert.deepEqual(payload.square, [50, 50]);
        assert.equal(signal.aborted, false);
        controller.abort();
        assert.equal(signal.aborted, true);
        return { schema: 5, revision: 243, size: 64, square: [50, 50] };
    });
    client.workerPool = { queueLoad };
    await assert.rejects(client.worldRenderer.loadScene(position, controller.signal, {}),
        { name: "AbortError" });
    assert.equal(queueLoad.mock.callCount(), 1);

    t.mock.method(WebGLOsrsRenderer, "isSupported", () => false);
    assert.equal(await pickRendererType(), undefined);
});
