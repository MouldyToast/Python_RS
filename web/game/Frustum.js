export class Frustum {
    planes = Array.from({length: 6}, () => new Float32Array(4));

    setPlanes(matrix) {
        for (let i = 0; i < 6; i++) {
            const plane = this.planes[i], axis = i >> 1, sign = i % 2 ? 1 : -1;
            for (let j = 0; j < 4; j++) plane[j] = matrix[j * 4 + 3] + sign * matrix[j * 4 + axis];
            const length = Math.hypot(plane[0], plane[1], plane[2]);
            if (length) for (let j = 0; j < 4; j++) plane[j] /= length;
        }
    }

    intersectsBox(bounds, offsetX = 0, offsetZ = 0) {
        return this.classifyBox(bounds, offsetX, offsetZ, false) >= 0;
    }

    classifyBox({min, max}, offsetX = 0, offsetZ = 0, contained = true) {
        for (const plane of this.planes) {
            const x = plane[0], y = plane[1], z = plane[2];
            const w = plane[3] + x * offsetX + z * offsetZ;
            if (x * (x > 0 ? max[0] : min[0]) + y * (y > 0 ? max[1] : min[1]) +
                z * (z > 0 ? max[2] : min[2]) + w < 0) return -1;
            if (contained) contained = x * (x > 0 ? min[0] : max[0]) + y * (y > 0 ? min[1] : max[1]) +
                z * (z > 0 ? min[2] : max[2]) + w >= 0;
        }
        return contained ? 1 : 0;
    }
}
