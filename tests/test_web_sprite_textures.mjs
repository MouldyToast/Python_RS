import assert from "node:assert/strict";
import { test } from "node:test";
import { SpriteTextureLoader } from "../web/rs/texture/SpriteTextureLoader.js";

test("texture layers respect cropped offsets, palette zero, explicit alpha and cache views", async () => {
    const definitions = new Map([0, 1, 2].map(id =>
        [id, Uint8Array.of(0, id, 0, 0, Number(id !== 1), 4, 2)]));
    const index = {getArchive: async () => definitions};
    let reads = 0;
    const sprites = {getArchive: async id => {
        reads++;
        // 2x2 column-major frame at x=1 on a 4x2 canvas, inside a larger buffer.
        const blob = Uint8Array.of(99, id === 2 ? 3 : 1, 0,1,1,0,
            ...(id === 2 ? [91,32,64,128] : []), 33,66,99,
            0,4,0,2,1, 0,1,0,0,0,2,0,2, 0,1, 99);
        return new Map([[0, blob.subarray(1,-1)]]);
    }};
    const loader = new SpriteTextureLoader(index, sprites);
    const refs = await loader.squareMaterials([0, 1, 99]);
    assert.deepEqual(refs, {textures: {0: null, 1: null}, textureScrolls: {0: [2, 0], 1: [2, 0]}});
    assert.equal(reads, 0);
    const pixel = (layer, x, y) => Array.from(layer.rgba.subarray((y*128+x)*4,(y*128+x)*4+4));
    const [opaque, shared] = await Promise.all([loader.getTexture(0), loader.getTexture(0)]);
    assert.equal(reads, 1);
    assert.equal(shared, opaque);
    assert.deepEqual(pixel(opaque, 0, 0), [0,0,0,0]);
    assert.deepEqual(pixel(opaque,32,0), [0,0,0,255]);
    assert.deepEqual(pixel(opaque,64,0), [33,66,99,255]);
    assert.deepEqual(opaque.scroll,[2,0]);
    assert.deepEqual(pixel(await loader.getTexture(1),32,0),[0,0,0,0]);
    const alpha = await loader.getTexture(2);
    assert.deepEqual(pixel(alpha,32,0),[0,0,0,91]);
    assert.deepEqual(pixel(alpha,64,0),[33,66,99,64]);
    assert.deepEqual(pixel(alpha,32,64),[33,66,99,32]);
    assert.equal(await loader.getTexture(99),undefined);
});
