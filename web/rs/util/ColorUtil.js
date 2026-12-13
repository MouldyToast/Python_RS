const palette = new Map();
export function faceColor(packed) {
    if (palette.has(packed)) return palette.get(packed);
    const hue = ((packed >> 10) + 0.5) / 64;
    const saturation = (((packed >> 7) & 7) + 0.5) / 8;
    const lightness = (packed & 127) / 128;
    const channel = (offset) => {
        const k = (offset + hue * 12) % 12;
        return lightness - saturation * Math.min(lightness, 1 - lightness) *
            Math.max(-1, Math.min(k - 3, 9 - k, 1));
    };
    const color = [channel(0), channel(8), channel(4)];
    palette.set(packed, color);
    return color;
}

export function clampModelLight(light) {
    return Math.max(2, Math.min(126, Math.floor(light)));
}

export function adjustHslLight(packed, light) {
    return (packed & 0xff80) | clampModelLight(((packed & 127) * light) >> 7);
}

const HUE_OFFSET = 0.0078125;
const SATURATION_OFFSET = 0.0625;
export function buildPalette(brightness, var2, var3) {
    return fillPalette(new Int32Array(65536), brightness, var2, var3);
}
function fillPalette(palette, brightness, var2, var3) {
    let paletteIndex = var2 * 128;
    for (let var5 = var2; var5 < var3; var5++) {
        const var6 = (var5 >> 3) / 64.0 + HUE_OFFSET;
        const var8 = (var5 & 7) / 8.0 + SATURATION_OFFSET;
        for (let var10 = 0; var10 < 128; var10++) {
            const var11 = var10 / 128.0;
            let var13 = var11;
            let var15 = var11;
            let var17 = var11;
            if (var8 !== 0.0) {
                let var19;
                if (var11 < 0.5) {
                    var19 = var11 * (1.0 + var8);
                } else {
                    var19 = var11 + var8 - var11 * var8;
                }
                const var21 = 2.0 * var11 - var19;
                let var23 = var6 + 0.3333333333333333;
                if (var23 > 1.0) {
                    var23--;
                }
                let var27 = var6 - 0.3333333333333333;
                if (var27 < 0.0) {
                    var27++;
                }
                if (6.0 * var23 < 1.0) {
                    var13 = var21 + (var19 - var21) * 6.0 * var23;
                } else if (2.0 * var23 < 1.0) {
                    var13 = var19;
                } else if (3.0 * var23 < 2.0) {
                    var13 = var21 + (var19 - var21) * (0.6666666666666666 - var23) * 6.0;
                } else {
                    var13 = var21;
                }
                if (6.0 * var6 < 1.0) {
                    var15 = var21 + (var19 - var21) * 6.0 * var6;
                } else if (2.0 * var6 < 1.0) {
                    var15 = var19;
                } else if (3.0 * var6 < 2.0) {
                    var15 = var21 + (var19 - var21) * (0.6666666666666666 - var6) * 6.0;
                } else {
                    var15 = var21;
                }
                if (6.0 * var27 < 1.0) {
                    var17 = var21 + (var19 - var21) * 6.0 * var27;
                } else if (2.0 * var27 < 1.0) {
                    var17 = var19;
                } else if (3.0 * var27 < 2.0) {
                    var17 = var21 + (var19 - var21) * (0.6666666666666666 - var27) * 6.0;
                } else {
                    var17 = var21;
                }
            }
            const r = var13 * 256.0 | 0;
            const g = var15 * 256.0 | 0;
            const b = var17 * 256.0 | 0;
            let rgb = (r << 16) + (g << 8) + b;
            rgb = brightenRgb(rgb, brightness);
            if (rgb === 0) {
                rgb = 1;
            }
            palette[paletteIndex++] = rgb;
        }
    }
    return palette;
}
export function brightenRgb(rgb, brightness) {
    let r = (rgb >> 16) / 256.0;
    let g = (rgb >> 8 & 255) / 256.0;
    let b = (rgb & 255) / 256.0;
    r = Math.pow(r, brightness);
    g = Math.pow(g, brightness);
    b = Math.pow(b, brightness);
    const newR = r * 256.0 | 0;
    const newG = g * 256.0 | 0;
    const newB = b * 256.0 | 0;
    return newR << 16 | newG << 8 | newB;
}

// TSPS refills the shared software palette in place as brightness changes.
let paletteGamma = 0.8;
let paletteRevision = 0;
export const HSL_RGB_MAP = buildPalette(paletteGamma, 0, 512);

export function setPaletteBrightness(gamma) {
    if (!Number.isFinite(gamma) || gamma <= 0 || gamma === paletteGamma) return false;
    fillPalette(HSL_RGB_MAP, gamma, 0, 512);
    paletteGamma = gamma;
    paletteRevision++;
    return true;
}

export function getPaletteBrightness() { return paletteGamma; }
export function getPaletteRevision() { return paletteRevision; }
