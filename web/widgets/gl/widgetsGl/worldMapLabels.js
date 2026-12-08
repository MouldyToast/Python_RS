import { drawWrappedTextGL, measureParagraphWidth } from "../../components/TextRenderer.js";

// The flash marker follows TSPS's two concentric circles.
const flashes = new WeakMap();

export function getWorldMapFlashTexture(renderer) {
    if (flashes.has(renderer)) return flashes.get(renderer);
    const canvas = new OffscreenCanvas(30, 30);
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    for (const [radius, color] of [[15, "rgba(255,255,0,0.5)"], [7, "#fff"]]) {
        ctx.beginPath();
        ctx.arc(15, 15, radius, 0, Math.PI * 2);
        ctx.fillStyle = color;
        ctx.fill();
    }
    const texture = renderer.texture(canvas);
    flashes.set(renderer, texture);
    return texture;
}

// Use the cache's Verdana label sizes and draw labels after the square's sprites.
export function drawWorldMapLabelGL(renderer, textures, icon, x, y) {
    const fontId = [1442, 1445, 1447][icon.textSize] ?? 1442;
    const font = textures.getFont(fontId);
    if (!font) return;
    const text = icon.name.replace(/<br\s*\/?>/gi, "\n");
    const lines = text.split("\n");
    const widget = {
        textColor: icon.textColor ?? 0,
        textShadowed: true,
        xTextAlignment: 1,
        lineHeight: Math.max(1, font.ascent >> 1),
    };
    for (const [i, line] of lines.entries()) {
        const width = measureParagraphWidth(line, font, Infinity);
        drawWrappedTextGL(renderer, font, {...widget, text: line}, x - width / 2,
            y + i * widget.lineHeight, width, font.maxAscent + font.maxDescent);
    }
}
