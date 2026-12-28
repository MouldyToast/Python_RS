import { getPerformancePolicy } from "../../game/performance/PerformancePolicy.js";
import { roofRangeVisible } from "../RoofCutaway.js";
import { sceneryRangeInArea, sceneryRangeVisible, useLodRange } from "../SceneryVisibility.js";

export function resolveEffectiveRenderDistanceTiles(host) {
    const policy = getPerformancePolicy();
    const base = Math.max(25, Math.min(90, host.osrsClient.renderDistance | 0));
    if (policy.explicitDrawDistance !== null) {
        return Math.max(25, Math.min(90, policy.explicitDrawDistance | 0));
    }
    return Math.min(base, policy.drawDistanceCap);
}

export function getMapZoneDistanceFromPoint(map, tileX, tileZ) {
    const originX = map.baseWorldX ?? map.baseX ?? map.x ?? map[0] * 64;
    const originZ = map.baseWorldY ?? map.baseZ ?? map.z ?? map[1] * 64;
    const x = (tileX >> 3) - (originX >> 3);
    const z = (tileZ >> 3) - (originZ >> 3);
    const last = ((map.size ?? 64) >> 3) - 1;
    return Math.max(0, -x, x - last, -z, z - last);
}

export function isMapWithinRenderDistance(map, tileX, tileZ, renderDistanceTiles, renderDistancePadTiles = 0) {
    const zones = Math.max(0, Math.ceil((renderDistanceTiles + renderDistancePadTiles) / 8));
    return getMapZoneDistanceFromPoint(map, tileX, tileZ) <= zones;
}

// Coalesce adjacent visible terrain ranges with the same plane and uniforms.
export function drawTerrain(gl, square, point, distance, inFrustum, lodDistance = distance, roofPlaneLimit = 3, roofMask, area,
    setDepthLayer, activeLevel = 0, covers) {
    let offset = 0, elements = 0, batchKey, drawLevel;
    for (let i = 0; i < square.drawRanges.length; i++) {
        const full = square.drawRanges[i];
        if (area !== undefined && !sceneryRangeInArea(full, square, area)) continue;
        const lod = square.drawRangesLod && useLodRange(full, square, point, lodDistance);
        const range = lod ? square.drawRangesLod[i] : full;
        if (!roofRangeVisible(range, range.planeCullLevel ?? 0, roofPlaneLimit, roofMask) ||
            !sceneryRangeVisible(range, square, point, distance, inFrustum)) continue;
        // A bridge or VIS_BELOW surface can revisit a source plane at a
        // different draw level. TSPS addTerrainCell orders by the latter.
        const level = range.planeCullLevel ?? activeLevel;
        // A loc-only edit can replace a chunk without rebuilding the terrain.
        // If its exact covered tile set changed, keep the original ground.
        const alt = !lod && range.uncovered;
        const draw = alt && covers?.get(alt.chunk)?.key === alt.key ? alt : range;
        if (!draw.elements) continue;
        if (elements && (level !== drawLevel || range.batchKey !== batchKey || draw.offset !== offset + elements * 4)) {
            gl.drawElements(gl.TRIANGLES, elements, gl.UNSIGNED_INT, offset);
            elements = 0;
        }
        if (!elements) {
            offset = draw.offset;
            batchKey = range.batchKey;
            drawLevel = level;
            setDepthLayer?.(level);
        }
        elements += draw.elements;
    }
    if (elements) gl.drawElements(gl.TRIANGLES, elements, gl.UNSIGNED_INT, offset);
}

// Keep each accepted command intact, including instances spanning the cutoff.
function drawWithRoofPlaneFilter(commands, alpha, visible, batch,
    {map, point, lodDistance, moving, roofPlaneLimit = 3, roofMask, area}, animated, append) {
    function drawTier(ranges, lod) {
        const visibility = batch?.(ranges) ?? 0;
        if (visibility < 0) return;
        for (const range of ranges) {
            if (area !== undefined && !sceneryRangeInArea(range, map, area)) continue;
            if (lod === undefined) {
                if (animated?.has(range.start)) continue;
            } else if (!moving && useLodRange(range, map, point, lodDistance) !== lod) continue;
            if (!roofRangeVisible(range, range.planeCullLevel ?? 0, roofPlaneLimit, roofMask) ||
                (!visibility && !visible(range))) continue;
            append(range);
        }
    }
    if (alpha && !moving) drawTier(commands.lod, true);
    drawTier(commands.full, false);
    if (!alpha && !moving) drawTier(commands.lod, true);
    drawTier(commands.ungrouped);
}

export function filterSceneryRanges(geometry, visible, batch, culling) {
    const result = [];
    drawWithRoofPlaneFilter(geometry.sceneryDrawRanges, false, visible, batch, culling,
        geometry.animatedOpaqueStarts, range => result.push(range.native));
    return result;
}

export function addLocAlphaDraws(geometry, matrix, offsetX, offsetZ, draws, visible, batch, culling, drawNative) {
    drawWithRoofPlaneFilter(geometry.sceneryDrawRangesAlpha, true, visible, batch, culling,
        geometry.animatedAlphaStarts, range => {
            const [x, y, z] = range.center ?? range.bounds.min.map((value, axis) => (value + range.bounds.max[axis]) / 2);
            const depth = matrix[3] * (offsetX + x) + matrix[7] * y + matrix[11] * (offsetZ + z);
            draws.push({depth, drawNative, nativeCommand: range.native});
        });
}

export function createSceneryDraw(gl, program, defaultTexture, drawBackend) {
    drawBackend.initIndexed(program);
    const drawIdOffset = gl.getUniformLocation(program, "u_drawIdOffset");
    const offset = gl.getUniformLocation(program, "offset");
    const facing = gl.getUniformLocation(program, "facing");
    gl.uniform1i(gl.getUniformLocation(program, "u_modelInfoTexture"), 4);
    gl.activeTexture(gl.TEXTURE4);
    gl.bindTexture(gl.TEXTURE_2D, defaultTexture);
    gl.activeTexture(gl.TEXTURE0);
    return (layout, texture, offsetX, offsetZ, commands) => {
        gl.activeTexture(gl.TEXTURE4);
        gl.bindTexture(gl.TEXTURE_2D, texture);
        gl.uniform1i(drawIdOffset, 1);
        gl.uniform3f(offset, offsetX, 0, offsetZ);
        gl.uniform2f(facing, 1, 0);
        gl.bindVertexArray(layout);
        drawBackend.drawIndexed(commands);
        gl.uniform1i(drawIdOffset, 0);
        gl.activeTexture(gl.TEXTURE4);
        gl.bindTexture(gl.TEXTURE_2D, defaultTexture);
        gl.activeTexture(gl.TEXTURE0);
    };
}
