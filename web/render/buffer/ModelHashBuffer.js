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
}

// Cross-build identity includes topology and exact UV bits. Within-build
// grouping below uses the separate TSPS colour and authored-material key.
export function getModelSignature(modelHashBuf, model) {
    const ints = [
        model.faceColors1,
        model.faceColors2,
        model.faceColors3,
        model.verticesX,
        model.verticesY,
        model.verticesZ,
        model.contourVerticesY,
        model.indices1,
        model.indices2,
        model.indices3,
        model.faceAlphas,
        model.faceRenderPriorities,
        model.faceBias,
        model.faceRenderLayers,
        model.faceDecalRanks,
        model.faceTextures,
    ];
    let length = model.uvs?.length ?? 0;
    for (const data of ints) length += data?.length ?? 0;
    modelHashBuf.ensureSize(length + ints.length);

    let offset = 0;
    for (const data of ints) {
        // Each array's length leads it, so equal bytes split differently don't collide.
        modelHashBuf.ints[offset++] = data ? data.length : -1;
        if (data) {
            modelHashBuf.ints.set(data, offset);
            offset += data.length;
        }
    }
    if (model.uvs) {
        new Float32Array(modelHashBuf.ints.buffer, offset * 4, model.uvs.length).set(model.uvs);
        offset += model.uvs.length;
    }
    return hash32(modelHashBuf.ints, offset);
}

export function getModelHash(modelHashBuf, model, authoredUvs = false) {
    const datas = [
        model.faceColors1,
        model.faceColors2,
        model.faceColors3,
        // HD can render the unlit color and use opacity in authored face rules.
        model.faceColors,
        model.faceAlphas,
        model.faceBias,
        model.faceRenderPriorities,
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
    // Distinguish the optional bias and priority arrays even when their contents match.
    let dataLength = authoredUvs ? 2 : 1;
    for (const data of datas) {
        dataLength += data?.length ?? 0;
    }

    modelHashBuf.ensureSize(dataLength);

    let modelDataOffset = 1;
    modelHashBuf.ints[0] = Number(!!model.faceBias) | (Number(!!model.faceRenderPriorities) << 1);
    if (authoredUvs) modelHashBuf.ints[modelDataOffset++] = model.hdUvOrientation;
    for (const data of datas) {
        if (!data) continue;
        modelHashBuf.ints.set(data, modelDataOffset);
        modelDataOffset += data.length;
    }

    return hash32(modelHashBuf.ints, modelDataOffset);
}
