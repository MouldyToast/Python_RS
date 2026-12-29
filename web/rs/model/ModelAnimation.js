const f32 = Math.fround;
// rev243 fq.on uses float angles in units of 8 client rotation steps.
const FLOAT_RADIANS = 8 * f32(0.0030679617);
const RADIANS = Math.PI * 2 / 256;

const SINE = Int32Array.from({ length: 256 }, (_, i) => Math.sin(i * RADIANS) * 65536);
const COSINE = Int32Array.from({ length: 256 }, (_, i) => Math.cos(i * RADIANS) * 65536);

export function groupLabels(labels, include = () => true) {
    const groups = [];
    for (let index = 0; index < (labels?.length ?? 0); index++) {
        const label = labels[index];
        if (label >= 0 && include(index)) (groups[label] ??= []).push(index);
    }
    return groups;
}

export function animationModel(mesh) {
    return {
        mesh,
        vertexLabels: groupLabels(mesh.skins),
        hasBoneWeights: mesh.boneWeights?.some(weights => weights.length > 0) ?? false,
        faceLabels: groupLabels(mesh.faceSkins, face => !mesh.hiddenFaces?.[face] && (mesh.faceAlphas?.[face] ?? 0) < 254),
    };
}

// The TSPS Model CPU transform backend, using Python_RS's interleaved cache coordinates.
export function copyAnimated(base, fractionalAnimation = true) {
    const { mesh, vertexLabels, faceLabels } = base;
    const vertices = fractionalAnimation ? Float32Array.from(mesh.vertices) : mesh.vertices.slice();
    const faceAlphas = mesh.faceAlphas?.slice() ?? [];
    let faces = mesh.faces;
    const faceOpacities = { ...mesh.faceOpacities };
    let ox = 0, oy = 0, oz = 0;

    function addFaceTransparency(labels, amount) {
        for (const label of labels) {
            for (const face of faceLabels[label] ?? []) {
                const transparency = Math.trunc(Math.max(0, Math.min(255, (faceAlphas[face] ?? 0) + amount)));
                faceAlphas[face] = transparency;
                faceOpacities[face] = Math.min(255, 256 - (transparency === 255 ? 253 : transparency));
            }
        }
    }

    return {
        faceAlphas,
        resetAnimateOrigin() { ox = oy = oz = 0; },
        // TSPS Model.animateSkeletal blends bone matrices before moving a vertex.
        animateSkeletal({ matrices, alphas }) {
            const boneWeights = mesh.boneWeights ?? [];
            for (let index = 0; index < boneWeights.length; index++) {
                const weights = boneWeights[index];
                if (!weights?.length) continue;
                const offset = index * 3;
                const x = vertices[offset], y = -vertices[offset + 1], z = -vertices[offset + 2];
                let px = 0, py = 0, pz = 0;
                for (const [bone, weight] of weights) {
                    const m = matrices[bone];
                    if (!m) continue;
                    const factor = weight / 255;
                    px += (m[0] * x + m[3] * y + m[6] * z + m[9]) * factor;
                    py += (m[1] * x + m[4] * y + m[7] * z + m[10]) * factor;
                    pz += (m[2] * x + m[5] * y + m[8] * z + m[11]) * factor;
                }
                vertices[offset] = px;
                vertices[offset + 1] = -py;
                vertices[offset + 2] = -pz;
            }
            for (const [labels, value] of alphas) addFaceTransparency(labels, value * 255);
        },
        transform(type, labels, tx, ty, tz) {
            if (type === 5) {
                addFaceTransparency(labels, tx * 8);
                return;
            }
            if (type === 7) {
                for (const label of labels) {
                    for (const face of faceLabels[label] ?? []) {
                        if (faces === mesh.faces) faces = mesh.faces.slice();
                        const index = face * 4 + 3;
                        const color = faces[index];
                        const hue = ((color >> 10) + tx) & 63;
                        const saturation = Math.max(0, Math.min(7, ((color >> 7) & 7) + ty));
                        const lightness = Math.max(0, Math.min(127, (color & 127) + tz));
                        faces[index] = (hue << 10) | (saturation << 7) | lightness;
                    }
                }
                return;
            }
            if (type < 0 || type > 3) return;
            let xSum = 0, ySum = 0, zSum = 0, count = 0;
            // The default GPU flag NO_VERTEX_SNAPPING selects fq.on. Round each
            // product and sum as in Java, including pivots reused by later groups.
            if (fractionalAnimation) {
                tx = f32(tx);
                ty = f32(ty);
                tz = f32(tz);
            }
            let sx, cx, sy, cy, sz, cz;
            if (type === 2 && fractionalAnimation) {
                const rx = f32(tx * FLOAT_RADIANS), ry = f32(ty * FLOAT_RADIANS), rz = f32(tz * FLOAT_RADIANS);
                if (tx) { sx = f32(Math.sin(rx)); cx = f32(Math.cos(rx)); }
                if (ty) { sy = f32(Math.sin(ry)); cy = f32(Math.cos(ry)); }
                if (tz) { sz = f32(Math.sin(rz)); cz = f32(Math.cos(rz)); }
            }
            for (const label of labels) {
                for (const vertex of vertexLabels[label] ?? []) {
                    const i = vertex * 3;
                    if (type === 0) {
                        xSum += vertices[i];
                        ySum += vertices[i + 1];
                        zSum += vertices[i + 2];
                        if (fractionalAnimation) {
                            xSum = f32(xSum);
                            ySum = f32(ySum);
                            zSum = f32(zSum);
                        }
                        count++;
                    } else if (type === 1) {
                        vertices[i] += tx;
                        vertices[i + 1] += ty;
                        vertices[i + 2] += tz;
                    } else {
                        let x = vertices[i] - ox, y = vertices[i + 1] - oy, z = vertices[i + 2] - oz;
                        if (fractionalAnimation) {
                            x = f32(x);
                            y = f32(y);
                            z = f32(z);
                            if (type === 2) {
                                if (tz) [x, y] = [f32(f32(sz * y) + f32(cz * x)), f32(f32(cz * y) - f32(sz * x))];
                                if (tx) [y, z] = [f32(f32(cx * y) - f32(sx * z)), f32(f32(sx * y) + f32(cx * z))];
                                if (ty) [x, z] = [f32(f32(sy * z) + f32(cy * x)), f32(f32(cy * z) - f32(sy * x))];
                            } else {
                                x = f32(x * tx) / 128;
                                y = f32(y * ty) / 128;
                                z = f32(z * tz) / 128;
                            }
                        } else if (type === 2) {
                            const sinX = SINE[tx & 255], cosX = COSINE[tx & 255];
                            const sinY = SINE[ty & 255], cosY = COSINE[ty & 255];
                            const sinZ = SINE[tz & 255], cosZ = COSINE[tz & 255];
                            if (tz & 255) [x, y] = [(sinZ * y + cosZ * x) >> 16, (cosZ * y - sinZ * x) >> 16];
                            if (tx & 255) [y, z] = [(cosX * y - sinX * z) >> 16, (sinX * y + cosX * z) >> 16];
                            if (ty & 255) [x, z] = [(sinY * z + cosY * x) >> 16, (cosY * z - sinY * x) >> 16];
                        } else {
                            x = Math.trunc(x * tx / 128);
                            y = Math.trunc(y * ty / 128);
                            z = Math.trunc(z * tz / 128);
                        }
                        vertices[i] = x + ox;
                        vertices[i + 1] = y + oy;
                        vertices[i + 2] = z + oz;
                    }
                }
            }
            if (type === 0) {
                const mean = fractionalAnimation ? f32 : Math.trunc;
                ox = tx + (count ? mean(xSum / count) : 0);
                oy = ty + (count ? mean(ySum / count) : 0);
                oz = tz + (count ? mean(zSum / count) : 0);
                if (fractionalAnimation) {
                    ox = f32(ox);
                    oy = f32(oy);
                    oz = f32(oz);
                }
            }
        },
        finish() {
            return { ...mesh, vertices, faces, faceAlphas, faceOpacities };
        },
    };
}
