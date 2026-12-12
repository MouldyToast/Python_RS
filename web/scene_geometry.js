import { finishBuild } from "./common/utils/BuildSteps.js";
import { isDoorLocType, isLowDetail } from "./render/loc/SceneLocs.js";
import { getLocAnimationOverride, locOverridesBySlot } from "./rs/scene/LocOverride.js";
import { scenerySequence } from "./rs/scene/LocPacketAnimation.js";
import { compressPriority } from "./render/buffer/VertexBuffer.js";
import { sceneryModelLights } from "./rs/model/SceneryLighting.js";
import { mergeSceneNormals, scenerySharesNormals } from "./rs/scene/SceneNormals.js";
import { SceneBuffer } from "./render/buffer/SceneBuffer.js";
import { adjustHslLight, clampModelLight, faceColor } from "./rs/util/ColorUtil.js";
import { embeddedWallDecorationShift, wallDecorationNudge, wallDecorationOffset } from "./rs/scene/WallDecorationOffset.js";

const DIAGONAL_ROTATION = 46340 / 65536;
const TEXTURE_SEAM_EDGES = [[1, 0], [2, 1], [0, 2], [0, 1], [1, 2], [2, 0]];

function textureCoordinates(vertices, face, mapping, mirrored) {
    const [p, m, n] = mapping.map(index => vertices.slice(index * 3, index * 3 + 3));
    const axisU = m.map((value, axis) => value - p[axis]);
    const axisV = n.map((value, axis) => value - p[axis]);
    const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    const uu = dot(axisU, axisU), vv = dot(axisV, axisV), uv = dot(axisU, axisV);
    const det = uu * vv - uv * uv;
    if (!det) return [[0, 0], [1, 0], [0, 1]];
    const coordinates = face.map(offset => {
        const delta = p.map((value, axis) => vertices[offset + axis] - value);
        const du = dot(axisU, delta), dv = dot(axisV, delta);
        return [(du * vv - dv * uv) / det, (dv * uu - du * uv) / det];
    });
    // Mirroring reverses cache face order. Keep that order for seam corrections
    // while retaining the coordinates at the corresponding rendered vertices.
    for (const [first, second] of TEXTURE_SEAM_EDGES) {
        const a = mirrored ? 2 - first : first;
        const b = mirrored ? 2 - second : second;
        const span = coordinates[a][0] - coordinates[b][0];
        if (span > 0.99 && span < 1.1) coordinates[a][0] = 1;
    }
    return coordinates;
}

// Cache models share indices on smooth surfaces. Hard faces keep their own normal.
const ACTOR_LIGHT = [-30, -50, -30];
const ACTOR_LIGHT_LENGTH = Math.hypot(...ACTOR_LIGHT);

function actorModelLights(mesh, points, ambient, contrast) {
    const base = (64 + ambient) / 128;
    const intensity = Math.max(1, (Math.trunc(ACTOR_LIGHT_LENGTH) * (850 + contrast)) >> 8);
    const diffuse = 2 / intensity;
    const [lightX, lightY, lightZ] = ACTOR_LIGHT;
    const faceLights = new Float32Array(mesh.faces.length / 4).fill(Math.max(0, base));
    const vertexLights = new Float32Array(points.length / 3);
    const normalCounts = new Uint32Array(vertexLights.length);
    for (let i = 0; i < mesh.faces.length; i += 4) {
        if (mesh.hiddenFaces?.[i / 4]) continue;
        const a = mesh.faces[i] * 3, b = mesh.faces[i + 1] * 3, c = mesh.faces[i + 2] * 3;
        const ux = points[b] - points[a], uy = points[b + 1] - points[a + 1], uz = points[b + 2] - points[a + 2];
        const vx = points[c] - points[a], vy = points[c + 1] - points[a + 1], vz = points[c + 2] - points[a + 2];
        const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
        const length = Math.hypot(nx, ny, nz);
        if (!length) continue;
        const projected = (lightX * nx + lightY * ny + lightZ * nz) / length;
        if (mesh.flatFaces?.[i / 4]) {
            faceLights[i / 4] = Math.max(0, base + diffuse * projected / 1.5);
            continue;
        }
        for (const offset of [a, b, c]) {
            vertexLights[offset / 3] += projected;
            normalCounts[offset / 3]++;
        }
    }

    // Averaging the projected unit normals keeps the reduced strength of divergent faces.
    for (let i = 0; i < vertexLights.length; i++) {
        vertexLights[i] = Math.max(0, base + diffuse * vertexLights[i] / (normalCounts[i] || 1));
    }
    return (face, vertex) => mesh.flatFaces?.[face] ? faceLights[face] : vertexLights[vertex];
}

