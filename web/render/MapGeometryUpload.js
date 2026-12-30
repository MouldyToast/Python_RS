export function mapGeometrySources(data) {
    const sources = [];
    function add(vertices, indices, faceBias) {
        if (!vertices?.byteLength || !indices?.byteLength) return;
        sources.push({data: vertices, faceBias, index: false}, {data: indices, index: true});
    }
    add(data.terrainVertices, data.indices);
    for (const mesh of [data.doors?.nativeScenery, data.nativeScenery]) {
        if (mesh) add(mesh.vertices, mesh.indices, mesh.faceBias);
    }
    return sources;
}

export function uploadBytes(source) {
    return source.data.byteLength + (source.faceBias?.byteLength ?? 0);
}

export class MapGeometryUpload {
    static CHUNK_BYTES = 256 * 1024;
    static FRAME_BYTES = 2 * 1024 * 1024;
    sourceIndex = 0;
    offset = 0;
    buffers = new Map();

    constructor(sources, create, write, release) {
        this.sources = sources;
        this.create = create;
        this.write = write;
        this.release = release;
    }

    step() {
        const start = performance.now();
        let copied = 0;
        while (this.sourceIndex < this.sources.length) {
            const remaining = Math.floor((MapGeometryUpload.FRAME_BYTES - copied) / 4) * 4;
            if (remaining === 0) break;
            const source = this.sources[this.sourceIndex];
            let buffer = this.buffers.get(source.data);
            if (!buffer) {
                buffer = this.create(source);
                this.buffers.set(source.data, buffer);
            }
            const tail = this.offset >= source.data.byteLength;
            const data = tail ? source.faceBias : source.data;
            const offset = tail ? this.offset - source.data.byteLength : this.offset;
            const size = Math.min(MapGeometryUpload.CHUNK_BYTES, remaining, data.byteLength - offset);
            this.write(buffer, new Uint8Array(data.buffer, data.byteOffset + offset, size), this.offset);
            this.offset += size;
            copied += size;
            if (this.offset === uploadBytes(source)) {
                this.sourceIndex++;
                this.offset = 0;
            }
            if (copied >= MapGeometryUpload.FRAME_BYTES || performance.now() - start >= 2) break;
        }
        globalThis.sceneProbe?.upload(this.probeData, "slice", {bytes: copied, ms: performance.now() - start});
        return this.sourceIndex === this.sources.length;
    }

    take() {
        if (this.sourceIndex !== this.sources.length) throw new Error("Map geometry upload is incomplete");
        const result = new Map(this.buffers);
        this.buffers.clear();
        this.sources.length = 0;
        return result;
    }

    dispose() {
        globalThis.sceneProbe?.upload(this.probeData, "abandoned", {bytes: this.sources.slice(0, this.sourceIndex).reduce((n, s) => n + uploadBytes(s), this.offset)});
        for (const buffer of this.buffers.values()) this.release(buffer);
        this.buffers.clear();
        this.sources.length = 0;
    }
}
