export function getMapSquareId(mapX, mapY) {
    return (mapX << 8) + mapY;
}

export function getMapPlaneId(mapX, mapY, plane) {
    const level = Math.max(0, Math.min(3, plane | 0));
    return (level << 16) + getMapSquareId(mapX, mapY);
}

export function getMapIndexFromTile(tile) {
    return Math.floor(tile / 64);
}

// Revision 243 packs terrain file 0 and locations file 1 into an unnamed region archive.
export class Dat2MapIndex {
    constructor(groups) {
        this.groups = groups;
    }

    getTerrainArchiveId(mapX, mapY) {
        if (mapX < 0 || mapX > 255 || mapY < 0 || mapY > 255) return -1;
        const id = getMapSquareId(mapX, mapY);
        return this.groups[id]?.includes(0) ? id : -1;
    }
}