function litModelColor(packed, light) {
    const lightness = clampModelLight((packed & 127) * Math.floor(light * 128) / 128);
    return faceColor((packed & 0xff80) | lightness);
}

export function sceneryOrientations(shape, angle) {
    const reverse = (angle + 2) & 3;
    switch (shape) {
        case 2: return [angle + 4, (angle + 1) & 3];
        case 6: return [angle + 4];
        case 7: return [reverse + 4];
        case 8: return [angle + 4, reverse + 4];
        default: return [angle];
    }
}

export function makeGeometry(...args) {
    return finishBuild(makeGeometrySteps(...args));
}

export function* makeGeometrySteps(scene, level, layers, height, onlyPlacement = null, animationPoses = null, transparentTextures,
    vertexGround = false, {includeTerrain = true, locGroup = "all", packByChunk, addSceneModels, appendFarSceneModels} = {}) {
    const { locations } = scene.planes[level];
    const buffer = new SceneBuffer();
    const vertices = [];
    const cornerSamplers = new Map();
    const drawRanges = onlyPlacement === null && includeTerrain
        ? yield* buffer.addTerrainSteps(scene, level, layers, height, vertices, cornerSamplers)
        : [];
    const terrainEnd = vertices.length;
    const staticLocRanges = [];
    const sceneryRanges = [];
    const translucentVertices = [];
    const translucentLocations = [];
    const appendStatic = (target, packed, door) => {
        if (!door) {
            for (const value of packed) target.push(value);
            return;
        }
        for (let i = 0; i < packed.length; i += 9) {
            const encoded = packed[i + 8];
            const texture = Math.floor(encoded);
            target.push(...packed.subarray(i, i + 8),
                texture >= 0 ? (layers.get(texture) ?? -1) + encoded - texture : encoded);
        }
    };
    if (onlyPlacement === null) {
        for (const {vertices: packed, alpha, door, ...placement} of scene.planes[level].staticLocs ?? []) {
            if (locGroup !== "all" && !!door !== (locGroup === "door")) continue;
            staticLocRanges.push({...placement, first: (vertices.length - terrainEnd) / 9, count: packed.length / 9});
            if (packed.length) sceneryRanges.push({start: vertices.length, count: packed.length});
            appendStatic(vertices, packed, door);
            if (alpha?.length) {
                const start = translucentVertices.length;
                appendStatic(translucentVertices, alpha, door);
                const center = [0, 0, 0];
                for (let i = 0; i < alpha.length; i += 9) {
                    for (let axis = 0; axis < 3; axis++) center[axis] += alpha[i + axis];
                }
                translucentLocations.push({start, count: alpha.length, center: center.map(sum => sum * 9 / alpha.length)});
            }
        }
    }
    const animatedLocations = [];
    const belongsToGroup = ([id, , , , , , , , seqOverride]) => locGroup === "all" ||
        (!(seqOverride >= 0) && isDoorLocType(scene.types[id])) === (locGroup === "door");
    const wallDisplacements = new Map();
    const diagonalWalls = new Map();
    for (const [id, x, z, shape, rotation, , baseId = id, mapLevel = level] of locations) {
        const tile = (mapLevel * 64 + x) * 64 + z;
        const displacement = (scene.types[baseId] ?? scene.types[id]).decorDisplacement ?? 16;
        if (shape <= 3) wallDisplacements.set(tile, displacement);
        if (shape === 9 && !diagonalWalls.has(tile)) diagonalWalls.set(tile, { rotation, displacement });
    }
    function preparePlacement(placement, shared = false, source = scene) {
        const parts = [];
        const [id, x, z, shape, angle, modelIds, baseId = id, mapLevel = level, seqOverride] = placement;
        const cornerHeight = cornerSamplers.get(mapLevel) ?? ((x, z) => height(x, z, mapLevel));
        const type = source.types[id];
        const footprint = source.types[baseId] ?? type;
        const [width, length] = angle % 2 ? [footprint.length, footprint.width] : [footprint.width, footprint.length];
        const centerX = x + width / 2, centerZ = z + length / 2;
        let cx = centerX, cz = centerZ;
        if (shape >= 4 && shape <= 8) {
            const tile = (mapLevel * 64 + x) * 64 + z;
            const [dx, dz] = wallDecorationOffset(shape, angle, wallDisplacements.get(tile) ?? 16);
            const [nx, nz] = wallDecorationNudge(shape, angle);
            const [sx, sz] = embeddedWallDecorationShift(shape, angle, diagonalWalls.get(tile));
            cx += (dx + nx + sx) / 128;
            cz += (dz + nz + sz) / 128;
        }
        const animated = scenerySequence(baseId, shape, type, footprint, seqOverride).seqId >= 0;
        // Sample the grid points around the center of the rotated footprint.
        const west = x + Math.floor(width / 2), east = x + Math.ceil(width / 2);
        const south = z + Math.floor(length / 2), north = z + Math.ceil(length / 2);
        const base = (cornerHeight(west, south) + cornerHeight(east, south) +
            cornerHeight(west, north) + cornerHeight(east, north)) / 4;
        // Scene.getDeltaHeight uses the placement's anchor tile even when the
        // rendered model height is sampled at the center of a larger footprint.
        const mergeYShift = shared ? Math.ceil(128 * (cornerHeight(x, z) + cornerHeight(x + 1, z) +
            cornerHeight(x, z + 1) + cornerHeight(x + 1, z + 1)) / 4) - base * 128 : 0;
        const [scaleX, scaleY, scaleZ] = type.resize;
        const [offsetX, offsetY, offsetZ] = type.offset;
        const contourLimit = vertexGround ? 0 : type.contourLimit ?? 0;
        for (const orientation of sceneryOrientations(shape, angle)) {
            const pose = animationPoses?.get(orientation);
            let minModelY = 0;
            if (contourLimit) {
                for (const [index, modelId] of modelIds.entries()) {
                    const coordinates = pose?.vertices[index] ?? source.models[modelId].vertices;
                    for (let i = 1; i < coordinates.length; i += 3) {
                        const y = coordinates[i];
                        minModelY = Math.min(minModelY, pose?.prepared ? y : Math.trunc(y * scaleY / 128) + offsetY);
                    }
                }
            }
            for (const [modelIndex, modelId] of modelIds.entries()) {
                const restMesh = source.models[modelId];
                const mesh = pose ? {
                    ...restMesh,
                    posedColors: pose.faceColors?.[modelIndex],
                    posedUvs: pose.faceUvs?.[modelIndex],
                    faceOpacities: { ...restMesh.faceOpacities, ...pose.faceOpacities?.[modelIndex] },
                } : restMesh;
                const mirrored = type.mirror || (shape === 2 && orientation >= 4);
                const placeVertices = (coordinates, prepared = false) => {
                    const points = [];
                    for (let i = 0; i < coordinates.length; i += 3) {
                        let mx = coordinates[i];
                        const my = coordinates[i + 1];
                        let mz = coordinates[i + 2];
                        if (!prepared && mirrored) mz = -mz;
                        if (!prepared && shape >= 6 && shape <= 8) {
                            // Diagonal decorations turn and shift before their cardinal rotation.
                            [mx, mz] = [
                                Math.floor((mx + mz) * DIAGONAL_ROTATION) + 45,
                                Math.floor((mz - mx) * DIAGONAL_ROTATION) - 45,
                            ];
                        }
                        switch (prepared && pose.oriented ? 0 : orientation % 4) {
                            case 1: [mx, mz] = [mz, -mx]; break;
                            case 2: [mx, mz] = [-mx, -mz]; break;
                            case 3: [mx, mz] = [-mz, mx]; break;
                        }
                        const placedY = prepared ? my : Math.trunc(my * scaleY / 128) + offsetY;
                        if (!prepared) {
                            mx = Math.trunc(mx * scaleX / 128) + offsetX;
                            mz = Math.trunc(mz * scaleZ / 128) + offsetZ;
                        }
                        if (shape === 11) {
                            // Diagonal scenery reuses shape 10 models with an extra eighth turn.
                            [mx, mz] = [
                                Math.floor((mx + mz) * DIAGONAL_ROTATION),
                                Math.floor((mz - mx) * DIAGONAL_ROTATION),
                            ];
                        }
                        points.push(cx + mx / 128 - 32,
                            base - placedY / 128 - 1.5,
                            cz + mz / 128 - 32);
                    }
                    return points;
                };
                const points = pose ? placeVertices(pose.vertices[modelIndex], pose.prepared) : placeVertices(mesh.vertices);
                const restPoints = pose ? placeVertices(restMesh.vertices) : points;
                const lighting = sceneryModelLights(restMesh, restPoints, mirrored, type.ambient, type.contrast, shared);
                const contouredY = !vertexGround && (type.contourGround || contourLimit) ? new Float64Array(points.length / 3) : null;
                if (contouredY) {
                    for (let i = 0; i < points.length; i += 3) {
                        contouredY[i / 3] = points[i + 1];
                        const modelY = (base - 1.5 - points[i + 1]) * 128;
                        let weight = 1;
                        if (contourLimit) {
                            const ratio = ((modelY << 16) / minModelY) | 0;
                            if (ratio >= contourLimit) continue;
                            weight = (contourLimit - ratio) / contourLimit;
                        }
                        const px = points[i] + 32 - (cx - centerX);
                        const pz = points[i + 2] + 32 - (cz - centerZ);
                        const tileX = Math.floor(px), tileZ = Math.floor(pz);
                        const u = px - tileX, v = pz - tileZ;
                        // The cache renderer rounds downward at each step in its Y-down space.
                        const south = Math.ceil(128 * (cornerHeight(tileX, tileZ) * (1 - u) +
                            cornerHeight(tileX + 1, tileZ) * u));
                        const north = Math.ceil(128 * (cornerHeight(tileX, tileZ + 1) * (1 - u) +
                            cornerHeight(tileX + 1, tileZ + 1) * u));
                        const sampled = Math.ceil(south * (1 - v) + north * v);
                        // The contoured model stores the result as a signed integer in Y-down units.
                        const vertexY = Math.trunc(modelY + (base * 128 - sampled) * weight);
                        contouredY[i / 3] = base - 1.5 - vertexY / 128;
                    }
                }
                parts.push({
                    mesh, restMesh, points, restPoints, mirrored, contouredY, orientation, mergeYShift,
                    normals: shared ? lighting : null,
                    lights: lighting,
                    hidden: shared ? new Set() : null,
                });
            }
        }
        return {
            parts, type, animated, x, z, level: mapLevel, sceneX: cx * 128, sceneZ: cz * 128,
            origin: [cx - 32, base - 1.5, cz - 32],
            lowDetail: source === scene && isLowDetail(scene.planes[mapLevel], x, z, type, shape),
            floor: shape === 22, corner: shape === 2,
            width: shape === 10 || shape === 11 ? width : 1,
            length: shape === 10 || shape === 11 ? length : 1,
        };
    }

    const sharedPlacements = new Map();
    if (onlyPlacement === null) {
        function sharesNormals([id, , , shape, , , baseId = id]) {
            return baseId === id && scenerySharesNormals(scene.types[id], shape);
        }

        for (const [index, placement] of locations.entries()) {
            if (belongsToGroup(placement) && sharesNormals(placement)) sharedPlacements.set(index, preparePlacement(placement, true));
        }
        if (sharedPlacements.size) {
            const neighbors = [...sharedPlacements.values()];
            const adjacentLevels = new Set(neighbors.flatMap(({ level }) => [level - 1, level + 1]));
            adjacentLevels.delete(level); // This plane has already been resolved.
            for (const mapLevel of adjacentLevels) {
                for (const [id, x, z, shape, angle, models] of scene.planes[mapLevel]?.locations ?? []) {
                    // Visible placements already appear in the resolved list.
                    if (sceneryVisibleOnLevel(scene, level, mapLevel, x * 64 + z)) continue;
                    const placement = [id, x, z, shape, angle, models, id, mapLevel];
                    if (belongsToGroup(placement) && sharesNormals(placement)) neighbors.push(preparePlacement(placement, true));
                }
            }
            for (const border of scene.normalBorders ?? []) {
                for (const placement of border.locations) neighbors.push(preparePlacement(placement, true, border));
            }
            mergeSceneNormals(neighbors);
        }
    }

    function* sceneModels() {
        for (const [index, placement] of locations.entries()) {
            if (onlyPlacement !== null ? index !== onlyPlacement : !belongsToGroup(placement)) continue;
            const model = sharedPlacements.get(index) ?? preparePlacement(placement);
            yield {...model, index, placement, doubleSided: placement[3] >= 12 && placement[3] <= 21};
        }
    }

    const simplified = new Map();
    function addSceneModel(model, index, {vertices, translucentVertices, animatedLocations, translucentLocations, sceneryRanges}, far = false) {
        const {parts, type, animated, doubleSided} = model;
        const opaqueStart = vertices.length;
        const translucentStart = translucentVertices.length;
        const translucentFaces = [];
        for (const { mesh, restMesh, points, restPoints, mirrored, lights, contouredY, hidden } of parts) {
            // TSPS ModelData.mirror swaps the first and third face indices after reflecting Z.
            const vertexOrder = mirrored ? [2, 1, 0] : [0, 1, 2];
            for (let i = 0; i < mesh.faces.length; i += 4) {
                if (mesh.hiddenFaces?.[i / 4] || hidden?.has(i / 4)) continue;
                const priority = mesh.facePriorities?.[i / 4] ?? 0;
                const opacity = mesh.faceOpacities?.[i / 4] ?? 255;
                const a = mesh.faces[i] * 3, b = mesh.faces[i + 1] * 3, c = mesh.faces[i + 2] * 3;
                const color = mesh.faces[i + 3];
                const packed = mesh.posedColors ? mesh.posedColors[i / 4] & 0xffff : type.recolor[color] ?? color;
                // Cache alpha 254 is TSPS render type 3 for untextured faces.
                const constantShade = color === 128 && restMesh.faceOpacities?.[i / 4] === 2;
                const material = mesh.materials[i / 4];
                const textureId = material && (type.retexture[material[0]] ?? material[0]);
                const translucent = opacity < 255 || (transparentTextures
                    ? transparentTextures.has(textureId) : animated && mesh.hasFaceSkins);
                const faceVertices = translucent ? [] : vertices;
                const layer = layers.get(textureId) ?? -1;
                const face = [a, b, c];
                const uvOffset = i / 4 * 6;
                const modelUvs = layer >= 0 && Number.isFinite(mesh.posedUvs?.[uvOffset]) ? mesh.posedUvs : undefined;
                const uvs = modelUvs ? undefined : layer < 0 ? [[0, 0], [0, 0], [0, 0]] :
                    textureCoordinates(restPoints, face, material.slice(1), mirrored);
                const faceStart = faceVertices.length;
                for (let corner = 0; corner < 3; corner++) {
                    const vertex = vertexOrder[corner];
                    const index = face[vertex];
                    const light = lights.light(i / 4, index / 3);
                    const textureShade = clampModelLight(light) / 128;
                    const litHsl = adjustHslLight(packed, light);
                    // A negative red component marks packed HSL in the existing colour slot.
                    const shade = layer < 0 ? [-1 - (constantShade ? 128 : litHsl), 0, 0]
                        : [textureShade, textureShade, textureShade];
                    const packedLayer = layer + (transparentTextures ? compressPriority(priority) : priority & 7) / 8 + (255 - opacity) / 2048;
                    const u = modelUvs ? modelUvs[uvOffset + corner * 2] : uvs[vertex][0];
                    const v = modelUvs ? modelUvs[uvOffset + corner * 2 + 1] : uvs[vertex][1];
                    faceVertices.push(points[index], contouredY?.[index / 3] ?? points[index + 1],
                        points[index + 2], ...shade, u, v, packedLayer);
                }
                if (doubleSided) {
                    for (const offset of [18, 9, 0]) {
                        const start = faceStart + offset;
                        faceVertices.push(...faceVertices.slice(start, start + 9));
                    }
                }
                if (translucent) translucentFaces.push({ priority, vertices: faceVertices });
            }
        }
        translucentFaces.sort((a, b) => a.priority - b.priority);
        for (const face of translucentFaces) translucentVertices.push(...face.vertices);
        if (far) return;
        const count = translucentVertices.length - translucentStart;
        const detail = onlyPlacement === null && !animated
            ? appendFarSceneModels?.(model, addSceneModel, simplified) : undefined;
        if (onlyPlacement === null && vertices.length > opaqueStart) {
            sceneryRanges.push({start: opaqueStart, count: vertices.length - opaqueStart,
                chunk: detail?.chunk, farVertices: detail?.vertices});
        }
        if (onlyPlacement === null && locGroup !== "door" && animated && (vertices.length > opaqueStart || count)) {
            animatedLocations.push({ index, opaqueStart, opaqueCount: vertices.length - opaqueStart,
                translucentStart, translucentCount: count });
        }
        if (count) {
            const center = [0, 0, 0];
            for (let i = translucentStart; i < translucentVertices.length; i += 9) {
                for (let axis = 0; axis < 3; axis++) center[axis] += translucentVertices[i + axis];
            }
            translucentLocations.push({start: translucentStart, count, center: center.map(sum => sum * 9 / count),
                chunk: detail?.chunk, farVertices: detail?.translucentVertices});
        }
    }
    if (packByChunk) {
        yield* packByChunk(buffer, sceneModels(), addSceneModel);
    } else {
        const output = {vertices, translucentVertices, animatedLocations, translucentLocations, sceneryRanges};
        if (addSceneModels) yield* addSceneModels(sceneModels(), addSceneModel, output);
        else for (const model of sceneModels()) addSceneModel(model, model.index, output);
    }
    const packed = buffer.packScenery(vertices, translucentVertices, animatedLocations, translucentLocations, sceneryRanges);
    return {...packed, drawRanges, terrainEnd, staticLocRanges, translucentLocations, animatedLocations};
}

