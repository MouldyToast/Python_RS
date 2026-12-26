import { Scene } from "../../rs/scene/Scene.js";
import { sceneryVisibleOnLevel } from "../../scene_geometry.js";
import { addFarTerrainChunk } from "../loader/FarScene.js";
import { VertexBuffer, compressPriority } from "./VertexBuffer.js";
import { OverlayFloorType } from "../../rs/config/floortype/OverlayFloorType.js";
import { addHdTerrainGapTile, terrainGapFaces, nearestBankColor, isShoreline, findSceneryCutouts, linkedWaterFillsGap, uncoveredShorelineFaces } from "../loader/HdTerrainGaps.js";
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

export function getModelFacesFiltered(model, transparentTextures, transparent) {
    const faces = [];
    for (let face = 0; face < model.faceCount; face++) {
        if (model.faceColors3[face] === -2) continue;
        const transparency = model.faceAlphas?.[face] ?? 0;
        const value = transparency === -1 ? 253 : transparency & 255;
        const texture = model.faceTextures?.[face] ?? -1;
        const translucent = value > 1 || (texture !== -1 && transparentTextures.has(texture));
        if (translucent === transparent) faces.push(face);
    }
    if (transparent) {
        const priority = face => model.faceRenderLayers?.[face] ?? model.faceRenderPriorities?.[face] ?? 0;
        faces.sort((a, b) => priority(a) - priority(b));
    }
    return faces;
}

export function mergeBounds(a, b) {
    if (!a || !b) return a ?? b;
    return {min: a.min.map((value, axis) => Math.min(value, b.min[axis])),
        max: a.max.map((value, axis) => Math.max(value, b.max[axis]))};
}

export function geometryBounds(range, start = 0, count = range.length) {
    const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
    for (let vertex = start; vertex < start + count; vertex += 9) {
        for (let axis = 0; axis < 3; axis++) {
            const value = range[vertex + axis];
            min[axis] = Math.min(min[axis], value);
            max[axis] = Math.max(max[axis], value);
        }
    }
    return min[0] === Infinity ? null : {min, max};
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
            textureData[offset + 2] = (model.priority & 7) | ((model.interactId >> 16) << 3) |
                ((model.interactId === 0xffff ? 0 : 1) << 4) | (model.planeCullLevel << 6) |
                (Math.round(model.heightOffset / 8) << 8);
            textureData[offset + 3] = model.interactId;
        }
    }
    return textureData;
}

// Keep the native corner attributes with each span until instance vertex packing.
export class SceneBuffer {
    addModel(model, offsetX, height, offsetZ, vertices, alphaVertices, textureIds, doubleSided = false) {
        const ys = model.contourVerticesY ?? model.verticesY;
        for (const [translucent, target] of [[false, vertices], [true, alphaVertices]]) {
            for (const face of getModelFacesFiltered(model, this.transparentTextures, translucent)) {
                const texture = model.faceTextures?.[face] ?? -1;
                if (texture >= 0) textureIds.add(texture);
                const priority = model.faceRenderLayers?.[face] ?? model.faceRenderPriorities?.[face] ?? model.priority ?? 0;
                const transparency = model.faceAlphas?.[face] ?? 0;
                const alpha = transparency === -1 ? 253 : transparency & 255;
                const layer = texture + (priority & 7) / 8 + alpha / 2048;
                const flat = model.faceColors3[face] === -1;
                const start = target.length;
                for (let corner = 0; corner < 3; corner++) {
                    const i = [model.indices1, model.indices2, model.indices3][corner][face];
                    const color = (flat ? model.faceColors1 : [model.faceColors1, model.faceColors2, model.faceColors3][corner])[face];
                    const shade = texture < 0 ? -1 - (color & 65535) : clampModelLight(color) / 128;
                    const uv = face * 6 + corner * 2;
                    target.push((offsetX + model.verticesX[i]) / 128 - 32,
                        -(height + ys[i]) / 128 - 1.5, (offsetZ + model.verticesZ[i]) / 128 - 32,
                        shade, texture < 0 ? 0 : shade, texture < 0 ? 0 : shade,
                        model.uvs?.[uv] ?? 0, model.uvs?.[uv + 1] ?? 0, layer);
                }
                if (doubleSided) {
                    for (const offset of [18, 9, 0]) target.push(...target.slice(start + offset, start + offset + 9));
                }
            }
        }
    }

