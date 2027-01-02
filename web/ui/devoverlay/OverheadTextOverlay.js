// Shared actor text layout adapted from TSPS OverheadTextOverlay.
import { decodeFontMetrics } from "../../rs/font/BitmapFont.js";
import { glyphCode } from "../../rs/util/StringUtil.js";

export class OverheadTextOverlay {
    init(font) {
        const metrics = decodeFontMetrics(font.metrics, font.glyphs);
        this.font = metrics;
        this.glyphs = font.glyphs.map(glyph => {
            const {pixels, x, y, frameWidth: width, frameHeight: height} = glyph;
            if (!width || !height) return;
            const mask = pixels.slice();
            for (let i = 0; i < mask.length; i += 4) mask.fill(255, i, i + 3);
            return {pixels: mask, x, y, width, height};
        });
    }

    draw(draw, entries) {
        if (!this.font || !entries.length) return;
        const {advances, kerning, ascent} = this.font;
        const layouts = [];
        for (const {text, point: [x, y], stack, endCycle} of entries) {
            // Player history escapes brackets. The bitmap overlay draws literal glyphs.
            const plain = endCycle === undefined ? text : text.replace(/<lt>|<gt>/g, tag => tag === "<lt>" ? "<" : ">");
            const glyphs = [];
            let width = 0, previous = -1;
            for (const character of plain) {
                const code = glyphCode(character);
                if (previous >= 0) width += kerning?.[previous * 256 + code] ?? 0;
                const glyph = this.glyphs[code];
                if (glyph) glyphs.push({glyph, pen: width});
                width += advances[code];
                previous = code;
            }
            const halfWidth = Math.floor(width / 2);
            const center = Math.round(x);
            let baseline = Math.round(y) - stack;
            let moved;
            do {
                moved = false;
                for (const other of layouts) {
                    if (baseline + 2 > other.baseline - ascent &&
                        baseline - ascent < other.baseline + 2 &&
                        center - halfWidth < other.center + other.halfWidth &&
                        center + halfWidth > other.center - other.halfWidth &&
                        other.baseline - ascent < baseline) {
                        baseline = other.baseline - ascent;
                        moved = true;
                    }
                }
            } while (moved);
            layouts.push({center, baseline, halfWidth, glyphs});
        }
        for (const {center, baseline, halfWidth, glyphs} of layouts) {
            for (const {glyph, pen} of glyphs) {
                const x = center - halfWidth + pen + glyph.x;
                const y = baseline - ascent + glyph.y;
                draw.image(glyph, x + 1, y + 1, 1, 1, 0);
                draw.image(glyph, x, y, 1, 1, 0xffff00);
            }
        }
    }
}
