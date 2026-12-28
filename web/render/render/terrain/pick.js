import { Scene } from "../../../rs/scene/Scene.js";
import { rayIntersectsBox } from "../../../game/math/Raycast.js";
import { mapAreaAt, squareVisibility } from "../../MapAreas.js";
import { roofRangeVisible } from "../../RoofCutaway.js";
import { getWorldEntityAdjustedTerrainRay } from "../worldEntity2.js";

// Read the raw height plane without promoting it a second time at a bridge edge.
export function sampleHeightAtExactPlane(square, worldX, worldZ, plane) {
    const data = square?.heightMapTextureData;
    if (!data?.length) return 0;
    const border = square.size ? 0 : Scene.MAP_SQUARE_BORDER_SIZE;
    const size = square.size ?? Scene.MAP_SQUARE_SIZE + 2 * border;
    const localX = Math.floor((worldX - square.getRenderBaseTileX()) * 128);
    const localZ = Math.floor((worldZ - square.getRenderBaseTileY()) * 128);
    const ix = (localX >> 7) + border, iz = (localZ >> 7) + border;
    if (ix < 0 || iz < 0 || ix + 1 >= size || iz + 1 >= size) return 0;
    const index = (plane * size + iz) * size + ix;
    const u = localX & 127, v = localZ & 127;
    const units = Scene.UNITS_TILE_HEIGHT_BASIS;
    const south = ((data[index] * (128 - u) + data[index + 1] * u) * units) >> 7;
    const north = ((data[index + size] * (128 - u) + data[index + size + 1] * u) * units) >> 7;
    return ((south * (128 - v) + north * v) >> 7) / 128;
}

function intersectTerrainPickTriangle(ray, geometry, i, closest, stride = 9) {
    const [ox, oy, oz] = ray.eye;
    const [dx, dy, dz] = ray.direction;
    const ax = geometry[i], ay = geometry[i + 1], az = geometry[i + 2];
    const b = i + stride, c = b + stride;
    const ux = geometry[b] - ax, uy = geometry[b + 1] - ay, uz = geometry[b + 2] - az;
    const vx = geometry[c] - ax, vy = geometry[c + 1] - ay, vz = geometry[c + 2] - az;
    const px = dy * vz - dz * vy, py = dz * vx - dx * vz, pz = dx * vy - dy * vx;
    const determinant = ux * px + uy * py + uz * pz;
    if (Math.abs(determinant) < 1e-8) return;
    const tx = ox - ax, ty = oy - ay, tz = oz - az;
    const u = (tx * px + ty * py + tz * pz) / determinant;
    if (u < 0 || u > 1) return;
    const qx = ty * uz - tz * uy, qy = tz * ux - tx * uz, qz = tx * uy - ty * ux;
    const v = (dx * qx + dy * qy + dz * qz) / determinant;
    if (v < 0 || u + v > 1) return;
    const depth = (vx * qx + vy * qy + vz * qz) / determinant;
    return depth >= ray.near && depth < closest ? depth : undefined;
}

function pickTerrainColumns(square, ray, closest, roofPlaneLimit, roofMask, area) {
    const span = square.getLocalTileSpan();
    // The packed vertex origin stays 32 tiles from the southwest corner.
    const center = 32;
    const box = rayIntersectsBox({...ray, far: closest}, [-center, -1000, -center], [span - center, 1000, span - center]);
    if (!box) return;
    const {tMin, tMax} = box;
    const entry = Math.min(tMin + 1e-6, tMax);
    const [ox, , oz] = ray.eye;
    const [dx, , dz] = ray.direction;
    const start = (origin, direction) => Math.max(0, Math.min(span - 1,
        Math.floor(origin + direction * entry + center)));
    let x = start(ox, dx), z = start(oz, dz);
    const stepX = Math.sign(dx), stepZ = Math.sign(dz);
    const deltaX = dx ? Math.abs(1 / dx) : Infinity;
    const deltaZ = dz ? Math.abs(1 / dz) : Infinity;
    let nextX = dx ? (x + Number(dx > 0) - center - ox) / dx : Infinity;
    let nextZ = dz ? (z + Number(dz > 0) - center - oz) / dz : Infinity;
    const {terrainPickTileOffsets: offsets, terrainPickTriangles: triangles, terrainPickVertices: vertices,
        terrainPickPlanes: planes, floor} = square;
    let hit;
    while (x >= 0 && x < span && z >= 0 && z < span) {
        const tileIndex = z * span + x;
        const tile = [x, z];
        const end = area === undefined || mapAreaAt(square.getRenderBaseTileX() + x, square.getRenderBaseTileY() + z) === area
            ? offsets[tileIndex + 1] : offsets[tileIndex];
        for (let i = offsets[tileIndex]; i < end; i++) {
            const packed = vertices ? planes[i] : triangles[i] & 15;
            if (!roofRangeVisible({roofTile: tile}, packed >> 2, roofPlaneLimit, roofMask)) continue;
            const depth = vertices ? intersectTerrainPickTriangle(ray, vertices, i * 9, closest, 3) :
                intersectTerrainPickTriangle(ray, floor, (triangles[i] >>> 4) * 27, closest);
            if (depth === undefined) continue;
            closest = depth;
            hit = {tile, plane: packed & 3, depth};
        }
        if (Math.min(nextX, nextZ) > Math.min(tMax, closest)) break;
        const crossX = nextX <= nextZ, crossZ = nextZ <= nextX;
        if (crossX) {
            x += stepX;
            nextX += deltaX;
        }
        if (crossZ) {
            z += stepZ;
            nextZ += deltaZ;
        }
    }
    return hit;
}

