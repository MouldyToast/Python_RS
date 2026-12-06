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
    const vertices = mesh.vertices.slice();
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
            const sx = Math.sin(tx * RADIANS), cx = Math.cos(tx * RADIANS);
            const sy = Math.sin(ty * RADIANS), cy = Math.cos(ty * RADIANS);
            const sz = Math.sin(tz * RADIANS), cz = Math.cos(tz * RADIANS);
            for (const label of labels) {
                for (const vertex of vertexLabels[label] ?? []) {
                    const i = vertex * 3;
                    if (type === 0) {
                        xSum += vertices[i];
                        ySum += vertices[i + 1];
                        zSum += vertices[i + 2];
                        count++;
                    } else if (type === 1) {
                        vertices[i] += tx;
                        vertices[i + 1] += ty;
                        vertices[i + 2] += tz;
                    } else {
                        let x = vertices[i] - ox, y = vertices[i + 1] - oy, z = vertices[i + 2] - oz;
                        if (type === 2) {
                            if (fractionalAnimation) {
                                [x, y] = [sz * y + cz * x, cz * y - sz * x];
                                [y, z] = [cx * y - sx * z, sx * y + cx * z];
                                [x, z] = [sy * z + cy * x, cy * z - sy * x];
                            } else {
                                const sinX = SINE[tx & 255], cosX = COSINE[tx & 255];
                                const sinY = SINE[ty & 255], cosY = COSINE[ty & 255];
                                const sinZ = SINE[tz & 255], cosZ = COSINE[tz & 255];
                                if (tz & 255) [x, y] = [(sinZ * y + cosZ * x) >> 16, (cosZ * y - sinZ * x) >> 16];
                                if (tx & 255) [y, z] = [(cosX * y - sinX * z) >> 16, (sinX * y + cosX * z) >> 16];
                                if (ty & 255) [x, z] = [(sinY * z + cosY * x) >> 16, (cosY * z - sinY * x) >> 16];
                            }
                        } else {
                            x *= tx / 128;
                            y *= ty / 128;
                            z *= tz / 128;
                            if (!fractionalAnimation) {
                                x = Math.trunc(x);
                                y = Math.trunc(y);
                                z = Math.trunc(z);
                            }
                        }
                        vertices[i] = x + ox;
                        vertices[i + 1] = y + oy;
                        vertices[i + 2] = z + oz;
                    }
                }
            }
            if (type === 0) {
                ox = tx + (count ? xSum / count : 0);
                oy = ty + (count ? ySum / count : 0);
                oz = tz + (count ? zSum / count : 0);
                if (!fractionalAnimation && count) {
                    ox = tx + Math.trunc(xSum / count);
                    oy = ty + Math.trunc(ySum / count);
                    oz = tz + Math.trunc(zSum / count);
                }
            }
        },
        finish() {
            return { ...mesh, vertices, faces, faceOpacities };
        },
    };
}
