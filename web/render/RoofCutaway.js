/** The first hidden plane for each map-local column. Zero leaves it visible. */
export function roofRangeVisible(range, plane, planeLimit, mask) {
    if (plane > planeLimit) return false;
    if (!mask || plane === 0 || !range.roofTile) return true;
    const [x, y] = range.roofTile;
    if (x < 0 || y < 0 || x >= mask.span || y >= mask.span) return true;
    const hiddenPlane = mask.planes[y * mask.span + x];
    return hiddenPlane === 0 || plane < hiddenPlane;
}

export class RoofCutaway {
    masks = new Map();
    revision = 0;

    getMask(map) {
        return this.masks.get(map);
    }

    update(manager, tiles) {
        if (!tiles?.length && this.masks.size === 0) return;
        const masks = new Map();
        for (const {x, y, plane} of tiles ?? []) {
            const map = manager.getMapForWorldTile(x, y);
            if (!map || map.farOnly) continue;
            const span = map.getLocalTileSpan?.() ?? 64;
            const localX = x - (map.getRenderBaseTileX?.() ?? map.x);
            const localY = y - (map.getRenderBaseTileY?.() ?? map.z);
            if (localX < 0 || localY < 0 || localX >= span || localY >= span) continue;
            let mask = masks.get(map);
            if (!mask) {
                mask = {span, planes: new Uint8Array(span * span)};
                masks.set(map, mask);
            }
            const index = localY * span + localX;
            const firstHiddenPlane = plane + 1;
            const previous = mask.planes[index];
            mask.planes[index] = previous ? Math.min(previous, firstHiddenPlane) : firstHiddenPlane;
        }
        let changed = masks.size !== this.masks.size;
        for (const [map, mask] of masks) {
            const previous = this.masks.get(map);
            if (!previous || mask.span !== previous.span ||
                mask.planes.some((plane, i) => plane !== previous.planes[i])) changed = true;
        }
        if (changed) {
            this.masks = masks;
            this.revision++;
        }
    }
}
