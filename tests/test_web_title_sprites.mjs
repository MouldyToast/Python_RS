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
