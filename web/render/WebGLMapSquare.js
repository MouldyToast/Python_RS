import { CollisionMap } from "../rs/scene/CollisionMap.js";
import { objSurfaceHeightAt } from "../rs/scene/ObjSurfaceHeights.js";
import { LocAnimated } from "./loc/LocAnimated.js";
import { animationTrack } from "../scene_actor.js";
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

export function createModelInfoTexture(gl, data) {
    const texture = gl.createTexture();
    if (!texture) throw new Error("Could not allocate the scenery model-info texture.");
    gl.activeTexture(gl.TEXTURE4);
    const previous = gl.getParameter(gl.TEXTURE_BINDING_2D);
    try {
        gl.bindTexture(gl.TEXTURE_2D, texture);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA16UI, 16, data.length / 64, 0, gl.RGBA_INTEGER, gl.UNSIGNED_SHORT, data);
    } catch (error) {
        gl.deleteTexture(texture);
        throw error;
    } finally {
        gl.bindTexture(gl.TEXTURE_2D, previous);
        gl.activeTexture(gl.TEXTURE0);
    }
    return texture;
}

function expandedScenery(data) {
    if (!data?.nativeScenery) return data?.geometry;
    const {sceneryDrawRanges, sceneryDrawRangesAlpha} = data;
    const requiresExpanded = commands => commands.ungrouped.length ||
        commands.full.some(range => !range.native) || commands.lod.some(range => !range.native);
    if (requiresExpanded(sceneryDrawRanges) || requiresExpanded(sceneryDrawRangesAlpha)) return data.geometry;
}

function takePreparedBuffer(prepared, data) {
    const buffer = prepared?.get(data);
    prepared?.delete(data);
    return buffer;
}

function releasePreparedBuffers(host, prepared) {
    if (prepared) for (const buffer of prepared.values()) host.releaseBuffer(buffer);
}

function mergeBounds(...bounds) {
    const present = bounds.filter(Boolean);
    if (!present.length) return null;
    return {
        min: [0, 1, 2].map(axis => Math.min(...present.map(bounds => bounds.min[axis]))),
        max: [0, 1, 2].map(axis => Math.max(...present.map(bounds => bounds.max[axis]))),
    };
}

function instanceLocBounds(packed, offset) {
    return {
        min: packed.min.map((value, axis) => value + offset[axis]),
        max: packed.max.map((value, axis) => value + offset[axis]),
    };
}

export class WebGLMapSquare {
    static pendingGeometry = new Map();
    locIdsAtLocalBuffer = [];
    locTypeRotsAtLocalBuffer = [];
    interactionPlane = -1;

