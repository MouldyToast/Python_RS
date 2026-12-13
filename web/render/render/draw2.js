import { getPerformancePolicy } from "../../game/performance/PerformancePolicy.js";
import { roofRangeVisible } from "../RoofCutaway.js";
import { sceneryRangeVisible, useLodRange } from "../SceneryVisibility.js";

export function resolveEffectiveRenderDistanceTiles(host) {
    const policy = getPerformancePolicy();
    const base = Math.max(25, Math.min(90, host.osrsClient.renderDistance | 0));
    if (policy.explicitDrawDistance !== null) {
        return Math.max(25, Math.min(90, policy.explicitDrawDistance | 0));
    }
    return Math.min(base, policy.drawDistanceCap);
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
export function drawTerrain(gl, square, point, distance, inFrustum, lodDistance = distance, roofPlaneLimit = 3, roofMask) {
    let offset = 0, elements = 0, batchKey;
    for (let i = 0; i < square.drawRanges.length; i++) {
        const full = square.drawRanges[i];
        const range = square.drawRangesLod && useLodRange(full, square, point, lodDistance)
            ? square.drawRangesLod[i] : full;
        if (!roofRangeVisible(range, range.planeCullLevel ?? 0, roofPlaneLimit, roofMask) ||
            !sceneryRangeVisible(range, square, point, distance, inFrustum)) continue;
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

// Resident animated locs already have their own draw. Keep the gaps in the
// static pass when combining consecutive visible placements.
export function filterSceneryRanges(geometry, visible, select = range => range, batch, culling, drawNative) {
    const commands = culling && geometry.sceneryDrawRanges;
    const ranges = commands?.ungrouped ?? geometry.sceneryRanges;
    const visibility = batch?.(ranges) ?? 0;
    const result = [];
    const append = ({start, count}) => {
        const last = result.at(-1);
        if (last && last[0] + last[1] === start) last[1] += count;
        else result.push([start, count]);
    };
    if (commands) drawWithRoofPlaneFilter(commands, false, visible, batch, culling, append,
        drawNative && (ranges => drawNative(ranges.map(range => range.native))));
    if (visibility < 0) return result;
    let span = 0;
    for (const range of ranges) {
        while (span < geometry.opaqueRanges.length) {
            const [start, count] = geometry.opaqueRanges[span];
            if (range.start < start + count) break;
            span++;
        }
        if (span === geometry.opaqueRanges.length) break;
        if (range.start < geometry.opaqueRanges[span][0] || (!visibility && !visible(range)) || !roofRangeVisible(range, range.planeCullLevel ?? 0,
            culling?.roofPlaneLimit ?? 3, culling?.roofMask)) continue;
        const selected = select(range);
        if (selected.count) append(selected);
    }
    return result;
}

// TSPS filters full and distant commands independently. A command accepted
// here submits all of its spans, even when an individual span crosses the cutoff.
function drawWithRoofPlaneFilter(commands, alpha, visible, batch, {map, point, lodDistance, moving, roofPlaneLimit = 3, roofMask}, append, drawNative) {
    function drawTier(ranges, lod) {
        const visibility = batch?.(ranges) ?? 0;
        if (visibility < 0) return;
        const nativeRanges = [];
        for (const range of ranges) {
            if (!moving && useLodRange(range, map, point, lodDistance) !== lod) continue;
            if (!roofRangeVisible(range, range.planeCullLevel ?? 0, roofPlaneLimit, roofMask) ||
                (!visibility && !visible(range))) continue;
            if (range.native && drawNative) nativeRanges.push(range);
            else for (const span of range.spans) append(lod && span.lod ? span.lod : span, span);
        }
        if (nativeRanges.length) drawNative(nativeRanges);
    }
    if (alpha && !moving) drawTier(commands.lod, true);
    drawTier(commands.full, false);
    if (!alpha && !moving) drawTier(commands.lod, true);
}

export function addLocAlphaDraws(geometry, matrix, offsetX, offsetZ, draws, visible, select, batch, culling, drawNative) {
    const append = ({start, count}, {center: [cx, cy, cz]}) => {
        const depth = matrix[3] * (offsetX + cx) + matrix[7] * cy + matrix[11] * (offsetZ + cz);
        draws.push({buffer: geometry.buffer, offsetX, offsetZ, depth, start: geometry.opaqueEnd + start, count});
    };
    const commands = culling && geometry.sceneryDrawRangesAlpha;
    if (commands) drawWithRoofPlaneFilter(commands, true, visible, batch, culling, append, drawNative && (ranges => {
        for (const range of ranges) {
            const [x, y, z] = range.bounds.min.map((value, axis) => (value + range.bounds.max[axis]) / 2);
            const depth = matrix[3] * (offsetX + x) + matrix[7] * y + matrix[11] * (offsetZ + z);
            draws.push({depth, drawNative, nativeCommand: range.native});
        }
    }));
    const ranges = commands?.ungrouped ?? geometry.translucentLocations;
    const visibility = batch(ranges);
    if (visibility < 0) return;
    for (const range of ranges) {
        if (geometry.animatedAlphaStarts?.has(range.start) ||
            !roofRangeVisible(range, range.planeCullLevel ?? 0, culling?.roofPlaneLimit ?? 3, culling?.roofMask) ||
            (!visibility && !visible(range))) continue;
        const selected = select(range);
        if (selected.count) append(selected, range);
    }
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
