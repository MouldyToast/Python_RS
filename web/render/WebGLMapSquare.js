import { MapGeometryUpload } from "./MapGeometryUpload.js";
import { HEIGHT_MAP_LAYERS } from "../game/scene/TileSurface.js";
import { HEIGHT_MAP_SIZE } from "./loader/SdMapDataLoader.js";

export function createHeightMapTexture(gl, heightMapTextureData) {
    const texture = gl.createTexture();
    if (!texture) throw new Error("Could not allocate the map square height texture.");

    // Units 0 and 1 hold the terrain material textures.
    gl.activeTexture(gl.TEXTURE2);
    try {
        gl.bindTexture(gl.TEXTURE_2D_ARRAY, texture);
        gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        gl.texImage3D(gl.TEXTURE_2D_ARRAY, 0, gl.R16I, HEIGHT_MAP_SIZE, HEIGHT_MAP_SIZE,
            HEIGHT_MAP_LAYERS, 0, gl.RED_INTEGER, gl.SHORT, heightMapTextureData);
    } catch (error) {
        gl.deleteTexture(texture);
        throw error;
    } finally {
        gl.bindTexture(gl.TEXTURE_2D_ARRAY, null);
        gl.activeTexture(gl.TEXTURE0);
    }
    return texture;
}

export class WebGLMapSquare {
    static pendingGeometry = new Map();

    static prepareLoad(host, data) {
        const geometry = data.geometry;
        if (geometry.byteLength + (data.terrainVertices?.byteLength ?? 0) <= MapGeometryUpload.FRAME_BYTES) return true;
        let upload = this.pendingGeometry.get(data);
        if (!upload) {
            const sources = [{data: geometry}];
            if (data.terrainVertices?.length) sources.push({data: data.terrainVertices, packed: true});
            upload = new MapGeometryUpload(sources,
                source => host.createBuffer(source.data.byteLength, source.packed), host.writeBuffer, host.releaseBuffer);
            this.pendingGeometry.set(data, upload);
        }
        try {
            return upload.step();
        } catch (error) {
            this.cancelPreparedLoad(data);
            throw error;
        }
    }

    static cancelPreparedLoad(data) {
        this.pendingGeometry.get(data)?.dispose();
        this.pendingGeometry.delete(data);
    }

    constructor(host, data, existing) {
        this.host = host;
        this.floor = data.floor;
        this.bounds = data.bounds;
        this.terrainEnd = data.terrainEnd;
        this.indexCount = data.indices?.length ?? 0;
        this.opaqueEnd = data.opaqueEnd;
        this.staticLocRanges = data.staticLocRanges;
        this.translucentLocations = data.translucentLocations;
        this.scrollBounds = data.scrollBounds;
        this.sceneryAnimations = [];
        this.opaqueRanges = [[this.terrainEnd, this.opaqueEnd - this.terrainEnd]];
        this.locBuffers = new Map();
        this.locTracks = [];
        this.sceneryStarts = new Map(data.animatedLocations.length ? existing?.sceneryStarts : undefined);
        const upload = WebGLMapSquare.pendingGeometry.get(data);
        const prepared = upload?.take();
        WebGLMapSquare.pendingGeometry.delete(data);
        this.buffer = prepared?.get(data.geometry) ?? host.createBuffer(data.geometry);
        try {
            this.terrainBytes = data.terrainVertices?.byteLength ?? 0;
            if (this.indexCount) {
                this.terrainBuffer = prepared?.get(data.terrainVertices) ?? host.createBuffer(data.terrainVertices, true);
                this.indexBuffer = host.createTerrainIndexBuffer(this.terrainBuffer, data.indices);
            }
            this.heightMapTextureData = data.heightMapTextureData.length
                ? data.heightMapTextureData : existing.heightMapTextureData;
            this.heightMapTexture = data.heightMapTextureData.length
                ? createHeightMapTexture(host.gl, data.heightMapTextureData) : existing.heightMapTexture;
            this.bytes = this.terrainBytes + (data.indices?.byteLength ?? 0) + data.geometry.byteLength + data.floor.byteLength + this.heightMapTextureData.byteLength * 2;
        } catch (error) {
            if (this.indexBuffer) host.gl.deleteBuffer(this.indexBuffer);
            if (this.terrainBuffer) host.releaseBuffer(this.terrainBuffer);
            host.releaseBuffer(this.buffer);
            throw error;
        }
    }

    installSceneryAnimations(tracks) {
        const ranges = [];
        const alphaStarts = new Set();
        const groups = new Map();
        let start = this.terrainEnd;
        let bytes = 0;
        try {
            for (const track of tracks) {
                if (track.opaqueCount) {
                    if (track.opaqueStart > start) ranges.push([start, track.opaqueStart - start]);
                    start = track.opaqueStart + track.opaqueCount;
                }
                if (track.translucentCount) alphaStarts.add(track.translucentStart);
                const groupKey = track.frames;
                const group = groups.get(groupKey);
                if (group) {
                    track.frames = group.frames;
                    track.buffer = group.buffer;
                    delete track.rest;
                    continue;
                }
                const frames = [...track.frames, track.rest];
                const ends = [...track.frameOpaqueEnds, track.restOpaqueEnd];
                const packed = new Float32Array(frames.reduce((sum, frame) => sum + frame.length, 0));
                let offset = 0;
                track.frames = frames.map((frame, i) => {
                    packed.set(frame, offset);
                    const range = [[offset, ends[i]], [offset + ends[i], frame.length - ends[i]]];
                    offset += frame.length;
                    return range;
                });
                delete track.rest;
                track.buffer = this.host.createBuffer(packed);
                groups.set(groupKey, track);
                bytes += packed.byteLength;
            }
        } catch (error) {
            for (const track of groups.values()) this.host.releaseBuffer(track.buffer);
            throw error;
        }
        if (start < this.opaqueEnd) ranges.push([start, this.opaqueEnd - start]);
        this.opaqueRanges = ranges;
        this.translucentLocations = this.translucentLocations.filter(range => !alphaStarts.has(range.start));
        this.sceneryAnimations = tracks;
        return bytes;
    }

    delete(replacement) {
        for (const buffer of new Set(this.sceneryAnimations.map(track => track.buffer))) this.host.releaseBuffer(buffer);
        for (const buffer of this.locBuffers.values()) this.host.releaseBuffer(buffer);
        if (this.indexBuffer) this.host.gl.deleteBuffer(this.indexBuffer);
        if (this.terrainBuffer) this.host.releaseBuffer(this.terrainBuffer);
        this.host.releaseBuffer(this.buffer);
        if (this.heightMapTexture !== replacement?.heightMapTexture)
            this.host.gl.deleteTexture(this.heightMapTexture);
    }
}
