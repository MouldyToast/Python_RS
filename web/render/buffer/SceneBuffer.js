import { TILE_FLAG_BRIDGE, TILE_FLAG_VIS_BELOW, tileDrawPlane } from "../../game/scene/TileRenderFlags.js";
import { Int32IndexMap } from "../../common/utils/Int32IndexMap.js";
import { Scene } from "../../rs/scene/Scene.js";
import { sceneryVisibleOnLevel } from "../../scene_geometry.js";
import { addUncoveredTerrain, floorCoverage } from "../loader/FloorCover.js";
import { addFarTerrainChunk } from "../loader/FarScene.js";
import { IndexBuffer } from "./IndexBuffer.js";
import { VertexBuffer } from "./VertexBuffer.js";
import { OverlayFloorType } from "../../rs/config/floortype/OverlayFloorType.js";
import { addHdTerrainGapTile, terrainGapFaces, nearestBankColor, isShoreline, findSceneryCutouts, linkedWaterFillsGap, uncoveredGroundFaces } from "../loader/HdTerrainGaps.js";
import { TILE_FACES, underlayVertexHsl } from "../../rs/scene/SceneTileModel.js";
import { adjustHslLight, clampModelLight, faceColor } from "../../rs/util/ColorUtil.js";
import { NULL_DRAW_RANGE, newDrawRange } from "../DrawRange.js";
import { actorGeometry } from "../../scene_geometry.js";

// The interleaved actor format stores three nine-float vertices per face.
const FACE_STRIDE = 27;

function terrainCornerColor(packed, light) {
    return faceColor(adjustHslLight(packed, light));
}

// Scene.calculateTileLights uses signed cache heights and truncates before adding ambient.
const TERRAIN_LIGHT_INTENSITY = (Math.trunc(Math.hypot(50, 10, 50)) * 768) >> 8;

function getActorFacesFiltered(meshes, restMeshes, transparentTextures) {
    const opaque = [], alpha = [];
    let offset = 0;
    for (const [part, mesh] of meshes.entries()) {
        const rest = restMeshes[part];
        for (let face = 0; face < mesh.faces.length / 4; face++) {
            if (mesh.hiddenFaces?.[face]) continue;
            const source = offset;
            offset += FACE_STRIDE;
            const opacity = mesh.faceOpacities?.[face] ?? 255;
            if (opacity === 0) continue;
            const texture = rest.materials?.[face]?.[0];
            if (opacity < 255 || transparentTextures?.has(texture)) {
                const priority = rest.faceRenderLayers?.[face] ?? rest.renderLayer ??
                    rest.facePriorities?.[face] ?? rest.priority ?? 0;
                alpha.push({source, priority});
            } else {
                opaque.push(source);
            }
        }
    }
    alpha.sort((a, b) => a.priority - b.priority);
    return {opaque, alpha};
}

export function buildNpcGeometry(meshes, scale, options, transparentTextures) {
    const geometry = actorGeometry(meshes, scale, undefined, options);
    const {opaque, alpha} = getActorFacesFiltered(meshes, options.restMeshes ?? meshes, transparentTextures);
    const opaqueEnd = opaque.length * FACE_STRIDE;
    if (!alpha.length && opaqueEnd === geometry.length) return {geometry, opaqueEnd};
    const ordered = new Float32Array(opaqueEnd + alpha.length * FACE_STRIDE);
    let dest = 0;
    function copy(source) {
        ordered.set(geometry.subarray(source, source + FACE_STRIDE), dest);
        dest += FACE_STRIDE;
    }
    for (const source of opaque) copy(source);
    for (const {source} of alpha) copy(source);
    return {geometry: ordered, opaqueEnd};
}

// Filtered faces belong to one writer and expire on its next filtered call.
export class ModelFaceScratch {
    pool = [];
    list = [];

    face(n) {
        return this.pool[n] ??= {index: 0, alpha: 0, priority: 0, renderLayer: undefined, textureId: -1};
    }
}

function faceTransparencyToAlpha(value) {
    return Math.min(255, 256 - (value === -1 ? 253 : value & 255));
}

export function isModelFaceTransparent(textures, face) {
    return face.alpha < 255 || (face.textureId !== -1 && textures.has(face.textureId));
}

const FACE_COUNTS = new Int32Array(2);

// Consume both counts before counting another group.
export function countModelFaces(model, textures) {
    FACE_COUNTS.fill(0);
    for (let i = 0; i < model.faceCount; i++) {
        if (model.faceColors3[i] === -2) continue;
        const texture = model.faceTextures?.[i] ?? -1;
        const alpha = model.faceAlphas ? faceTransparencyToAlpha(model.faceAlphas[i]) : 255;
        if (alpha === 0) continue;
        FACE_COUNTS[alpha < 255 || (texture !== -1 && textures.has(texture)) ? 1 : 0]++;
    }
    return FACE_COUNTS;
}

export function getModelFaces(model) {
    return getModelFacesFiltered(model);
}

export function getModelFacesFiltered(model, textures, transparent, scratch) {
    const faces = scratch ? scratch.list : [];
    let count = 0;
    for (let index = 0; index < model.faceCount; index++) {
        if (model.faceColors3[index] === -2) continue;
        const textureId = model.faceTextures?.[index] ?? -1;
        const alpha = model.faceAlphas ? faceTransparencyToAlpha(model.faceAlphas[index]) : 255;
        if (alpha === 0) continue;
        if (transparent !== undefined &&
            (alpha < 255 || (textureId !== -1 && textures.has(textureId))) !== transparent) continue;
        const face = scratch ? scratch.face(count) : {};
        face.index = index;
        face.alpha = alpha;
        face.priority = model.faceRenderPriorities?.[index] ?? 0;
        face.renderLayer = model.faceRenderLayers?.[index];
        face.textureId = textureId;
        faces[count++] = face;
    }
    faces.length = count;
    if (transparent && faces.some(face => (face.renderLayer ?? face.priority) !== (faces[0].renderLayer ?? faces[0].priority))) {
        faces.sort((a, b) => (a.renderLayer ?? a.priority) - (b.renderLayer ?? b.priority));
    }
    return faces;
}

