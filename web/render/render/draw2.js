import { sceneryRangeVisible, useLodRange } from "../SceneryVisibility.js";

export function resolveEffectiveRenderDistanceTiles(host) {
    return Math.max(25, Math.min(90, host.osrsClient.renderDistance | 0));
}

export function getMapZoneDistanceFromPoint(map, tileX, tileZ) {
    const originX = map.baseWorldX ?? map.x ?? map[0] * 64;
    const originZ = map.baseWorldY ?? map.z ?? map[1] * 64;
    const x = (tileX >> 3) - (originX >> 3);
    const z = (tileZ >> 3) - (originZ >> 3);
    return Math.max(0, -x, x - 7, -z, z - 7);
}

export function isMapWithinRenderDistance(map, tileX, tileZ, renderDistanceTiles, renderDistancePadTiles = 0) {
    const zones = Math.max(0, Math.ceil((renderDistanceTiles + renderDistancePadTiles) / 8));
    return getMapZoneDistanceFromPoint(map, tileX, tileZ) <= zones;
}

// Coalesce adjacent visible terrain ranges with the same plane and uniforms.
export function drawTerrain(gl, square, point, distance, inFrustum, lodDistance = distance) {
    let offset = 0, elements = 0, batchKey;
    for (let i = 0; i < square.drawRanges.length; i++) {
        const full = square.drawRanges[i];
        const range = square.drawRangesLod && useLodRange(full, square, point, lodDistance)
            ? square.drawRangesLod[i] : full;
        if (!sceneryRangeVisible(range, square, point, distance, inFrustum)) continue;
        if (elements && (range.batchKey !== batchKey || range.offset !== offset + elements * 4)) {
            gl.drawElements(gl.TRIANGLES, elements, gl.UNSIGNED_INT, offset);
            elements = 0;
        }
        if (!elements) {
            offset = range.offset;
            batchKey = range.batchKey;
        }
        elements += range.elements;
    }
    if (elements) gl.drawElements(gl.TRIANGLES, elements, gl.UNSIGNED_INT, offset);
}
