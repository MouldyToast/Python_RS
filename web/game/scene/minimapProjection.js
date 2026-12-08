// Inverse of TSPS MinimapRenderer.relativeToScreen, using CSS pixels.
export function createMinimapGeometry(mask, worldX, worldY, angle, zoom) {
    const {x, y, width, height, xStarts, xWidths} = mask;
    const centerX = x + width / 2, centerY = y + height / 2;
    const cos = Math.cos(angle), sin = Math.sin(angle);
    const contains = (px, py) => {
        const row = Math.floor(py - y), col = Math.floor(px - x);
        return row >= 0 && row < height && col >= xStarts[row] && col < xStarts[row] + xWidths[row];
    };
    return {
        centerX, centerY, contains,
        project(dx, dy) {
            return {x: centerX + (dx * cos - dy * sin) * zoom,
                y: centerY + (dx * sin + dy * cos) * zoom};
        },
        tileAt(px, py) {
            if (!contains(px, py)) return;
            const dx = px - centerX, dy = py - centerY;
            return {x: Math.round(worldX + (dx * cos + dy * sin) / (4 * zoom)),
                y: Math.round(worldY - (-dx * sin + dy * cos) / (4 * zoom))};
        },
    };
}