function emptyBounds() {
    return {min: [Infinity, Infinity, Infinity], max: [-Infinity, -Infinity, -Infinity]};
}

function extend({min, max}, x, y, z) {
    min[0] = Math.min(min[0], x);
    min[1] = Math.min(min[1], y);
    min[2] = Math.min(min[2], z);
    max[0] = Math.max(max[0], x);
    max[1] = Math.max(max[1], y);
    max[2] = Math.max(max[2], z);
}

export function mergeBounds(a, b) {
    if (!a || !b) return a ?? b;
    return {min: a.min.map((value, axis) => Math.min(value, b.min[axis])),
        max: a.max.map((value, axis) => Math.max(value, b.max[axis]))};
}

export function geometryBounds(range, start = 0, count = range.length, bounds = emptyBounds()) {
    const {min, max} = bounds;
    for (let vertex = start; vertex < start + count; vertex += 9) {
        for (let axis = 0; axis < 3; axis++) {
            const value = range[vertex + axis];
            min[axis] = Math.min(min[axis], value);
            max[axis] = Math.max(max[axis], value);
        }
    }
    return min[0] === Infinity ? null : bounds;
}

export const ContourGroundType = Object.freeze({
    CENTER_TILE: 0,
    VERTEX: 1,
    NONE: 2,
    TERRAIN: 3,
});

// The stock model-info texture stores one header per draw, followed by the
// instance records addressed by that header and gl_InstanceID.
export function createModelInfoTextureData(commands) {
    const instances = commands.reduce((count, command) => count + command.instances.length, 0);
    const texels = commands.length + instances;
    const textureData = new Uint16Array(Math.max(1, Math.ceil(texels / 16)) * 16 * 4);
    let next = commands.length;
    for (const [drawId, command] of commands.entries()) {
        textureData[drawId * 4] = next;
        for (const model of command.instances) {
            const offset = next++ * 4;
            textureData[offset] = model.sceneX | (model.level << 14);
            textureData[offset + 1] = model.sceneZ | ((model.contourGround ?? ContourGroundType.NONE) << 14);
            // Bit 5 keeps a complete ground covering aligned with the tile edges.
            textureData[offset + 2] = (model.priority & 7) | ((model.interactId >> 16) << 3) |
                ((model.interactId === 0xffff ? 0 : 1) << 4) | (model.floorCover ? 32 : 0) | (model.planeCullLevel << 6) |
                (Math.round(model.heightOffset / 8) << 8);
            textureData[offset + 3] = model.interactId;
        }
    }
    return textureData;
}

// Ground items and instance sources use nine floats and source texture IDs
// until their texture slots are known. Both rest and animated corners use this layout.
function sourceLayer(model, face, bands) {
    return model.faceRenderLayers?.[face] ?? bands?.[model.faceRenderPriorities[face] & 255] ?? 0;
}

function appendSourceCorner(target, model, face, corner, textureIds, x, y, z, ys, priority) {
    const vertex = (corner === 0 ? model.indices1 : corner === 1 ? model.indices2 : model.indices3)[face];
    const color = model.faceColors3[face] === -1 || !corner ? model.faceColors1[face] :
        corner === 1 ? model.faceColors2[face] : model.faceColors3[face];
    const transparency = model.faceAlphas?.[face] ?? 0;
    const alpha = transparency === -1 ? 253 : transparency & 255;
    const texture = model.faceTextures?.[face] ?? -1;
    if (texture >= 0) textureIds.add(texture);
    const shade = texture < 0 ? -1 - (color & 65535) : clampModelLight(color) / 128;
    const uv = face * 6 + corner * 2;
    target.push((x + model.verticesX[vertex]) / 128, -(y + ys[vertex]) / 128, (z + model.verticesZ[vertex]) / 128,
        shade, texture < 0 ? 0 : shade, texture < 0 ? 0 : shade,
        model.uvs?.[uv] ?? 0, model.uvs?.[uv + 1] ?? 0, texture + (priority & 7) / 8 + alpha / 2048);
}

export class SceneBuffer {
    addModelVertices(model, offsetX, height, offsetZ, vertices, alphaVertices, textureIds, doubleSided = false) {
        const ys = model.contourVerticesY ?? model.verticesY;
        const bands = model.faceRenderPriorities && VertexBuffer.packedPriorities(model.faceRenderPriorities);
        for (const [transparent, target] of [[false, vertices], [true, alphaVertices]]) {
            const faces = getModelFacesFiltered(model, this.transparentTextures, transparent, this.faceScratch);
            for (const {index} of faces) {
                const priority = sourceLayer(model, index, bands);
                for (let i = 0; i < (doubleSided ? 6 : 3); i++) {
                    appendSourceCorner(target, model, index, i < 3 ? i : 5 - i, textureIds,
                        offsetX - 4096, height + 192, offsetZ - 4096, ys, priority);
                }
            }
        }
    }

    constructor(transparentTextures = new Set(), textureIdIndexMap, scrollingLayers, allPlanes = false) {
        if (textureIdIndexMap) {
            this.textureIdIndexMap = textureIdIndexMap;
            this.vertexBuf = new VertexBuffer(1024);
            this.resetCommands();
            this.scrollingLayers = scrollingLayers;
            this.allPlanes = allPlanes;
            this.triangle = new Int32Array(3);
            this.modelOffset = new Float64Array(3);
        }
        this.transparentTextures = transparentTextures;
        this.indices = new IndexBuffer();
        this.faceScratch = new ModelFaceScratch();
        this.models = [];
        this.vertexCount = 0;
    }

