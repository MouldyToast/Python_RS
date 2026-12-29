// Static OSRS scenery uses full-ground, weighted-ground and upper-plane contours.
export class Model {
    static copyAnimated(model, fractional = false) {
        const copy = values => fractional ? Float32Array.from(values) : values.slice();
        return Object.assign(new Model(), model, {
            verticesX: copy(model.verticesX), verticesY: copy(model.verticesY), verticesZ: copy(model.verticesZ),
        });
    }

    getXZRadius() {
        let radiusSquared = 0;
        for (let i = 0; i < this.usedVertexCount; i++) {
            const x = this.verticesX[i], z = this.verticesZ[i];
            radiusSquared = Math.max(radiusSquared, x * x + z * z);
        }
        return Math.trunc(Math.sqrt(radiusSquared) + 0.99);
    }

    rotate(angle) {
        const sin = Math.trunc(65536 * Math.sin(angle * Math.PI / 1024));
        const cos = Math.trunc(65536 * Math.cos(angle * Math.PI / 1024));

        const fractional = this.verticesX instanceof Float32Array;
        for (let i = 0; i < this.verticesCount; i++) {
            const x = sin * this.verticesZ[i] + cos * this.verticesX[i];
            const z = cos * this.verticesZ[i] - sin * this.verticesX[i];
            this.verticesX[i] = fractional ? x / 65536 : x >> 16;
            this.verticesZ[i] = fractional ? z / 65536 : z >> 16;
        }

        this.invalidate?.();
    }

    contourGround(type, param, heightMap, heightMapAbove, sceneX, sceneHeight, sceneZ) {
        const map = type === 4 ? heightMapAbove : heightMap;
        if (!map || !this.usedVertexCount) return this;
        let minX = Infinity, maxX = -Infinity, minZ = Infinity, maxZ = -Infinity;
        let minY = Infinity, maxY = -Infinity;
        for (let i = 0; i < this.usedVertexCount; i++) {
            minX = Math.min(minX, this.verticesX[i]);
            maxX = Math.max(maxX, this.verticesX[i]);
            minZ = Math.min(minZ, this.verticesZ[i]);
            maxZ = Math.max(maxZ, this.verticesZ[i]);
            minY = Math.min(minY, this.verticesY[i]);
            maxY = Math.max(maxY, this.verticesY[i]);
        }
        const x0 = sceneX + minX, x1 = sceneX + maxX;
        const z0 = sceneZ + minZ, z1 = sceneZ + maxZ;
        if (x0 < 0 || z0 < 0 || ((x1 + 128) >> 7) >= map.length ||
            ((z1 + 128) >> 7) >= map[0].length) return this;
        const left = x0 >> 7, right = (x1 + 127) >> 7;
        const bottom = z0 >> 7, top = (z1 + 127) >> 7;
        if (type !== 4 && map[left][bottom] === sceneHeight && map[right][bottom] === sceneHeight &&
            map[left][top] === sceneHeight && map[right][top] === sceneHeight) return this;

        const model = Object.assign(Object.create(Object.getPrototypeOf(this)), this);
        const ys = model.contourVerticesY = this.verticesY instanceof Float32Array
            ? new Float32Array(this.verticesCount) : new Int32Array(this.verticesCount);
        const lit = !!this.faceColors1;
        const divisor = lit ? minY : Math.min(minY, 0);
        const count = type === 4 ? this.usedVertexCount : this.verticesCount;
        for (let i = 0; i < count; i++) {
            const y = this.verticesY[i];
            const ratio = type === 2 ? ((y << 16) / divisor) | 0 : 0;
            if (type === 2 && ratio >= param) {
                ys[i] = y;
                continue;
            }
            const x = this.verticesX[i] + sceneX, z = this.verticesZ[i] + sceneZ;
            const tx = x >> 7, tz = z >> 7;
            if (tx < 0 || tz < 0 || tx + 1 >= map.length || tz + 1 >= map[0].length) {
                if (lit && type === 1) ys[i] = y;
                continue;
            }
            const rx = x & 127, rz = z & 127;
            const a = (map[tx][tz] * (128 - rx) + map[tx + 1][tz] * rx) >> 7;
            const b = (map[tx][tz + 1] * (128 - rx) + map[tx + 1][tz + 1] * rx) >> 7;
            const delta = ((a * (128 - rz) + b * rz) >> 7) - sceneHeight;
            if (type === 2) ys[i] = y + delta * (param - ratio) / param;
            else if (type === 4) ys[i] = y + delta + maxY - minY;
            else ys[i] = y + delta;
        }
        model.invalidate?.();
        return model;
    }
}
