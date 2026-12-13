// Group adjacent equal spans, as in TSPS's widget draw rules.
export function spriteMaskRows(xStarts, xWidths) {
    const rows = [];
    const count = Math.min(xStarts.length, xWidths.length);
    for (let y = 0; y < count; y++) {
        const x = xStarts[y] | 0, w = xWidths[y] | 0;
        if (w <= 0) continue;
        const last = rows.at(-1);
        if (last && last.x === x && last.w === w && last.y + last.h === y) last.h++;
        else rows.push({x, y, w, h: 1});
    }
    return rows;
}