    constructor(transparentTextures = new Set(), textureIdIndexMap) {
        if (textureIdIndexMap) {
            this.textureIdIndexMap = textureIdIndexMap;
            this.vertexBuf = new VertexBuffer(1024);
        }
        this.transparentTextures = transparentTextures;
        this.indices = [];
        this.models = [];
        this.vertexCount = 0;
    }

    // A cached chunk owns packed SD words and local commands. Neither the
    // transient face attributes nor decoded models cross the worker boundary.
    static toFragment(buffer, ranges) {
        const vertices = buffer.sceneryVertices;
        const words = vertices ? vertices.words.slice(0, vertices.count * 3) : new Uint32Array();
        const indices = Uint32Array.from(buffer.sceneryIndices ?? []);
        return {...ranges, vertices: words, indices, commands: buffer.sceneryCommands ?? [],
            indexBase: 0, byteLength: words.byteLength + indices.byteLength};
    }

    appendFragment(fragment, placementIndices) {
        const vertexOffset = this.vertexCount;
        const indexOffset = this.indexCount ?? 0;
        this.vertexCount += fragment.vertices.length / 3;
        this.indexCount = indexOffset + fragment.indices.length;
        (this.sceneryFragments ??= []).push({fragment, placementIndices, vertexOffset, indexOffset});
        return {vertexOffset, indexOffset};
    }

    buildLocGeometryData() {
        const vertices = new Uint32Array(this.vertexCount * 3);
        const indices = new Uint32Array(this.indexCount ?? 0);
        const commands = [], animatedLocations = [];
        const tiers = () => ({full: [], lod: [], ungrouped: []});
        const sceneryDrawRanges = tiers(), sceneryDrawRangesAlpha = tiers();
        let bounds = null, scrollBounds = null;
        let opaqueEnd = 0, alphaEnd = 0;
        for (const {fragment, placementIndices, vertexOffset, indexOffset} of this.sceneryFragments ?? []) {
            vertices.set(fragment.vertices, vertexOffset * 3);
            const delta = vertexOffset - fragment.indexBase;
            for (let i = 0; i < fragment.indices.length; i++) indices[indexOffset + i] = fragment.indices[i] + delta;
            const drawBase = commands.length;
            for (const command of fragment.commands) commands.push(command);
            function append(target, source, base) {
                for (const tier of ["full", "lod", "ungrouped"]) {
                    for (const range of source[tier]) {
                        const cmd = range.native;
                        const native = {...cmd, drawId: cmd.drawId + drawBase, offset: cmd.offset + indexOffset * 4};
                        if (cmd.segments) native.segments = cmd.segments.map(segment => ({
                            ...segment, offset: segment.offset + indexOffset * 4,
                        }));
                        const copy = {...range, native};
                        if (tier === "ungrouped") copy.start += base;
                        target[tier].push(copy);
                    }
                }
            }
            append(sceneryDrawRanges, fragment.opaque, opaqueEnd);
            append(sceneryDrawRangesAlpha, fragment.alpha, alphaEnd);
            for (const range of fragment.animatedLocations) {
                animatedLocations.push({...range, index: placementIndices?.[range.index] ?? range.index,
                    opaqueStart: range.opaqueStart + opaqueEnd, translucentStart: range.translucentStart + alphaEnd});
            }
            opaqueEnd += fragment.opaqueLength;
            alphaEnd += fragment.alphaLength;
            bounds = mergeBounds(bounds, fragment.bounds);
            scrollBounds = mergeBounds(scrollBounds, fragment.scrollBounds);
        }
        const nativeScenery = commands.length ? {vertices, indices, modelTextureData: createModelInfoTextureData(commands)} : undefined;
        return {nativeScenery, sceneryDrawRanges, sceneryDrawRangesAlpha, animatedLocations, opaqueEnd,
            terrainEnd: 0, bounds, scrollBounds};
    }

