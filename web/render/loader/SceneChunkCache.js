export const CHUNK_SIGNATURE_HEADER = 5;
export const CHUNK_SIGNATURE_WORDS = 25;

let defaultMaxSquares = 4;
let defaultMaxBytes = 128 << 20;

export function setSceneChunkCacheLimits(maxSquares, maxBytes) {
    defaultMaxSquares = Math.max(1, maxSquares | 0);
    defaultMaxBytes = Math.max(0, maxBytes | 0);
}

/** Last packed scenery fragments for each square in this render worker. */
export class SceneChunkCache {
    constructor(maxSquares = defaultMaxSquares, maxBytes = defaultMaxBytes) {
        this.maxSquares = Math.max(1, maxSquares | 0);
        this.maxBytes = Math.max(0, maxBytes | 0);
        this.squares = new Map();
        this.bytes = 0;
    }

    // Keep only bounded IDs for diagnostic attribution. No evicted data.
    noteLookup(squareId) {
        if (!globalThis.sceneProbe) return;
        const chunks = this.chunksOf(squareId);
        globalThis.sceneProbe.count("chunk.resident", chunks?.size ?? 0);
        if (!chunks) globalThis.sceneProbe.count(this.evicted?.has(squareId) ? "chunk.priorEviction" : "chunk.noPrior");
    }

    chunksOf(squareId) {
        return this.squares.get(squareId)?.chunks;
    }

    fits(bytes) {
        return bytes <= this.maxBytes;
    }

    // Each fragment aliases the completed upload, including its optional bias stream.
    geometryView(squareId, vertices, indices, faceBias) {
        const chunks = this.chunksOf(squareId);
        if (!chunks?.size || !vertices || !indices) return;
        const result = new Map();
        for (const [key, chunk] of chunks) {
            const {fragment, vertexOffset, indexOffset} = chunk;
            const start = chunk.vertexByteOffset / 4;
            if (fragment.faceBias && !faceBias) return;
            if (start + fragment.vertices.length > vertices.length ||
                indexOffset + fragment.indices.length > indices.length) return;
            result.set(key, {...chunk, fragment: {...fragment,
                vertices: vertices.subarray(start, start + fragment.vertices.length),
                faceBias: faceBias?.subarray(vertexOffset, vertexOffset + fragment.vertexCount),
                byteLength: fragment.vertices.byteLength + fragment.indices.byteLength + (faceBias ? fragment.vertexCount : 0),
                indices: indices.subarray(indexOffset, indexOffset + fragment.indices.length),
                indexBase: vertexOffset,
            }});
        }
        return result;
    }

    // Stored fragments alias the final upload. Reject malformed subviews
    // independently of the resident data, before they can be appended.
    restore(squareId, chunks, mesh) {
        if (!(chunks instanceof Map) || !chunks.size || !mesh) {
            globalThis.sceneProbe?.count("chunk.unavailable");
            return;
        }
        const layout = chunks.values().next().value?.layout;
        if (!validChunks(chunks, layout, mesh)) {
            globalThis.sceneProbe?.count("chunk.incompatible");
            return;
        }
        if (this.store(squareId, chunks)) {
            globalThis.sceneProbe?.count("chunk.restored", chunks.size);
            return true;
        }
    }

    forget(squareId) {
        this.bytes -= this.squares.get(squareId)?.size ?? 0;
        this.squares.delete(squareId);
    }

    store(squareId, chunks) {
        this.forget(squareId);
        let size = 0;
        const buffers = new Set();
        for (const {signature, fragment} of chunks.values()) {
            if (typeof signature === "string") size += signature.length * 2;
            else buffers.add(signature.buffer);
            buffers.add(fragment.vertices.buffer);
            if (fragment.faceBias) buffers.add(fragment.faceBias.buffer);
            buffers.add(fragment.indices.buffer);
        }
        for (const buffer of buffers) size += buffer.byteLength;
        if (!this.fits(size)) {
            globalThis.sceneProbe?.count("chunk.oversize");
            return;
        }
        this.evicted?.delete(squareId);
        this.squares.set(squareId, {chunks, size});
        this.bytes += size;
        for (const [id, square] of this.squares) {
            if (this.squares.size <= this.maxSquares && this.bytes <= this.maxBytes) break;
            globalThis.sceneProbe?.count(this.squares.size > this.maxSquares ? "chunk.evictCount" : "chunk.evictBytes");
            if (globalThis.sceneProbe) {
                this.evicted ??= new Set();
                this.evicted.add(id);
                if (this.evicted.size > 128) this.evicted.delete(this.evicted.values().next().value);
                globalThis.sceneProbe.count("chunk.evictedBytes", square.size);
            }
            this.forget(id);
        }
        globalThis.sceneProbe?.peak("chunk.retainedBytes", this.bytes);
        return true;
    }

