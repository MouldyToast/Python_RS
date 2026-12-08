import { SpriteLoader } from "../sprite/SpriteLoader.js";

export class BitmapFont {
    static async tryLoad(cache, fontId) {
        if (fontId < 0) return;
        const [glyphs, archive] = await Promise.all([
            SpriteLoader.loadIntoIndexedSprites(cache.sprites, fontId),
            cache.fonts.getArchive(fontId),
        ]);
        const metrics = archive?.get(0);
        if (glyphs && metrics) return {glyphs, metrics};
    }
}

// AbstractFont metrics and row overlap adapted from TSPS.
export function decodeFontMetrics(data, glyphs) {
    const advances = data.subarray(0, 256);
    let ascent = data[256], kerning;
    if (data.length !== 257) {
        const heights = data.subarray(256, 512);
        const tops = data.subarray(512, 768);
        let offset = 768;
        const readRows = () => Array.from(heights, height => {
            let total = 0;
            return Array.from({length: height}, () => (total += data[offset++]) & 255);
        });
        const right = readRows(), left = readRows();
        if (offset !== data.length) throw new Error("Invalid bitmap font metrics");
        kerning = new Int8Array(65536);
        for (let a = 0; a < 256; a++) {
            if (a === 32 || a === 160) continue;
            for (let b = 0; b < 256; b++) {
                if (b === 32 || b === 160) continue;
                const top = Math.max(tops[a], tops[b]);
                const bottom = Math.min(tops[a] + heights[a], tops[b] + heights[b]);
                let overlap = Math.min(advances[a], advances[b]);
                for (let row = top; row < bottom; row++) {
                    overlap = Math.min(overlap, left[a][row - tops[a]] + right[b][row - tops[b]]);
                }
                kerning[(a << 8) | b] = Math.max(-128, -overlap);
            }
        }
        ascent = tops[32] + heights[32];
    }
    const visible = glyphs.filter(glyph => glyph.frameHeight > 0);
    return {advances, ascent, kerning,
        maxAscent: ascent - Math.min(...visible.map(glyph => glyph.y)),
        maxDescent: Math.max(...visible.map(glyph => glyph.y + glyph.frameHeight)) - ascent};
}
