function slotKey(x, y, level, shape) {
    return `${x},${y},${level},${shape}`;
}

export function locOverridesBySlot({extraLocs = [], locOverrides = [], locAnimationOverrides = []}, baseX, baseY) {
    const added = new Map();
    const removed = new Map();
    const key = (loc) => slotKey(loc.x - baseX, loc.y - baseY, loc.level, loc.shape);
    for (const loc of extraLocs) added.set(key(loc), loc);
    for (const loc of locOverrides) {
        const slot = key(loc);
        if (!removed.has(slot)) removed.set(slot, []);
        removed.get(slot).push(loc);
    }
    const animations = new Map(locAnimationOverrides.map(loc => [`${key(loc)},${loc.rotation}`, loc]));
    return {added, removed, animations};
}

export function isLocSuppressed({added, removed}, id, x, y, level, shape, rotation, instance = false) {
    const key = slotKey(x, y, level, shape);
    const replacement = added.get(key);
    // A native add can precede the first tile index. Suppress its own slot
    // during that first decode. Template hotspots match every rotation.
    if (replacement && (instance || (replacement.rotation === rotation &&
        (replacement.locId === id || !replacement.replacedIds.length)))) return true;
    return removed.get(key)?.some(loc => loc.rotation === rotation &&
        (loc.locId === undefined || loc.locId === id)) ?? false;
}


export function getLocAnimationOverride({animations}, id, x, y, level, shape, rotation) {
    const record = animations.get(`${slotKey(x, y, level, shape)},${rotation}`);
    if (record && (record.locId === undefined || record.locId === id)) return record.seqId;
}
