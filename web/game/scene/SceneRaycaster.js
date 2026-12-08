// Ordinary scenery branch of TSPS SceneRaycaster.ts.
// Scene geometry is already rotated, contoured and placed in square space.
import { rayIntersectsBox } from "../math/Raycast.js";
import { InteractType } from "../../render/InteractType.js";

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

    raycast(ray, squares, baseX, baseZ, focalPx) {
        const length = Math.hypot(...ray.direction);
        if (!length) return [];
        const direction = ray.direction.map(value => value / length);
        const hits = [];
        for (const square of squares) {
            if (!square.locPickTiles?.size) continue;
            const local = {
                eye: [ray.eye[0] + baseX - square.x, ray.eye[1], ray.eye[2] + baseZ - square.z],
                direction, near: ray.near * length, far: ray.far * length,
            };
            const box = rayIntersectsBox(local, [-HALF_SQUARE, -1000, -HALF_SQUARE], [HALF_SQUARE, 1000, HALF_SQUARE]);
            if (box) this.traverseMapTiles(square, local, box, mouseFrame(local, focalPx), hits);
        }
        return hits.sort((a, b) => a.t - b.t);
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
                for (const loc of square.locPickTiles.get(index) ?? []) {
                    const t = this.intersectLocModel(square.locPickVertices, loc, ray, frame);
                    if (t === undefined) continue;
                    hits.push({t, interactType: InteractType.LOC, interactId: loc.id, name: loc.name,
                        tileX: square.x + anchorX, tileY: square.z + anchorZ,
                        locLevel: loc.level, locTypeRot: loc.shape | (loc.rotation << 6)});
                }
            }
        }
    }

    intersectLocModel(vertices, loc, ray, frame) {
        if (!rayIntersectsBox(ray, loc.min, loc.max)) return;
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
