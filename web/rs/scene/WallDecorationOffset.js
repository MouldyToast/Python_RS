// Placement rules from TSPS rs/scene/WallDecorationOffset.
const CARDINAL_DISPLACEMENT = [[1, 0], [0, -1], [-1, 0], [0, 1]];
const DIAGONAL_DISPLACEMENT = [[1, -1], [-1, -1], [-1, 1], [1, 1]];

export function wallDecorationOffset(type, rotation, wallDisplacement) {
    if (type === 5) return CARDINAL_DISPLACEMENT[rotation].map(axis => axis * wallDisplacement);
    if (type === 6 || type === 8) {
        return DIAGONAL_DISPLACEMENT[rotation].map(axis => axis * Math.trunc(wallDisplacement / 2));
    }
    return [0, 0];
}

export function wallDecorationNudge(type, rotation) {
    return type === 4 || type === 5 ? CARDINAL_DISPLACEMENT[rotation] : [0, 0];
}

export function embeddedWallDecorationShift(type, rotation, wall) {
    if (type < 6 || type > 8 || wall?.rotation !== ((rotation + 2) & 3)) return [0, 0];
    return wallDecorationOffset(6, wall.rotation, wall.displacement);
}