    // Build into the parent's typed buffers. Only command lists, native
    // selectors and the vertex lookup are local to a chunk.
    *buildChunk(build, models) {
        const vertexOffset = this.vertexBuf.count, indexOffset = this.indices.length;
        const outer = this.commandLists(), outerLocal = this.chunkLocal;
        const outerVertexIndices = this.vertexBuf.vertexIndices;
        const vertexIndices = this.chunkVertexIndices ??= new Int32IndexMap();
        vertexIndices.clear();
        this.vertexBuf.vertexIndices = vertexIndices;
        this.chunkLocal = true;
        this.resetCommands();
        let lists;
        try {
            yield* build;
            lists = this.commandLists();
        } finally {
            Object.assign(this, outer);
            this.vertexBuf.vertexIndices = outerVertexIndices;
            this.chunkLocal = outerLocal;
            // No incomplete chunk may become the prefix of another attempt.
            if (!lists) {
                this.vertexBuf.count = vertexOffset;
                this.indices.length = indexOffset;
            }
        }
        const end = globalThis.sceneProbe?.span("locBuffers");
        const commands = this.placementCommands(lists, -indexOffset * 4);
        this.appendCommands(lists, models);
        end?.();
        return {vertexOffset, vertexCount: this.vertexBuf.count - vertexOffset,
            indexOffset, indexCount: this.indices.length - indexOffset, commands};
    }

    resetCommands() {
        this.sceneryCommands = [];
        this.opaque = {full: [], lod: [], ungrouped: []};
        this.alpha = {full: [], lod: [], ungrouped: []};
        this.animatedLocations = [];
        this.opaqueLength = this.alphaLength = 0;
        this.bounds = this.scrollBounds = null;
    }

    commandLists() {
        const {sceneryCommands, opaque, alpha, animatedLocations, opaqueLength, alphaLength, bounds, scrollBounds} = this;
        return {sceneryCommands, opaque, alpha, animatedLocations, opaqueLength, alphaLength, bounds, scrollBounds};
    }

    // addCommand has already stripped the model from each instance. Capture
    // byte offsets relative to the chunk and preserve aliases across lists.
    placementCommands(lists, byteDelta) {
        const copies = new Map();
        const result = {...lists};
        for (const pass of ["opaque", "alpha"]) {
            result[pass] = {};
            for (const tier of ["full", "lod", "ungrouped"]) {
                result[pass][tier] = lists[pass][tier].map(range => {
                    const cmd = range.native;
                    let native = copies.get(cmd);
                    if (!native) {
                        native = {...cmd, offset: cmd.offset + byteDelta};
                        if (cmd.segments) native.segments = cmd.segments.map(segment => ({
                            ...segment, offset: segment.offset + byteDelta,
                        }));
                        copies.set(cmd, native);
                    }
                    return {...range, native};
                });
            }
        }
        return result;
    }

    appendCommands(lists, models) {
        const drawBase = this.sceneryCommands.length;
        for (const command of lists.sceneryCommands) this.sceneryCommands.push(command);
        const seen = new Set();
        for (const pass of ["opaque", "alpha"]) {
            const base = pass === "opaque" ? this.opaqueLength : this.alphaLength;
            for (const tier of ["full", "lod", "ungrouped"]) {
                for (const range of lists[pass][tier]) {
                    if (!seen.has(range.native)) {
                        range.native.drawId += drawBase;
                        seen.add(range.native);
                    }
                    if (tier === "ungrouped") range.start += base;
                    this[pass][tier].push(range);
                }
            }
        }
        for (const loc of lists.animatedLocations) {
            if (!loc.opaqueCount && !loc.translucentCount) continue;
            const {partCount, ...range} = loc;
            this.animatedLocations.push({...range, index: models[loc.index].placementIndex,
                opaqueStart: loc.opaqueStart + this.opaqueLength, translucentStart: loc.translucentStart + this.alphaLength});
        }
        this.opaqueLength += lists.opaqueLength;
        this.alphaLength += lists.alphaLength;
        this.bounds = mergeBounds(this.bounds, lists.bounds);
        this.scrollBounds = mergeBounds(this.scrollBounds, lists.scrollBounds);
    }

    appendFragment(fragment, models) {
        const vertexOffset = this.vertexBuf.count, indexOffset = this.indices.length;
        this.vertexBuf.ensureSize(fragment.vertexCount);
        this.vertexBuf.words.set(fragment.vertices, vertexOffset * 3);
        this.vertexBuf.count += fragment.vertexCount;
        this.indices.appendRebased(fragment.indices, vertexOffset - fragment.indexBase);
        const lists = this.placementCommands(fragment.commands, indexOffset * 4);
        // Pre-depth-ordering fragments have zeroed rest headers. Reuse their
        // geometry and recover just those commands from the matched placements.
        for (const pass of ["opaque", "alpha"]) {
            const ranges = lists[pass].ungrouped;
            if (!ranges.length) continue;
            let i = 0;
            for (const loc of lists.animatedLocations) {
                if (!(pass === "opaque" ? loc.opaqueCount : loc.translucentCount)) continue;
                const {drawId} = ranges[i++].native;
                const header = lists.sceneryCommands[drawId].instances[0];
                if (header.priority) continue;
                const {level, priority, planeCullLevel} = models[loc.index];
                if (lists.sceneryCommands === fragment.commands.sceneryCommands) {
                    lists.sceneryCommands = lists.sceneryCommands.slice();
                }
                lists.sceneryCommands[drawId] = {instances: [{...header, level, priority, planeCullLevel}]};
            }
        }
        this.appendCommands(lists, models);
        return {vertexOffset, vertexCount: fragment.vertexCount, indexOffset, indexCount: fragment.indices.length,
            commands: fragment.commands};
    }

    // One compact pair for the retained span. Animated geometry preceding the
    // first chunk stays out of the copy. Indices keep their original base.
    chunkFragments(chunks) {
        if (!chunks.length) return [];
        const first = chunks[0], last = chunks[chunks.length - 1];
        const vertices = this.vertexBuf.words.slice(first.vertexOffset * 3, (last.vertexOffset + last.vertexCount) * 3);
        const indices = this.indices.slice(first.indexOffset, last.indexOffset + last.indexCount);
        return chunks.map(({vertexOffset, vertexCount, indexOffset, indexCount, commands}) => {
            const start = (vertexOffset - first.vertexOffset) * 3;
            const at = indexOffset - first.indexOffset;
            return {vertices: vertices.subarray(start, start + vertexCount * 3), vertexCount,
                indices: indices.subarray(at, at + indexCount), indexBase: vertexOffset, commands,
                byteLength: vertexCount * VertexBuffer.STRIDE + indexCount * 4};
        });
    }

