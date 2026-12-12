import { isMapWithinRenderDistance } from "../draw2.js";

export function isGeometryMapVisible(mapManager, map, cullTile, renderDistance) {
    return mapManager.worldEntityMapIds.has(map.id) ||
        isMapWithinRenderDistance(map, cullTile.x, cullTile.y, renderDistance, 0);
}

// Static opaque scenery shares a vertex layout and uniforms within each square.
export function renderGeometryPass(gl, drawBackend, layout, drawRanges) {
    if (!layout || !drawRanges.length) return;
    gl.bindVertexArray(layout);
    drawBackend.draw(drawRanges);
}
