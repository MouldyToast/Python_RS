const PRIME1 = 0x9e3779b1, PRIME2 = 0x85ebca77, PRIME3 = 0xc2b2ae3d;
const PRIME4 = 0x27d4eb2f, PRIME5 = 0x165667b1;
const rotateLeft = (value, bits) => (value << bits) | (value >>> (32 - bits));
const round = (acc, value) => Math.imul(rotateLeft(acc + Math.imul(value, PRIME2), 13), PRIME1);

// xxHash32 over the complete 32-bit words written by ModelHashBuffer.
function hash32(words, count) {
    let index = 0;
    let hash = PRIME5;
    if (count >= 4) {
        let a = (PRIME1 + PRIME2) | 0, b = PRIME2, c = 0, d = -PRIME1;
        for (; index <= count - 4; index += 4) {
            a = round(a, words[index]);
            b = round(b, words[index + 1]);
            c = round(c, words[index + 2]);
            d = round(d, words[index + 3]);
        }
        hash = rotateLeft(a, 1) + rotateLeft(b, 7) + rotateLeft(c, 12) + rotateLeft(d, 18);
    }
    hash += count * 4;
    for (; index < count; index++) {
        hash = Math.imul(rotateLeft(hash + Math.imul(words[index], PRIME3), 17), PRIME4);
    }
    hash = Math.imul(hash ^ (hash >>> 15), PRIME2);
    hash = Math.imul(hash ^ (hash >>> 13), PRIME3);
    return (hash ^ (hash >>> 16)) >>> 0;
}

export class ModelHashBuffer {
    numbers = new Float64Array(1024);
    words = new Uint32Array(this.numbers.buffer);

    hash(arrays) {
        const length = arrays.reduce((size, array) => size + 1 + (array?.length ?? 0), 0);
        if (length > this.numbers.length) {
            this.numbers = new Float64Array(Math.max(length, this.numbers.length * 2));
            this.words = new Uint32Array(this.numbers.buffer);
        }
        let offset = 0;
        for (const array of arrays) {
            this.numbers[offset++] = array?.length ?? -1;
            if (!array) continue;
            this.numbers.set(array, offset);
            offset += array.length;
        }
        return hash32(this.words, offset * 2);
    }
}

// Include topology, colors, face rules and texture mapping once per source mesh.
export function getMeshSignature(buffer, mesh) {
    const faces = values => values && Object.entries(values).flatMap(([face, value]) => [Number(face), value]);
    const materials = Object.entries(mesh.materials).flatMap(([face, mapping]) => [Number(face), ...mapping]);
    return buffer.hash([mesh.faces, faces(mesh.facePriorities), faces(mesh.faceOpacities), faces(mesh.hiddenFaces), faces(mesh.flatFaces),
        mesh.posedColors, mesh.posedUvs, materials, [Number(!!mesh.hasFaceSkins)]]);
}

// Positions and final lighting can change when adjacent placements contribute normals.
export function getModelSignature(buffer, part, origin) {
    const {points, restPoints, mirrored, contouredY, hidden, lights} = part;
    const vertexLights = new Int32Array(lights.counts.length);
    for (let vertex = 0; vertex < vertexLights.length; vertex++) vertexLights[vertex] = lights.vertexLight(vertex);
    // Keep the signature independent of which placement appears first.
    const local = origin ? points.map((v, i) => v - origin[i % 3]) : points;
    return buffer.hash([local, restPoints === points ? null : restPoints, contouredY,
        lights.faceLights, vertexLights, hidden && [...hidden], [Number(mirrored)]]);
}


// In the native scenery path the model identity is local to the model.
// Placement height and post-placement contour vertices do not split a group.
export function getModelHash(buffer, part, type) {
    const {mesh, local, lights, mirrored} = part;
    const faceColors = [], faceTextures = [], faceAlphas = [];
    const shaded = [[], [], []];
    for (let i = 0; i < mesh.faces.length; i += 4) {
        const face = i / 4;
        const color = mesh.faces[i + 3];
        const texture = mesh.materials?.[face]?.[0] ?? -1;
        faceColors.push(type.recolor?.[color] ?? color);
        faceTextures.push(type.retexture?.[texture] ?? texture);
        faceAlphas.push(255 - (mesh.faceOpacities?.[face] ?? 255));
        for (let corner = 0; corner < 3; corner++) {
            const index = mesh.faces[i + (mirrored ? 2 - corner : corner)];
            shaded[corner].push(lights.light(face, index));
        }
    }
    return buffer.hash([local, faceColors, ...shaded, faceAlphas, faceTextures]);
}