    // A command retains only native scalar data and bounds. The source model,
    // face list and placement objects all expire with this build.
    addCommand(first, transparent, offset, elements, bounds, instances, span, segments) {
        if (!elements) return;
        const drawId = this.sceneryCommands.length;
        const contoured = !!instances;
        instances ??= [{sceneX: 0, sceneZ: 0, heightOffset: 0, level: first.level, priority: first.priority,
            planeCullLevel: first.planeCullLevel, floorCover: first.floorCover, interactId: 0xffff}];
        this.sceneryCommands.push({instances});
        const native = {drawId, offset, elements, instanceCount: instances.length, contoured, segments};
        const {min, max, scroll} = bounds;
        this.bounds = mergeBounds(this.bounds, {min, max});
        this.scrollBounds = mergeBounds(this.scrollBounds, scroll ?? null);
        const range = span ? {...span, bounds: {min, max}, native} : {
            chunk: first.chunk, bounds: {min: min.map(v => v - 0.05), max: max.map(v => v + 0.05)}, native,
        };
        if (this.allPlanes || first.roofTile) {
            range.roofTile = first.roofTile;
            range.planeCullLevel = first.planeCullLevel;
        }
        const tier = transparent ? this.alpha : this.opaque;
        (span ? tier.ungrouped : tier.full).push(range);
        return native;
    }

    addModelGroup({models, transparent}, span) {
        const offset = this.indexByteOffset();
        const bounds = emptyBounds();
        if (span && transparent) bounds.sum = [0, 0, 0];
        const segments = models[0].prepacked ? [] : undefined;
        for (const sm of models) {
            if (sm.prepacked) {
                this.addStaticLoc(sm, transparent, bounds, segments);
                continue;
            }
            const faces = getModelFacesFiltered(sm.model, this.transparentTextures, transparent, this.faceScratch);
            const vertexOffset = this.modelOffset;
            vertexOffset[0] = sm.sceneX - 4096;
            vertexOffset[1] = sm.sceneHeight + 192;
            vertexOffset[2] = sm.sceneZ - 4096;
            this.addModel(sm.model, faces, vertexOffset, true, undefined, sm.doubleSided, bounds);
        }
        const elements = (this.indexByteOffset() - offset) / 4;
        if (span) {
            span.count = elements * 9;
            if (elements && bounds.sum) span.center = bounds.sum.map(sum => sum * (models[0].doubleSided ? 2 : 1) / elements);
        }
        const command = this.addCommand(models[0], transparent, offset, elements, bounds, undefined, span, segments);
        if (command && models[0].floorCover && !transparent && !span) {
            const [x, z] = models[0].chunk;
            const tiles = models.map(sm => ((sm.sceneX >> 7) & 7) * 8 + ((sm.sceneZ >> 7) & 7));
            tiles.sort((a, b) => a - b);
            command.floorCover = {chunk: x * 8 + (z >> 3), tiles, key: tiles.join(",")};
        }
    }

    // Instance terrain supplies nine-float corners with source texture IDs.
    // Read them in place, including the original picking span.
    addStaticLoc(sm, transparent, bounds, segments) {
        const data = transparent ? sm.alpha : sm.vertices;
        if (!data?.length) return;
        const start = transparent ? sm.alphaStart : sm.opaqueStart;
        segments.push({span: {start, count: data.length}, offset: this.indexByteOffset(), elements: data.length / 9});
        for (let i = 0; i < data.length; i += 9) {
            const x = data[i], y = data[i + 1], z = data[i + 2], r = data[i + 3];
            const encoded = data[i + 8], texture = Math.floor(encoded);
            const layer = sm.textureIds && texture >= 0 ? this.textureIdIndexMap.get(texture) ?? -1 : texture;
            const attrs = Math.round((encoded - texture) * 2048);
            const hsl = layer >= 0 ? Math.trunc(r * 128) : r < 0 ? -1 - r : OverlayFloorType.packedHsl(
                (Math.round(r * 255) << 16) | (Math.round(data[i + 4] * 255) << 8) | Math.round(data[i + 5] * 255));
            this.indices.push(this.vertexBuf.addVertex(x * 128, -y * 128, z * 128, hsl,
                255 - (attrs & 255), data[i + 6], data[i + 7], layer, true, attrs >> 8, true));
            extend(bounds, x, y, z);
            if (this.scrollingLayers?.has(layer)) extend(bounds.scroll ??= emptyBounds(), x, y, z);
        }
    }

    addInstances(models, transparent, offset, elements, local, heights) {
        const bounds = emptyBounds();
        const instances = [];
        for (const sm of models) {
            const {sceneX, sceneZ, level, priority, planeCullLevel, interactId, contourGround} = sm;
            instances.push({sceneX, sceneZ, level, priority, planeCullLevel, interactId, contourGround, heightOffset: 0});
            for (const edge of ["min", "max"]) {
                const y = heights[edge === "min" ? 0 : 1];
                const [x, dy, z] = local[edge];
                extend(bounds, x + sceneX / 128, dy + y, z + sceneZ / 128);
                if (local.scroll) {
                    const [sx, sy, sz] = local.scroll[edge];
                    extend(bounds.scroll ??= emptyBounds(), sx + sceneX / 128, sy + y, sz + sceneZ / 128);
                }
            }
        }
        this.addCommand(models[0], transparent, offset, elements, bounds, instances);
    }

    addSharedModel(sm, faces) {
        const local = emptyBounds();
        this.addModel(sm.model, faces, undefined, true, undefined, sm.doubleSided, local, true);
        return local;
    }

