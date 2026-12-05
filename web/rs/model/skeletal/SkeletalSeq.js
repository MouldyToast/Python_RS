import { getCurveValue } from "./Curve.js";

const FRAME_CACHE_SIZE = 8;

function multiply(left, right) {
    const matrix = new Array(12);
    for (let column = 0; column < 12; column += 3) {
        for (let row = 0; row < 3; row++) {
            matrix[column + row] = left[row] * right[column] + left[3 + row] * right[column + 1] +
                left[6 + row] * right[column + 2] + (column === 9 ? left[9 + row] : 0);
        }
    }
    return matrix;
}

function compose([rx, ry, rz, x, y, z, sx, sy, sz]) {
    const cx = Math.cos(rx), cy = Math.cos(ry), cz = Math.cos(rz);
    const ax = Math.sin(rx), ay = Math.sin(ry), az = Math.sin(rz);
    // TSPS SkeletalSeq applies roll, pitch, yaw, row scaling and translation.
    return [
        (cy * cz + ay * ax * az) * sx, cx * az * sy, (cy * ax * az - ay * cz) * sz,
        (ay * ax * cz - cy * az) * sx, cx * cz * sy, (cy * ax * cz + ay * az) * sz,
        ay * cx * sx, -ax * sy, cy * cx * sz, x, y, z,
    ];
}

export class SkeletalSeq {
    constructor({ baseId, parents, defaults, inverseBind, boneCurves, alphaCurves }) {
        this.baseId = baseId;
        this.parents = parents;
        this.defaults = defaults;
        this.inverseBind = inverseBind;
        this.boneCurves = boneCurves;
        this.alphaCurves = alphaCurves;
        this.frames = new Map();
    }

    frameAt(tick) {
        const cached = this.frames.get(tick);
        if (cached) {
            this.frames.delete(tick);
            this.frames.set(tick, cached);
            return cached;
        }
        const frame = this.poseAt(tick);
        this.frames.set(tick, frame);
        if (this.frames.size > FRAME_CACHE_SIZE) this.frames.delete(this.frames.keys().next().value);
        return frame;
    }
    localAt(tick) {
        return this.defaults.map((defaults, index) => {
            const curves = this.boneCurves[index];
            return compose(curves ? defaults.map((value, channel) =>
                curves[channel] ? getCurveValue(curves[channel], tick) : value) : defaults);
        });
    }

    poseAt(tick, mask, match, overlay, overlayTick) {
        const local = this.localAt(tick);
        if (mask) {
            const replacement = overlay ? overlay.localAt(overlayTick) : this.defaults.map(compose);
            for (let index = 0; index < local.length; index++) {
                if (mask.has(index) !== match) local[index] = replacement[index];
            }
        }
        const world = new Array(local.length);
        const worldFor = index => {
            if (world[index]) return world[index];
            const parent = this.parents[index];
            return world[index] = parent < 0 ? local[index] : multiply(worldFor(parent), local[index]);
        };
        const matrices = this.inverseBind.map((inverse, index) => multiply(worldFor(index), inverse));
        const alphas = this.alphaCurves.map(([labels, curve]) => [labels, getCurveValue(curve, tick)]);
        return { matrices, alphas };
    }

}
