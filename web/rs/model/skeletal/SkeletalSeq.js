import { ByteBuffer } from "../../io/ByteBuffer.js";
import { getCurveValue } from "./Curve.js";

const curveIndices = [-1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 0, 1, 2, 3, 4, 5, 0];

const FRAME_CACHE_SIZE = 8;

export function multiply(left, right) {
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
    static async load(baseLoader, file) {
        const buf = new ByteBuffer(file);
        buf.readUnsignedByte(); // Version uses the rev243 curve point format.
        const base = await baseLoader.load(buf.readUnsignedShort());
        buf.offset += 4;
        const bind = base.skeletalBase.bind(buf.readUnsignedByte());
        const count = buf.readUnsignedShort();
        const boneCurves = {};
        const alpha = new Map();
        for (let i = 0; i < count; i++) {
            const kind = buf.readUnsignedByte();
            const group = buf.readSmart2();
            const channel = curveIndices[buf.readUnsignedByte()];
            const length = buf.readUnsignedShort();
            buf.offset += 3; // Curve type and pre/post interpolation modes.
            const parametric = Boolean(buf.readUnsignedByte());
            const keys = Array.from({ length }, () => [buf.readShort(),
                buf.readFloat(), buf.readFloat(), buf.readFloat(), buf.readFloat(), buf.readFloat()]);
            const curve = [parametric, keys];
            if (kind === 1 && channel >= 0) (boneCurves[group] ??= {})[channel] = curve;
            if (kind === 4 && channel === 0) alpha.set(group, curve);
        }
        const alphaCurves = base.labels.flatMap((labels, group) =>
            base.types[group] === 5 && alpha.has(group) ? [[labels, alpha.get(group)]] : []);
        return new SkeletalSeq({ baseId: base.baseId, ...bind, boneCurves, alphaCurves });
    }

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
