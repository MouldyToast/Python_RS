// Capture the displayed frame in logical widget pixels. The plugin, sprite
// renderer and mouse handler each round at a different stage.
export function createMinimapGeometry(view, renderer, widget, x, y, state) {
    const {sin16, cos16, yaw} = renderer;
    const zoom = renderer.zoom * 4;
    const scale = zoom / 128;
    const radius = Math.trunc(20 * 128 * 4 / zoom);
    const centerX = x + (widget.width >> 1), centerY = y + (widget.height >> 1);
    const fineX = Math.floor(view.x * 128), fineY = Math.floor(view.z * 128);
    const {baseX, baseY} = state;
    const {level, decks, localFineX, localFineY} = view;
    return {
        centerX, centerY, level, decks,
        // Perspective.localToMinimap tests distance in fine units BEFORE
        // scaling, and shifts the signed screen Y, unlike map dots.
        worldToMinimap(tileX, tileY, deck) {
            if (deck) {
                const root = deck.project(tileX, tileY);
                tileX = root.x;
                tileY = root.z;
            }
            const dx = Math.floor(tileX * 128) - fineX, dy = Math.floor(tileY * 128) - fineY;
            if (dx * dx + dy * dy >= radius * radius) return;
            const east = Math.trunc(dx * scale), north = Math.trunc(dy * scale);
            return [centerX + ((cos16 * east + sin16 * north) >> 16),
                centerY + ((sin16 * east - cos16 * north) >> 16)];
        },
        inScene(tx, ty) {
            return tx >= baseX && ty >= baseY && tx < baseX + 104 && ty < baseY + 104;
        },
        // class204.method6693 uses the alternate sprite mask at widget origin.
        clicks(mask, clip) {
            const cx = x + (mask.width >> 1), cy = y + (mask.height >> 1);
            const contains = (px, py) => px >= clip.x0 && px < clip.x1 && py >= clip.y0 && py < clip.y1 &&
                mask.contains(Math.floor(px - x), Math.floor(py - y));
            function tileAt(px, py) {
                if (!contains(px, py)) return;
                const dx = Math.floor(px - cx), dy = Math.floor(py - cy);
                const east = (cos16 * dx + sin16 * dy) >> 16;
                const south = (cos16 * dy - sin16 * dx) >> 16;
                return {x: (fineX + Math.trunc(Math.fround(east / scale))) >> 7,
                    y: (fineY - Math.trunc(Math.fround(south / scale))) >> 7};
            }
            return {
                centerX: cx, centerY: cy, contains, tileAt,
                headingAt(px, py) {
                    const angle = Math.fround(Math.atan2(Math.floor(py - cy), Math.floor(px - cx)));
                    const direction = Math.round(Math.fround(angle * Math.fround(325.9493)));
                    return ((direction - 512 - (yaw >> 3) + 64) & 2047) >> 7;
                },
                telemetry(px, py, shift) {
                    return {dx: Math.floor(px - cx), dy: Math.floor(py - cy), yaw: yaw >> 3, shift,
                        fineX: localFineX ?? fineX - baseX * 128,
                        fineY: localFineY ?? fineY - baseY * 128};
                },
            };
        },
    };
}
