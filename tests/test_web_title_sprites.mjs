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
    const canvas = {
        getContext: () => ({
            drawImage: (image, x, y) => transforms.push(["draw", image.src, x, y]),
            translate: (x, y) => transforms.push(["translate", x, y]),
            scale: (x, y) => transforms.push(["scale", x, y]),
        }),
    };
    const globals = {
        Image: class {
            naturalWidth = 545;
            naturalHeight = 671;
            async decode() {}
        },
        document: { createElement: () => canvas },
    };
    for (const [name, value] of Object.entries(globals)) {
        globalThis[name] = value;
        t.after(() => { delete globalThis[name]; });
    }
    const landscape = { replaceChildren: art => assert.equal(art, canvas) };

    await loadTitleBackground({ querySelector: () => landscape });

    assert.deepEqual([canvas.width, canvas.height], [1089, 671]);
    assert.deepEqual(transforms, [
        ["draw", "/title/background", 0, 0],
        ["translate", 1089, 0],
        ["scale", -1, 1],
        ["draw", "/title/background", 0, 0],
    ]);
});
