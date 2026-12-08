import { BitmapFont } from "../../rs/font/BitmapFont.js";

// Revision 243 uses p11_full for the emitted hitmark types.
const loadDigits = cache => BitmapFont.tryLoad(cache, 494);

// Default revision-243 transforms, including green hitmarks 65 → 68 and 66 → 69.
const styles = new Map([[12,0], [16,1], [11,22], [15,23], [65,2], [66,36], [74,41]]);
const offsets = [[0,0],[0,-20],[-15,-10],[15,-10]];

export function drawHitsplat(draw, hit, slot, x, y) {
    const graphic = styles.get(hit.type);
    if (graphic === undefined && hit.type !== 1) return;
    const background = draw.sprite(hit.type === 1 ? "hitmark_blocked" : "hitmark," + graphic);
    if (!background) return;
    const [dx, dy] = offsets[slot];
    x = Math.round(x + dx);
    y = Math.round(y + dy);
    draw.image(background, x - (background.width >> 1), y - 12 + background.y, 1, 1);
    if (hit.type === 1) return;
    const digits = Array.from(String(hit.damage), digit => draw.sprite("p11_full", digit.charCodeAt(0), loadDigits));
    if (digits.some(digit => !digit)) return;
    const width = digits.reduce((sum, digit) => sum + digit.advance, 0);
    const damageYOffset = hit.type === 11 || hit.type === 15 ? 2 : 1;
    let left = x - (width >> 1);
    for (const digit of digits) {
        draw.image(digit, left + digit.x, y + 3 + damageYOffset - digit.ascent + digit.y, 1, 1);
        left += digit.advance;
    }
}
