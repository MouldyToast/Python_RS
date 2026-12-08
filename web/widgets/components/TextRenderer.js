// Wrapped bitmap widget text adapted from TSPS. See web/LICENSE-cache-model-reader.
const CP1252 = "€\u0000‚ƒ„…†‡ˆ‰Š‹Œ\u0000Ž\u0000\u0000‘’“”•–—˜™š›œ\u0000žŸ";

function glyphCode(char) {
    const code = char.codePointAt(0);
    if (code === 160) return 32;
    if (code < 256) return code;
    const extended = CP1252.indexOf(char);
    return extended >= 0 ? extended + 128 : 63;
}

function parseLines(text, baseColor) {
    const values = new Map();
    let color = baseColor;
    const lines = [[]];
    for (const token of text.match(/<[^>]*>|[^<]+|</g) ?? []) {
        const tag = token.toLowerCase();
        if (tag === "<br>" || tag === "<br/>") {
            lines.push([]);
            color = baseColor;
            continue;
        }
        if (tag.startsWith("<col=")) {
            color = Number.parseInt(tag.slice(5, -1), 16) || 0;
            continue;
        }
        if (tag === "</col>") {
            color = baseColor;
            continue;
        }
        const template = /^<(int_\d+)(?:=(.*?)|:.*)>$/.exec(token);
        if (template?.[2] !== undefined) {
            values.set(template[1], template[2]);
            continue;
        }
        const value = template ? values.get(template[1]) : tag === "<lt>" ? "<" : tag === "<gt>" ? ">" :
            token.startsWith("<") && token.endsWith(">") ? "" : token;
        for (const char of value ?? "") lines.at(-1).push({code: glyphCode(char), color});
    }
    return lines;
}

function widthOf(line, font) {
    let width = 0, previous = -1;
    for (const {code} of line) {
        width += (font.advances[code] ?? 0) + (font.kerning?.[(previous << 8) | code] ?? 0);
        previous = code;
    }
    return width;
}

function wrapText(text, color, width, font, autoWrap) {
    const lines = parseLines(text, color);
    if (autoWrap) {
        for (let index = 0; index < lines.length; index++) {
            const line = lines[index];
            if (widthOf(line, font) <= width) continue;
            let space = -1;
            for (let end = 0; end < line.length; end++) {
                if (widthOf(line.slice(0, end + 1), font) > width) break;
                if (line[end].code === 32) space = end;
            }
            if (space >= 0) lines.splice(index, 1, line.slice(0, space), line.slice(space + 1));
        }
    }
    return lines;
}

export function countTextLines(text, font, width) {
    if (!text) return 0;
    return font ? wrapText(text, 0, width, font, true).length : parseLines(text, 0).length;
}

export function measureParagraphWidth(text, font, width) {
    if (!text || !font) return 0;
    return Math.max(...wrapText(text, 0, width, font, true).map(line => widthOf(line, font)));
}

export function drawWrappedTextGL(renderer, font, widget, x, y, width, height) {
    const lineHeight = widget.lineHeight || font.ascent;
    const lines = wrapText(widget.text, widget.textColor, width, font,
        height >= lineHeight + font.maxAscent + font.maxDescent || height >= 2 * lineHeight);
    const endSpace = height - font.maxAscent - font.maxDescent - lineHeight * (lines.length - 1);
    const align = (mode, space) => mode === 1 ? Math.trunc(space / 2) : mode === 2 ? space : 0;
    let baseline = y + font.maxAscent + align(widget.yTextAlignment, endSpace);
    const alpha = (255 - (widget.transparency ?? widget.opacity ?? 0)) / 255;
    for (const line of lines) {
        let pen = x + align(widget.xTextAlignment, width - widthOf(line, font));
        let previous = -1;
        for (const {code, color} of line) {
            pen += font.kerning?.[(previous << 8) | code] ?? 0;
            const glyph = font.glyphs[code];
            if (glyph?.texture) {
                const gx = pen + glyph.x, gy = baseline - font.ascent + glyph.y;
                if (widget.textShadowed) renderer.drawQuad(glyph.texture, gx + 1, gy + 1, glyph.frameWidth, glyph.frameHeight, 0, alpha);
                renderer.drawQuad(glyph.texture, gx, gy, glyph.frameWidth, glyph.frameHeight, color, alpha);
            }
            pen += font.advances[code] ?? 0;
            previous = code;
        }
        baseline += lineHeight;
    }
}