    appendFarScenery(far) {
        const vertexOffset = this.vertexBuf.count, indexOffset = this.indexByteOffset();
        this.vertexBuf.ensureSize(far.vertexBuf.count);
        this.vertexBuf.words.set(far.vertexBuf.words.subarray(0, far.vertexBuf.count * 3), vertexOffset * 3);
        this.vertexBuf.count += far.vertexBuf.count;
        this.indices.appendRebased(far.indices.view(), vertexOffset);
        const drawBase = this.sceneryCommands.length;
        for (const command of far.sceneryCommands) this.sceneryCommands.push(command);
        for (const tier of ["opaque", "alpha"]) {
            for (const range of far[tier].full) {
                const native = range.native;
                native.drawId += drawBase;
                native.offset += indexOffset;
                for (const segment of native.segments ?? []) segment.offset += indexOffset;
                this[tier].lod.push(range);
            }
        }
        this.scrollBounds = mergeBounds(this.scrollBounds, far.scrollBounds);
        if (!vertexOffset) this.bounds = far.bounds;
    }

    *addTerrainSteps(scene, level, layers, height, vertices, terrainLighting, roofCutawayGeometry, allPlanes, activeLevel = level, fillTerrainGaps = false, sharedScene) {
        const size = scene.size ?? 64, cornersPerRow = size + 1, chunks = size >> 3;
        const bridgeFlags = scene.planes[1]?.renderFlags;
        const gapVertices = [];
        const gapRanges = [];
        // TSPS addTerrainCell draws forced ground and the lower surface as
        // one chunk. Keep their separate ranges together at the distance limit.
        const forcedBounds = [];
        const ranges = [];
        function emit(target, start, end, chunk, plane) {
            if (end === start) return;
            target.push({offset: start / 9 * 4, elements: (end - start) / 9, chunk, batchKey: plane, ...(allPlanes ? {planeCullLevel: level} : {})});
        }
        let sceneryCutouts;
        if (fillTerrainGaps && level === 0) {
            const endCutouts = globalThis.sceneProbe?.span("gapCutouts");
            const groundLocations = allPlanes
                ? scene.planes[activeLevel].locations.filter(([, x, z, , , , , sourceLevel = activeLevel]) =>
                    sceneryVisibleOnLevel(scene, 0, sourceLevel, x * size + z))
                : scene.planes[level].locations;
            sceneryCutouts = findSceneryCutouts(scene, groundLocations, sharedScene?.renderModels);
            endCutouts?.();
        }
        // Sparse flags identify the only extra 8x8 chunks that can contribute
        // to this level. Ordinary and instanced squares use the same source planes.
        const floorLevels = [level];
        const extraChunks = new Uint8Array(chunks * chunks);
        const endLevel = level === 0 ? scene.planes.length : Math.min(level + 2, scene.planes.length);
        for (let source = level + 1; source < endLevel; source++) {
            const flags = level === 0 ? scene.planes[source].renderFlags : bridgeFlags;
            const mask = level > 0 ? TILE_FLAG_BRIDGE :
                source === 1 ? TILE_FLAG_BRIDGE | TILE_FLAG_VIS_BELOW : TILE_FLAG_VIS_BELOW;
            let found = false;
            for (const tile in flags) {
                if (!(flags[tile] & mask)) continue;
                const chunk = (tile / size >> 3) * chunks + (tile % size >> 3);
                extraChunks[chunk] |= 1 << source;
                if (level === 0 && (flags[tile] & TILE_FLAG_VIS_BELOW)) forcedBounds[chunk] ??= emptyBounds();
                found = true;
            }
            // Keep the bridge and bank before coincident linked ground.
            if (found && level === 0 && source === 1) floorLevels.unshift(source);
            else if (found) floorLevels.push(source);
        }
        for (const mapLevel of floorLevels) {
            const { heights, colors, underlayCorners, floorTextures, overlays,
                shadowCorners, wallShadowCorners, renderFlags, present } = scene.planes[mapLevel];
            if (heights.length !== size * size || colors.length !== size * size) throw new Error("Invalid terrain dimensions.");
            // Include one corner beyond each edge for the centered lighting differences.
            const stride = size + 3;
            let {cornerHeights, lights} = terrainLighting[mapLevel] ?? {};
            if (!lights) {
                cornerHeights = new Float64Array(stride * stride);
                const shadows = sharedScene ? undefined : new Uint8Array(stride * stride);
                if (shadows) for (const [x, z, strength = 50] of shadowCorners ?? wallShadowCorners ?? []) {
                    const index = (x + 1) * stride + z + 1;
                    shadows[index] = Math.max(shadows[index], strength);
                }
                for (let x = -1; x <= cornersPerRow; x++) {
                    for (let z = -1; z <= cornersPerRow; z++) {
                        cornerHeights[(x + 1) * stride + z + 1] = height(x, z, mapLevel);
                    }
                }
                // Reuse the same corner normal for underlays, overlays and textured faces.
                const grid = sharedScene?.tileLightOcclusions[mapLevel];
                lights = new Int32Array(cornersPerRow * cornersPerRow);
                for (let x = 0; x <= size; x++) {
                    for (let z = 0; z <= size; z++) {
                        const index = (x + 1) * stride + z + 1;
                        const dx = (cornerHeights[index - stride] - cornerHeights[index + stride]) * 128;
                        const dz = (cornerHeights[index - 1] - cornerHeights[index + 1]) * 128;
                        const length = Math.trunc(Math.sqrt(dx * dx + dz * dz + 65536));
                        const nx = Math.trunc((dx << 8) / length);
                        const ny = Math.trunc(65536 / length);
                        const nz = Math.trunc((dz << 8) / length);
                        const directional = Math.trunc((-50 * nx - 10 * ny - 50 * nz) / TERRAIN_LIGHT_INTENSITY);
                        const sx = x + Scene.MAP_SQUARE_BORDER_SIZE, sz = z + Scene.MAP_SQUARE_BORDER_SIZE;
                        const occlusion = grid ? (grid[sx-1][sz] >> 2) + (grid[sx][sz-1] >> 2) +
                            (grid[sx+1][sz] >> 3) + (grid[sx][sz+1] >> 3) + (grid[sx][sz] >> 1)
                            : (shadows[index - stride] >> 2) + (shadows[index - 1] >> 2) +
                            (shadows[index + stride] >> 3) + (shadows[index + 1] >> 3) +
                            (shadows[index] >> 1);
                        lights[x * cornersPerRow + z] = 96 + directional - occlusion;
                    }
                }
                // Linked surfaces can revisit the same raw plane on the next level.
                terrainLighting[mapLevel] = {cornerHeights, lights};
            }
            for (let cx = 0; cx < size; cx += 8) for (let cz = 0; cz < size; cz += 8) {
                const chunkIndex = (cx >> 3) * chunks + (cz >> 3);
                if (mapLevel !== level && !(extraChunks[chunkIndex] & (1 << mapLevel))) continue;
                yield;
                const start = vertices.length, gapStart = gapVertices.length;
                const chunk = [cx, cz];
                const tileStarts = new Uint32Array(65);
                for (let x = cx; x < cx + 8; x++) for (let z = cz; z < cz + 8; z++) {
                    tileStarts[(x - cx) * 8 + z - cz] = vertices.length / 9;
                    const tile = x * size + z;
                    if (present?.[tile] === 0 ||
                        tileDrawPlane(mapLevel, bridgeFlags?.[tile], renderFlags?.[tile]) !== level) continue;
                    const overlay = overlays[tile];
                    const [overlayColor, overlayTexture, shape, rotation] = overlay ?? [null, null, -1, 0];
                    const overlayHsl = overlayColor == null ? 0 : OverlayFloorType.packedHsl(overlayColor);
                    const index = (x + 1) * stride + z + 1;
                    const h00 = cornerHeights[index], h10 = cornerHeights[index + stride];
                    const h11 = cornerHeights[index + stride + 1], h01 = cornerHeights[index + 1];
                    const corner = x * cornersPerRow + z;
                    const corners = [corner, corner + cornersPerRow, corner + cornersPerRow + 1, corner + 1];
                    const baseHsl = underlayCorners?.[corner];
                    const underlayHsl = baseHsl == null ? undefined : corners.map(i =>
                        adjustHslLight(scene.smoothTerrain ? underlayCorners[i] ?? baseHsl : baseHsl, lights[i]));
                    const hiddenFaces = sceneryCutouts ? [] : undefined;
                    let hasFloor = false;
                    for (const face of TILE_FACES[shape + 1][rotation]) {
                        const layer = layers.get(face.overlay ? overlayTexture : floorTextures[tile]) ?? -1;
                        const color = face.overlay ? overlayColor : colors[tile];
                        const hasMaterial = color != null || (face.overlay ? overlayTexture : floorTextures[tile]) != null;
                        hasFloor ||= hasMaterial;
                        if (layer < 0 && color == null) {
                            if (!hasMaterial) hiddenFaces?.push(face);
                            continue;
                        }
                        const packed = layer < 0 && (face.overlay
                            ? corners.map(i => adjustHslLight(overlayHsl, lights[i]))
                            : underlayHsl);
                        const rgb = !packed && layer < 0
                            ? [color >> 16 & 255, color >> 8 & 255, color & 255].map(value => value / 255)
                            : [1, 1, 1];
                        const shades = packed ? undefined : corners.map(index => {
                            const light = lights[index];
                            // Expanded exports can omit the underlay blend.
                            const brightness = clampModelLight(light) / 128;
                            return rgb.map(channel => channel * brightness);
                        });
                        for (let vertex = 0; vertex < face.corners.length; vertex++) {
                            const [u, v] = face.corners[vertex];
                            const [s, t] = face.samples[vertex];
                            const h = (h00 * (1 - s) + h10 * s) * (1 - t) + (h01 * (1 - s) + h11 * s) * t;
                            if (packed) {
                                const hsl = underlayVertexHsl(packed, face.surfaceIndices[vertex]);
                                vertices.push(x + u - 32, h - 1.5, z + v - 32, -1 - hsl, 0, 0, u, v, layer);
                                continue;
                            }
                            const [sw, se, ne, nw] = shades;
                            const shade = sw.map((channel, index) =>
                                (channel * (1 - s) + se[index] * s) * (1 - t) +
                                (nw[index] * (1 - s) + ne[index] * s) * t);
                            vertices.push(x + u - 32, h - 1.5, z + v - 32, ...shade, u, v, layer);
                        }
                    }
                    if (!sceneryCutouts || mapLevel >= 2 || !hiddenFaces.length || sceneryCutouts.has(mapLevel * size * size + tile)) continue;
                    const onBridge = !!(bridgeFlags?.[tile] & TILE_FLAG_BRIDGE);
                    if (mapLevel === 1 && (!onBridge || (shape <= 0 && !hasFloor) ||
                        linkedWaterFillsGap(scene.planes[0], tile))) continue;
                    if (mapLevel === 0 && onBridge) {
                        const bridge = scene.planes[1];
                        const [color, texture, bridgeShape] = bridge.overlays[tile] ?? [];
                        // A full transparent overlay on both linked surfaces leaves room for
                        // the bridge scenery. A black lower cap would sit across that opening.
                        if (shape === 0 && !hasFloor && bridgeShape === 0 && color == null && texture == null) continue;
                        if (bridgeShape > 0 || color != null || texture != null ||
                            (bridgeShape == null && (bridge.colors[tile] != null || bridge.floorTextures[tile] != null))) continue;
                    }

                    if (allPlanes && level > 0) continue;
                    const tileHeights = [h00, h10, h11, h01];
                    const shoreline = isShoreline(shape, colors[tile], floorTextures[tile], overlayTexture);
                    let gaps = terrainGapFaces(shape, rotation, hiddenFaces, hasFloor);
                    if (mapLevel === 0 && forcedBounds[chunkIndex]) {
                        for (let upper = 1; upper < scene.planes.length && gaps.length; upper++) {
                            const plane = scene.planes[upper];
                            if (!(plane.renderFlags?.[tile] & TILE_FLAG_VIS_BELOW) || plane.present?.[tile] === 0) continue;
                            const upperHeights = [height(x, z, upper), height(x + 1, z, upper),
                                height(x + 1, z + 1, upper), height(x, z + 1, upper)];
                            gaps = uncoveredGroundFaces(gaps, plane, tile, tileHeights, upperHeights, layers);
                        }
                    }
                    const shadeAt = shoreline
                        ? (px, pz, y) => nearestBankColor(px, pz, y, scene.planes[mapLevel], lights, height, mapLevel, terrainCornerColor)
                        : undefined;
                    addHdTerrainGapTile(gapVertices, x, z, tileHeights, gaps, shadeAt);
                }
                if (vertices.length > start) {
                    tileStarts[64] = vertices.length / 9;
                    if (roofCutawayGeometry && level > 0) {
                        for (let i = 0; i < 64; i++) {
                            if (tileStarts[i] === tileStarts[i + 1]) continue;
                            emit(ranges, tileStarts[i] * 9, tileStarts[i + 1] * 9, chunk, mapLevel);
                            const x = cx + (i >> 3), z = cz + (i & 7);
                            Object.assign(ranges.at(-1), {roofTile: [x, z], planeCullLevel: level});
                        }
                    } else {
                        emit(ranges, start, vertices.length, chunk, mapLevel);
                        ranges.at(-1).tileStarts = tileStarts;
                        if (forcedBounds[chunkIndex]) ranges.at(-1).bounds = forcedBounds[chunkIndex];
                    }
                }
                emit(gapRanges, gapStart, gapVertices.length, chunk, mapLevel);
            }
        }
        const endGaps = globalThis.sceneProbe?.span("gapPacking");
        const gapOffset = vertices.length / 9 * 4;
        for (const range of gapRanges) range.offset += gapOffset;
        for (const value of gapVertices) vertices.push(value);
        endGaps?.();
        globalThis.sceneProbe?.count("gap.vertices", gapVertices.length / 9);
        return ranges.concat(gapRanges);
    }

