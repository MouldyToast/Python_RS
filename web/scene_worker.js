import { actorGeometry, makeGeometry, squareHeight } from "./scene_geometry.js";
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

const POSES_PER_BATCH = 4;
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

function readSceneryTrack(id, shape, variantId) {
    const modelShape = shape === 11 ? 10 : shape >= 5 && shape <= 8 ? 4 : shape;
    const key = variantId === undefined ? `${id}/${modelShape}` : `${id}/${modelShape}/${variantId}`;
    if (sceneryTracks.has(key)) return sceneryTracks.get(key);
    const request = fetch(`/scene/loc/${key}/animations.json`).then(response => {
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
        const ownSequence = scene.types[id].seqId;
        const track = await (ownSequence != null ? readSceneryTrack(id, shape)
            : readSceneryTrack(baseId, shape, id)).catch(() => null);
        if (!track || track.seqId !== (ownSequence ?? scene.types[baseId].seqId) ||
            models.length !== track.modelIds.length || models.some((model, i) => model !== track.modelIds[i])) continue;
        const { durations, poses, loopStart, looping, seqRandomStart, faceOpacities,
            poseIndices = durations.map((_, index) => index), poseEncoding } = track;
        if (!durations.length || poseIndices.length !== durations.length ||
            poseIndices.some(index => !Number.isInteger(index) || index < 0 || index >= poses.length) ||
            durations.some(duration => !Number.isFinite(duration) || duration <= 0) ||
            !Number.isInteger(loopStart) || loopStart < 0 || loopStart >= durations.length) continue;
        const decodedPoses = poseEncoding ? poses.map(pose => decodePose(pose, poseEncoding)) : poses;
        if (decodedPoses.some(pose => pose.length !== models.length ||
            pose.some((vertices, i) => vertices.length !== scene.models[models[i]].vertices.length))) continue;
        const rest = makeGeometry(scene, level, layers, height, index);
        const frames = decodedPoses.map((pose, poseIndex) => {
            const animatedModels = Object.create(scene.models);
            models.forEach((model, i) => {
                const mesh = scene.models[model];
                animatedModels[model] = {
                    ...mesh, vertices: pose[i], restVertices: mesh.vertices,
                    faceOpacities: { ...mesh.faceOpacities, ...faceOpacities?.[poseIndex]?.[i] },
                };
            });
            return makeGeometry({ ...scene, models: animatedModels }, level, layers, height, index);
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
            result.floor = result.geometry.slice(0, result.terrainEnd);
            result.textures = textures.map(([id, data]) => [id, textureLevels(data, textureSize)]);
            transfer = [result.geometry.buffer, result.floor.buffer,
                ...result.textures.flatMap(([, levels]) => levels.map(pixels => pixels.buffer))];
        } else if (operation === "scenery-animations") {
            result = await sceneryAnimations(payload);
            transfer = result.flatMap(track => [track.rest.buffer, ...track.frames.map(frame => frame.buffer)]);
        } else if (operation === "player-animations") {
            result = await loadAnimations("/scene/player-animations.json", "player", { meshes: payload });
        } else if (operation === "npc-animations") {
            const { type, actor } = payload;
            const model = actors.get(actor) ?? await readNpcModel(type);
            const tracks = await loadAnimations(`/scene/npc/${type}/animations.json`, actor, model) ?? [];
            const coordinates = model?.meshes.reduce((total, mesh) => total + mesh.vertices.length, 0) ?? 0;
            const frames = tracks.reduce((total, track) => total + track.poseCount, 0);
            result = { tracks, bytes: coordinates * (frames + 1) * Float64Array.BYTES_PER_ELEMENT };
        } else if (operation === "forget-actor") {
            actors.delete(payload);
        } else if (operation === "actor-poses" || operation === "npc-poses") {
            const { actor, name, start } = payload;
            const model = actors.get(actor);
            const { poses, faceOpacities, poseEncoding } = model?.sequences.get(name) ?? {};
            const npc = operation === "npc-poses";
            if (!poses || (!npc && (start < 0 || start >= poses.length))) {
                throw new Error("Invalid actor pose batch.");
            }
            const indices = npc ? payload.indices : poses.slice(start, start + POSES_PER_BATCH)
                .map((_, index) => start + index);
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
                return actorGeometry(meshes, model.scale, model.recolor, {
                    ambient: model.ambient, contrast: model.contrast, restMeshes: model.meshes,
                });
            });
            result = npc ? frames.map((frame, index) => [indices[index], frame]) : frames;
            transfer = frames.map(geometry => geometry.buffer);
        } else if (operation === "npc") {
            const { type, actor } = payload;
            const model = await readNpcModel(type);
            if (model) {
                const geometry = actorGeometry(model.meshes, model.scale, model.recolor, model);
                if (model.animated) actors.set(actor, model);
                result = { geometry, size: model.size, animated: model.animated };
                transfer = [geometry.buffer];
            }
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
