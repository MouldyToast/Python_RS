import { roofRangeVisible } from "../../RoofCutaway.js";

export function screenToRay(host, mouseX, mouseY) {
    const {canvas, interactionView} = host;
    if (!interactionView) return;
    const {left, top, width, height} = canvas.getBoundingClientRect();
    const x = mouseX - left, y = mouseY - top;
    if (!width || !height || x < 0 || y < 0 || x >= width || y >= height) return;
    const {view, baseX, baseZ} = interactionView;
    const ray = view.ray(2 * x / width - 1, 1 - 2 * y / height);
    const eye = [ray.eye[0] + baseX + 32, ray.eye[1], ray.eye[2] + baseZ + 32];
    return {...ray, eye, focalPx: view.focal * height / 2};
}

function pickTile(square, ray, closest, roofPlaneLimit, roofMask) {
    const geometry = square.floor;
    const [ox, oy, oz] = ray.eye;
    const [dx, dy, dz] = ray.direction;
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
        const start = (range.offset / 4) * 9;
        const end = start + range.elements * 9;
        for (let i = start; i < end; i += 27) {
            const ax = geometry[i], ay = geometry[i + 1], az = geometry[i + 2];
            const ux = geometry[i + 9] - ax, uy = geometry[i + 10] - ay, uz = geometry[i + 11] - az;
            const vx = geometry[i + 18] - ax, vy = geometry[i + 19] - ay, vz = geometry[i + 20] - az;
            const px = dy * vz - dz * vy, py = dz * vx - dx * vz, pz = dx * vy - dy * vx;
            const determinant = ux * px + uy * py + uz * pz;
            if (Math.abs(determinant) < 1e-8) continue;
            const tx = ox - ax, ty = oy - ay, tz = oz - az;
            const u = (tx * px + ty * py + tz * pz) / determinant;
            if (u < 0 || u > 1) continue;
            const qx = ty * uz - tz * uy, qy = tz * ux - tx * uz, qz = tx * uy - ty * ux;
            const v = (dx * qx + dy * qy + dz * qz) / determinant;
            if (v < 0 || u + v > 1) continue;
            const depth = (vx * qx + vy * qy + vz * qz) / determinant;
            if (depth < ray.near || depth >= closest) continue;
            closest = depth;
            hit = [Math.floor(32 + ax + (ux + vx) / 3), Math.floor(32 + az + (uz + vz) / 3)];
        }
    }
    return hit && { tile: hit, depth: closest };
}

export function computeTileAt(host, ray) {
    let closest = ray.far;
    let tile;
    const {visibleMaps, visibleMapCount} = host.mapManager;
    for (let i = 0; i < visibleMapCount; i++) {
        const square = visibleMaps[i];
        const baseX = square.getRenderBaseTileX(), baseZ = square.getRenderBaseTileY();
        const [x, y, z] = ray.eye;
        const localRay = {...ray, eye: [x - baseX - 32, y, z - baseZ - 32]};
        const hit = pickTile(square, localRay, closest, host.roofPlaneLimit ?? 3, host.roofCutaway?.getMask(square));
        if (!hit) continue;
        closest = hit.depth;
        tile = {x: baseX + hit.tile[0], y: baseZ + hit.tile[1], plane: host.getPlayerRawPlane()};
    }
    return tile;
}
