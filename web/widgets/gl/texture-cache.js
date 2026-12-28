// Widget sprite and font texture ownership follows TSPS. See web/LICENSE-cache-model-reader.
import { BitmapFont, decodeFontMetrics } from "../../rs/font/BitmapFont.js";
import { SpritePixels } from "../../rs/sprite/SpritePixels.js";
import { decodeIndexedSprites, SpriteLoader } from "../../rs/sprite/SpriteLoader.js";

// Rotated minimap blits pivot on the trimmed frame within the padded texture.
function spriteSize(sprite) {
    return {width: sprite.width, height: sprite.height, trimX: sprite.x, trimY: sprite.y,
        frameWidth: sprite.frameWidth, frameHeight: sprite.frameHeight};
}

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

function widgetSpriteToCanvas(sprite, flipH, flipV, borderType, shadowColor) {
    const rgba = sprite.pixels;
    const pixels = new Int32Array(sprite.frameWidth * sprite.frameHeight);
    for (let i = 0; i < pixels.length; i++) {
        const offset = i * 4;
        if (rgba[offset + 3]) {
            pixels[i] = (rgba[offset + 3] << 24) | (rgba[offset] << 16) | (rgba[offset + 1] << 8) | rgba[offset + 2];
        }
    }
    const transformed = SpritePixels.fromPixels(pixels, sprite.frameWidth, sprite.frameHeight);
    Object.assign(transformed, {width: sprite.width, height: sprite.height, xOffset: sprite.x, yOffset: sprite.y});
    if (flipV) transformed.flipVertically();
    if (flipH) transformed.flipHorizontally();
    if (borderType > 0) transformed.pad(borderType);
    if (borderType >= 1) transformed.outline(0x000001);
    if (borderType >= 2) transformed.outline(0xffffff);
    if (shadowColor !== 0) transformed.shadow(shadowColor);

    const normalized = transformed.copyNormalized();
    const data = new Uint8ClampedArray(normalized.pixels.length * 4);
    for (let i = 0; i < normalized.pixels.length; i++) {
        const pixel = normalized.pixels[i];
        if (pixel === 0) continue;
        const offset = i * 4;
        data[offset] = (pixel >>> 16) & 255;
        data[offset + 1] = (pixel >>> 8) & 255;
        data[offset + 2] = pixel & 255;
        data[offset + 3] = (pixel >>> 24) || 255;
    }
    const canvas = document.createElement("canvas");
    canvas.width = normalized.width;
    canvas.height = normalized.height;
    canvas.getContext("2d").putImageData(new ImageData(data, canvas.width, canvas.height), 0, 0);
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

    createSpriteTexture(sprite) {
        if (sprite?.frameWidth && sprite.frameHeight) {
            return {texture: this.renderer.texture(spriteCanvas(sprite)), ...spriteSize(sprite)};
        }
    }

    getSpriteById(id) {
        return this.load(this.sprites, id, async () =>
            this.createSpriteTexture(await SpriteLoader.loadIntoIndexedSprite(this.cache.sprites, id)));
    }

    getWidgetSpriteById(id) {
        return this.getSpriteById(id);
    }

    pendingSpriteIds = new Map();

    peekSpriteById(id) {
        if (id < 0 || this.sprites.has(id)) return this.sprites.get(id);
        // Archive reads are asynchronous here. Budget the actual decode and GL
        // upload on the next overlay frame, after the bytes have arrived.
        this.sprites.set(id, null);
        this.cache.sprites.getArchive(id).then(archive => {
            const bytes = archive?.get(0);
            if (!bytes) return;
            this.pendingSpriteIds.set(id, bytes);
            this.requestRender();
        }).catch(error => console.warn("Could not read minimap sprite", id, error));
    }

    warmPendingSprites(budgetMs = 2) {
        if (!this.pendingSpriteIds.size) return false;
        const started = performance.now();
        let created = false;
        for (const [id, bytes] of this.pendingSpriteIds) {
            this.pendingSpriteIds.delete(id);
            try {
                const sprite = this.createSpriteTexture(decodeIndexedSprites(bytes)[0]);
                if (sprite) {
                    this.sprites.set(id, sprite);
                    created = true;
                }
            } catch (error) {
                console.warn("Could not load minimap sprite", id, error);
            }
            if (performance.now() - started >= budgetMs) break;
        }
        if (this.pendingSpriteIds.size) this.requestRender();
        return created;
    }

    getByNameToken(token) {
        const sprites = this.cache.sprites;
        const id = sprites.getArchiveId(token);
        if (id >= 0) return this.getWidgetSpriteById(id);
        const match = /^(.*),(\d+)$/.exec(token);
        if (!match) return;
        const archive = sprites.getArchiveId(match[1]);
        const group = this.load(this.spriteGroups, archive, async () => {
            const frames = await SpriteLoader.loadIntoIndexedSprites(sprites, archive);
            if (match[1] === "mapdots" && frames?.length) {
                // One atlas keeps the original draw order even when social
                // colours alternate between players on the same tile.
                const {width, height} = frames[0];
                const atlas = document.createElement("canvas");
                atlas.width = width * frames.length;
                atlas.height = height;
                const ctx = atlas.getContext("2d");
                frames.forEach((sprite, i) => ctx.drawImage(spriteCanvas(sprite), i * width, 0));
                const texture = this.renderer.texture(atlas);
                return frames.map((_, i) => ({texture, width, height, u0: i / frames.length, u1: (i + 1) / frames.length}));
            }
            return frames?.map(sprite => ({
                texture: this.renderer.texture(spriteCanvas(sprite)),
                ...spriteSize(sprite),
            }));
        });
        return group?.[Number(match[2])] ?? group?.[0];
    }

    getWidgetSpriteMaskById(id, {borderType = 0, shadowColor = 0, flipH = false, flipV = false} = {}) {
        if (id < 0) return;
        const key = `${id}:${borderType}:${shadowColor}:${Number(flipH)}:${Number(flipV)}`;
        return this.load(this.spriteMasks, key, async () => {
            const sprite = await SpriteLoader.loadIntoIndexedSprite(this.cache.sprites, id);
            if (!sprite) return;
            const canvas = borderType || shadowColor || flipH || flipV
                ? widgetSpriteToCanvas(sprite, flipH, flipV, borderType, shadowColor) : spriteCanvas(sprite);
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
            return {texture: this.renderer.texture(canvas), width, height, xStarts, xWidths,
                contains(x, y) {
                    const row = y | 0;
                    if (row < 0 || row >= height) return false;
                    const start = xStarts[row];
                    return (x | 0) >= start && (x | 0) <= start + xWidths[row];
                }};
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

    invalidatePaletteCaches() {
        for (const {texture} of this.itemTextures.values()) {
            if (texture) this.renderer.gl.deleteTexture(texture);
        }
        this.itemTextures.clear();
        this.itemIcons.invalidatePaletteCaches();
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
