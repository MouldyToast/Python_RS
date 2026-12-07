import { decodeIndexedSprites } from "../../../rs/sprite/SpriteLoader.js";

async function readFontAsset(name) {
    const response = await fetch(`/title/font/${name}`);
    if (!response.ok) throw new Error("Cache title font unavailable.");
    return response.arrayBuffer();
}

function paintLabel(canvas, text, glyphs, advances, color) {
    const codes = Array.from(text, char => char === "…" ? 133 : char.codePointAt(0));
    if (!codes.length || codes.some(code => code > 255 || !advances[code])) return false;

    canvas.width = codes.reduce((width, code) => width + advances[code], 0) + 2;
    canvas.height = glyphs[0].height + 2;
    const context = canvas.getContext("2d");
    if (!context) return false;

    let x = 1;
    for (const code of codes) {
        const glyph = glyphs[code];
        if (glyph.frameWidth && glyph.frameHeight) {
            const image = new ImageData(glyph.pixels, glyph.frameWidth, glyph.frameHeight);
            context.putImageData(image, x + glyph.x, glyph.y);
        }
        x += advances[code];
    }
    context.globalCompositeOperation = "source-in";
    context.fillStyle = color;
    context.fillRect(0, 0, canvas.width, canvas.height);
    return true;
}

export async function loadTitleFont(root, font) {
    if (!font) {
        const [sprites, metrics] = await Promise.all([readFontAsset("glyphs"), readFontAsset("metrics")]);
        font = {glyphs: decodeIndexedSprites(sprites), metrics};
    }
    const {glyphs, metrics} = font;
    const advances = new Uint8Array(metrics);
    if (glyphs.length !== 256 || advances.length !== 257) throw new Error("Rev 243 title font is invalid.");

    for (const label of root.querySelectorAll("#client-loading h2, #client-loading-status, #title-actions h2, #login-form h2, #connecting-status, .title-buttons button")) {
        const color = getComputedStyle(label).color;
        const canvas = document.createElement("canvas");
        canvas.setAttribute("aria-hidden", "true");
        canvas.className = "title-bitmap-label";
        label.append(canvas);
        const update = () => {
            const painted = paintLabel(canvas, label.textContent.trim(), glyphs, advances, color);
            label.classList.toggle("has-title-bitmap-label", painted);
            // Login headings can be replaced by the sign-in and connection handlers.
            if (!canvas.isConnected) label.append(canvas);
        };
        new MutationObserver(records => {
            if (records.some(record => record.type === "characterData" ||
                [...record.addedNodes, ...record.removedNodes].some(node => node !== canvas) ||
                !canvas.isConnected)) update();
        }).observe(label, { childList: true, characterData: true, subtree: true });
        update();
    }
}
