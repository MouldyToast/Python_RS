// Widget sprite and font texture ownership follows TSPS. See web/LICENSE-cache-model-reader.
import { BitmapFont, decodeFontMetrics } from "../../rs/font/BitmapFont.js";
import { SpriteLoader } from "../../rs/sprite/SpriteLoader.js";

function spriteCanvas(sprite, glyph = false) {
    const canvas = document.createElement("canvas");
    canvas.width = glyph ? sprite.frameWidth : sprite.width;
    canvas.height = glyph ? sprite.frameHeight : sprite.height;
    const pixels = new Uint8ClampedArray(sprite.pixels);
    if (glyph) {
        for (let i = 0; i < pixels.length; i += 4) pixels.fill(255, i, i + 3);
    }
    canvas.getContext("2d").putImageData(new ImageData(pixels, sprite.frameWidth, sprite.frameHeight),
        glyph ? 0 : sprite.x, glyph ? 0 : sprite.y);
    return canvas;
}

export class TextureCache {
    constructor(renderer, cache, requestRender) {
        this.renderer = renderer;
        this.cache = cache;
        this.requestRender = requestRender;
        this.sprites = new Map();
        this.fonts = new Map();
    }

    load(map, id, loader) {
        if (id < 0) return;
        if (!map.has(id)) {
            map.set(id, null);
            loader().then(asset => {
                if (!asset) return;
                map.set(id, asset);
                this.requestRender();
            }).catch(error => console.warn("Could not load widget asset", id, error));
        }
        return map.get(id);
    }

    getWidgetSpriteById(id) {
        return this.load(this.sprites, id, async () => {
            const sprite = await SpriteLoader.loadIntoIndexedSprite(this.cache.sprites, id);
            if (sprite?.frameWidth && sprite.frameHeight) {
                return {texture: this.renderer.texture(spriteCanvas(sprite)), width: sprite.width, height: sprite.height};
            }
        });
    }

    getFont(id) {
        return this.load(this.fonts, id, async () => {
            const font = await BitmapFont.tryLoad(this.cache, id);
            if (!font) return;
            const glyphs = font.glyphs.map(glyph => ({
                ...glyph,
                texture: glyph.frameWidth && glyph.frameHeight ? this.renderer.texture(spriteCanvas(glyph, true)) : null,
            }));
            return {...decodeFontMetrics(font.metrics, glyphs), glyphs};
        });
    }
}
