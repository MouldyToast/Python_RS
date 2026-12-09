// CP1252 glyph lookup used by the cache bitmap fonts.
const CP1252 = "€\u0000‚ƒ„…†‡ˆ‰Š‹Œ\u0000Ž\u0000\u0000‘’“”•–—˜™š›œ\u0000žŸ";

export function glyphCode(char) {
    const code = char.codePointAt(0);
    if (code === 160) return 32;
    if (code < 256) return code;
    const extended = CP1252.indexOf(char);
    return extended >= 0 ? extended + 128 : 63;
}
