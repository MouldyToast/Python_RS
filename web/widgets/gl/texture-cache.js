// Widget sprite and font texture ownership follows TSPS. See web/LICENSE-cache-model-reader.
import { BitmapFont, decodeFontMetrics } from "../../rs/font/BitmapFont.js";
import { SpriteLoader } from "../../rs/sprite/SpriteLoader.js";

function spriteCanvas(sprite, glyph = false, frame = glyph) {
    const canvas = document.createElement("canvas");
    canvas.width = frame ? sprite.frameWidth : sprite.width;
    canvas.height = frame ? sprite.frameHeight : sprite.height;
    const pixels = new Uint8ClampedArray(sprite.pixels);
    if (glyph) {
        for (let i = 0; i < pixels.length; i += 4) pixels.fill(255, i, i + 3);
    }
    canvas.getContext("2d").putImageData(new ImageData(pixels, sprite.frameWidth, sprite.frameHeight),
        frame ? 0 : sprite.x, frame ? 0 : sprite.y);
    return canvas;
}

export class TextureCache {
    constructor(renderer, cache, requestRender, itemIcons) {
        this.renderer = renderer;
        this.cache = cache;
        this.requestRender = requestRender;
        this.sprites = new Map();
        this.spriteMasks = new Map();
        this.spriteGroups = new Map();
        this.fonts = new Map();
        this.itemIcons = itemIcons;
        this.itemTextures = new Map();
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

    getSpriteGroupFrame(name, frame) {
        const id = this.cache.sprites.getArchiveId(name);
        const sprites = this.load(this.spriteGroups, id, async () => {
            const group = await SpriteLoader.loadIntoIndexedSprites(this.cache.sprites, id);
            return group?.map(sprite => ({
                texture: this.renderer.texture(spriteCanvas(sprite, false, true)),
                width: sprite.frameWidth, height: sprite.frameHeight,
            }));
        });
        return sprites?.[frame];
    }

    getWidgetSpriteMaskById(id) {
        return this.load(this.spriteMasks, id, async () => {
            const sprite = await SpriteLoader.loadIntoIndexedSprite(this.cache.sprites, id);
            if (!sprite) return;
            const canvas = spriteCanvas(sprite);
            const {width, height} = canvas;
            const {data} = canvas.getContext("2d").getImageData(0, 0, width, height);
            const xStarts = new Int32Array(height), xWidths = new Int32Array(height);
            for (let row = 0; row < height; row++) {
                let start = 0, end = width;
                for (let x = 0; x < width; x++) {
                    if (data[(row * width + x) * 4 + 3] === 0) {
                        start = x;
                        break;
                    }
                }
                for (let x = width - 1; x >= start; x--) {
                    if (data[(row * width + x) * 4 + 3] === 0) {
                        end = x + 1;
                        break;
                    }
                }
                xStarts[row] = start;
                xWidths[row] = end - start;
            }
            return {texture: this.renderer.texture(canvas), width, height, xStarts, xWidths};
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

    getItemIconById(widget, objLoader, selected) {
        const {itemId, itemQuantity = 1, borderType = 0, graphicShadow = 0, itemQuantityMode = 2} = widget;
        const outline = selected ? Math.max(2, borderType) : borderType;
        const key = [itemId, itemQuantity, outline, graphicShadow, itemQuantityMode].join(":");
        let entry = this.itemTextures.get(key);
        if (!entry) {
            if (this.itemTextures.size >= 256) {
                const oldest = this.itemTextures.keys().next().value;
                const texture = this.itemTextures.get(oldest).texture;
                if (texture) this.renderer.gl.deleteTexture(texture);
                this.itemTextures.delete(oldest);
            }
            entry = {};
            this.itemTextures.set(key, entry);
            this.itemIcons.renderToCanvas(objLoader, itemId, itemQuantity, {
                outline, shadow: graphicShadow, quantityMode: itemQuantityMode,
            }).then(icon => {
                if (!icon || this.itemTextures.get(key) !== entry) return;
                entry.texture = this.renderer.texture(icon.canvas);
                entry.showQuantity = icon.showQuantity;
                this.requestRender();
            }).catch(error => {
                console.warn("Could not load item icon", itemId, error);
            });
        }
        return entry.texture ? entry : undefined;
    }
}
