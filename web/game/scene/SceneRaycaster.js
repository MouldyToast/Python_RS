// Scenery branch of TSPS SceneRaycaster.ts.
// Scene geometry is already rotated, contoured and placed in square space.
import { rayIntersectsBox } from "../math/Raycast.js";
import { InteractType } from "../../render/InteractType.js";
import { sampleLocVertexHeight } from "./BridgeHeightSampler.js";

const MAP_TILE_SPAN = 64;
const HALF_SQUARE = MAP_TILE_SPAN / 2;
const LOC_SEARCH_RANGE = 6;

function mouseFrame(ray, focalPx) {
    const [ox, oy, oz] = ray.eye;
    const [dx, dy, dz] = ray.direction;
    const horizontal = Math.hypot(dx, dz);
    const rx = horizontal > 1e-6 ? -dz / horizontal : 1;
    const rz = horizontal > 1e-6 ? dx / horizontal : 0;
    return {ox, oy, oz, dx, dy, dz, rx, rz,
        ux: -rz * dy, uy: rz * dx - rx * dz, uz: rx * dy, pad: 5 / focalPx};
}

function projectToMouseFrame(frame, vertices, start, count, out) {
    const {ox, oy, oz, dx, dy, dz, rx, rz, ux, uy, uz} = frame;
    for (let i = 0; i < count; i += 3) {
        const x = vertices[start + i] - ox;
        const y = vertices[start + i + 1] - oy;
        const z = vertices[start + i + 2] - oz;
        const depth = x * dx + y * dy + z * dz;
        out[i] = (x * rx + z * rz) / depth;
        out[i + 1] = (x * ux + y * uy + z * uz) / depth;
        out[i + 2] = depth;
    }
}

function paddedFaceDepth(projected, pad, a) {
    const ax = projected[a], ay = projected[a + 1], az = projected[a + 2];
    const bx = projected[a + 3], by = projected[a + 4], bz = projected[a + 5];
    const cx = projected[a + 6], cy = projected[a + 7], cz = projected[a + 8];
    if (az <= 0 || bz <= 0 || cz <= 0 ||
        Math.min(ax, bx, cx) > pad || Math.max(ax, bx, cx) < -pad ||
        Math.min(ay, by, cy) > pad || Math.max(ay, by, cy) < -pad) return;
    return (az + bz + cz) / 3;
}

export class SceneRaycaster {
    projected = new Float32Array(0);
    animatedLocMeshes = new WeakMap();

    constructor(mapManager) {
        this.mapManager = mapManager;
    }

    raycast(ray, {focalPx, maxHits = Infinity}) {
        const length = Math.hypot(...ray.direction);
        if (!length) return [];
        const direction = ray.direction.map(value => value / length);
        const hits = [];
        const {visibleMaps, visibleMapCount} = this.mapManager;
        for (let i = 0; i < visibleMapCount; i++) {
            const square = visibleMaps[i];
            if (!square.locPickTiles?.size && !square.animatedLocTiles?.size) continue;
            const local = {
                eye: [ray.eye[0] - square.getRenderBaseTileX() - HALF_SQUARE, ray.eye[1],
                    ray.eye[2] - square.getRenderBaseTileY() - HALF_SQUARE],
                direction, near: ray.near * length, far: ray.far * length,
            };
            const box = rayIntersectsBox(local, [-HALF_SQUARE, -1000, -HALF_SQUARE], [HALF_SQUARE, 1000, HALF_SQUARE]);
            if (box) this.traverseMapTiles(square, local, box, mouseFrame(local, focalPx), hits);
        }
        hits.sort((a, b) => a.t - b.t);
        if (hits.length > maxHits) hits.length = maxHits;
        return hits;
    }

    traverseMapTiles(square, ray, {tMin, tMax}, frame, hits) {
        const clampTile = value => Math.min(MAP_TILE_SPAN - 1, Math.max(0, Math.floor(value)));
        const x0 = HALF_SQUARE + ray.eye[0] + tMin * ray.direction[0];
        const z0 = HALF_SQUARE + ray.eye[2] + tMin * ray.direction[2];
        const dx = (tMax - tMin) * ray.direction[0], dz = (tMax - tMin) * ray.direction[2];
        let x = clampTile(x0), z = clampTile(z0);
        const endX = clampTile(x0 + dx), endZ = clampTile(z0 + dz);
        const stepX = dx > 0 ? 1 : -1, stepZ = dz > 0 ? 1 : -1;
        const deltaX = dx ? Math.abs(1 / dx) : Infinity;
        const deltaZ = dz ? Math.abs(1 / dz) : Infinity;
        let nextX = dx ? (stepX > 0 ? x + 1 - x0 : x0 - x) * deltaX : Infinity;
        let nextZ = dz ? (stepZ > 0 ? z + 1 - z0 : z0 - z) * deltaZ : Infinity;
        const visited = new Uint8Array(MAP_TILE_SPAN * MAP_TILE_SPAN);
        for (let step = 0; step <= MAP_TILE_SPAN * 2 + 2; step++) {
            this.collectTileHits(square, ray, frame, x, z, visited, hits);
            if (x === endX && z === endZ) break;
            if (nextX < nextZ) {
                x += stepX;
                nextX += deltaX;
            } else {
                z += stepZ;
                nextZ += deltaZ;
            }
            if (x < 0 || x >= MAP_TILE_SPAN || z < 0 || z >= MAP_TILE_SPAN) break;
        }
    }

