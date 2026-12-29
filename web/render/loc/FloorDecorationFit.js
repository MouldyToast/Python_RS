// Adapted from TSPS render/loc/FloorDecorationFit.ts (BSD-2-Clause).
// See web/runelite/LICENSE-TSPS. All positions use cache units, positive Y down.
import { TILE_FACES } from "../../rs/scene/SceneTileModel.js";

// TSPS ground snap range and penetration tolerated by decoration depth ordering.
const FLOOR_RANGE = 4;
const COVERED = 0.25;
const EPSILON = 1e-6;
const ROUNDING = Math.SQRT1_2 + EPSILON;

// Light and packed HSL occupy independent fields.
function blendColor(first, second, third, a, b, c) {
    const light = Math.round((first >> 17) * a + (second >> 17) * b + (third >> 17) * c);
    const hsl = Math.round((first & 0xffff) * a + (second & 0xffff) * b + (third & 0xffff) * c);
    return (light << 17) | hsl;
}

const distance = ([nx, nz, d], x, z) => x * nx + z * nz - d;
const groundY = ({ px, pz, p }, x, z) => x * px + z * pz + p;
const isOver = ({ sides: [a, b, c] }, x, z, margin = EPSILON) =>
    distance(a, x, z) >= -margin && distance(b, x, z) >= -margin && distance(c, x, z) >= -margin;

/** The parts of a convex polygon on the kept side and beyond it, corners in the same order. */
function split(polygon, side) {
    const kept = [], beyond = [];
    let before = distance(side, polygon[0][0], polygon[0][1]);
    for (let i = 0; i < polygon.length; i++) {
        const from = polygon[i], to = polygon[(i + 1) % polygon.length];
        const after = distance(side, to[0], to[1]);
        if (before >= -EPSILON) kept.push(from);
        if (before <= EPSILON) beyond.push(from);
        if ((before > EPSILON && after < -EPSILON) || (before < -EPSILON && after > EPSILON)) {
            const t = before / (before - after);
            const cut = from.map((value, axis) => value + (to[axis] - value) * t);
            kept.push(cut);
            beyond.push(cut);
        }
        before = after;
    }
    return [kept, beyond];
}

// Match SceneBuffer.addTerrainSteps, including inset vertices whose height
// samples differ from their XZ positions. Missing materials leave real holes.
function groundTriangles({corners: [sw, se, ne, nw], shape, rotation, underlay, overlay}, x, z, height) {
    const ground = [];
    for (const face of TILE_FACES[shape + 1][rotation]) {
        if (!(face.overlay ? overlay : underlay)) continue;
        const [a, b, c] = face.corners.map(([u, v], i) => {
            const [s, t] = face.samples[i];
            const y = (sw * (1 - s) + se * s) * (1 - t) + (nw * (1 - s) + ne * s) * t;
            return {x: u * 128 - x, y: y - height, z: v * 128 - z};
        });
        const area = (b.x - a.x) * (c.z - a.z) - (b.z - a.z) * (c.x - a.x);
        if (area === 0) continue;
        const px = ((b.y - a.y) * (c.z - a.z) - (c.y - a.y) * (b.z - a.z)) / area;
        const pz = ((c.y - a.y) * (b.x - a.x) - (b.y - a.y) * (c.x - a.x)) / area;
        const winding = Math.sign(area);
        const side = (from, to) => {
            const length = Math.hypot(to.x - from.x, to.z - from.z) * winding;
            const nx = (from.z - to.z) / length, nz = (to.x - from.x) / length;
            return [nx, nz, from.x * nx + from.z * nz];
        };
        ground.push({ sides: [side(a, b), side(b, c), side(c, a)], px, pz, p: a.y - a.x * px - a.z * pz });
    }
    return ground;
}

/** Cuts a face along the ground's triangles; what lies past the tile's drawn ground stays in the last pieces. */
function cutFace(face, ground) {
    const over = [], triangles = [];
    let past = [face];
    for (const triangle of ground) {
        const outside = [];
        for (let polygon of past) {
            for (const side of triangle.sides) {
                const [kept, beyond] = split(polygon, side);
                // An edge along the side belongs to both parts, without an area of its own beyond it.
                if (beyond.length > 2 && beyond.some((corner) => distance(side, corner[0], corner[1]) < -EPSILON)) outside.push(beyond);
                polygon = kept;
                if (polygon.length < 3) break;
            }
            if (polygon.length < 3) continue;
            over.push(polygon);
            triangles.push(triangle);
        }
        past = outside;
        if (past.length === 0) break;
    }
    return { over, triangles, past };
}