    addModelGroup({chunk, models, heightRange, roofTile, planeCullLevel}, geometry, lod) {
        const spans = models.map(model => model.range);
        const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
        for (const span of spans) {
            const selected = lod && span.lod ? span.lod : span;
            const {bounds} = selected;
            for (let axis = 0; axis < 3; axis++) {
                min[axis] = Math.min(min[axis], bounds.min[axis]);
                max[axis] = Math.max(max[axis], bounds.max[axis]);
            }
        }
        if (heightRange) {
            min[1] = heightRange[0];
            max[1] = heightRange[1];
        }
        // Expanded placements are already in square space, including contoured vertices.
        const margin = 0.05;
        const range = {chunk, bounds: {min: min.map(value => value - margin), max: max.map(value => value + margin)}};
        if (planeCullLevel !== undefined) Object.assign(range, {roofTile, planeCullLevel});
        range.native = this.addSceneryDrawCommand(models, geometry, lod, !!heightRange);
        return range;
    }

    addSceneryDrawCommand(models, geometry, lod, instanced) {
        const vertices = this.sceneryVertices ??= new VertexBuffer(Math.min(4096, geometry.length / 9));
        const indices = this.sceneryIndices ??= [];
        const commands = this.sceneryCommands ??= [];
        const segments = models.some(model => model.prepacked) ? [] : undefined;
        const offset = indices.length * 4;
        const maxHeight = instanced ? Math.max(...models.map(model => model.y)) : 0;
        const first = models[0];
        const modelOrigin = model => [model.sceneX / 128, model.y - maxHeight, model.sceneZ / 128];
        const source = model => lod && model.farVertices ? model.farVertices : geometry;
        const firstSource = source(first);
        const firstStart = first.range.start;
        const shaderContour = instanced && models.every(model =>
            model.contourGround === ContourGroundType.CENTER_TILE ||
            (model.contourGround === ContourGroundType.VERTEX && model.restY));
        const vertexY = (model, points, i) => model.restY?.[(i - model.range.start) / 9] ?? (points[i + 1] - model.y);
        const firstOrigin = modelOrigin(first);
        // A native command can share the lit local mesh even when its placements
        // sample different ground heights. Retain merged geometry if corners differ.
        const shared = instanced && models.every(model => {
            const heightOffset = shaderContour ? 0 : (maxHeight - model.y) * 128;
            if (!Number.isInteger(model.sceneX) || model.sceneX < 0 || model.sceneX >= 16384 ||
                !Number.isInteger(model.sceneZ) || model.sceneZ < 0 || model.sceneZ >= 16384 ||
                heightOffset < 0 || heightOffset > 2040 || heightOffset % 8 !== 0) return false;
            if (model === first) return true;
            const points = source(model);
            const origin = modelOrigin(model);
            if (model.range.count !== first.range.count) return false;
            for (let k = 0; k < model.range.count; k += 9) {
                const i = model.range.start + k, j = firstStart + k;
                if (Math.abs(points[i] - origin[0] - (firstSource[j] - firstOrigin[0])) > 1e-6 ||
                    Math.abs(points[i + 2] - origin[2] - (firstSource[j + 2] - firstOrigin[2])) > 1e-6) return false;
                const y = shaderContour ? vertexY(model, points, i) - vertexY(first, firstSource, j)
                    : points[i + 1] - origin[1] - (firstSource[j + 1] - firstOrigin[1]);
                if (Math.abs(y) > 1e-6) return false;
                for (let attr = 3; attr < 9; attr++) {
                    if (points[i + attr] !== firstSource[j + attr]) return false;
                }
            }
            return true;
        });
        for (const model of shared ? [first] : models) {
            const origin = shared ? firstOrigin : [0, 0, 0];
            const data = source(model);
            const {start, count} = lod && model.range.lod ? model.range.lod : model.range;
            segments?.push({span: model.range, offset: indices.length * 4, elements: count / 9});
            // An unchanged distant mesh can reuse its full-detail indices.
            if (lod && !model.range.lod && model.firstIndex !== undefined) {
                for (let i = 0; i < count / 9; i++) indices.push(indices[model.firstIndex + i]);
                continue;
            }
            if (!shared && !lod) model.firstIndex = indices.length;
            for (let i = start; i < start + count; i += 9) {
                const r = data[i + 3];
                const encodedLayer = data[i + 8];
                const texture = Math.floor(encodedLayer);
                const attributes = Math.round((encodedLayer - texture) * 2048);
                let hsl;
                if (texture >= 0) hsl = Math.trunc(r * 128);
                else if (r < 0) hsl = -1 - r;
                else hsl = OverlayFloorType.packedHsl(
                    (Math.round(r * 255) << 16) | (Math.round(data[i + 4] * 255) << 8) | Math.round(data[i + 5] * 255));
                const y = shared && shaderContour ? vertexY(model, data, i) : data[i + 1] - origin[1];
                indices.push(vertices.addVertex((data[i] - origin[0]) * 128,
                    -y * 128, (data[i + 2] - origin[2]) * 128,
                    hsl, 255 - (attributes & 255), data[i + 6], data[i + 7], texture, attributes >> 8));
            }
        }
        const instances = shared ? models.map(model => ({
            sceneX: model.sceneX, sceneZ: model.sceneZ, level: model.level, priority: model.priority,
            planeCullLevel: model.planeCullLevel, interactId: model.interactId, heightOffset: shaderContour ? 0 : (maxHeight - model.y) * 128,
            contourGround: shaderContour ? model.contourGround : ContourGroundType.NONE,
        })) : [{sceneX: 0, sceneZ: 0, heightOffset: 0, level: first.level, priority: first.priority,
            planeCullLevel: first.planeCullLevel, interactId: 0xffff}];
        const drawId = commands.length;
        commands.push({instances});
        return {drawId, offset, elements: indices.length - offset / 4, instanceCount: instances.length,
            contoured: shared && shaderContour, segments};
    }

