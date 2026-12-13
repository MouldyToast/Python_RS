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
// Convert a root-world ray into the static model space of a moving deck.
// Keep the direction's length so t is comparable with hits in the root world.
export function inverseViewModelRay(ray, view, modelView, originX, originZ) {
    const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
    const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    const a = modelView.subarray(0, 3), b = modelView.subarray(4, 7), c = modelView.subarray(8, 11);
    const rows = [cross(b, c), cross(c, a), cross(a, b)];
    const determinant = dot(a, rows[0]);
    if (Math.abs(determinant) < 1e-8) return;
    const transformVector = (x, y, z) => [
        view[0] * x + view[4] * y + view[8] * z,
        view[1] * x + view[5] * y + view[9] * z,
        view[2] * x + view[6] * y + view[10] * z,
    ];
    const eye = transformVector(ray.eye[0] - originX, ray.eye[1], ray.eye[2] - originZ);
    for (let i = 0; i < 3; i++) eye[i] += view[i + 12] - modelView[i + 12];
    const direction = transformVector(...ray.direction);
    const origin = [originX, 0, originZ];
    return {...ray, eye: rows.map((row, i) => dot(row, eye) / determinant + origin[i]),
        direction: rows.map(row => dot(row, direction) / determinant)};
}