    clear() {
        this.squares.clear();
        this.evicted?.clear();
        this.bytes = 0;
    }
}

// Only accept exact views of this upload and current draw headers.
function validChunks(chunks, layout, mesh) {
    if (!(layout?.transparentTextures instanceof Set) ||
        !(layout.scrollingLayers instanceof Set) || typeof layout.allPlanes !== "boolean") return false;
    const view = (array, whole, offset, type = Uint32Array) => array instanceof type && whole instanceof type &&
        array.buffer === whole.buffer && array.byteOffset === whole.byteOffset + offset * type.BYTES_PER_ELEMENT &&
        offset >= 0 && offset + array.length <= whole.length;
    let vertexEnd, indexEnd;
    for (const [id, chunk] of chunks) {
        const {fragment: f, vertexByteOffset, vertexOffset, indexOffset, signature} = chunk ?? {};
        if (!Number.isInteger(id) || !f || chunk.layout !== layout || !(signature instanceof Float64Array) ||
            signature.byteLength !== signature.buffer.byteLength || signature.length <= CHUNK_SIGNATURE_HEADER ||
            (signature.length - CHUNK_SIGNATURE_HEADER) % CHUNK_SIGNATURE_WORDS !== 0 ||
            !Number.isInteger(vertexOffset) || !Number.isInteger(indexOffset) ||
            vertexByteOffset !== vertexOffset * 12 || f.indexBase !== vertexOffset ||
            (vertexEnd !== undefined && (vertexOffset !== vertexEnd || indexOffset !== indexEnd)) ||
            !view(f.vertices, mesh.vertices, vertexOffset * 3) || f.vertices.length !== f.vertexCount * 3 ||
            !view(f.indices, mesh.indices, indexOffset) || f.indices.length % 3 ||
            (mesh.faceBias ? !view(f.faceBias, mesh.faceBias, vertexOffset, Int8Array) ||
                f.faceBias.length !== f.vertexCount : !!f.faceBias) ||
            f.byteLength !== f.vertices.byteLength + f.indices.byteLength + (f.faceBias?.byteLength ?? 0) ||
            !validCommands(f.commands, f.indices.length, (signature.length - CHUNK_SIGNATURE_HEADER) / CHUNK_SIGNATURE_WORDS)) return false;
        vertexEnd = vertexOffset + f.vertexCount;
        indexEnd = indexOffset + f.indices.length;
    }
    return true;
}

function validCommands(lists, count, models) {
    if (!Array.isArray(lists?.sceneryCommands) || !Array.isArray(lists.animatedLocations) ||
        !Number.isInteger(lists.opaqueLength) || !Number.isInteger(lists.alphaLength)) return false;
    for (const command of lists.sceneryCommands) {
        if (!Array.isArray(command?.instances) || !command.instances.length ||
            command.instances.some(instance => !instance || !Number.isFinite(instance.sceneX) ||
                !Number.isFinite(instance.sceneZ))) return false;
    }
    for (const loc of lists.animatedLocations) {
        if (!Number.isInteger(loc?.index) || loc.index < 0 || !Number.isInteger(loc.partCount) ||
            loc.partCount < 1 || loc.index + loc.partCount > models ||
            !validSpan(loc.opaqueStart, loc.opaqueCount, lists.opaqueLength) ||
            !validSpan(loc.translucentStart, loc.translucentCount, lists.alphaLength)) return false;
    }
    for (const pass of [lists.opaque, lists.alpha]) {
        for (const tier of ["full", "lod", "ungrouped"]) {
            if (!Array.isArray(pass?.[tier])) return false;
            for (const range of pass[tier]) {
                const cmd = range?.native;
                if (!cmd || !Number.isInteger(cmd.drawId) ||
                    lists.sceneryCommands[cmd.drawId]?.instances?.length !== cmd.instanceCount ||
                    (tier === "ungrouped" && !lists.sceneryCommands[cmd.drawId].instances[0]?.priority) ||
                    !Number.isInteger(cmd.offset / 4) || cmd.offset < 0 ||
                    !Number.isInteger(cmd.elements) || cmd.elements <= 0 || cmd.elements % 3 ||
                    cmd.offset / 4 + cmd.elements > count) return false;
            }
        }
    }
    return true;
}

function validSpan(start, count, length) {
    return Number.isInteger(start) && start >= 0 && Number.isInteger(count) && count >= 0 && start + count <= length;
}