    packLocFrames({indices, models}, anim) {
        const spans = new Map(models.map(span => [span.vertexOffset, span]));
        const vertices = [];
        const textureIds = new Set();
        function pack(range) {
            const first = vertices.length / 9;
            if (!range?.[1]) return [first, 0];
            const start = range[0] / 4;
            const span = spans.get(indices[start]);
            const {model, faces, vertexOffset} = span;
            const bands = model.faceRenderPriorities && VertexBuffer.packedPriorities(model.faceRenderPriorities);
            for (let i = start; i < start + range[1]; i++) {
                const local = indices[i] - vertexOffset;
                const face = faces[Math.floor(local / 3)], corner = local % 3;
                appendSourceCorner(vertices, model, face, corner, textureIds, 0, 0, 0, model.contourVerticesY ?? model.verticesY,
                    sourceLayer(model, face, bands));
            }
            return [first, range[1]];
        }
        const frames = anim.frames.map((range, i) => [pack(range), pack(anim.framesAlpha?.[i])]);
        const count = anim.baseFrame ?? frames.length;
        const durations = frames.slice(0, count).map((_, i) => Math.max(1, anim.frameLengths?.[i] ?? 1) * 20);
        const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
        for (let i = 0; i < vertices.length; i += 9) {
            for (let axis = 0; axis < 3; axis++) {
                min[axis] = Math.min(min[axis], vertices[i+axis]);
                max[axis] = Math.max(max[axis], vertices[i+axis]);
            }
        }
        return {vertices: Float32Array.from(vertices), textureIds, frames, durations, min, max, baseFrame: anim.baseFrame,
            loopStart: Math.max(0, count - anim.frameStep), looping: anim.frameStep > 0 && anim.frameStep <= count};
    }

