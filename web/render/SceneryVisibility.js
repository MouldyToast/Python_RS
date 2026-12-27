import { mapAreaAt } from "./MapAreas.js";

// TSPS uses the chunk first. Bounds of ungrouped ranges are square-centred here.
export function sceneryRangeInArea({chunk, bounds}, square, area) {
    if (chunk) return mapAreaAt(square.x + chunk[0], square.z + chunk[1]) === area;
    if (!bounds) return true;
    const {min, max} = bounds;
    return mapAreaAt(square.x + 32 + (min[0] + max[0]) / 2,
        square.z + 32 + (min[2] + max[2]) / 2) === area;
}

// Python_RS vertices are centred on the square, 32 tiles from its SW corner.
export function sceneryBoundsVisible(bounds, baseX, baseZ, playerX, playerZ, distance, inFrustum) {
    const {min, max} = bounds;
    const x = playerX - baseX - 32;
    const z = playerZ - baseZ - 32;
    const near = Math.max(min[0] - x, x - max[0], min[2] - z, z - max[2], 0);
    return near <= distance && inFrustum(bounds);
}

export function useLodRange(range, map, point, lodDistance) {
    const x = map.x + range.chunk[0], z = map.z + range.chunk[1];
    const near = Math.max(x - point.x, point.x - x - 8, z - point.y, point.y - z - 8, 0);
    return near > lodDistance;
}

export function sceneryRangeVisible(range, map, point, distance, inFrustum) {
    return !range.bounds || sceneryBoundsVisible(range.bounds, map.x, map.z, point.x, point.y, distance, inFrustum);
}

// Uploads replace the range arrays. Their bounds cover every animation pose.
const cullBounds = new WeakMap();

function sceneryBatchBounds(ranges) {
    const cached = cullBounds.get(ranges);
    if (cached?.length === ranges.length) return cached.bounds;
    const first = ranges[0].bounds;
    let bounds = first && {min: [...first.min], max: [...first.max]};
    for (let i = 1; bounds && i < ranges.length; i++) {
        const next = ranges[i].bounds;
        if (!next) {
            bounds = undefined;
            break;
        }
        for (let axis = 0; axis < 3; axis++) {
            bounds.min[axis] = Math.min(bounds.min[axis], next.min[axis]);
            bounds.max[axis] = Math.max(bounds.max[axis], next.max[axis]);
        }
    }
    cullBounds.set(ranges, {length: ranges.length, bounds});
    return bounds;
}

// Both detail tiers share a range here. Keep per-chunk LOD selection even
// when the whole batch fits inside the camera and the distance cutoff.
export function sceneryBatchVisibility(ranges, map, point, distance, camera, offsetX, offsetZ) {
    if (ranges.length <= 1) return 0;
    const bounds = sceneryBatchBounds(ranges);
    if (!bounds) return 0;
    const {min, max} = bounds;
    const x = point.x - map.x - 32, z = point.y - map.z - 32;
    if (Math.max(min[0] - x, x - max[0], min[2] - z, z - max[2], 0) > distance) return -1;
    const far = Math.max(x - min[0], max[0] - x, z - min[2], max[2] - z);
    const visible = camera.classifyBox(bounds, offsetX, offsetZ);
    return visible === 1 && far > distance ? 0 : visible;
}
