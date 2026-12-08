import { animationTrack, samplePose } from "../scene_actor.js";
import { MapGeometryUpload } from "./MapGeometryUpload.js";
import { getMapSquareId } from "../rs/map/MapFileIndex.js";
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

function indexAnimatedLoc(tiles, track) {
    const key = track.pickLoc.x * 64 + track.pickLoc.z;
    if (!tiles.has(key)) tiles.set(key, []);
    tiles.get(key).push(track);
}

export class WebGLMapSquare {
    static pendingGeometry = new Map();
    locIdsAtLocalBuffer = [];
    locTypeRotsAtLocalBuffer = [];
    interactionPlane = -1;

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
        this.locPickVertices = data.locPickVertices;
        this.locPickTiles = data.locPickTiles;
        this.tileRenderFlags = data.tileRenderFlags;
        this.bridgeSurfaceFlags = data.bridgeSurfaceFlags;
        this.tilePresenceByLevel = data.tilePresenceByLevel;
        this.tileLocOffsetsByLevel = data.tileLocOffsetsByLevel;
        this.tileLocIdsByLevel = data.tileLocIdsByLevel;
        this.tileLocTypeRotByLevel = data.tileLocTypeRotByLevel;
        this.translucentLocations = data.translucentLocations;
        this.scrollBounds = data.scrollBounds;
        this.sceneryAnimations = [];
        this.animatedLocTiles = new Map();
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
                this.indexBuffer = host.createIndexBuffer(this.terrainBuffer, data.indices);
            }
            this.heightMapTextureData = data.heightMapTextureData.length
                ? data.heightMapTextureData : existing.heightMapTextureData;
            this.heightMapTexture = data.heightMapTextureData.length
                ? createHeightMapTexture(host.gl, data.heightMapTextureData) : existing.heightMapTexture;
            const tileBytes = [this.tileRenderFlags, this.bridgeSurfaceFlags, this.tilePresenceByLevel,
                this.tileLocOffsetsByLevel, this.tileLocIdsByLevel, this.tileLocTypeRotByLevel]
                .flat().reduce((total, array) => total + (array?.byteLength ?? 0), 0);
            this.bytes = tileBytes + this.terrainBytes + (data.indices?.byteLength ?? 0) + data.geometry.byteLength + data.floor.byteLength +
                this.heightMapTextureData.byteLength * 2 + (data.locPickVertices?.byteLength ?? 0);
        } catch (error) {
            if (this.indexBuffer) host.gl.deleteBuffer(this.indexBuffer);
            if (this.terrainBuffer) host.releaseBuffer(this.terrainBuffer);
            host.releaseBuffer(this.buffer);
            throw error;
        }
    }

    get id() {
        return getMapSquareId(this.x >> 6, this.z >> 6);
    }

    getLocalTileSpan() {
        return 64;
    }

    getTileRenderFlag(level, tileX, tileY) {
        const span = this.getLocalTileSpan();
        if (tileX < 0 || tileY < 0 || tileX >= span || tileY >= span) return 0;
        return this.tileRenderFlags?.[level]?.[tileX * span + tileY] ?? 0;
    }

    isBridgeSurface(level, tileX, tileY) {
        const span = this.getLocalTileSpan();
        if (tileX < 0 || tileY < 0 || tileX >= span || tileY >= span) return false;
        return !!this.bridgeSurfaceFlags?.[level]?.[tileX * span + tileY];
    }

    // These separate scratch buffers stay aligned and are reused on the next query.
    getLocIdsAtLocal(level, localX, localY) {
        return this.getLocDataAtLocal(level, localX, localY, this.tileLocIdsByLevel, this.locIdsAtLocalBuffer);
    }

    getLocTypeRotsAtLocal(level, localX, localY) {
        return this.getLocDataAtLocal(level, localX, localY, this.tileLocTypeRotByLevel, this.locTypeRotsAtLocalBuffer);
    }

    getLocDataAtLocal(level, localX, localY, data, out) {
        out.length = 0;
        const span = this.getLocalTileSpan();
        const offsets = this.tileLocOffsetsByLevel?.[level];
        if (!offsets || localX < 0 || localY < 0 || localX >= span || localY >= span) return out;
        const index = (localY | 0) * span + (localX | 0);
        const values = data[level];
        for (let i = offsets[index]; i < offsets[index + 1]; i++) out.push(values[i]);
        return out;
    }

    getRenderBaseTileX() {
        return this.x;
    }

    getRenderBaseTileY() {
        return this.z;
    }

    installSceneryAnimations(tracks) {
        const ranges = [];
        const alphaStarts = new Set();
        const groups = new Map();
        const animatedLocTiles = new Map();
        let start = this.terrainEnd;
        let bytes = 0;
        try {
            for (const track of tracks) {
                if (track.opaqueCount) {
                    if (track.opaqueStart > start) ranges.push([start, track.opaqueStart - start]);
                    start = track.opaqueStart + track.opaqueCount;
                }
                if (track.translucentCount) alphaStarts.add(track.translucentStart);
                const geometry = track.geometry;
                let group = groups.get(geometry);
                if (!group) {
                    const buffer = this.host.createBuffer(geometry.vertices, true);
                    group = {buffer};
                    groups.set(geometry, group);
                    group.indexBuffer = this.host.createIndexBuffer(buffer, geometry.indices);
                    bytes += geometry.vertices.byteLength + geometry.indices.byteLength;
                }
                track.buffer = group.buffer;
                track.frames = geometry.ranges;
                if (track.pickLoc) {
                    if (!group.pickGeometry) {
                        group.pickGeometry = geometry;
                        bytes += geometry.vertices.byteLength + geometry.indices.byteLength;
                    }
                    track.pickGeometry = group.pickGeometry;
                    indexAnimatedLoc(animatedLocTiles, track);
                }
                delete track.geometry;
            }
        } catch (error) {
            for (const group of groups.values()) {
                if (group.indexBuffer) this.host.gl.deleteBuffer(group.indexBuffer);
                this.host.releaseBuffer(group.buffer);
            }
            throw error;
        }
        if (start < this.opaqueEnd) ranges.push([start, this.opaqueEnd - start]);
        this.opaqueRanges = ranges;
        this.translucentLocations = this.translucentLocations.filter(range => !alphaStarts.has(range.start));
        this.sceneryBuffers = Array.from(groups.values());
        this.sceneryAnimations = tracks;
        this.animatedLocTiles = animatedLocTiles;
        return bytes;
    }

    installInstanceLocTracks(locations, level) {
        for (const loc of locations) {
            const {packed, ...placement} = loc;
            if (placement.level !== level || !packed.vertices.length) continue;
            if (!this.locBuffers.has(packed)) {
                this.locBuffers.set(packed, this.host.createBuffer(packed.vertices));
                this.bytes += packed.vertices.byteLength * 2;
            }
            const bounds = {
                min: packed.min.map((value, axis) => value + loc.offset[axis]),
                max: packed.max.map((value, axis) => value + loc.offset[axis]),
            };
            this.bounds ??= {min: [Infinity, Infinity, Infinity], max: [-Infinity, -Infinity, -Infinity]};
            for (let axis = 0; axis < 3; axis++) {
                this.bounds.min[axis] = Math.min(this.bounds.min[axis], bounds.min[axis]);
                this.bounds.max[axis] = Math.max(this.bounds.max[axis], bounds.max[axis]);
            }
            const timeline = animationTrack(packed.durations, packed.loopStart, null, []);
            const phase = packed.looping && loc.randomStart ? Math.random() * timeline.duration : 0;
            const track = {...placement, bounds, frames: packed.frames, looping: packed.looping,
                baseFrame: packed.baseFrame, timeline, started: performance.now() - phase,
                buffer: this.locBuffers.get(packed)};
            if (track.pickLoc) {
                track.pickGeometry = packed;
                indexAnimatedLoc(this.animatedLocTiles, track);
            }
            this.locTracks.push(track);
        }
    }

    updateAnimatedLocs(now) {
        let nextFrame = Infinity;
        for (const tracks of [this.sceneryAnimations, this.locTracks]) {
            for (const track of tracks) {
                const elapsed = now - track.started;
                const pose = track.looping || elapsed < track.timeline.duration
                    ? samplePose(track.timeline, elapsed) : null;
                track.frame = pose?.index ?? -1;
                if (pose) nextFrame = Math.min(nextFrame, now + pose.remaining);
            }
        }
        return nextFrame;
    }

    delete(replacement) {
        for (const group of this.sceneryBuffers ?? []) {
            this.host.gl.deleteBuffer(group.indexBuffer);
            this.host.releaseBuffer(group.buffer);
        }
        for (const buffer of this.locBuffers.values()) this.host.releaseBuffer(buffer);
        if (this.indexBuffer) this.host.gl.deleteBuffer(this.indexBuffer);
        if (this.terrainBuffer) this.host.releaseBuffer(this.terrainBuffer);
        this.host.releaseBuffer(this.buffer);
        if (this.heightMapTexture !== replacement?.heightMapTexture)
            this.host.gl.deleteTexture(this.heightMapTexture);
    }
}
