import gameCache from "../web/game-cache.json" with { type: "json" };
import assert from "node:assert/strict";
import { test } from "node:test";
import { decodeIndexedSprites } from "../web/rs/sprite/SpriteLoader.js";

test("indexed title sprites retain frame offsets, column order, and alpha", () => {
    const data = Uint8Array.of(
        0, 1,
        3, 1, 0, 0, 1, 32, 0, 64, 255,
        210, 142, 75,
        0, 4, 0, 3, 1,
        0, 1, 0, 2,
        0, 0, 0, 1,
        0, 1, 0, 2,
        0, 1, 0, 2,
        0, 2,
    );
    const [first, second] = decodeIndexedSprites(data.buffer);
    assert.deepEqual([first.width, first.height, first.x, first.y], [4, 3, 1, 0]);
    assert.deepEqual([...first.pixels], [210, 142, 75, 255]);
    assert.deepEqual([second.x, second.y, second.frameWidth, second.frameHeight], [2, 1, 2, 2]);
    assert.deepEqual([...second.pixels], [
        210, 142, 75, 32, 0, 0, 0, 64,
        0, 0, 0, 0, 210, 142, 75, 255,
    ]);
    data[2] = 4;
    assert.throws(() => decodeIndexedSprites(data.buffer), /Invalid sprite pixels/);
});

test("title art mirrors the cache half around one shared center column", async t => {
    const { loadTitleBackground } = await import("../web/game/login/renderer/assets.js");
    const transforms = [];
    const bitmap = {width: 545, height: 671, close: () => transforms.push(["close"])};
    const canvas = {
        getContext: () => ({
            drawImage: (image, x, y) => {
                assert.equal(image, bitmap);
                transforms.push(["draw", x, y]);
            },
            translate: (x, y) => transforms.push(["translate", x, y]),
            scale: (x, y) => transforms.push(["scale", x, y]),
        }),
    };
    const globals = {
        createImageBitmap: async blob => {
            assert.equal(blob.type, "image/png");
            assert.deepEqual(new Uint8Array(await blob.arrayBuffer()), Uint8Array.of(42));
            return bitmap;
        },
        document: { createElement: () => canvas },
    };
    for (const [name, value] of Object.entries(globals)) {
        globalThis[name] = value;
        t.after(() => { delete globalThis[name]; });
    }
    const landscape = { replaceChildren: art => assert.equal(art, canvas) };
    t.mock.method(globalThis, "fetch", async path => {
        assert.equal(path, `/scene/cache/${gameCache.cache}/10/3.dat2`);
        return new Response(Uint8Array.of(0, 0, 0, 0, 1, 42));
    });

    await loadTitleBackground({ querySelector: () => landscape }, {
        indices: {10: {3: [0]}},
        binaryNames: {"-314772762": 3}, // titlewide.png in cache 2777
    });

    assert.deepEqual([canvas.width, canvas.height], [1089, 671]);
    assert.deepEqual(transforms, [
        ["draw", 0, 0],
        ["translate", 1089, 0],
        ["scale", -1, 1],
        ["draw", 0, 0],
        ["close"],
    ]);
});
