export class SpriteLoader {
    static loadMapScenes(index, defaults) {
        return this.loadIntoIndexedSprites(index, defaults?.mapScenes >= 0 ? defaults.mapScenes : 317);
    }

    static async loadIntoIndexedSprites(index, id) {
        const file = (await index.getArchive(id))?.get(0);
        return file && decodeIndexedSprites(file);
    }

    static async loadIntoIndexedSprite(index, id) {
        return (await this.loadIntoIndexedSprites(index, id))?.[0];
    }
}

export function decodeIndexedSprites(data, opaque = false) {
    const view = ArrayBuffer.isView(data) ? new DataView(data.buffer, data.byteOffset, data.byteLength) : new DataView(data);
    if (view.byteLength < 7) throw new Error("Truncated sprite group.");
    const count = view.getUint16(view.byteLength - 2);
    const metadata = view.byteLength - 7 - count * 8;
    if (!count || metadata < count) throw new Error("Invalid sprite metadata.");

    const width = view.getUint16(metadata);
    const height = view.getUint16(metadata + 2);
    const colors = view.getUint8(metadata + 4) + 1;
    const paletteStart = metadata - (colors - 1) * 3;
    if (!width || !height || paletteStart < count) throw new Error("Invalid sprite palette.");
    const palette = new Uint8Array(view.buffer, view.byteOffset + paletteStart, (colors - 1) * 3);
    let offset = 0;

    return Array.from({ length: count }, (_, frame) => {
        const field = index => view.getUint16(metadata + 5 + 2 * (index * count + frame));
        const x = field(0), y = field(1), frameWidth = field(2), frameHeight = field(3);
        const size = frameWidth * frameHeight;
        if (offset >= paletteStart || x + frameWidth > width || y + frameHeight > height) {
            throw new Error("Invalid sprite frame.");
        }
        const flags = view.getUint8(offset++);
        const hasAlpha = Boolean(flags & 2);
        const columns = Boolean(flags & 1);
        const end = offset + size * (hasAlpha ? 2 : 1);
        if (flags & ~3 || end > paletteStart) throw new Error("Invalid sprite pixels.");

        const pixels = new Uint8ClampedArray(size * 4);
        for (let row = 0; row < frameHeight; row++) {
            for (let col = 0; col < frameWidth; col++) {
                const source = columns ? col * frameHeight + row : row * frameWidth + col;
                const color = view.getUint8(offset + source);
                if (color >= colors) throw new Error("Invalid sprite color.");
                const target = (row * frameWidth + col) * 4;
                if (color) {
                    const base = (color - 1) * 3;
                    pixels[target] = palette[base];
                    pixels[target + 1] = palette[base + 1];
                    pixels[target + 2] = palette[base + 2];
                }
                pixels[target + 3] = hasAlpha ? view.getUint8(offset + size + source) : (opaque || color) ? 255 : 0;
            }
        }
        offset = end;
        return { width, height, x, y, frameWidth, frameHeight, pixels };
    });
}

export function spriteImage({ width, height, x, y, frameWidth, frameHeight, pixels }) {
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    canvas.getContext("2d").putImageData(new ImageData(pixels, frameWidth, frameHeight), x, y);
    return canvas.toDataURL();
}