const actorLights = new WeakMap();

export function actorGeometry(meshes, scale = [128, 128], recolor = {}, {
    ambient = 0, contrast = 0, restMeshes = meshes, layers,
} = {}) {
    const vertices = [];
    // TSPS ModelData.merge expands fixed priorities only when the merged
    // model needs per-face ordering.
    const mergedFacePriorities = restMeshes.some(mesh => mesh.facePriorities != null ||
        (mesh.priority ?? 0) !== (restMeshes[0].priority ?? 0));
    const hasScale = scale[0] !== 128 || scale[1] !== 128;
    for (const [index, mesh] of meshes.entries()) {
        const points = mesh.vertices.map((value, index) => {
            const vertical = index % 3 === 1;
            // NpcModelLoader applies Model.scale after the default integer pose.
            const coordinate = hasScale ? (value * scale[vertical ? 1 : 0] / 128) | 0 : value;
            return coordinate / (vertical ? -128 : 128);
        });
        // Actor animation moves positions while retaining lighting from the base model.
        const rest = restMeshes[index];
        let saved = actorLights.get(rest);
        if (!saved || saved.ambient !== ambient || saved.contrast !== contrast) {
            saved = { ambient, contrast, lighting: actorModelLights(rest, rest.lightingVertices ?? rest.vertices, ambient, contrast) };
            actorLights.set(rest, saved);
        }
        const { lighting } = saved;
        for (let i = 0; i < mesh.faces.length; i += 4) {
            if (mesh.hiddenFaces?.[i / 4]) continue;
            const color = mesh.faces[i + 3];
            const opacity = mesh.faceOpacities?.[i / 4] ?? 255;
            const face = i / 4;
            const cachePriority = rest.facePriorities ? rest.facePriorities[face] ?? 0 : rest.priority ?? 0;
            const renderLayer = rest.faceRenderLayers?.[face] ?? rest.renderLayer;
            const priority = renderLayer === undefined ? compressPriority(mergedFacePriorities ? cachePriority : 0)
                : Math.max(0, Math.min(7, renderLayer));
            const definition = rest.materials?.[face];
            const layer = definition ? layers?.get(definition[0]) ?? -1 : -1;
            const material = layer + (priority & 7) / 8 + (255 - opacity) / 2048;
            const uvs = layer < 0 ? undefined : textureCoordinates(rest.vertices,
                [mesh.faces[i] * 3, mesh.faces[i + 1] * 3, mesh.faces[i + 2] * 3], definition.slice(1), false);
            for (let corner = 0; corner < 3; corner++) {
                const vertex = mesh.faces[i + corner];
                const offset = vertex * 3;
                const light = lighting(face, vertex);
                let rgb;
                if (uvs) {
                    const brightness = clampModelLight(Math.floor(light * 128)) / 128;
                    rgb = [brightness, brightness, brightness];
                } else {
                    rgb = litModelColor(recolor[color] ?? color, light);
                }
                const uv = uvs?.[corner];
                vertices.push(points[offset], points[offset + 1], points[offset + 2],
                    ...rgb, uv?.[0] ?? 0, uv?.[1] ?? 0, material);
            }
        }
    }
    return new Float32Array(vertices);
}

