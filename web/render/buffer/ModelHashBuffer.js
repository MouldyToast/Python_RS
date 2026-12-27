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
    constructor(count = 1024) {
        this.ints = new Int32Array(count);
    }

    ensureSize(count) {
        if (count <= this.ints.length) return false;
        this.ints = new Int32Array(Math.max(128, count, this.ints.length * 2));
        return true;
    }

    // Existing cross-build signature encoding.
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

// Keep the existing mesh and placement signature split. Transformations
// and lighting are already reflected in the extracted model arrays.
export function getMeshSignature(buffer, mesh) {
    return buffer.hash([mesh.indices1, mesh.indices2, mesh.indices3, mesh.faceColors,
        mesh.faceRenderPriorities, mesh.faceAlphas, mesh.faceTextures, mesh.uvs, [Number(!!mesh.faceSkins)]]);
}

export function getModelSignature(buffer, part, origin) {
    const {points, contouredY, hidden, mesh} = part;
    const local = origin ? points.map((v, i) => v - origin[i % 3]) : points;
    return buffer.hash([local, contouredY, mesh.faceColors1, mesh.faceColors2, mesh.faceColors3, hidden && [...hidden]]);
}

export function getModelHash(modelHashBuf, model, authoredUvs = false) {
    const datas = [
        model.faceColors1,
        model.faceColors2,
        model.faceColors3,
        // HD can render the unlit color and use opacity in authored face rules.
        model.faceColors,
        model.faceAlphas,
        model.verticesX,
        model.verticesY,
        model.verticesZ,
        model.faceTextures,
    ];
    if (authoredUvs) {
        const uvs = model.uvs;
        // Retain fractional UV coordinates when adding them to the integer key.
        const uvBits = uvs && new Int32Array(uvs.buffer, uvs.byteOffset, uvs.length);
        datas.push(model.indices1, model.indices2, model.indices3, model.textureCoords, uvBits);
    }
    let dataLength = authoredUvs ? 1 : 0;
    for (const data of datas) {
        dataLength += data?.length ?? 0;
    }

    modelHashBuf.ensureSize(dataLength);

    let modelDataOffset = authoredUvs ? 1 : 0;
    if (authoredUvs) modelHashBuf.ints[0] = model.hdUvOrientation;
    for (const data of datas) {
        if (!data) continue;
        modelHashBuf.ints.set(data, modelDataOffset);
        modelDataOffset += data.length;
    }

    return hash32(modelHashBuf.ints, modelDataOffset);
}
