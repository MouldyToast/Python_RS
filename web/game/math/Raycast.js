// Slab bounds test from TSPS Raycast.ts, using the WebGL camera's ray.
export function rayIntersectsBox(ray, min, max) {
    let tMin = ray.near, tMax = ray.far;
    for (let axis = 0; axis < 3; axis++) {
        const origin = ray.eye[axis], direction = ray.direction[axis];
        if (!direction) {
            if (origin < min[axis] || origin > max[axis]) return;
            continue;
        }
        const a = (min[axis] - origin) / direction;
        const b = (max[axis] - origin) / direction;
        tMin = Math.max(tMin, Math.min(a, b));
        tMax = Math.min(tMax, Math.max(a, b));
        if (tMax < tMin) return;
    }
    return {tMin, tMax};
}