    collectTileHits(square, ray, frame, x, z, visited, hits) {
        for (let anchorX = Math.max(0, x - LOC_SEARCH_RANGE); anchorX <= Math.min(63, x + LOC_SEARCH_RANGE); anchorX++) {
            for (let anchorZ = Math.max(0, z - LOC_SEARCH_RANGE); anchorZ <= Math.min(63, z + LOC_SEARCH_RANGE); anchorZ++) {
                const index = anchorX * MAP_TILE_SPAN + anchorZ;
                if (visited[index]) continue;
                visited[index] = 1;
                for (const loc of square.locPickTiles?.get(index) ?? []) {
                    this.collectLocHit(square, loc, square.locPickVertices, ray, frame, hits);
                }
                for (const track of square.animatedLocTiles?.get(index) ?? []) {
                    if (!rayIntersectsBox(ray, track.bounds.min, track.bounds.max)) continue;
                    const mesh = this.getLocModelMesh(square, track);
                    if (mesh) this.collectLocHit(square, mesh, mesh.vertices, ray, frame, hits);
                }
            }
        }
    }

    collectLocHit(square, loc, vertices, ray, frame, hits) {
        const t = this.intersectLocModel(vertices, loc, ray, frame);
        if (t === undefined) return;
        hits.push({t, interactType: InteractType.LOC, interactId: loc.id, name: loc.name,
            tileX: square.getRenderBaseTileX() + loc.x, tileY: square.getRenderBaseTileY() + loc.z,
            locLevel: loc.level, locTypeRot: loc.shape | (loc.rotation << 6)});
    }

    getLocModelMesh(square, track) {
        // TSPS uses the displayed legacy frame and the first frame for a skeletal sequence.
        // Before the first draw the animation starts at frame zero; a finished sequence uses rest.
        const {vertices: modelVertices, indices} = track.pickGeometry;
        const displayed = track.skeletal ? 0 : (track.frame ?? 0);
        const frame = track.frame === -1 ? (indices ? track.frames.length - 1 : track.baseFrame)
            : (track.poseIndices?.[displayed] ?? displayed);
        const ranges = track.frames[frame];
        if (!ranges) return;
        const cached = this.animatedLocMeshes.get(track);
        if (cached?.frame === frame) return cached;

        const vertices = new Float32Array((ranges[0][1] + ranges[1][1]) * 3);
        const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
        const [dx, dy, dz] = track.offset;
        let end = 0;
        for (const [first, count] of ranges) {
            const start = indices ? first / Uint32Array.BYTES_PER_ELEMENT : first;
            for (let i = start; i < start + count; i++) {
                const word = indices ? indices[i] * 3 : i * 9;
                const x = dx + (indices
                    ? ((modelVertices[word] >>> 17) - 16384) / 128 - HALF_SQUARE : modelVertices[word]);
                let y = dy + (indices
                    ? ((modelVertices[word + 1] & 32767) - 16384) / 128 - 1.5 : modelVertices[word + 1]);
                const z = dz + (indices
                    ? ((modelVertices[word + 2] >>> 17) - 16384) / 128 - HALF_SQUARE : modelVertices[word + 2]);
                if (track.groundPlane !== undefined) {
                    y += sampleLocVertexHeight(square.heightMapTextureData, track.groundPlane,
                        x + HALF_SQUARE, z + HALF_SQUARE);
                }
                vertices[end] = x;
                vertices[end + 1] = y;
                vertices[end + 2] = z;
                for (let axis = 0; axis < 3; axis++) {
                    const value = vertices[end + axis];
                    min[axis] = Math.min(min[axis], value);
                    max[axis] = Math.max(max[axis], value);
                }
                end += 3;
            }
        }
        const mesh = {...track.pickLoc, frame, vertices, start: 0, count: vertices.length, min, max};
        this.animatedLocMeshes.set(track, mesh);
        return mesh;
    }

    intersectLocModel(vertices, loc, ray, frame) {
        if (!loc.count || !rayIntersectsBox(ray, loc.min, loc.max)) return;
        const {start, count} = loc;
        if (this.projected.length < count) this.projected = new Float32Array(count);
        projectToMouseFrame(frame, vertices, start, count, this.projected);
        let best = ray.far;
        for (let face = 0; face < count; face += 9) {
            const depth = paddedFaceDepth(this.projected, frame.pad, face);
            if (depth !== undefined && depth < best) best = depth;
        }
        return best < ray.far ? best : undefined;
    }
}
