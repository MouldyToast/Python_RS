// TSPS LocModelLoader uses this light in cache space, where Y increases downward.
const LIGHT_X = -50, LIGHT_Y = -10, LIGHT_Z = -50;
const LIGHT_MAGNITUDE = Math.trunc(Math.hypot(LIGHT_X, LIGHT_Y, LIGHT_Z));

export function sceneryModelLights(mesh, points, mirrored, ambient = 0, contrast = 0, shared = false) {
    const base = 64 + ambient;
    const intensity = (LIGHT_MAGNITUDE * (768 + contrast)) >> 8;
    const flatIntensity = intensity + (intensity >> 1);
    const faceLights = new Int32Array(mesh.faces.length / 4);
    const projected = new Float64Array(points.length / 3);
    const counts = new Uint32Array(projected.length);

    for (let i = 0; i < mesh.faces.length; i += 4) {
        const face = i / 4;
        if (mesh.hiddenFaces?.[face]) continue;
        const a = mesh.faces[i + (mirrored ? 2 : 0)] * 3;
        const b = mesh.faces[i + 1] * 3;
        const c = mesh.faces[i + (mirrored ? 0 : 2)] * 3;
        const ux = (points[b] - points[a]) * 128;
        const uy = (points[a + 1] - points[b + 1]) * 128;
        const uz = (points[b + 2] - points[a + 2]) * 128;
        const vx = (points[c] - points[a]) * 128;
        const vy = (points[a + 1] - points[c + 1]) * 128;
        const vz = (points[c + 2] - points[a + 2]) * 128;
        let nx = uy * vz - uz * vy;
        let ny = uz * vx - ux * vz;
        let nz = ux * vy - uy * vx;
        while (Math.max(Math.abs(nx), Math.abs(ny), Math.abs(nz)) > 8192) {
            nx >>= 1;
            ny >>= 1;
            nz >>= 1;
        }

        const length = Math.trunc(Math.hypot(nx, ny, nz)) || 1;
        // With one fixed light vector, summing integer dot products is equivalent
        // to summing normal components and projecting the merged normal once.
        const dot = LIGHT_X * Math.trunc(nx * 256 / length)
            + LIGHT_Y * Math.trunc(ny * 256 / length)
            + LIGHT_Z * Math.trunc(nz * 256 / length);
        if (mesh.flatFaces?.[face]) {
            faceLights[face] = base + (dot / flatIntensity | 0);
        } else {
            for (const offset of [a, b, c]) {
                projected[offset / 3] += dot;
                counts[offset / 3]++;
            }
        }
    }

    return lighting(shared);

    // The fixed-light projection belongs to the transformed model. Only
    // the accumulated contributions from neighbours vary by placement.
    function lighting(shared) {
        const merged = shared ? projected.slice() : projected;
        const mergedCounts = shared ? counts.slice() : counts;
        const vertexLight = vertex => base + (merged[vertex] / (intensity * mergedCounts[vertex]) | 0);
        return {
            counts,
            copy: () => lighting(true),
            faceLights,
            vertexLight,
            add(index, other, otherIndex) {
                merged[index] += other.projected[otherIndex];
                mergedCounts[index] += other.counts[otherIndex];
            },
            projected,
            light(face, vertex) {
                if (mesh.flatFaces?.[face]) return faceLights[face];
                return vertexLight(vertex);
            },
        };
    }
}
