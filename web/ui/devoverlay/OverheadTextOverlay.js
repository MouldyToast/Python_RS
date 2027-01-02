// Shared actor text layout adapted from TSPS OverheadTextOverlay.
import { decodeFontMetrics } from "../../rs/font/BitmapFont.js";
import { glyphCode } from "../../rs/util/StringUtil.js";
import { faceColor } from "../../rs/util/ColorUtil.js";

const baseColors = [0xffff00, 0xff0000, 0x00ff00, 0x00ffff, 0xff00ff, 0xffffff];
// Revision 243 ChatColoursAndModelMath.chatPatternColours, digits 0–9 then a–z.
const patternColors = [
    16777215, 14942979, 16747520, 16772352, 32806, 2375822, 7547266, 16720268, 11884176,
    5261772, 10724259, 13970688, 15693351, 16577588, 494960, 2208255, 10178454, 16756679,
    13722276, 8105443, 16751190, 2543274, 7591918, 10246609, 10021057, 11894492, 2894892,
    9699842, 6371605, 13680896, 4882723, 14504, 8388736, 14025328, 10682978, 4004472,
];
// ViewportColourHelpers uses fixed gamma before quantization, independently of scene brightness.
const rainbow = Array.from({length: 64}, (_, hue) =>
    faceColor((hue << 10) | 960).reduce((rgb, channel) =>
        (rgb << 8) | Math.trunc(256 * channel ** Math.fround(0.95)), 0));

function lineColor(id, cycle, age) {
    const flash = cycle % 20 < 10;
    switch (id) {
        case 6: return flash ? 0xff0000 : 0xffff00;
        case 7: return flash ? 0x0000ff : 0x00ffff;
        case 8: return flash ? 0x00b000 : 0x80ff80;
        case 9: return age < 50 ? 0xff0000 + age * 1280 :
            age < 100 ? 0xffff00 - (age - 50) * 327680 : 0x00ff00 + (age - 100) * 5;
        case 10: return age < 50 ? 0xff0000 + age * 5 :
            age < 100 ? 0xff00ff - (age - 50) * 327680 : 255 + (age - 100) * 327675;
        case 11: return age < 50 ? 0xffffff - age * 327685 :
            age < 100 ? 0x00ff00 + (age - 50) * 327685 : 0xffffff - (age - 100) * 327680;
        default: return baseColors[id] ?? 0xffff00;
    }
}

export class OverheadTextOverlay {
    // Each player line owns its immutable glyph run until replacement or expiry.
    runs = new WeakMap();

    init(font) {
        const metrics = decodeFontMetrics(font.metrics, font.glyphs);
        this.font = metrics;
        this.runs = new WeakMap();
        this.glyphs = font.glyphs.map(glyph => {
            const {pixels, x, y, frameWidth: width, frameHeight: height} = glyph;
            if (!width || !height) return;
            const mask = pixels.slice();
            for (let i = 0; i < mask.length; i += 4) mask.fill(255, i, i + 3);
            return {pixels: mask, x, y, width, height};
        });
    }

    measure(entry) {
        const {source, text, colorId, pattern, endCycle} = entry;
        const cached = this.runs.get(source);
        if (cached) return cached;
        const {advances, kerning} = this.font;
        const glyphs = [];
        let width = 0, previous = -1, index = 0;
        // FontTypeFace resamples against the escaped string, then advances one
        // index per displayed character, including spaces and literal brackets.
        const plain = endCycle === undefined ? text : text.replace(/<lt>|<gt>/g, tag => tag === "<lt>" ? "<" : ">");
        const patterned = colorId >= 13 && colorId <= 20 && pattern?.length === colorId - 12 &&
            pattern.every(n => Number.isInteger(n) && n >= 0 && n < patternColors.length);
        const step = patterned ? Math.fround(pattern.length / text.length) : 0;
        for (const character of plain) {
            const code = glyphCode(character);
            if (previous >= 0) width += kerning?.[previous * 256 + code] ?? 0;
            const glyph = this.glyphs[code];
            if (glyph) {
                let color;
                if (colorId === 12) color = rainbow[Math.trunc(64 * Math.fround(index / text.length))];
                if (patterned) color = patternColors[pattern[Math.trunc(Math.fround(index * step))]];
                glyphs.push({glyph, pen: width, index, color});
            }
            width += advances[code];
            previous = code;
            index++;
        }
        const run = {glyphs, width, halfWidth: Math.floor(width / 2)};
        if (source && endCycle !== undefined) this.runs.set(source, run);
        return run;
    }

    draw(draw, entries, cycle = 0, effects = true) {
        if (!this.font || !entries.length) return;
        const {ascent} = this.font;
        const layouts = [];
        for (const entry of entries) {
            const {point: [x, y], stack} = entry;
            const run = this.measure(entry);
            const {halfWidth} = run;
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
            layouts.push({entry, center, baseline, halfWidth, run});
        }
        for (const {entry, center, baseline, halfWidth, run} of layouts) {
            const age = Math.max(0, Math.min(149, 150 + cycle - (entry.endCycle ?? cycle + 150)));
            const effect = effects ? entry.effectId : 0;
            const color = effects ? lineColor(entry.colorId, cycle, age) : 0xffff00;
            let left = center - halfWidth, top = baseline - ascent, clip;
            if (effect === 4) {
                left = center + 50 - Math.trunc(age * (run.width + 100) / 150);
                clip = {left: center - 50, right: center + 50, top: -Infinity, bottom: Infinity};
            } else if (effect === 5) {
                clip = {left: -Infinity, right: Infinity, top: top - 1, bottom: baseline + 5};
                top += age < 25 ? age - 25 : age > 125 ? age - 125 : 0;
            }
            for (const {glyph, pen, index, color: perGlyph} of run.glyphs) {
                let x = left + pen + glyph.x, y = top + glyph.y;
                if (effect === 1) y += Math.trunc(Math.sin(index / 2 + cycle / 5) * 5);
                if (effect === 2) {
                    x += Math.trunc(Math.sin(index / 5 + cycle / 5) * 5);
                    y += Math.trunc(Math.sin(index / 3 + cycle / 5) * 5);
                }
                if (effect === 3) y += Math.trunc(Math.sin(index / 1.5 + cycle) * Math.max(0, 7 - age / 8));
                draw.image(glyph, x + 1, y + 1, 1, 1, 0, clip);
                draw.image(glyph, x, y, 1, 1, effects ? perGlyph ?? color : color, clip);
            }
        }
    }
}
