import { loadHeightMapTextureData } from "./render/loader/SdMapDataLoader.js";
import { actorGeometry, makeGeometry, sceneryOrientations, squareHeight } from "./scene_geometry.js";
import { createTerrainCache, terrainCacheKey } from "./terrain_cache.js";

function textureLevels(data, size) {
    const rgba = Uint8Array.from(atob(data), value => value.charCodeAt(0));
    // Mipmaps blend transparent texels, so upload premultiplied colours.
    for (let i = 0; i < rgba.length; i += 4) {
        const alpha = rgba[i + 3] / 255;
        if (alpha === 1) continue;
        rgba[i] *= alpha;
        rgba[i + 1] *= alpha;
        rgba[i + 2] *= alpha;
    }
    if (!Number.isInteger(size) || size < 1 || (size & (size - 1)) || rgba.length !== size * size * 4) {
        throw new Error("Invalid scene texture dimensions.");
    }
    const levels = [rgba];
    let previous = rgba;
    for (let width = size; width > 1; width >>= 1) {
        const nextWidth = width >> 1;
        const next = new Uint8Array(nextWidth * nextWidth * 4);
        const stride = width * 4;
        for (let y = 0; y < nextWidth; y++) {
            for (let x = 0; x < nextWidth; x++) {
                const source = y * 2 * stride + x * 8;
                const target = (y * nextWidth + x) * 4;
                for (let channel = 0; channel < 4; channel++) {
                    const offset = source + channel;
                    next[target + channel] = (previous[offset] + previous[offset + 4] +
                        previous[offset + stride] + previous[offset + stride + 4] + 2) >> 2;
                }
            }
        }
        levels.push(next);
        previous = next;
    }
    return levels;
}

function decodeActorTextures(textures = {}, size) {
    return Object.entries(textures).map(([id, data]) => [Number(id), textureLevels(data, size)]);
}

const actors = new Map();

function decodePose(pose, encoding) {
    if (encoding === undefined) return pose;
    if (encoding !== "f32le") throw new Error("Unsupported skeletal pose encoding.");
    return pose.map(values => {
        const data = Uint8Array.from(atob(values), character => character.charCodeAt(0));
        if (data.byteLength % 4) throw new Error("Invalid skeletal pose data.");
        const view = new DataView(data.buffer);
        return Float32Array.from({ length: data.byteLength / 4 }, (_, index) => view.getFloat32(index * 4, true));
    });
}

async function loadAnimations(url, actor, model) {
    if (!model) return;
    const response = await fetch(url);
    if (response.status === 404) return;
    if (!response.ok) throw new Error("Actor animations are unavailable.");
    const data = await response.json();
    const sequences = new Map();
    const tracks = [];
    for (const [name, sequence] of Object.entries(data)) {
        const { durations, poses, loopStart = 0, maxLoops = null, sequenceId, poseIndices, faceOpacities, poseEncoding } = sequence;
        const validPoses = poseIndices === undefined ? durations.length === poses.length
            : poseIndices.length === durations.length &&
                poseIndices.every(index => Number.isInteger(index) && index >= 0 && index < poses.length);
        if (!durations.length || !validPoses ||
            durations.some(duration => !Number.isFinite(duration) || duration <= 0) ||
            !Number.isInteger(loopStart) || loopStart < 0 || loopStart >= durations.length ||
            (maxLoops !== null && (!Number.isInteger(maxLoops) || maxLoops < 0))) {
            throw new Error(`Invalid ${name} animation.`);
        }
        sequences.set(name, { poses, faceOpacities, poseEncoding });
        tracks.push({ name, durations, loopStart, maxLoops, sequenceId, poseIndices, poseCount: poses.length });
    }
    actors.set(actor, { ...model, sequences });
    return tracks;
}

async function readNpcModel(type) {
    const response = await fetch(`/scene/npc/${type}.json`);
    if (response.status === 404) return;
    if (!response.ok) throw new Error("NPC assets are unavailable.");
    return response.json();
}

const sceneryTracks = new Map();

