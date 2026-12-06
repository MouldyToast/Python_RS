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