    buildLocAnimationData(anim, scrollingLayers) {
        const vertices = this.vertexBuf.words.slice(0, this.vertexBuf.count * 3);
        const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
        let usesScrollingTexture = false;
        // The packed terrain shader subtracts the square centre before the placement offset.
        for (let i = 0; i < vertices.length; i += 3) {
            const a = vertices[i], b = vertices[i + 1], c = vertices[i + 2];
            const x = ((a >>> 17) - 16384) / 128 - 32;
            const y = ((b & 32767) - 16384) / 128 - 1.5;
            const z = ((c >>> 17) - 16384) / 128 - 32;
            min[0] = Math.min(min[0], x);
            min[1] = Math.min(min[1], y);
            min[2] = Math.min(min[2], z);
            max[0] = Math.max(max[0], x);
            max[1] = Math.max(max[1], y);
            max[2] = Math.max(max[2], z);
            if ((b >>> 31) && scrollingLayers?.has(((b >>> 22) & 511) | ((c & 32) << 4))) usesScrollingTexture = true;
        }
        const ranges = anim.frames.map((opaque, i) => [opaque, anim.framesAlpha?.[i] ?? NULL_DRAW_RANGE]);
        return {vertices, indices: new Uint32Array(this.indices.slice().buffer), ranges, bounds: {min, max}, usesScrollingTexture};
    }

    indexByteOffset() {
        return this.indices.length * 4;
    }

