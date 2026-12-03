import { actorGeometry, makeGeometry, squareHeight } from "./scene.js";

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

async function loadAnimations(url, actor, model) {
    if (!model) return;
    const response = await fetch(url);
    if (response.status === 404) return;
    if (!response.ok) throw new Error("Actor animations are unavailable.");
    const data = await response.json();
    const sequences = new Map();
    const tracks = [];
    for (const name of ["idle", "walk", "run"]) {
        const sequence = data[name];
        if (!sequence) continue;
        const { durations, poses, loopStart = 0, maxLoops = null } = sequence;
        if (!durations.length || durations.length !== poses.length ||
            durations.some(duration => !Number.isFinite(duration) || duration <= 0) ||
            !Number.isInteger(loopStart) || loopStart < 0 || loopStart >= durations.length ||
            (maxLoops !== null && (!Number.isInteger(maxLoops) || maxLoops < 0))) {
            throw new Error(`Invalid ${name} animation.`);
        }
        sequences.set(name, poses);
        tracks.push({ name, durations, loopStart, maxLoops });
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

self.onmessage = async ({ data: { id, operation, payload } }) => {
    try {
        let result;
        let transfer = [];
        if (operation === "terrain") {
            const { scene, level, layers, heights, textures, textureSize } = payload;
            const [x, z] = scene.square.map(value => value * 64);
            result = makeGeometry(scene, level, layers,
                (u, v) => squareHeight(heights, level, x + u, z + v, scene));
            result.floor = result.geometry.slice(0, result.terrainEnd);
            result.textures = textures.map(([id, data]) => [id, textureLevels(data, textureSize)]);
            transfer = [result.geometry.buffer, result.floor.buffer,
                ...result.textures.flatMap(([, levels]) => levels.map(pixels => pixels.buffer))];
        } else if (operation === "player-animations") {
            result = await loadAnimations("/scene/player-animations.json", "player", { meshes: payload });
        } else if (operation === "npc-animations") {
            const { type, actor } = payload;
            const model = actors.get(actor) ?? await readNpcModel(type);
            result = await loadAnimations(`/scene/npc/${type}/animations.json`, actor, model);
        } else if (operation === "forget-actor") {
            actors.delete(payload);
        } else if (operation === "actor-poses" || operation === "npc-poses") {
            const { actor, name, start } = payload;
            const model = actors.get(actor);
            const poses = model?.sequences.get(name);
            const npc = operation === "npc-poses";
            if (!poses || (!npc && (start < 0 || start >= poses.length))) {
                throw new Error("Invalid actor pose batch.");
            }
            const indices = npc ? payload.indices : poses.slice(start, start + POSES_PER_BATCH)
                .map((_, index) => start + index);
            const frames = indices.map(index => {
                const pose = poses[index];
                if (!pose || pose.length !== model.meshes.length ||
                    pose.some((vertices, index) => vertices.length !== model.meshes[index].vertices.length)) {
                    throw new Error(`Invalid ${name} pose geometry.`);
                }
                const meshes = model.meshes.map((mesh, index) => ({ ...mesh, vertices: pose[index] }));
                return actorGeometry(meshes, model.scale, model.recolor);
            });
            result = npc ? frames.map((frame, index) => [indices[index], frame]) : frames;
            transfer = frames.map(geometry => geometry.buffer);
        } else if (operation === "npc") {
            const { type, actor } = payload;
            const model = await readNpcModel(type);
            if (model) {
                const geometry = actorGeometry(model.meshes, model.scale, model.recolor);
                if (model.animated) actors.set(actor, model);
                result = { geometry, size: model.size, animated: model.animated };
                transfer = [geometry.buffer];
            }
        } else if (operation === "square") {
            const { url, required } = payload;
            const response = await fetch(url);
            if (response.ok) result = await response.json();
            else if (required || response.status !== 404) throw new Error("Scene assets are unavailable.");
        } else {
            throw new Error("Unknown scene worker operation.");
        }
        self.postMessage({ id, result }, transfer);
    } catch (error) {
        self.postMessage({ id, error: error.message });
    }
};