function pickTile(square, ray, closest, roofPlaneLimit, roofMask, area) {
    const geometry = square.floor;
    // Terrain vertices occupy [-32, 32] on both horizontal axes.
    let enter = ray.near, exit = closest;
    for (const axis of [0, 2]) {
        const origin = ray.eye[axis], direction = ray.direction[axis];
        if (direction === 0) {
            if (origin < -32 || origin > 32) return undefined;
            continue;
        }
        const a = (-32 - origin) / direction, b = (32 - origin) / direction;
        enter = Math.max(enter, Math.min(a, b));
        exit = Math.min(exit, Math.max(a, b));
        if (enter > exit) return undefined;
    }
    let hit;
    for (const range of square.drawRanges) {
        if (!roofRangeVisible(range, range.planeCullLevel ?? 0, roofPlaneLimit, roofMask)) continue;
        if (range.bounds && !rayIntersectsBox({...ray, far: closest}, range.bounds.min, range.bounds.max)) continue;
        const start = (range.offset / 4) * 9;
        const end = start + range.elements * 9;
        for (let i = start; i < end; i += 27) {
            const depth = intersectTerrainPickTriangle(ray, geometry, i, closest);
            if (depth === undefined) continue;
            const ax = geometry[i], az = geometry[i + 2];
            const ux = geometry[i + 9] - ax, uz = geometry[i + 11] - az;
            const vx = geometry[i + 18] - ax, vz = geometry[i + 20] - az;
            const tile = range.roofTile ?? [Math.floor(32 + ax + (ux + vx) / 3), Math.floor(32 + az + (uz + vz) / 3)];
            if (area !== undefined &&
                mapAreaAt(square.getRenderBaseTileX() + tile[0], square.getRenderBaseTileY() + tile[1]) !== area) continue;
            closest = depth;
            hit = {tile, plane: range.batchKey ?? range.planeCullLevel ?? 0};
        }
    }
    return hit && {...hit, depth: closest};
}

export function pickSceneTerrain(host, ray, uncut = false) {
    let closest = ray.far;
    let tile;
    const {visibleMaps, visibleMapCount} = host.mapManager;
    const roofPlaneLimit = uncut ? 3 : host.roofPlaneLimit ?? 3;
    const selectLimit = uncut ? roofPlaneLimit : Math.min(host.getPlayerRawPlane?.() ?? roofPlaneLimit, roofPlaneLimit);
    const area = host.sceneRaycaster?.mapAreaProvider?.();
    const decks = uncut ? [] : host.interactionView?.deckSquares ?? [];
    for (const square of [...visibleMaps.slice(0, visibleMapCount), ...decks]) {
        if (square.farOnly || (uncut && square.interactionPlane >= 0)) continue;
        const visibility = squareVisibility(square, area);
        if (visibility < 0) continue;
        const moving = square.worldViewId !== undefined;
        const effectiveRay = getWorldEntityAdjustedTerrainRay(host, ray, square);
        if (!effectiveRay) continue;
        const baseX = square.getRenderBaseTileX(), baseZ = square.getRenderBaseTileY();
        const [x, y, z] = effectiveRay.eye;
        const localRay = {...effectiveRay, eye: [x - baseX - 32, y, z - baseZ - 32]};
        const pick = square.terrainPickTileOffsets ? pickTerrainColumns : pickTile;
        const hit = pick(square, localRay, closest, moving ? 3 : selectLimit,
            uncut || moving ? undefined : host.roofCutaway?.getMask(square), visibility === 0 ? area : undefined);
        if (!hit) continue;
        closest = hit.depth;
        tile = {tileX: baseX + hit.tile[0], tileY: baseZ + hit.tile[1],
            plane: moving ? square.interactionPlane : hit.plane, t: hit.depth};
        if (moving) tile.worldViewId = square.worldViewId;
    }
    return tile;
}
