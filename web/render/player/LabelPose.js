// Adapted from TSPS LabelPose.ts. See LICENSE-cache-model-reader.
const FLOATS_PER_LABEL = 12;
const RADIANS = Math.PI * 2 / 256;

export class LabelRig {
    constructor({ mesh, vertexLabels, faceLabels }) {
        this.sums = new Float64Array(vertexLabels.length * 3);
        this.counts = new Int32Array(vertexLabels.length);
        this.faceLabels = faceLabels;
        for (const [label, indices] of vertexLabels.entries()) {
            if (!indices) continue;
            this.counts[label] = indices.length;
            for (const index of indices) {
                for (let axis = 0; axis < 3; axis++) {
                    this.sums[label * 3 + axis] += mesh.vertices[index * 3 + axis];
                }
            }
        }
    }

    static of(model) {
        return model.vertexLabels.length > 0 && model.vertexLabels.length <= 255
            ? new LabelRig(model) : undefined;
    }
}

export class LabelPose {
    constructor(rig) {
        this.rig = rig;
        this.matrices = new Float64Array(rig.counts.length * FLOATS_PER_LABEL);
        this.origin = [0, 0, 0];
        this.needsCpu = false;
        for (let i = 0; i < this.matrices.length; i += FLOATS_PER_LABEL) {
            this.matrices[i] = this.matrices[i + 5] = this.matrices[i + 10] = 1;
        }
    }

    resetAnimateOrigin() {
        this.origin = [0, 0, 0];
    }

    transform(type, labels, tx, ty, tz) {
        const { counts, sums, faceLabels } = this.rig;
        const m = this.matrices;
        if (type === 0) {
            const sum = [0, 0, 0];
            let total = 0;
            for (const label of labels) {
                const count = counts[label];
                if (!count) continue;
                total += count;
                for (let axis = 0; axis < 3; axis++) {
                    const row = label * FLOATS_PER_LABEL + axis * 4;
                    sum[axis] += m[row] * sums[label * 3] + m[row + 1] * sums[label * 3 + 1] +
                        m[row + 2] * sums[label * 3 + 2] + m[row + 3] * count;
                }
            }
            this.origin = [tx, ty, tz].map((value, axis) => value + (total ? sum[axis] / total : 0));
        } else if (type === 1) {
            for (const label of labels) {
                if (label >= counts.length) continue;
                const offset = label * FLOATS_PER_LABEL;
                m[offset + 3] += tx;
                m[offset + 7] += ty;
                m[offset + 11] += tz;
            }
        } else if (type === 2) {
            const sx = Math.sin(tx * RADIANS), cx = Math.cos(tx * RADIANS);
            const sy = Math.sin(ty * RADIANS), cy = Math.cos(ty * RADIANS);
            const sz = Math.sin(tz * RADIANS), cz = Math.cos(tz * RADIANS);
            // Roll, pitch, yaw. Composed as Ry * Rx * Rz for column vectors.
            this.applyAboutOrigin(labels,
                cy * cz - sy * sx * sz, cy * sz + sy * sx * cz, sy * cx,
                -cx * sz, cx * cz, -sx,
                -sy * cz - cy * sx * sz, -sy * sz + cy * sx * cz, cy * cx);
        } else if (type === 3) {
            this.applyAboutOrigin(labels, tx / 128, 0, 0, 0, ty / 128, 0, 0, 0, tz / 128);
        } else if ((type === 5 || type === 7) && labels.some(label => faceLabels[label]?.length)) {
            this.needsCpu = true;
        }
    }

    applyAboutOrigin(labels, l00, l01, l02, l10, l11, l12, l20, l21, l22) {
        const [ox, oy, oz] = this.origin;
        const m = this.matrices;
        for (const label of labels) {
            if (label >= this.rig.counts.length) continue;
            const offset = label * FLOATS_PER_LABEL;
            for (let column = 0; column < 4; column++) {
                const i = offset + column;
                const translation = column === 3;
                const x = m[i] - (translation ? ox : 0);
                const y = m[i + 4] - (translation ? oy : 0);
                const z = m[i + 8] - (translation ? oz : 0);
                m[i] = l00 * x + l01 * y + l02 * z + (translation ? ox : 0);
                m[i + 4] = l10 * x + l11 * y + l12 * z + (translation ? oy : 0);
                m[i + 8] = l20 * x + l21 * y + l22 * z + (translation ? oz : 0);
            }
        }
    }

    finish() {
        return Float32Array.from(this.matrices);
    }
}

// Cache 2796 left-arm labels, including the additional female sleeve anchor.
function isLeftArmLabel(label) {
    return (label >= 22 && label <= 26) || label === 59;
}

function isHandLabel(label) {
    return label === 27 || label === 28;
}

export function restMeshLabels(meshes) {
    const labels = [];
    for (const mesh of meshes) {
        for (let i = 0; i < mesh.faces.length; i += 4) {
            const face = i / 4;
            if (mesh.hiddenFaces?.[face]) continue;
            const a = mesh.skins?.[mesh.faces[i]] ?? -1;
            const b = mesh.skins?.[mesh.faces[i + 1]] ?? -1;
            const c = mesh.skins?.[mesh.faces[i + 2]] ?? -1;
            // Cache 2796 limb labels. Tag the entire face, including corners shared with
            // the wrist or ankle, so the helm depth rule never changes within a triangle.
            const hand = isHandLabel(a) || isHandLabel(b) || isHandLabel(c);
            // Use a majority so a single sleeve vertex shared at the shoulder cannot tag the torso.
            const leftSleeve = mesh.skinFaces?.[face] === 0 &&
                Number(isLeftArmLabel(a)) + Number(isLeftArmLabel(b)) + Number(isLeftArmLabel(c)) >= 2;
            const rightFoot = a === 45 || b === 45 || c === 45 || a === 48 || b === 48 || c === 48;
            const flags = (hand || leftSleeve ? 0x200 : 0) | (rightFoot ? 0x400 : 0);
            labels.push(flags | (a + 1), flags | (b + 1), flags | (c + 1));
        }
    }
    return Uint16Array.from(labels);
}
