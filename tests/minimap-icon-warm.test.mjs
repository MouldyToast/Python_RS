import assert from "node:assert/strict";
import test from "node:test";
import { TextureCache } from "../web/widgets/gl/texture-cache.js";

test("minimap peeks coalesce reads and overlay frames budget the actual sprite uploads", async t => {
    let now = 0;
    t.mock.method(performance, "now", () => now);
    const reads = [], uploads = [];
    const bytes = Uint8Array.of(0, 1, 255, 0, 0, 0, 5, 0, 3, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1);
    const cache = new TextureCache({}, {sprites: {async getArchive(id) {
        reads.push(id);
        if (id !== 99) return new Map([[0, bytes]]);
    }}}, () => {});
    cache.createSpriteTexture = sprite => {
        now += 3;
        uploads.push(sprite);
        return {texture: {}, width: sprite.width, height: sprite.height};
    };
    for (const id of [20, 20, 99, 21]) assert.ok(!cache.peekSpriteById(id));
    await new Promise(resolve => setImmediate(resolve));
    assert.deepEqual(reads, [20, 99, 21]);
    assert.equal(uploads.length, 0);
    assert.equal(cache.warmPendingSprites(2), true);
    assert.equal(uploads.length, 1);
    assert.equal(cache.peekSpriteById(20), cache.getWidgetSpriteById(20));
    assert.equal(cache.peekSpriteById(20).width, 5);
    assert.ok(!cache.peekSpriteById(21));
    assert.equal(cache.warmPendingSprites(2), true);
    assert.equal(uploads.length, 2);
    assert.ok(!cache.peekSpriteById(99));
    assert.equal(cache.warmPendingSprites(2), false);
    assert.deepEqual(reads, [20, 99, 21]);
});
