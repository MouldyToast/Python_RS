// Adapted from TSPS game/scene/minimapProjection.ts. Coordinates here are CSS pixels.
export function createMinimapGeometry(input) {
    const {plane, scale, worldX, worldY, centerX, centerY, contains} = input;
    const inside = (x, y, padding) =>
        contains(x, y) && contains(x - padding, y - padding) && contains(x - padding, y + padding) &&
        contains(x + padding, y - padding) && contains(x + padding, y + padding);
    return {
        drawnAt: input.now ?? performance.now(), plane, scale,
        worldToMinimap(x, y) {
            const relX = (x - worldX) * 4;
            const relY = (worldY - y) * 4;
            if (relX * relX + relY * relY >= 80 * 80) return;
            const point = input.project(relX, relY);
            return [point.x, point.y];
        },
        projectMarker(x, y, padding = 6 * scale) {
            const point = input.project((x - worldX) * 4, (worldY - y) * 4);
            if (!Number.isFinite(point.x) || !Number.isFinite(point.y)) return;
            const dx = point.x - centerX, dy = point.y - centerY;
            const angle = Math.atan2(dy, dx);
            if (inside(point.x, point.y, padding)) return {...point, edge: false, angle};
            if (!inside(centerX, centerY, padding)) return;
            let low = 0, high = 1;
            for (let i = 0; i < 20; i++) {
                const fraction = (low + high) / 2;
                if (inside(centerX + dx * fraction, centerY + dy * fraction, padding)) low = fraction;
                else high = fraction;
            }
            return {x: centerX + dx * low, y: centerY + dy * low, edge: true, angle};
        },
    };
}