function readSceneryTrack(id, shape, variantId, orientation, type) {
    const modelShape = shape === 11 ? 10 : shape >= 5 && shape <= 8 ? 4 : shape;
    const [scaleX, , scaleZ] = type.resize;
    const [offsetX, , offsetZ] = type.offset;
    const basis = offsetX || offsetZ ? orientation : orientation & (scaleX === scaleZ ? 4 : 5);
    const path = variantId === undefined ? `${id}/${modelShape}` : `${id}/${modelShape}/${variantId}`;
    const key = `${path}/animations.json${basis ? `?orientation=${basis}` : ""}`;
    if (sceneryTracks.has(key)) return sceneryTracks.get(key);
    const request = fetch(`/scene/loc/${key}`).then(response => {
        if (response.status === 404) return null;
        if (!response.ok) throw new Error("Scenery animation is unavailable.");
        return response.json();
    }).catch(error => {
        if (sceneryTracks.get(key) === request) sceneryTracks.delete(key);
        throw error;
    });
    sceneryTracks.set(key, request);
    if (sceneryTracks.size > 16) sceneryTracks.delete(sceneryTracks.keys().next().value);
    return request;
}

function scrollingGeometryBounds(geometry, scrollingLayers) {
    if (!scrollingLayers?.size) return null;
    const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < geometry.length; i += 9) {
        if (!scrollingLayers.has(Math.floor(geometry[i + 8]))) continue;
        for (let axis = 0; axis < 3; axis++) {
            min[axis] = Math.min(min[axis], geometry[i + axis]);
            max[axis] = Math.max(max[axis], geometry[i + axis]);
        }
    }
    return min[0] === Infinity ? null : { min, max };
}

async function sceneryAnimations({ scene, level, layers, heights, locations, scrollingLayers }) {
    const [x, z] = scene.square.map(value => value * 64);
    const height = (u, v, mapLevel = level) => squareHeight(heights, mapLevel, x + u, z + v, scene);
    const tracks = [];
    for (const range of locations) {
        const { index, opaqueCount, translucentCount } = range;
        const [id, tileX, tileZ, shape, angle, models, baseId = id, mapLevel = level] = scene.planes[level].locations[index];
        const type = scene.types[id];
        const ownSequence = type.seqId;
        const orientations = sceneryOrientations(shape, angle);
        const requestTrack = orientation => (ownSequence != null
            ? readSceneryTrack(id, shape, undefined, orientation, type)
            : readSceneryTrack(baseId, shape, id, orientation, type)).catch(() => null);
        const track = await requestTrack(orientations[0]);
        if (!track || track.seqId !== (ownSequence ?? scene.types[baseId].seqId)) continue;
        const { durations, loopStart, looping, seqRandomStart } = track;
        const { poseIndices = durations.map((_, frame) => frame) } = track;
        if (!durations.length || poseIndices.length !== durations.length ||
            poseIndices.some(pose => !Number.isInteger(pose) || pose < 0 || pose >= track.poses.length) ||
            durations.some(duration => !Number.isFinite(duration) || duration <= 0) ||
            !Number.isInteger(loopStart) || loopStart < 0 || loopStart >= durations.length) continue;

        const prepared = track.poseSpace === "scenery-bind";
        const orientationTracks = await Promise.all(orientations.map((orientation, i) =>
            prepared && i > 0 ? requestTrack(orientation) : track));
        if (orientationTracks.some(other => !other || other.seqId !== track.seqId ||
            other.poseSpace !== track.poseSpace || other.poses.length !== track.poses.length ||
            models.length !== other.modelIds.length || models.some((model, i) => model !== other.modelIds[i]))) continue;
        const poseBuffers = new Map();
        const decoded = orientationTracks.map(other => {
            if (!poseBuffers.has(other)) poseBuffers.set(other, other.poses.map(pose => decodePose(pose, other.poseEncoding)));
            return poseBuffers.get(other);
        });
        if (decoded.some(poses => poses.some(pose => pose.length !== models.length ||
            pose.some((vertices, i) => vertices.length !== scene.models[models[i]].vertices.length)))) continue;

        const rest = makeGeometry(scene, level, layers, height, index);
        const frames = track.poses.map((_, poseIndex) => {
            const poses = new Map(orientations.map((orientation, i) => [orientation, {
                prepared, vertices: decoded[i][poseIndex], faceOpacities: orientationTracks[i].faceOpacities?.[poseIndex],
            }]));
            return makeGeometry(scene, level, layers, height, index, poses);
        });
        if (frames.some(frame => frame.opaqueEnd !== opaqueCount ||
            frame.geometry.length !== opaqueCount + translucentCount)) continue;
        // Every pose, including the static fallback, must remain visible at the frustum edge.
        const bounds = rest.bounds;
        for (const frame of frames) {
            for (let axis = 0; axis < 3; axis++) {
                bounds.min[axis] = Math.min(bounds.min[axis], frame.bounds.min[axis]);
                bounds.max[axis] = Math.max(bounds.max[axis], frame.bounds.max[axis]);
            }
        }
        tracks.push({ ...range, durations, loopStart, looping, poseIndices, randomStart: seqRandomStart, bounds,
            rest: rest.geometry, usesScrollingTexture: scrollingGeometryBounds(rest.geometry, scrollingLayers) !== null,
            key: `${baseId},${tileX},${tileZ},${shape},${angle},${mapLevel},${track.seqId}`,
            frames: frames.map(frame => frame.geometry) });
    }
    return tracks;
}

