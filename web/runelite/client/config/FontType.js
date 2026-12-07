// Adapted from TSPS. See web/runelite/LICENSE-TSPS.
export class FontType {
    family;
    size;
    bold;
    static RUNESCAPE = "RuneScape";
    static RUNESCAPE_SMALL = "RuneScape Small";
    static FAMILIES = [
        FontType.RUNESCAPE,
        FontType.RUNESCAPE_SMALL
    ];
    static DEFAULT_SIZE = 16;
    static MIN_SIZE = 1;
    static MAX_SIZE = 64;
    static REGULAR = new FontType(FontType.RUNESCAPE, FontType.DEFAULT_SIZE, false);
    static BOLD = new FontType(FontType.RUNESCAPE, FontType.DEFAULT_SIZE, true);
    static SMALL = new FontType(FontType.RUNESCAPE_SMALL, FontType.DEFAULT_SIZE, false);
    constructor(family, size, bold) {
        this.family = family;
        this.size = size;
        this.bold = bold;
    }
    withFamily(family) {
        return new FontType(family, this.size, this.bold);
    }
    withSize(size) {
        return new FontType(this.family, FontType.clampSize(size), this.bold);
    }
    withBold(bold) {
        return new FontType(this.family, this.size, bold);
    }
    equals(other) {
        return this.family === other.family && this.size === other.size && this.bold === other.bold;
    }
    toString() {
        return JSON.stringify({
            family: this.family,
            size: this.size,
            bold: this.bold
        });
    }
    static clampSize(size) {
        if (!Number.isFinite(size)) return FontType.DEFAULT_SIZE;
        return Math.max(FontType.MIN_SIZE, Math.min(FontType.MAX_SIZE, Math.round(size)));
    }
    static parse(raw, fallback) {
        if (raw === "REGULAR") return FontType.REGULAR;
        if (raw === "BOLD") return FontType.BOLD;
        if (raw === "SMALL") return FontType.SMALL;
        try {
            const json = JSON.parse(raw);
            if (!json || typeof json !== "object") return fallback;
            const family = FontType.FAMILIES.includes(json.family) ? json.family : fallback.family;
            const size = typeof json.size === "number" ? FontType.clampSize(json.size) : fallback.size;
            const bold = typeof json.bold === "boolean" ? json.bold : fallback.bold;
            return new FontType(family, size, bold);
        } catch  {
            return fallback;
        }
    }
}
