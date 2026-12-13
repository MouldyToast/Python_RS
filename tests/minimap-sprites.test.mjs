import assert from "node:assert/strict";
import test from "node:test";
import { TextureCache } from "../web/widgets/gl/texture-cache.js";

test("named marker frames retain padding and mask transforms use separate cache entries", async () => {
    const previousDocument = globalThis.document;
    const previousImageData = globalThis.ImageData;
    globalThis.ImageData = class {
        constructor(data, width) {
            this.data = data;
            this.width = width;
        }
    };
    globalThis.document = {
        createElement() {
            const canvas = {};
            const context = {
                putImageData(image, x, y) {
                    canvas.rgba = new Uint8ClampedArray(canvas.width * canvas.height * 4);
                    const stride = image.width * 4;
                    for (let row = 0; row < image.data.length / stride; row++) {
                        canvas.rgba.set(image.data.subarray(row * stride, (row + 1) * stride),
                            (x + (y + row) * canvas.width) * 4);
                    }
                },
                getImageData() { return {data: canvas.rgba}; },
            };
            canvas.getContext = () => context;
            return canvas;
        },
    };
    try {
        // One red pixel at (1, 1) inside a 5×3 archive frame.
        const bytes = Uint8Array.of(0, 1, 255, 0, 0,
            0, 5, 0, 3, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1);
        const sprites = {
            getArchiveId: name => name === "mapmarker" ? 422 : -1,
            getArchive: async () => new Map([[0, bytes]]),
        };
        const cache = new TextureCache({texture: canvas => canvas}, {sprites}, () => {});
        cache.getByNameToken("mapmarker,0");
        cache.getWidgetSpriteMaskById(422);
        cache.getWidgetSpriteMaskById(422, {flipH: true, borderType: 1});
        await new Promise(resolve => setImmediate(resolve));

        const marker = cache.getByNameToken("mapmarker,0");
        assert.deepEqual([marker.width, marker.height], [5, 3]);
        const pixel = (texture, x, y) => Array.from(texture.rgba.slice((x + y * texture.width) * 4,
            (x + y * texture.width) * 4 + 4));
        assert.deepEqual(pixel(marker.texture, 1, 1), [255, 0, 0, 255]);
        assert.deepEqual(pixel(marker.texture, 0, 0), [0, 0, 0, 0]);

        const plain = cache.getWidgetSpriteMaskById(422);
        const flipped = cache.getWidgetSpriteMaskById(422, {flipH: true, borderType: 1});
        assert.notEqual(flipped, plain);
        assert.deepEqual(pixel(flipped.texture, 3, 1), [255, 0, 0, 255]);
        assert.deepEqual(pixel(flipped.texture, 2, 1), [0, 0, 1, 255]);
        assert.deepEqual(pixel(plain.texture, 3, 1), [0, 0, 0, 0]);
    } finally {
        if (previousDocument === undefined) delete globalThis.document;
        else globalThis.document = previousDocument;
        if (previousImageData === undefined) delete globalThis.ImageData;
        else globalThis.ImageData = previousImageData;
    }
});