// Rev243 contours at model vertices. A triangle between those vertices
// can cross a fold in the painted ground. Clip only intersecting placements,
// retaining the source for other tiles, animations and collision.
export function fitFloorDecoration(model, x, z, height, tile) {
    if (!tile || (!tile.underlay && !tile.overlay)) return model;
    const { verticesX, verticesY, verticesZ, indices1, indices2, indices3, faceColors1, faceColors2, faceColors3, uvs } = model;
    const heights = model.contourVerticesY ?? verticesY;
    if (tile.corners.every(y => y === height) && !heights.some(y => y > COVERED && y <= FLOOR_RANGE)) return model;
    const ground = groundTriangles(tile, x, z, height);
    if (!ground.length) return model;
    const isFloor = (face) => faceColors3[face] !== -2 &&
        Math.abs(verticesY[indices1[face]]) <= FLOOR_RANGE &&
        Math.abs(verticesY[indices2[face]]) <= FLOOR_RANGE &&
        Math.abs(verticesY[indices3[face]]) <= FLOOR_RANGE;
    // A face with every corner over the planes of all the triangles is over the ground, however it folds.
    const { verticesCount } = model;
    const mayBeUnder = new Uint8Array(verticesCount);
    let anyUnder = false;
    for (const { px, pz, p } of ground) {
        for (let v = 0; v < verticesCount; v++) {
            if (heights[v] <= verticesX[v] * px + verticesZ[v] * pz + p + COVERED) continue;
            mayBeUnder[v] = 1;
            anyUnder = true;
        }
    }
    if (!anyUnder) return model;
    // XZ, placed Y, model Y and barycentric weights for colour and UVs.
    const corner = (v, at) =>
        [verticesX[v], verticesZ[v], heights[v], verticesY[v], Number(at === 0), Number(at === 1), Number(at === 2)];
    const whole = (face) => [corner(indices1[face], 0), corner(indices2[face], 1), corner(indices3[face], 2)];

    /** The ground triangle a face lies wholly over, which needs no cut. */
    const triangleUnder = (face) => {
        const a = indices1[face], b = indices2[face], c = indices3[face];
        for (const triangle of ground) {
            if (isOver(triangle, verticesX[a], verticesZ[a]) && isOver(triangle, verticesX[b], verticesZ[b]) &&
                isOver(triangle, verticesX[c], verticesZ[c])) return triangle;
        }
        return undefined;
    };

    let covered = false;
    for (let face = 0; face < model.faceCount && !covered; face++) {
        if (!mayBeUnder[indices1[face]] && !mayBeUnder[indices2[face]] && !mayBeUnder[indices3[face]]) continue;
        if (!isFloor(face)) continue;
        const { over, triangles } = cutFace(whole(face), ground);
        covered = over.some((polygon, i) => polygon.some(([px, pz, py]) => py > groundY(triangles[i], px, pz) + COVERED));
    }
    if (!covered) return model;

    // Every floor face over a fold is cut, so neighbours keep the corners they share.
    const cut = new Map();
    let faceCount = model.faceCount;
    for (let face = 0; face < model.faceCount; face++) {
        if (!isFloor(face) || triangleUnder(face)) continue;
        const { over, past } = cutFace(whole(face), ground);
        const pieces = past.length ? over.concat(past) : over;
        cut.set(face, pieces);
        faceCount--;
        for (const polygon of pieces) faceCount += polygon.length - 2;
    }

    const addedX = [], addedY = [], addedZ = [], addedHeights = [];
    const added = new Map();
    /** The vertex for a corner. The packed vertices hold whole units, so the ground is met at the rounded place. */
    const vertexFor = ([px, pz, py, modelY]) => {
        const vx = Math.round(px), vz = Math.round(pz), ownY = Math.round(modelY);
        let top = Infinity;
        for (const triangle of ground) if (isOver(triangle, vx, vz, ROUNDING)) top = Math.min(top, groundY(triangle, vx, vz));
        // Keep the model's own layers apart: a face over the model's ground stays that far over it.
        const vy = top === Infinity ? Math.round(py) : Math.floor(Math.min(py, top + Math.min(modelY, 0)) + EPSILON);
        const key = `${vx},${vz},${vy},${ownY}`;
        let index = added.get(key);
        if (index === undefined) {
            added.set(key, index = verticesCount + addedX.length);
            addedX.push(vx);
            addedY.push(ownY);
            addedZ.push(vz);
            addedHeights.push(vy);
        }
        return index;
    };

    // Source vertices the floor faces share are lifted once.
    const fittedVertex = new Int32Array(verticesCount).fill(-1);
    const fit = (v) => fittedVertex[v] >= 0 ? fittedVertex[v] : (fittedVertex[v] = vertexFor(corner(v, 0)));

    const sources = new Int32Array(faceCount);
    const indices = [new Int32Array(faceCount), new Int32Array(faceCount), new Int32Array(faceCount)];
    const colors = [new Int32Array(faceCount), new Int32Array(faceCount), new Int32Array(faceCount)];
    const fittedUvs = uvs && new Float32Array(faceCount * 6);
    let next = 0;
    for (let face = 0; face < model.faceCount; face++) {
        const pieces = cut.get(face);
        if (!pieces) {
            const floor = isFloor(face);
            sources[next] = face;
            indices[0][next] = floor ? fit(indices1[face]) : indices1[face];
            indices[1][next] = floor ? fit(indices2[face]) : indices2[face];
            indices[2][next] = floor ? fit(indices3[face]) : indices3[face];
            colors[0][next] = faceColors1[face];
            colors[1][next] = faceColors2[face];
            colors[2][next] = faceColors3[face];
            if (uvs) for (let i = 0; i < 6; i++) fittedUvs[next * 6 + i] = uvs[face * 6 + i];
            next++;
            continue;
        }
        const faceColors = [faceColors1[face], faceColors2[face], faceColors3[face]];
        const flatShaded = faceColors[2] === -1;
        for (const polygon of pieces) {
            const vertices = polygon.map(vertexFor);
            for (let i = 1; i + 1 < polygon.length; i++) {
                // Rounded to whole units, a sliver can lose a corner.
                if (vertices[0] === vertices[i] || vertices[i] === vertices[i + 1] || vertices[i + 1] === vertices[0]) continue;
                sources[next] = face;
                for (let at = 0; at < 3; at++) {
                    const from = at === 0 ? 0 : i + at - 1;
                    const [,,,, a, b, c] = polygon[from];
                    indices[at][next] = vertices[from];
                    colors[at][next] = flatShaded ? faceColors[at] : blendColor(faceColors[0], faceColors[1], faceColors[2], a, b, c);
                    if (uvs) for (let axis = 0; axis < 2; axis++) {
                        const uv = face * 6 + axis;
                        fittedUvs[next * 6 + at * 2 + axis] = uvs[uv] * a + uvs[uv + 2] * b + uvs[uv + 4] * c;
                    }
                }
                next++;
            }
        }
    }

    const extended = (values, more) => {
        const out = new Int32Array(verticesCount + more.length);
        out.set(values.subarray(0, verticesCount));
        out.set(more, verticesCount);
        return out;
    };
    const bySource = (values) => {
        if (!values) return values;
        const picked = new values.constructor(next);
        for (let face = 0; face < next; face++) picked[face] = values[sources[face]];
        return picked;
    };
    // Everything else is the placement's own model.
    const fitted = Object.assign(Object.create(Object.getPrototypeOf(model)), model);
    fitted.verticesCount = fitted.usedVertexCount = verticesCount + addedX.length;
    fitted.verticesX = extended(verticesX, addedX);
    fitted.verticesZ = extended(verticesZ, addedZ);
    // A contoured model keeps its own heights beside the placed ones, for the copies the shader places.
    fitted.verticesY = extended(verticesY, model.contourVerticesY ? addedY : addedHeights);
    if (model.contourVerticesY) fitted.contourVerticesY = extended(model.contourVerticesY, addedHeights);
    fitted.faceCount = next;
    [fitted.indices1, fitted.indices2, fitted.indices3] = indices.map((values) => values.subarray(0, next));
    [fitted.faceColors1, fitted.faceColors2, fitted.faceColors3] = colors.map((values) => values.subarray(0, next));
    if (fittedUvs) fitted.uvs = fittedUvs.subarray(0, next * 6);
    fitted.faceBias = bySource(model.faceBias);
    fitted.faceColors = bySource(model.faceColors);
    fitted.faceRenderTypes = model.faceRenderTypes && bySource(model.faceRenderTypes);
    fitted.faceRenderPriorities = bySource(model.faceRenderPriorities);
    fitted.faceRenderLayers = model.faceRenderLayers && bySource(model.faceRenderLayers);
    fitted.faceDecalRanks = model.faceDecalRanks && bySource(model.faceDecalRanks);
    fitted.faceAlphas = bySource(model.faceAlphas);
    fitted.textureCoords = bySource(model.textureCoords);
    fitted.faceTextures = model.faceTextures && bySource(model.faceTextures);
    fitted.boundsType = 0;
    return fitted;
}
