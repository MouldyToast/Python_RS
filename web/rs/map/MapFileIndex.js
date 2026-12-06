export function getMapSquareId(mapX, mapY) {
    return (mapX << 8) + mapY;
}

export function getMapIndexFromTile(tile) {
    return Math.floor(tile / 64);
}