const squareRequests = new Map();
const terrainCache = createTerrainCache();

self.onmessage = async ({ data: { id, operation, payload } }) => {
    if (operation === "cancel") {
        squareRequests.get(id)?.abort();
        return;
    }
    if (operation === "ready") {
        self.postMessage({ id });
        return;
    }
    try {
        let result;
        let transfer = [];
        if (operation === "terrain") {
            const { scene, level, layers, heights, textures, textureSize, scrollingLayers } = payload;
            const [x, z] = scene.square.map(value => value * 64);
            let key;
            try {
                key = await terrainCacheKey(payload);
                result = await terrainCache.get(key);
            } catch {
                // Storage is optional. Build the square normally on cache errors.
            }
            if (!result) {
                result = makeGeometry(scene, level, layers,
                    (u, v, mapLevel = level) => squareHeight(heights, mapLevel, x + u, z + v, scene));
                result.scrollBounds = scrollingGeometryBounds(result.geometry, scrollingLayers);
                if (key) {
                    try { await terrainCache.put(key, result); } catch {}
                }
            }
            const { heightMapSquares } = payload;
            result.heightMapTextureData = heightMapSquares
                ? loadHeightMapTextureData(scene, heightMapSquares,
                    (plane, x, z) => squareHeight(heights, plane, x, z, scene))
                : new Int16Array(0);
            result.floor = result.geometry.slice(0, result.terrainEnd);
            result.textures = textures.map(([id, data]) => [id, textureLevels(data, textureSize)]);
            transfer = [result.geometry.buffer, result.floor.buffer, result.heightMapTextureData.buffer,
                ...result.textures.flatMap(([, levels]) => levels.map(pixels => pixels.buffer))];
        } else if (operation === "scenery-animations") {
            result = await sceneryAnimations(payload);
            transfer = result.flatMap(track => [track.rest.buffer, ...track.frames.map(frame => frame.buffer)]);
        } else if (operation === "worn-player" || operation === "npc-model") {
            const { equipment, textureSize } = payload;
            const controller = new AbortController();
            squareRequests.set(id, controller);
            let model;
            try {
                const url = operation === "npc-model" ? `/scene/npc/${payload.type}/model.json` : `/scene/player/${equipment}.json`;
                const response = await fetch(url, { signal: controller.signal });
                if (response.status === 404) return self.postMessage({ id });
                if (!response.ok) throw new Error("Actor model is unavailable.");
                model = await response.json();
                if (controller.signal.aborted) return;
            } catch (error) {
                if (controller.signal.aborted) return;
                throw error;
            } finally {
                squareRequests.delete(id);
            }
            const { meshes, textures, textureScrolls } = model;
            const decoded = decodeActorTextures(textures, textureSize);
            result = { meshes, textures: decoded, textureScrolls, scale: model.scale,
                ambient: model.ambient, contrast: model.contrast };
            transfer = decoded.flatMap(([, levels]) => levels.map(pixels => pixels.buffer));
        } else if (operation === "npc-animations") {
            const { type, actor } = payload;
            const model = actors.get(actor) ?? await readNpcModel(type);
            if (model) {
                model.layers = payload.layers;
                delete model.textures;
            }
            const tracks = await loadAnimations(`/scene/npc/${type}/animations.json`, actor, model) ?? [];
            const coordinates = model?.meshes.reduce((total, mesh) => total + mesh.vertices.length, 0) ?? 0;
            const frames = tracks.reduce((total, track) => total + track.poseCount, 0);
            result = { tracks, bytes: coordinates * (frames + 1) * Float64Array.BYTES_PER_ELEMENT };
        } else if (operation === "forget-actor") {
            actors.delete(payload);
        } else if (operation === "npc-poses") {
            const { actor, name, indices } = payload;
            const model = actors.get(actor);
            const { poses, faceOpacities, poseEncoding } = model?.sequences.get(name) ?? {};
            if (!poses) throw new Error("Invalid NPC poses.");
            const frames = indices.map(index => {
                const pose = poses[index] && decodePose(poses[index], poseEncoding);
                if (!pose || pose.length !== model.meshes.length ||
                    pose.some((vertices, index) => vertices.length !== model.meshes[index].vertices.length)) {
                    throw new Error(`Invalid ${name} pose geometry.`);
                }
                const meshes = model.meshes.map((mesh, meshIndex) => ({
                    ...mesh, vertices: pose[meshIndex],
                    faceOpacities: { ...mesh.faceOpacities, ...faceOpacities?.[index]?.[meshIndex] },
                }));
                return actorGeometry(meshes, model.scale, undefined, {
                    ambient: model.ambient, contrast: model.contrast, restMeshes: model.meshes, layers: model.layers,
                });
            });
            result = frames.map((frame, index) => [indices[index], frame]);
            transfer = frames.map(geometry => geometry.buffer);
        } else if (operation === "npc") {
            const { type, actor } = payload;
            const model = await readNpcModel(type);
            if (model) {
                const textures = decodeActorTextures(model.textures, payload.textureSize);
                delete model.textures;
                result = { size: model.size, footprintSize: model.footprintSize,
                    animated: model.animated, textures, textureScrolls: model.textureScrolls };
                transfer = textures.flatMap(([, levels]) => levels.map(pixels => pixels.buffer));
                const needsLayers = textures.some(([id]) => !payload.layers?.has(id));
                if (!needsLayers) {
                    if (textures.length) model.layers = payload.layers;
                    result.geometry = actorGeometry(model.meshes, model.scale, undefined, model);
                    transfer.push(result.geometry.buffer);
                }
                if (model.animated || needsLayers) actors.set(actor, model);
            }
        } else if (operation === "npc-geometry") {
            const model = actors.get(payload.actor);
            if (!model) throw new Error("NPC bind model is unavailable.");
            model.layers = payload.layers;
            result = actorGeometry(model.meshes, model.scale, undefined, model);
            transfer = [result.buffer];
            if (!model.animated) actors.delete(payload.actor);
        } else if (operation === "square") {
            const { url, required } = payload;
            const controller = new AbortController();
            squareRequests.set(id, controller);
            try {
                const response = await fetch(url, { signal: controller.signal });
                if (response.ok) result = await response.json();
                else if (required || response.status !== 404) throw new Error("Scene assets are unavailable.");
                if (controller.signal.aborted) return;
            } catch (error) {
                if (controller.signal.aborted) return;
                throw error;
            } finally {
                squareRequests.delete(id);
            }
        } else {
            throw new Error("Unknown scene worker operation.");
        }
        self.postMessage({ id, result }, transfer);
    } catch (error) {
        self.postMessage({ id, error: error.message });
    }
};
