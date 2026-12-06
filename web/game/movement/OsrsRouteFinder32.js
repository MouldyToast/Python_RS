// Size-one search from TSPS OsrsRouteFinder32. The order breaks ties between
// equally short routes. Diagonals also check both adjacent cardinal tiles.
const BLOCK_TILE = 0x40000000 | 0x240100;
const WEST = 0x08, EAST = 0x80, SOUTH = 0x02, NORTH = 0x20;
const NEIGHBORS = [
    [-1, 0, WEST], [1, 0, EAST], [0, -1, SOUTH], [0, 1, NORTH],
    [-1, -1, WEST | SOUTH | 0x04], [1, -1, EAST | SOUTH | 0x01],
    [-1, 1, WEST | NORTH | 0x10], [1, 1, EAST | NORTH | 0x40],
];
const GRID_SIZE = 32;
const GRID_HALF = GRID_SIZE / 2;

export function findRouteSize1(from, dest, plane, getCollisionFlagAt) {
    const minX = from.x - GRID_HALF, minZ = from.z - GRID_HALF;
    const index = (x, z) => (z - minZ) * GRID_SIZE + x - minX;
    const flag = (x, z) => getCollisionFlagAt(plane, x, z);
    const queue = [{ x: from.x, z: from.z, depth: 0 }];
    const visited = new Set([index(from.x, from.z)]);
    let closest = queue[0];
    let bestDistance = Infinity;
    for (let i = 0; i < queue.length; i++) {
        const node = queue[i];
        const distance = (dest.x - node.x) ** 2 + (dest.z - node.z) ** 2;
        if (distance === 0) {
            closest = node;
            break;
        }
        // Match the reference's partial-route order: distance to destination,
        // then route length, then X and Z.
        const withinPartialRange = node.depth < 100 &&
            Math.abs(dest.x - node.x) <= 10 && Math.abs(dest.z - node.z) <= 10;
        const earlierTile = node.x < closest.x || (node.x === closest.x && node.z < closest.z);
        const shorterRoute = node.depth < closest.depth || (node.depth === closest.depth && earlierTile);
        if (withinPartialRange && (distance < bestDistance || (distance === bestDistance && shorterRoute))) {
            closest = node;
            bestDistance = distance;
        }
        for (const [dx, dz, mask] of NEIGHBORS) {
            const x = node.x + dx, z = node.z + dz;
            if (x < minX || x >= minX + GRID_SIZE || z < minZ || z >= minZ + GRID_SIZE) continue;
            const key = index(x, z);
            if (visited.has(key) || (flag(x, z) & (BLOCK_TILE | mask))) continue;
            if (dx && dz && ((flag(x, node.z) & (BLOCK_TILE | (dx < 0 ? WEST : EAST))) ||
                (flag(node.x, z) & (BLOCK_TILE | (dz < 0 ? SOUTH : NORTH))))) continue;
            visited.add(key);
            queue.push({ x, z, dx, dz, parent: node, depth: node.depth + 1 });
        }
    }

    // Return the turning points followed by the reached tile.
    const route = [];
    let direction;
    for (let node = closest; node.parent; node = node.parent) {
        if (node.dx !== direction?.dx || node.dz !== direction?.dz) {
            route.push({ x: node.x, z: node.z });
            direction = node;
        }
    }
    return route.reverse().slice(0, 50);
}