    // Native scenery uses square-centred positions. Instanced meshes add X/Z
    // in the shader and sample height there. Animation frames stay model-local.
    addModel(model, faces, offset, reuseVertices = true, actorNormals, doubleSided = false, bounds, instanced = false) {
        if (!this.vertexBuf) {
            // Instance frames are resolved before texture slots exist. Keep
            // only face numbers, never references into the mutable scratch.
            if (faces.length) this.models.push({model, faces: faces.map(face => face.index), vertexOffset: this.vertexCount});
            for (let i = 0; i < faces.length; i++) {
                const vertex = this.vertexCount;
                this.indices.push3(vertex, vertex + 1, vertex + 2);
                if (doubleSided) this.indices.push3(vertex + 2, vertex + 1, vertex);
                this.vertexCount += 3;
            }
            return;
        }
        if (model.faceTextures && !model.uvs) throw new Error("Model has face textures but no texture coordinates");
        const x = offset?.[0] ?? (instanced ? -4096 : 0);
        const y = offset?.[1] ?? 0;
        const z = offset?.[2] ?? (instanced ? -4096 : 0);
        const ys = instanced ? model.verticesY : model.contourVerticesY ?? model.verticesY;
        const bands = model.faceRenderPriorities && VertexBuffer.packedPriorities(model.faceRenderPriorities);
        const indices = [model.indices1, model.indices2, model.indices3];
        const colors = [model.faceColors1, model.faceColors2, model.faceColors3];
        for (const face of faces) {
            const {index, textureId, priority, alpha} = face;
            const rank = model.faceDecalRanks?.[index];
            const vertexAlpha = alpha === 255 && rank ? 255 - rank : alpha;
            const band = face.renderLayer ?? bands?.[priority & 255];
            const layer = this.textureIdIndexMap.get(textureId) ?? -1;
            const flat = model.faceColors3[index] === -1;
            const uv = layer < 0 ? undefined : model.uvs;
            const scroll = bounds && this.scrollingLayers?.has(layer);
            for (let corner = 0; corner < 3; corner++) {
                const v = indices[corner][index], at = index * 6 + corner * 2;
                const vx = x + model.verticesX[v], vy = y + ys[v], vz = z + model.verticesZ[v];
                this.triangle[corner] = this.vertexBuf.addVertex(vx, vy, vz, colors[flat ? 0 : corner][index] & 65535,
                    vertexAlpha, uv?.[at] ?? 0, uv?.[at + 1] ?? 0, layer, reuseVertices, band ?? priority, band !== undefined);
                if (bounds) {
                    extend(bounds, vx / 128, -vy / 128, vz / 128);
                    if (scroll) extend(bounds.scroll ??= emptyBounds(), vx / 128, -vy / 128, vz / 128);
                    if (bounds.sum) {
                        bounds.sum[0] += vx / 128;
                        bounds.sum[1] -= vy / 128;
                        bounds.sum[2] += vz / 128;
                    }
                }
            }
            const t = this.triangle;
            this.indices.push3(t[0], t[1], t[2]);
            if (doubleSided) this.indices.push3(t[2], t[1], t[0]);
        }
    }

    addModelAnimFrame(model, transparent, actorNormals, doubleSided = false) {
        const faces = getModelFacesFiltered(model, this.transparentTextures, transparent, this.faceScratch);
        const offset = this.indexByteOffset();
        this.addModel(model, faces, undefined, true, actorNormals, doubleSided);
        return newDrawRange(offset, (this.indexByteOffset() - offset) / 4);
    }
}

// Picking uses floor faces in square space. Scenery has separate, local indices.
export function indexTerrain(mesh, scene) {
    const floor = mesh.floor;
    const count = floor.length / 9;
    const indices = new IndexBuffer(count);
    const vertices = new VertexBuffer(count);
    for (let i = 0; i < count; i++) {
        const start = i * 9;
        const layer = floor[start + 8], red = floor[start + 3];
        let hsl;
        if (layer >= 0) hsl = Math.trunc(red * 128);
        else if (red < 0) hsl = -1 - red;
        else {
            // Gap faces and older square exports can supply only RGB.
            const rgb = (Math.round(red * 255) << 16) | (Math.round(floor[start + 4] * 255) << 8) |
                Math.round(floor[start + 5] * 255);
            hsl = OverlayFloorType.packedHsl(rgb);
        }
        indices.push(vertices.addVertex((floor[start] + 32) * 128, -(floor[start + 1] + 1.5) * 128,
            (floor[start + 2] + 32) * 128, hsl, 255, floor[start + 6], floor[start + 7], layer));
    }
    mesh.terrainVertices = vertices.words.slice(0, vertices.count * 3);
    for (const range of mesh.drawRanges ?? []) {
        range.bounds = geometryBounds(floor, range.offset / 4 * 9, range.elements * 9, range.bounds);
    }
    const size = scene?.size ?? 64;
    const occupied = new Uint8Array(size * size);
    for (const plane of scene?.planes ?? []) {
        for (const placement of plane.locPlacements ?? plane.locations ?? []) {
            const [id, x, z, , rotation] = placement;
            // Resolved locations store the plane and sequence in these slots.
            const width = plane.locPlacements && placement[7];
            const length = plane.locPlacements && placement[8];
            const type = scene.types?.[id];
            const w = width ?? (rotation % 2 ? type?.length : type?.width) ?? 1;
            const h = length ?? (rotation % 2 ? type?.width : type?.length) ?? 1;
            for (let dx = x; dx < Math.min(size, x + w); dx++) {
                for (let dz = z; dz < Math.min(size, z + h); dz++) occupied[dx * size + dz] = 1;
            }
        }
    }
    mesh.drawRangesLod = [];
    const roofTerrainPlanes = mesh.roofLocPlanes && new Uint8Array(size * size);
    for (const range of mesh.drawRanges ?? []) {
        if (roofTerrainPlanes && range.roofTile) {
            const [x, z] = range.roofTile;
            roofTerrainPlanes[z * size + x] |= 1 << range.planeCullLevel;
        }
        const plane = scene?.planes[range.batchKey];
        const start = indices.length;
        if (range.tileStarts && plane?.floorIds) {
            addFarTerrainChunk(range, plane, scene.planes[1]?.renderFlags, occupied, floor, indices);
        }
        const lod = start === indices.length ? range : {
            ...range, offset: start * 4, elements: indices.length - start,
        };
        if (lod !== range) delete lod.tileStarts;
        mesh.drawRangesLod.push(lod);
    }
    // Keep both full and distant ranges intact. Append the alternate ranges
    // together so adjacent chunks can still be submitted in a single draw.
    const covers = floorCoverage(mesh.sceneryDrawRanges?.full ?? []);
    for (const range of mesh.drawRanges ?? []) {
        addUncoveredTerrain(range, covers, indices);
        delete range.tileStarts;
    }
    if (roofTerrainPlanes) mesh.roofTerrainPlanes = roofTerrainPlanes;
    mesh.indices = new Uint32Array(indices.slice().buffer);
}
