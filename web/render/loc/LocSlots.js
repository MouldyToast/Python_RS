// Adapted from TSPS client/render/loc/LocSlots.ts. See web/runelite/LICENSE-TSPS.
export function matchingLocSlotIds(ids, typeRots, shape, rotation) {
    const matching = [];
    const count = Math.min(ids.length, typeRots.length);
    for (let i = 0; i < count; i++) {
        // Zero is a real loc ID. Tile indices store rotation above six shape bits.
        if (ids[i] >= 0 && (typeRots[i] & 63) === shape && (typeRots[i] >> 6 & 3) === rotation) {
            matching.push(ids[i]);
        }
    }
    return matching;
}

// Revision 243 can delete multiple rotations of the same ID on a tile.
// Preserve the native slot in the key used for deletion and retirement.
export function shapeSlotOverride(overrides, x, y, level, shape, rotation, locId) {
    return overrides.get(`${x},${y},${level},${shape},${rotation},${locId ?? -1}`);
}

export function suppressShapeSlotAt(overrides, x, y, level, shape, rotation, locId) {
    overrides.set(`${x},${y},${level},${shape},${rotation},${locId ?? -1}`,
        {x, y, level, shape, rotation, locId});
}