    *addTerrainSteps(scene, level, layers, height, vertices, cornerSamplers, roofCutawayGeometry, allPlanes, activeLevel = level, instance = false, fillTerrainGaps = true, sharedScene) {
        const groundLocations = level === 0 && allPlanes
            ? scene.planes[activeLevel].locations.filter(([, x, z, , , , , sourceLevel = activeLevel]) =>
                sceneryVisibleOnLevel(scene, 0, sourceLevel, x * 64 + z))
            : scene.planes[level].locations;
        const bridgeFlags = scene.planes[1]?.renderFlags;
        const gapVertices = [];
        const gapRanges = [];
        const ranges = [];
        function emit(target, start, end, chunk, plane) {
            if (end === start) return;
            target.push({offset: start / 9 * 4, elements: (end - start) / 9, chunk, batchKey: plane, ...(allPlanes ? {planeCullLevel: level} : {})});
        }
        const endCutouts = globalThis.sceneProbe?.span("gapCutouts");
        const sceneryCutouts = fillTerrainGaps && level === 0 ? findSceneryCutouts(scene, groundLocations, sharedScene?.renderModels) : null;
        endCutouts?.();
        const floorLevels = [level];
        if (floorLevels.length && level < 3 && Object.values(bridgeFlags ?? {}).some(flags => flags & (level === 0 ? 10 : 2))) {
            floorLevels.push(level + 1);
        }
        // Draw the bridge surface before its linked ground when their heights coincide.
        if (level === 0) {
            floorLevels.reverse();
            if (instance && Object.values(bridgeFlags ?? {}).some(flags => (flags & 10) === 10)) floorLevels.unshift(2);
        }
        for (const mapLevel of floorLevels) {
            const { heights, colors, underlayCorners, floorTextures, overlays,
                shadowCorners, wallShadowCorners } = scene.planes[mapLevel];
            if (heights.length !== 4096 || colors.length !== 4096) throw new Error("Invalid terrain dimensions.");
            // Include one corner beyond each edge for the centered lighting differences.
            const stride = 67;
            let {cornerHeights, lights} = sharedScene?.terrainLighting?.[mapLevel] ?? {};
            if (!lights) {
                cornerHeights = new Float64Array(stride * stride);
                const shadows = sharedScene ? undefined : new Uint8Array(stride * stride);
                if (shadows) for (const [x, z, strength = 50] of shadowCorners ?? wallShadowCorners ?? []) {
                    const index = (x + 1) * stride + z + 1;
                    shadows[index] = Math.max(shadows[index], strength);
                }
                for (let x = -1; x <= 65; x++) {
                    for (let z = -1; z <= 65; z++) {
                        cornerHeights[(x + 1) * stride + z + 1] = height(x, z, mapLevel);
                    }
                }
                // Reuse the same corner normal for underlays, overlays and textured faces.
                const grid = sharedScene?.tileLightOcclusions[mapLevel];
                lights = new Int32Array(65 * 65);
                for (let x = 0; x <= 64; x++) {
                    for (let z = 0; z <= 64; z++) {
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
                        lights[x * 65 + z] = 96 + directional - occlusion;
                    }
                }
                // Linked surfaces can revisit the same raw plane on the next level.
                if (sharedScene) (sharedScene.terrainLighting ??= [])[mapLevel] = {cornerHeights, lights};
            }
            for (let cx = 0; cx < 64; cx += 8) for (let cz = 0; cz < 64; cz += 8) {
                yield;
                const start = vertices.length, gapStart = gapVertices.length;
                const chunk = [cx, cz];
                const tileStarts = new Uint32Array(65);
                for (let x = cx; x < cx + 8; x++) for (let z = cz; z < cz + 8; z++) {
                    tileStarts[(x - cx) * 8 + z - cz] = vertices.length / 9;
                    const tile = x * 64 + z;
                    if (scene.planes[mapLevel].present?.[tile] === 0) continue;
                    const onBridge = Boolean(bridgeFlags?.[tile] & 2);
                    const forcedGround = Boolean(bridgeFlags?.[tile] & 8);
                    if (instance) {
                        const logicalLevel = Math.max(0, mapLevel - Number(onBridge));
                        if ((logicalLevel === 1 && forcedGround ? 0 : logicalLevel) !== level) continue;
                    } else if (mapLevel !== level ? !onBridge && !(level === 0 && forcedGround)
                        : level > 0 && (onBridge || (level === 1 && forcedGround))) continue;
                    const overlay = overlays[tile];
                    const [overlayColor, overlayTexture, shape, rotation] = overlay ?? [null, null, -1, 0];
                    const overlayHsl = overlayColor == null ? 0 : OverlayFloorType.packedHsl(overlayColor);
                    const index = (x + 1) * stride + z + 1;
                    const h00 = cornerHeights[index], h10 = cornerHeights[index + stride];
                    const h11 = cornerHeights[index + stride + 1], h01 = cornerHeights[index + 1];
                    const corner = x * 65 + z;
                    const corners = [corner, corner + 65, corner + 66, corner + 1];
                    const baseHsl = underlayCorners?.[corner];
                    const underlayHsl = baseHsl == null ? undefined : corners.map(i =>
                        adjustHslLight(scene.smoothTerrain ? underlayCorners[i] ?? baseHsl : baseHsl, lights[i]));
                    const hiddenFaces = [];
                    let hasFloor = false;
                    for (const face of TILE_FACES[shape + 1][rotation]) {
                        const layer = layers.get(face.overlay ? overlayTexture : floorTextures[tile]) ?? -1;
                        const color = face.overlay ? overlayColor : colors[tile];
                        const hasMaterial = color != null || (face.overlay ? overlayTexture : floorTextures[tile]) != null;
                        hasFloor ||= hasMaterial;
                        if (layer < 0 && color == null) {
                            if (!hasMaterial && sceneryCutouts) hiddenFaces.push(face);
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
                    if (!sceneryCutouts || mapLevel >= 2 || !hiddenFaces.length || sceneryCutouts.has(mapLevel * 4096 + tile)) continue;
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
                    if (mapLevel === 0 && forcedGround && shoreline && gaps.length) {
                        const upperHeight = cornerSamplers.get(1);
                        const upperHeights = [upperHeight(x, z), upperHeight(x + 1, z),
                            upperHeight(x + 1, z + 1), upperHeight(x, z + 1)];
                        gaps = uncoveredShorelineFaces(gaps, scene.planes[1], tile, tileHeights, upperHeights, layers);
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
                    }
                }
                emit(gapRanges, gapStart, gapVertices.length, chunk, mapLevel);
            }
            cornerSamplers.set(mapLevel, (x, z) => x >= -1 && x <= 65 && z >= -1 && z <= 65
                ? cornerHeights[(x + 1) * stride + z + 1] : height(x, z, mapLevel));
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
            for (let i = start; i < start + range[1]; i++) {
                const local = indices[i] - vertexOffset;
                const face = faces[Math.floor(local / 3)], corner = local % 3;
                const vertex = [model.indices1, model.indices2, model.indices3][corner][face];
                const color = model.faceColors3[face] === -1 ? model.faceColors1[face] :
                    [model.faceColors1, model.faceColors2, model.faceColors3][corner][face];
                const priority = model.faceRenderLayers?.[face] ?? model.faceRenderPriorities?.[face] ?? model.priority ?? 0;
                const transparency = model.faceAlphas?.[face] ?? 0;
                const alpha = transparency === -1 ? 253 : transparency & 255;
                const texture = model.faceTextures?.[face] ?? -1;
                if (texture >= 0) textureIds.add(texture);
                const shade = texture < 0 ? -1 - (color & 65535) : clampModelLight(color) / 128;
                const uv = face * 6 + corner * 2;
                vertices.push(model.verticesX[vertex] / 128, -model.verticesY[vertex] / 128,
                    model.verticesZ[vertex] / 128, shade, texture < 0 ? 0 : shade, texture < 0 ? 0 : shade,
                    model.uvs?.[uv] ?? 0, model.uvs?.[uv + 1] ?? 0, texture + (priority & 7) / 8 + alpha / 2048);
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
        return {vertices, indices: Uint32Array.from(this.indices), ranges, bounds: {min, max}, usesScrollingTexture};
    }

    addAnimatedModel(model, faces, doubleSided) {
        const bands = model.faceRenderPriorities && VertexBuffer.packedPriorities(model.faceRenderPriorities);
        const indices = [model.indices1, model.indices2, model.indices3];
        const colors = [model.faceColors1, model.faceColors2, model.faceColors3];
        for (const face of faces) {
            const layer = this.textureIdIndexMap.get(model.faceTextures?.[face]) ?? -1;
            const priority = model.faceRenderPriorities?.[face] ?? 0;
            const band = model.faceRenderLayers?.[face] ?? bands?.[priority & 255] ?? compressPriority(priority);
            const transparency = model.faceAlphas?.[face] ?? 0;
            const alpha = Math.min(255, 256 - (transparency === -1 ? 253 : transparency & 255));
            const flat = model.faceColors3[face] === -1;
            const uv = layer < 0 ? undefined : model.uvs;
            for (let corner = 0; corner < 3; corner++) {
                const v = indices[corner][face], at = face * 6 + corner * 2;
                this.indices.push(this.vertexBuf.addVertex(model.verticesX[v], model.verticesY[v], model.verticesZ[v],
                    colors[flat ? 0 : corner][face] & 65535, alpha, uv?.[at] ?? 0, uv?.[at + 1] ?? 0, layer, band));
            }
            if (doubleSided) {
                const end = this.indices.length;
                this.indices.push(this.indices[end - 1], this.indices[end - 2], this.indices[end - 3]);
            }
        }
    }

    addModelAnimFrame(model, transparent, actorNormals, doubleSided = false) {
        const faces = getModelFacesFiltered(model, this.transparentTextures, transparent);
        const start = this.indices.length;
        if (this.vertexBuf) {
            this.addAnimatedModel(model, faces, doubleSided);
            return newDrawRange(start * 4, this.indices.length - start);
        }
        if (faces.length) this.models.push({model, faces, vertexOffset: this.vertexCount});
        for (let i = 0; i < faces.length; i++) {
            const vertex = this.vertexCount;
            this.indices.push(vertex, vertex + 1, vertex + 2);
            if (doubleSided) this.indices.push(vertex + 2, vertex + 1, vertex);
            this.vertexCount += 3;
        }
        return newDrawRange(start * Uint32Array.BYTES_PER_ELEMENT, this.indices.length - start);
    }
}

// Picking uses floor faces in square space. Scenery has separate, local indices.
export function indexTerrain(mesh, scene) {
    const floor = mesh.floor;
    const indices = new Uint32Array(floor.length / 9);
    const vertices = new VertexBuffer(indices.length);
    for (let i = 0; i < indices.length; i++) {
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
        indices[i] = vertices.addVertex((floor[start] + 32) * 128, -(floor[start + 1] + 1.5) * 128,
            (floor[start + 2] + 32) * 128, hsl, 255, floor[start + 6], floor[start + 7], layer);
    }
    mesh.terrainVertices = vertices.words.slice(0, vertices.count * 3);
    for (const range of mesh.drawRanges ?? []) {
        const start = range.offset / 4 * 9;
        range.bounds = geometryBounds(floor.subarray(start, start + range.elements * 9));
    }
    const far = [];
    const occupied = new Uint8Array(4096);
    for (const plane of scene?.planes ?? []) {
        for (const placement of plane.locPlacements ?? plane.locations ?? []) {
            const [id, x, z, , rotation] = placement;
            // Resolved locations store the plane and sequence in these slots.
            const width = plane.locPlacements && placement[7];
            const length = plane.locPlacements && placement[8];
            const type = scene.types?.[id];
            const w = width ?? (rotation % 2 ? type?.length : type?.width) ?? 1;
            const h = length ?? (rotation % 2 ? type?.width : type?.length) ?? 1;
            for (let dx = x; dx < Math.min(64, x + w); dx++) {
                for (let dz = z; dz < Math.min(64, z + h); dz++) occupied[dx * 64 + dz] = 1;
            }
        }
    }
    mesh.drawRangesLod = [];
    const roofTerrainPlanes = mesh.roofLocPlanes && new Uint8Array(4096);
    for (const range of mesh.drawRanges ?? []) {
        if (roofTerrainPlanes && range.roofTile) {
            const [x, z] = range.roofTile;
            roofTerrainPlanes[z * 64 + x] |= 1 << range.planeCullLevel;
        }
        const plane = scene?.planes[range.batchKey];
        const start = far.length;
        if (range.tileStarts && plane?.floorIds) {
            addFarTerrainChunk(range, plane, scene.planes[1]?.renderFlags, occupied, floor, indices, far);
        }
        delete range.tileStarts;
        mesh.drawRangesLod.push(start === far.length ? range : {
            ...range, offset: (indices.length + start) * 4, elements: far.length - start,
        });
    }
    if (roofTerrainPlanes) mesh.roofTerrainPlanes = roofTerrainPlanes;
    mesh.indices = far.length ? new Uint32Array(indices.length + far.length) : indices;
    if (far.length) {
        mesh.indices.set(indices);
        mesh.indices.set(far, indices.length);
    }
}