    static prepareLoad(host, data) {
        const sources = [expandedScenery(data), expandedScenery(data.doors)].filter(Boolean).map(data => ({data}));
        for (const vertices of [data.nativeScenery?.vertices, data.doors?.nativeScenery?.vertices, data.terrainVertices]) {
            if (vertices?.length) sources.push({data: vertices, packed: true});
        }
        if (sources.reduce((bytes, source) => bytes + source.data.byteLength, 0) <= MapGeometryUpload.FRAME_BYTES) return true;
        let upload = this.pendingGeometry.get(data);
        if (!upload) {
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
        this.drawRanges = data.drawRanges;
        this.drawRangesLod = data.drawRangesLod;
        this.roofTerrainPlanes = data.roofTerrainPlanes;
        this.terrainPickTileOffsets = data.terrainPickTileOffsets;
        this.terrainPickTriangles = data.terrainPickTriangles;
        this.terrainPickVertices = data.terrainPickVertices;
        this.terrainPickPlanes = data.terrainPickPlanes;
        this.roofLocPlanes = data.roofLocPlanes;
        this.bounds = data.bounds;
        this.terrainEnd = data.terrainEnd;
        this.indexCount = data.indices?.length ?? 0;
        this.opaqueEnd = data.opaqueEnd;
        this.staticLocRanges = data.staticLocRanges;
        this.sceneryRanges = data.sceneryRanges;
        this.sceneryDrawRanges = data.sceneryDrawRanges;
        this.sceneryDrawRangesAlpha = data.sceneryDrawRangesAlpha;
        this.refreshLocSceneMetadata(data);
        this.terrainBounds = data.terrainBounds;
        this.terrainScrollBounds = data.terrainScrollBounds;
        this.locBounds = data.bounds;
        const expanded = expandedScenery(data);
        this.locBytes = (expanded?.byteLength ?? 0) + (this.roofLocPlanes?.byteLength ?? 0);
        this.translucentLocations = data.translucentLocations;
        this.locScrollBounds = data.scrollBounds;
        this.sceneryAnimations = [];
        this.locsAnimated = [];
        this.opaqueRanges = [[this.terrainEnd, this.opaqueEnd - this.terrainEnd]];
        this.locBuffers = new Map();
        this.locTracks = [];
        this.sceneryStarts = new Map(data.animatedLocations.length ? existing?.sceneryStarts : undefined);
        for (const track of existing?.sceneryAnimations ?? []) {
            if (track.frame === -1) this.sceneryStarts.delete(track.key);
        }
        const prepared = WebGLMapSquare.takePreparedLoad(data);
        try {
            if (expanded) this.buffer = takePreparedBuffer(prepared, expanded) ?? host.createBuffer(expanded);
            this.nativeScenery = this.createSceneryGeometry(data.nativeScenery, prepared);
            this.locBytes += this.nativeScenery?.bytes ?? 0;
            if (data.doors) this.doors = this.createDoorGeometry(data.doors, prepared);
            this.terrainBytes = (data.terrainVertices?.byteLength ?? 0) + (this.roofTerrainPlanes?.byteLength ?? 0) +
                (this.terrainPickTileOffsets?.byteLength ?? 0) + (this.terrainPickTriangles?.byteLength ?? 0) +
                (this.terrainPickVertices?.byteLength ?? 0) + (this.terrainPickPlanes?.byteLength ?? 0);
            if (this.indexCount) {
                this.terrainBuffer = takePreparedBuffer(prepared, data.terrainVertices) ?? host.createBuffer(data.terrainVertices, true);
                this.indexBuffer = host.createIndexBuffer(this.terrainBuffer, data.indices);
            }
            this.heightMapTextureData = data.heightMapTextureData.length
                ? data.heightMapTextureData : existing.heightMapTextureData;
            this.heightMapTexture = data.heightMapTextureData.length
                ? createHeightMapTexture(host.gl, data.heightMapTextureData) : existing.heightMapTexture;
            this.bytes = this.tileBytes + this.terrainBytes + (data.indices?.byteLength ?? 0) + this.locBytes +
                (this.doors?.bytes ?? 0) + data.floor.byteLength + this.heightMapTextureData.byteLength * 2;
            this.updateLocBounds();
        } catch (error) {
            if (this.indexBuffer) host.gl.deleteBuffer(this.indexBuffer);
            if (this.terrainBuffer) host.releaseBuffer(this.terrainBuffer);
            this.deleteDoorGeometry(this.doors);
            this.deleteSceneryGeometry(this.nativeScenery);
            if (this.buffer) host.releaseBuffer(this.buffer);
            throw error;
        } finally {
            releasePreparedBuffers(host, prepared);
        }
    }

    refreshLocSceneMetadata(data) {
        this.collisionMaps = data.collisionDatas?.map(CollisionMap.fromData);
        this.objSurfaceHeights = data.objSurfaceHeights ?? this.objSurfaceHeights;
        this.instanceLocs = data.instanceLocs;
        this.tileRenderFlags = data.tileRenderFlags;
        this.bridgeSurfaceFlags = data.bridgeSurfaceFlags;
        this.tilePresenceByLevel = data.tilePresenceByLevel;
        this.tileLocOffsetsByLevel = data.tileLocOffsetsByLevel;
        this.tileLocIdsByLevel = data.tileLocIdsByLevel;
        this.tileLocTypeRotByLevel = data.tileLocTypeRotByLevel;
        this.tileBytes = [this.tileRenderFlags, this.bridgeSurfaceFlags, this.tilePresenceByLevel,
            this.tileLocOffsetsByLevel, this.tileLocIdsByLevel, this.tileLocTypeRotByLevel, this.objSurfaceHeights, this.collisionMaps?.map(map => map.flags)]
            .flat().reduce((total, array) => total + (array?.byteLength ?? 0), 0);
    }

    createSceneryGeometry(data, prepared) {
        if (!data) return;
        const {vertices, indices, modelTextureData} = data;
        const buffer = takePreparedBuffer(prepared, vertices) ?? this.host.createBuffer(vertices, true);
        let indexBuffer;
        try {
            indexBuffer = this.host.createIndexBuffer(buffer, indices);
            const modelInfoTexture = createModelInfoTexture(this.host.gl, modelTextureData);
            return {buffer, indexBuffer, modelInfoTexture,
                bytes: vertices.byteLength + indices.byteLength + modelTextureData.byteLength};
        } catch (error) {
            if (indexBuffer) this.host.gl.deleteBuffer(indexBuffer);
            this.host.releaseBuffer(buffer);
            throw error;
        }
    }

    deleteSceneryGeometry(scenery) {
        if (!scenery) return;
        this.host.releaseBuffer(scenery.buffer);
        this.host.gl.deleteBuffer(scenery.indexBuffer);
        this.host.gl.deleteTexture(scenery.modelInfoTexture);
    }

    createDoorGeometry(doors, prepared) {
        const {geometry, nativeScenery: data, ...ranges} = doors;
        const expanded = expandedScenery(doors);
        const buffer = expanded?.length
            ? takePreparedBuffer(prepared, expanded) ?? this.host.createBuffer(expanded) : undefined;
        try {
            const nativeScenery = this.createSceneryGeometry(data, prepared);
            return {...ranges, buffer, nativeScenery, opaqueRanges: [[0, doors.opaqueEnd]],
                bytes: (expanded?.byteLength ?? 0) + (nativeScenery?.bytes ?? 0) + (doors.roofLocPlanes?.byteLength ?? 0)};
        } catch (error) {
            if (buffer) this.host.releaseBuffer(buffer);
            throw error;
        }
    }

    deleteDoorGeometry(doors) {
        if (doors?.buffer) this.host.releaseBuffer(doors.buffer);
        this.deleteSceneryGeometry(doors?.nativeScenery);
    }

    updateLocBounds() {
        this.bounds = mergeBounds(this.terrainBounds, this.locBounds, this.doors?.bounds,
            ...this.sceneryAnimations.map(track => track.bounds), ...(this.locTracks ?? []).map(track => track.bounds));
        this.scrollBounds = mergeBounds(this.terrainScrollBounds, this.locScrollBounds, this.doors?.scrollBounds,
            ...this.sceneryAnimations.filter(track => track.usesScrollingTexture).map(track => track.bounds));
    }

    refreshDoorGeometry(data) {
        const prepared = WebGLMapSquare.takePreparedLoad(data);
        let doors;
        try {
            doors = this.createDoorGeometry(data.doors, prepared);
        } finally {
            releasePreparedBuffers(this.host, prepared);
        }
        const previous = this.doors;
        const tileBytes = this.tileBytes;
        this.doors = doors;
        this.refreshLocSceneMetadata(data);
        this.updateLocBounds();
        this.deleteDoorGeometry(previous);
        return doors.bytes - (previous?.bytes ?? 0) + this.tileBytes - tileBytes;
    }

    refreshLocGeometry(data, tracks, instanceLocations) {
        const prepared = WebGLMapSquare.takePreparedLoad(data);
        let buffer, doors, nativeScenery;
        let delta;
        const expanded = expandedScenery(data);
        try {
            if (expanded) buffer = takePreparedBuffer(prepared, expanded) ?? this.host.createBuffer(expanded);
            nativeScenery = this.createSceneryGeometry(data.nativeScenery, prepared);
            if (data.doors) doors = this.createDoorGeometry(data.doors, prepared);
            if (instanceLocations) {
                delta = this.installInstanceLocTracks(instanceLocations);
                this.opaqueRanges = [[data.terrainEnd, data.opaqueEnd - data.terrainEnd]];
                this.translucentLocations = data.translucentLocations;
                this.animatedAlphaStarts = undefined;
            } else {
                delta = this.installSceneryAnimations(tracks, data);
            }
        } catch (error) {
            if (buffer) this.host.releaseBuffer(buffer);
            this.deleteDoorGeometry(doors);
            this.deleteSceneryGeometry(nativeScenery);
            throw error;
        } finally {
            releasePreparedBuffers(this.host, prepared);
        }

        const previousBuffer = this.buffer;
        const tileBytes = this.tileBytes;
        this.buffer = buffer;
        this.roofLocPlanes = data.roofLocPlanes;
        const locBytes = (expanded?.byteLength ?? 0) + (nativeScenery?.bytes ?? 0) + (this.roofLocPlanes?.byteLength ?? 0);
        delta += locBytes - this.locBytes;
        this.locBytes = locBytes;
        this.deleteSceneryGeometry(this.nativeScenery);
        this.nativeScenery = nativeScenery;
        this.terrainEnd = data.terrainEnd;
        this.opaqueEnd = data.opaqueEnd;
        this.staticLocRanges = data.staticLocRanges;
        this.sceneryRanges = data.sceneryRanges;
        this.sceneryDrawRanges = data.sceneryDrawRanges;
        this.sceneryDrawRangesAlpha = data.sceneryDrawRangesAlpha;
        this.locBounds = data.bounds;
        this.locScrollBounds = data.scrollBounds;
        if (doors) {
            delta += doors.bytes - (this.doors?.bytes ?? 0);
            this.deleteDoorGeometry(this.doors);
            this.doors = doors;
        }
        this.refreshLocSceneMetadata(data);
        this.updateLocBounds();
        if (previousBuffer) this.host.releaseBuffer(previousBuffer);
        return delta + this.tileBytes - tileBytes;
    }

    static takePreparedLoad(data) {
        const prepared = this.pendingGeometry.get(data)?.take();
        this.pendingGeometry.delete(data);
        return prepared;
    }

    get id() {
        return getMapSquareId(this.x >> 6, this.z >> 6);
    }

    getLocalTileSpan() {
        return 64;
    }

    getRoofColumnGeometry(tileX, tileZ) {
        const span = this.getLocalTileSpan();
        if (tileX < 0 || tileZ < 0 || tileX >= span || tileZ >= span) return {surfacePlanes: 0, attachmentPlanes: 0};
        const tile = tileZ * span + tileX;
        const locPlanes = (this.roofLocPlanes?.[tile] ?? 0) | (this.doors?.roofLocPlanes?.[tile] ?? 0);
        return {
            surfacePlanes: (this.roofTerrainPlanes?.[tile] ?? 0) | (locPlanes & 15),
            attachmentPlanes: locPlanes >> 4,
        };
    }

    getCollisionFlag(level, tileX, tileY) {
        const map = this.collisionMaps?.[level];
        if (!map) return;
        const border = (map.sizeX - this.getLocalTileSpan()) >> 1;
        const x = tileX + border, y = tileY + border;
        if (map.isWithinBounds(x, y)) return map.getFlag(x, y);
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

    getObjSurfaceHeight(level, x, z) {
        return objSurfaceHeightAt(this.objSurfaceHeights, level, x, z);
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

    installSceneryAnimations(tracks, data = this) {
        const ranges = [];
        const alphaStarts = new Set();
        const groups = new Map();
        const previous = new Set(this.sceneryBuffers);
        const used = new Set();
        let start = data.terrainEnd;
        let bytes = 0;
        try {
            for (const track of tracks) {
                if (track.opaqueCount) {
                    if (track.opaqueStart > start) ranges.push([start, track.opaqueStart - start]);
                    start = track.opaqueStart + track.opaqueCount;
                }
                if (track.translucentCount) alphaStarts.add(track.translucentStart);
                const geometry = track.geometry;
                let group = track.group ?? groups.get(geometry);
                if (!group) {
                    const buffer = this.host.createBuffer(geometry.vertices, true);
                    group = {buffer, bytes: geometry.vertices.byteLength + geometry.indices.byteLength};
                    groups.set(geometry, group);
                    group.indexBuffer = this.host.createIndexBuffer(buffer, geometry.indices);
                    bytes += group.bytes;
                }
                used.add(group);
                track.group = group;
                track.buffer = group.buffer;
                if (geometry) track.frames = geometry.ranges;
                delete track.geometry;
            }
        } catch (error) {
            for (const group of groups.values()) {
                if (group.indexBuffer) this.host.gl.deleteBuffer(group.indexBuffer);
                this.host.releaseBuffer(group.buffer);
            }
            throw error;
        }
        if (start < data.opaqueEnd) ranges.push([start, data.opaqueEnd - start]);
        this.opaqueRanges = ranges;
        this.translucentLocations = data.translucentLocations.filter(range => !alphaStarts.has(range.start));
        this.animatedAlphaStarts = alphaStarts;
        for (const group of previous) {
            if (used.has(group)) continue;
            this.host.gl.deleteBuffer(group.indexBuffer);
            this.host.releaseBuffer(group.buffer);
            bytes -= group.bytes;
        }
        this.sceneryBuffers = [...used];
        this.sceneryAnimations = tracks;
        this.locsAnimated = tracks.flatMap(track => track.locsAnimated ?? []);
        this.sceneryStarts = new Map(tracks.map(track => [track.key, track.started]));
        return bytes;
    }

    installInstanceLocTracks(locations) {
        const previous = new Map(this.locTracks.map(track => [track.geometryKey, track]));
        const buffers = new Map();
        const tracks = [];
        let bytes = 0;
        try {
            for (const loc of locations) {
                const prior = previous.get(loc.geometryKey);
                if (loc.resident) {
                    if (!prior) throw new Error("Missing resident instance loc animation");
                    if (loc.offset) {
                        const {entityPosition, resident, ...placement} = loc;
                        tracks.push({...prior, ...placement, bounds: instanceLocBounds(prior.packed, loc.offset),
                            locsAnimated: prior.locsAnimated.map(locAnimated => ({...locAnimated, ...entityPosition}))});
                    } else {
                        tracks.push(prior);
                    }
                    buffers.set(prior.packed, prior.buffer);
                    continue;
                }
                const {packed, ...placement} = loc;
                if (!packed.vertices.length) continue;
                let buffer = buffers.get(packed);
                if (!buffer) {
                    let vertices = packed.vertices;
                    if (packed.textureIds?.size) {
                        vertices = vertices.slice();
                        for (let i = 8; i < vertices.length; i += 9) {
                            const texture = Math.floor(vertices[i]);
                            if (texture >= 0) vertices[i] += (this.host.textureLayers.get(texture) ?? -1) - texture;
                        }
                    }
                    buffer = this.host.createBuffer(vertices);
                    buffers.set(packed, buffer);
                    bytes += packed.vertices.byteLength * 2;
                }
                const bounds = instanceLocBounds(packed, loc.offset);
                const timeline = animationTrack(packed.durations, packed.loopStart, null, []);
                const phase = packed.looping && loc.randomStart ? Math.random() * timeline.duration : 0;
                // Deck geometry can arrive several client cycles after the packet.
                const receivedAt = this.locAnimationOverrides?.get(loc.packetSlot)?.receivedAt;
                const started = loc.preparedOrigin ? undefined : receivedAt ?? performance.now() - phase;
                tracks.push({...placement, packed, bounds, frames: packed.frames, looping: packed.looping,
                    baseFrame: packed.baseFrame, timeline, started, buffer});
            }
        } catch (error) {
            for (const [packed, buffer] of buffers) {
                if (!this.locBuffers.has(packed)) this.host.releaseBuffer(buffer);
            }
            throw error;
        }
        for (const [packed, buffer] of this.locBuffers) {
            if (buffers.has(packed)) continue;
            this.host.releaseBuffer(buffer);
            bytes -= packed.vertices.byteLength * 2;
        }
        this.locBuffers = buffers;
        this.locTracks = tracks;
        this.locsAnimated = this.sceneryAnimations.concat(tracks).flatMap(track => track.locsAnimated ?? []);
        return bytes;
    }

    updateAnimatedLocs(now) {
        let nextFrame = Infinity;
        for (const tracks of [this.sceneryAnimations, this.locTracks]) {
            for (const track of tracks) {
                nextFrame = Math.min(nextFrame, LocAnimated.update(track, now));
            }
        }
        return nextFrame;
    }

    delete(replacement) {
        this.deleted = true;
        for (const group of this.sceneryBuffers ?? []) {
            this.host.gl.deleteBuffer(group.indexBuffer);
            this.host.releaseBuffer(group.buffer);
        }
        for (const buffer of this.locBuffers.values()) this.host.releaseBuffer(buffer);
        if (this.indexBuffer) this.host.gl.deleteBuffer(this.indexBuffer);
        if (this.terrainBuffer) this.host.releaseBuffer(this.terrainBuffer);
        if (this.buffer) this.host.releaseBuffer(this.buffer);
        this.deleteSceneryGeometry(this.nativeScenery);
        this.deleteDoorGeometry(this.doors);
        if (this.heightMapTexture !== replacement?.heightMapTexture)
            this.host.gl.deleteTexture(this.heightMapTexture);
    }
}