export function squareHeight(squares, level, x, z, fallback) {
    const square = squares.get(`${x >> 6},${z >> 6}`);
    if (square) return square.planes[level].heights[(x & 63) * 64 + (z & 63)] / 128;
    const localX = Math.max(0, Math.min(63, x - fallback.square[0] * 64));
    const localZ = Math.max(0, Math.min(63, z - fallback.square[1] * 64));
    return fallback.planes[level].heights[localX * 64 + localZ] / 128;
}

function sceneryVisibleOnLevel(scene, level, mapLevel, tile) {
    // Match Scene.getTileMinLevel for forced scenery while retaining its source height plane.
    if (level === 0 && (scene.planes[mapLevel].renderFlags?.[tile] & 8)) return true;
    const bridge = Boolean(scene.planes[1]?.renderFlags?.[tile] & 2);
    return mapLevel === level ? level === 0 || !bridge : bridge && mapLevel === level + 1;
}

export function resolveScenery(scene, level, {varbits = {}, varps = {}}, locAnimationOverrides = []) {
    const overrides = locAnimationOverrides.length
        ? locOverridesBySlot({locAnimationOverrides}, scene.square[0] * 64, scene.square[1] * 64)
        : undefined;
    const plane = scene.planes[level];
    const variants = [];
    const locations = [];
    const mapLevels = level === 0 ? scene.planes.map((_, mapLevel) => mapLevel) :
        [level, level + 1].filter(mapLevel => mapLevel < scene.planes.length);
    for (const mapLevel of mapLevels) {
        for (const [id, x, z, shape, angle, baseModels, models] of scene.planes[mapLevel].locations) {
            const tile = x * 64 + z;
            if (!sceneryVisibleOnLevel(scene, level, mapLevel, tile)) continue;
            const bridge = !!(scene.planes[1]?.renderFlags?.[tile] & 2);
            const seqOverride = overrides && getLocAnimationOverride(overrides, id, x, z,
                mapLevel - Number(bridge), shape, angle);
            if (!models) {
                locations.push([id, x, z, shape, angle, baseModels, id, mapLevel]);
                if (seqOverride !== undefined) locations.at(-1).push(seqOverride);
                continue;
            }
            const { varbit, varp, variants: choices, fallback } = scene.types[id].multiloc;
            const index = varbit !== null ? (varbits[varbit] ?? 0) : varp !== null ? (varps[varp] ?? 0) : -1;
            const target = choices[index] ?? fallback;
            variants.push(target);
            const modelIds = models[target];
            if (modelIds?.length) {
                locations.push([target, x, z, shape, angle, modelIds, id, mapLevel]);
                if (seqOverride !== undefined) locations.at(-1).push(seqOverride);
            }
        }
    }
    return { plane: { ...plane, locations }, variantKey: JSON.stringify(variants) };
}
