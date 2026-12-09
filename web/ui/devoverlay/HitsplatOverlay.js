import { BitmapFont } from "../../rs/font/BitmapFont.js";

// Revision 243 uses p11_full for the emitted hitmark types.
const loadDigits = cache => BitmapFont.tryLoad(cache, 494);

// Default revision-243 transforms, including green hitmarks 65 → 68 and 66 → 69.
const styles = new Map([[12,0], [16,1], [11,22], [15,23], [65,2], [66,36], [74,41]]);
const offsets = [[0,0],[0,-20],[-15,-10],[15,-10]];

function resolveType(definitions, id) {
    let type = definitions?.hitsplats.load(id);
    const transforms = type?.multihitsplats;
    if (transforms?.length) {
        const vars = definitions.vars();
        const index = type.varbitId >= 0 ? vars?.getVarbit(type.varbitId)
            : type.varpId >= 0 ? vars?.getVarp(type.varpId) : undefined;
        const next = index >= 0 && index < transforms.length - 1 ? transforms[index] : transforms.at(-1);
        type = definitions.hitsplats.load(next) ?? type;
    }
    return type;
}

export function initHitsplatAssets(definitions, cacheFont) {
    const spriteIds = new Set();
    for (const id of [1, ...styles.keys()]) {
        const definition = definitions.hitsplats.load(id);
        for (const candidate of [id, ...definition?.multihitsplats ?? []]) {
            const sprite = definitions.hitsplats.load(candidate)?.middleSpriteId ?? -1;
            if (sprite >= 0) spriteIds.add(sprite);
        }
    }
    return [...Array.from(spriteIds, id => [id]), ["p11_full", cacheFont ? () => cacheFont : loadDigits]];
}

export function drawHitsplat(draw, hit, slot, x, y) {
    const graphic = styles.get(hit.type);
    if (graphic === undefined && hit.type !== 1) return;
    const definition = resolveType(draw.definitions, hit.type);
    const name = definition?.middleSpriteId >= 0 ? definition.middleSpriteId
        : hit.type === 1 ? "hitmark_blocked" : "hitmark," + graphic;
    const background = draw.sprite(name);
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
