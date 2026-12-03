import { TILE_FACES } from "./floor.js";
import { cameraView, installOrbit, PROJECTION_DEPTH_OFFSET } from "./camera.js";

// A movement update describes a completed 600 ms server tick.
const STEP_DURATION_MS = 600;
// Keep some of the confirmed step in reserve for a late tick or render frame.
// The next update still starts from the visible position; motion never predicts a tile.
const MOVEMENT_JITTER_MARGIN_MS = 120;
// TSPS uses 32 of 2048 yaw units per 20 ms client cycle.
const TURN_RATE = Math.PI * 2 / (2048 * 20);
const NPC_DIRECTION_HEADINGS = [-3, 4, 3, -2, 2, -1, 0, 1].map(direction => direction * Math.PI / 4);
const MAX_RESIDENT_SQUARES = 16;
const MAX_TERRAIN_BYTES = 128 * 1024 * 1024;
const TERRAIN_UPLOAD_FLOATS = 1024 * 1024;
const TEXTURES_PER_UPLOAD = 4;
const MAX_NPC_MODEL_REQUESTS = 3;
const NPC_MODEL_RETRY_MS = 3000;
const MAX_NPC_POSE_BYTES = 48 * 1024 * 1024;
const NPC_POSES_PER_REQUEST = 6;
const NPC_POSE_UPLOAD_BYTES_PER_FRAME = 256 * 1024;
const DIAGONAL_ROTATION = 46340 / 65536;
const WALL_DECOR_DIRECTIONS = [[1, 0], [0, -1], [-1, 0], [0, 1]];
const DIAGONAL_DECOR_DIRECTIONS = [[1, -1], [-1, -1], [-1, 1], [1, 1]];
const TEXTURE_SEAM_EDGES = [[1, 0], [2, 1], [0, 2], [0, 1], [1, 2], [2, 0]];

const VERTEX = `#version 300 es
in vec3 point;
in vec3 color;
in vec3 nextPoint;
in vec3 nextColor;
in vec2 texCoord;
in float texLayer;
uniform mat4 viewProjection;
uniform vec3 offset;
uniform vec2 facing;
uniform float poseBlend;
uniform vec4 textureScrolls[128];
uniform float texturePhase;
out vec3 shade;
out vec2 uv;
flat out float layer;
flat out float opacity;
void main() {
    vec3 position = mix(point, nextPoint, poseBlend);
    vec3 oriented = vec3(position.x * facing.x - position.z * facing.y, position.y,
                         position.x * facing.y + position.z * facing.x);
    gl_Position = viewProjection * vec4(oriented + offset, 1.0);
    layer = floor(texLayer);
    // Pack the cache face priority in the fractional layer bits. Bias depth
    // without moving the projected geometry or its texture coordinates.
    // Three priority bits followed by eight transparency bits fit within
    // the fractional layer even at the highest texture array index.
    float faceBits = fract(texLayer) * 2048.0;
    float bias = floor(faceBits / 256.0) * 0.001;
    opacity = (255.0 - mod(faceBits, 256.0)) / 255.0;
    if (bias > 0.0 && gl_Position.w > bias) {
        gl_Position.z += ${PROJECTION_DEPTH_OFFSET} * bias / (gl_Position.w - bias);
    }
    shade = mix(color, nextColor, poseBlend);
    uv = texCoord;
    if (layer >= 0.0) {
        int textureIndex = int(layer);
        vec4 rates = textureScrolls[textureIndex / 2];
        uv += (textureIndex % 2 == 0 ? rates.xy : rates.zw) * texturePhase;
    }
}`;

const FRAGMENT = `#version 300 es
precision mediump float;
in vec3 shade;
in vec2 uv;
flat in float layer;
flat in float opacity;
uniform highp sampler2DArray textures;
out vec4 pixel;
void main() {
    if (layer < 0.0) {
        pixel = vec4(shade, opacity);
    } else {
        vec4 texel = texture(textures, vec3(uv, layer));
        if (texel.a < 0.5) discard;
        pixel = vec4(texel.rgb * shade / texel.a, opacity);
    }
}`;

async function readJson(url, signal) {
    const response = await fetch(url, { signal });
    if (!response.ok) throw new Error("Scene assets are unavailable.");
    return response.json();
}

function sceneWorker(signal) {
    const worker = new Worker(new URL("./scene_worker.js", import.meta.url), { type: "module" });
    const pending = new Map();
    let nextId = 0;
    let failure;
    worker.onmessage = ({ data: { id, error, result } }) => {
        const request = pending.get(id);
        if (!request) return;
        pending.delete(id);
        if (error) request.reject(new Error(error));
        else request.resolve(result);
    };
    function stop(error) {
        if (failure) return;
        failure = error;
        signal.removeEventListener("abort", abort);
        worker.terminate();
        for (const request of pending.values()) request.reject(error);
        pending.clear();
    }
    const abort = () => stop(new DOMException("Scene closed", "AbortError"));
    worker.onerror = event => stop(new Error(event.message || "Scene worker failed."));
    signal.addEventListener("abort", abort, { once: true });
    if (signal.aborted) abort();
    return {
        request(operation, payload) {
            if (failure) return Promise.reject(failure);
            return new Promise((resolve, reject) => {
                const id = ++nextId;
                worker.postMessage({ id, operation, payload });
                pending.set(id, { resolve, reject });
            });
        },
        dispose: abort,
    };
}

export function sceneWorkerPool(signal, size, createWorker = sceneWorker) {
    const workers = Array.from({ length: size }, () => ({
        worker: createWorker(signal), pending: 0, actors: 0, posing: false,
    }));
    const owners = new Map();
    const poseConcurrency = Math.min(2, size);
    let poseJobs = 0;

    function availableWorker() {
        return workers.reduce((best, entry) => {
            if (entry.posing !== best.posing) return entry.posing ? best : entry;
            if (entry.pending !== best.pending) return entry.pending < best.pending ? entry : best;
            return entry.actors < best.actors ? entry : best;
        });
    }

    return {
        size,
        poseConcurrency,
        poseWorkerLoad(actor) {
            const owner = owners.get(actor);
            return owner && !owner.posing && poseJobs < poseConcurrency ? owner.pending : undefined;
        },
        async request(operation, payload) {
            const actor = operation === "forget-actor" ? payload
                : operation === "player-animations" ? "player" : payload?.actor;
            let entry = owners.get(actor);
            if (operation === "forget-actor") {
                if (!entry) return;
                owners.delete(actor);
                entry.actors--;
            } else if (!entry) {
                entry = availableWorker();
                if (actor !== undefined) {
                    owners.set(actor, entry);
                    entry.actors++;
                }
            }
            const pose = operation === "npc-poses";
            if (pose) {
                entry.posing = true;
                poseJobs++;
            }
            entry.pending++;
            try {
                return await entry.worker.request(operation, payload);
            } finally {
                entry.pending--;
                if (pose) {
                    entry.posing = false;
                    poseJobs--;
                }
            }
        },
        dispose() {
            for (const { worker } of workers) worker.dispose();
            owners.clear();
        },
    };
}

export async function loadScene(canvas, position, signal, sceneryVars = {}) {
    const x = Math.floor(position.x / 64);
    const z = Math.floor(position.z / 64);
    const manifest = await readJson("/scene/manifest.json", signal);
    if (manifest.schema !== 5 || manifest.revision !== 243 || manifest.cache !== 2777) {
        throw new Error("Scene assets must use the revision-243 cache.");
    }
    const size = Math.max(1, Math.min(4, (navigator.hardwareConcurrency || 3) - 1));
    const worker = sceneWorkerPool(signal, size);
    async function readSquare(mx, mz, required = false) {
        const entry = manifest.squares?.[`${mx},${mz}`];
        const fromCache = manifest.source === "cache";
        if (!fromCache && (!entry || !new RegExp(`^${mx}-${mz}-[a-f0-9]{64}\\.json$`).test(entry.file))) {
            if (required) throw new Error(`Map square ${mx}, ${mz} has no export.`);
            return undefined;
        }
        const url = fromCache ? `/scene/${mx}/${mz}.json` : `/scene/${entry.file}`;
        const scene = await worker.request("square", { url, required });
        if (!scene) return undefined;
        if (scene.schema !== 5 || scene.revision !== 243 || scene.size !== 64 ||
            scene.square?.[0] !== mx || scene.square?.[1] !== mz) {
            throw new Error(`Scene export does not match map square ${mx}, ${mz}.`);
        }
        return scene;
    }
    try {
        const center = await readSquare(x, z, true);
        signal.throwIfAborted();
        return await drawScene(canvas, center, position, readSquare, signal, worker, sceneryVars);
    } catch (error) {
        worker.dispose();
        throw error;
    }
}

async function readWindow(x, z, readSquare, loaded) {
    const candidates = [];
    for (let dx = -1; dx <= 1; dx++) {
        for (let dz = -1; dz <= 1; dz++) {
            const mx = x + dx, mz = z + dz;
            candidates.push(loaded.get(`${mx},${mz}`) ?? readSquare(mx, mz).catch(error => {
                if (error.name === "AbortError") throw error;
                console.warn(`Map square ${mx},${mz} could not be loaded`, error);
                return undefined;
            }));
        }
    }
    return new Map((await Promise.all(candidates)).filter(Boolean)
        .map(square => [square.square.join(","), square]));
}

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

const palette = new Map();
function faceColor(packed) {
    if (palette.has(packed)) return palette.get(packed);
    const hue = ((packed >> 10) + 0.5) / 64;
    const saturation = (((packed >> 7) & 7) + 0.5) / 8;
    const lightness = (packed & 127) / 128;
    const channel = (offset) => {
        const k = (offset + hue * 12) % 12;
        return lightness - saturation * Math.min(lightness, 1 - lightness) *
            Math.max(-1, Math.min(k - 3, 9 - k, 1));
    };
    const color = [channel(0), channel(8), channel(4)];
    palette.set(packed, color);
    return color;
}

// Cache models share indices on smooth surfaces. Hard faces keep their own normal.
function modelLights(mesh, points, winding, ambient = 0, contrast = 0) {
    const base = 0.83 + ambient / 128;
    const diffuse = 0.29 * 768 / Math.max(128, 768 + contrast);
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
        const projected = winding * (-0.4 * nx + 0.82 * ny - 0.4 * nz) / length;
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

function clampModelLight(light) {
    return Math.max(2, Math.min(126, Math.floor(light)));
}

function litModelColor(packed, light) {
    const lightness = clampModelLight((packed & 127) * Math.floor(light * 128) / 128);
    return faceColor((packed & 0xff80) | lightness);
}

export function makeGeometry(scene, level, layers, height, onlyPlacement = null) {
    const { locations } = scene.planes[level];
    const vertices = [];
    const bridgeFlags = scene.planes[1]?.renderFlags;
    const cornerSamplers = new Map();
    const floorLevels = onlyPlacement !== null ? [] : [level];
    if (floorLevels.length && level < 3 && Object.values(bridgeFlags ?? {}).some(flags => flags & 2)) {
        floorLevels.push(level + 1);
    }
    for (const mapLevel of floorLevels) {
        const { heights, colors, underlayCorners, floorTextures, overlays,
            shadowCorners, wallShadowCorners } = scene.planes[mapLevel];
        if (heights.length !== 4096 || colors.length !== 4096) throw new Error("Invalid terrain dimensions.");
        // Include one corner beyond each edge for the centered lighting differences.
        const stride = 67;
        const cornerHeights = new Float64Array(stride * stride);
        const shadows = new Uint8Array(stride * stride);
        for (const [x, z, strength = 50] of shadowCorners ?? wallShadowCorners ?? []) {
            const index = (x + 1) * stride + z + 1;
            shadows[index] = Math.max(shadows[index], strength);
        }
        for (let x = -1; x <= 65; x++) {
            for (let z = -1; z <= 65; z++) {
                cornerHeights[(x + 1) * stride + z + 1] = height(x, z, mapLevel);
            }
        }
        // Reuse the same corner normal for underlays, overlays and textured faces.
        const lights = new Float32Array(65 * 65);
        for (let x = 0; x <= 64; x++) {
            for (let z = 0; z <= 64; z++) {
                const index = (x + 1) * stride + z + 1;
                const dx = cornerHeights[index + stride] - cornerHeights[index - stride];
                const dz = cornerHeights[index + 1] - cornerHeights[index - 1];
                // Heights increase upward here, so the centered slopes point into the light
                // when they rise toward positive X or Z. Keep the flat-ground shade at 0.94.
                const directional = (0.625 * (dx + dz) - 0.25) / Math.hypot(2, dx, dz);
                const occlusion = (shadows[index - stride] >> 2) + (shadows[index - 1] >> 2) +
                    (shadows[index + stride] >> 3) + (shadows[index + 1] >> 3) +
                    (shadows[index] >> 1);
                lights[x * 65 + z] = Math.max(0, 1.065 + directional - occlusion / 96);
            }
        }
        for (let x = 0; x < 64; x++) {
            for (let z = 0; z < 64; z++) {
                const tile = x * 64 + z;
                const onBridge = Boolean(bridgeFlags?.[tile] & 2);
                if (mapLevel !== level ? !onBridge : level > 0 && onBridge) continue;
                const overlay = overlays[tile];
                const [overlayColor, overlayTexture, shape, rotation] = overlay ?? [null, null, -1, 0];
                const index = (x + 1) * stride + z + 1;
                const h00 = cornerHeights[index], h10 = cornerHeights[index + stride];
                const h11 = cornerHeights[index + stride + 1], h01 = cornerHeights[index + 1];
                const corner = x * 65 + z;
                const corners = [corner, corner + 65, corner + 66, corner + 1];
                const baseHsl = underlayCorners?.[corner];
                const underlayShades = baseHsl == null ? null :
                    corners.map(index => faceColor(underlayCorners[index] ?? baseHsl));
                for (const face of TILE_FACES[shape + 1][rotation]) {
                    const layer = layers.get(face.overlay ? overlayTexture : floorTextures[tile]) ?? -1;
                    const color = face.overlay ? overlayColor : colors[tile];
                    if (layer < 0 && color === null) continue;
                    const rgb = layer < 0
                        ? [color >> 16 & 255, color >> 8 & 255, color & 255].map(value => value / 255)
                        : [1, 1, 1];
                    const shades = layer < 0 && !face.overlay ? underlayShades : null;
                    const [sw, se, ne, nw] = corners.map((index, vertex) =>
                        (shades?.[vertex] ?? rgb).map(channel => channel * lights[index]));
                    for (let vertex = 0; vertex < face.corners.length; vertex++) {
                        const [u, v] = face.corners[vertex];
                        const [s, t] = face.samples[vertex];
                        const h = (h00 * (1 - s) + h10 * s) * (1 - t) + (h01 * (1 - s) + h11 * s) * t;
                        const shade = sw.map((channel, index) =>
                            (channel * (1 - s) + se[index] * s) * (1 - t) +
                            (nw[index] * (1 - s) + ne[index] * s) * t);
                        vertices.push(x + u - 32, h - 1.5, z + v - 32, ...shade, u, v, layer);
                    }
                }
            }
        }
        cornerSamplers.set(mapLevel, (x, z) => x >= -1 && x <= 65 && z >= -1 && z <= 65
            ? cornerHeights[(x + 1) * stride + z + 1] : height(x, z, mapLevel));
    }
    const terrainEnd = vertices.length;
    const translucentVertices = [];
    const translucentLocations = [];
    const animatedLocations = [];
    const wallDisplacements = new Map();
    for (const [id, x, z, shape, , , baseId = id, mapLevel = level] of locations) {
        if (shape <= 3) wallDisplacements.set((mapLevel * 64 + x) * 64 + z, (scene.types[baseId] ?? scene.types[id]).decorDisplacement ?? 16);
    }
    for (const [index, placement] of locations.entries()) {
        if (onlyPlacement !== null && index !== onlyPlacement) continue;
        const [id, x, z, shape, angle, modelIds, baseId = id, mapLevel = level] = placement;
        const cornerHeight = cornerSamplers.get(mapLevel) ?? ((x, z) => height(x, z, mapLevel));
        const opaqueStart = vertices.length;
        const translucentStart = translucentVertices.length;
        const type = scene.types[id];
        const footprint = scene.types[baseId] ?? type;
        const [width, length] = angle % 2 ? [footprint.length, footprint.width] : [footprint.width, footprint.length];
        const centerX = x + width / 2, centerZ = z + length / 2;
        let cx = centerX, cz = centerZ;
        if (shape === 5 || shape === 6 || shape === 8) {
            const wallDisplacement = wallDisplacements.get((mapLevel * 64 + x) * 64 + z) ?? 16;
            const straight = shape === 5;
            const displacement = straight ? wallDisplacement : Math.floor(wallDisplacement / 2);
            const [dx, dz] = (straight ? WALL_DECOR_DIRECTIONS : DIAGONAL_DECOR_DIRECTIONS)[angle];
            cx += dx * displacement / 128;
            cz += dz * displacement / 128;
        }
        // Sample the grid points around the center of the rotated footprint.
        const west = x + Math.floor(width / 2), east = x + Math.ceil(width / 2);
        const south = z + Math.floor(length / 2), north = z + Math.ceil(length / 2);
        const base = (cornerHeight(west, south) + cornerHeight(east, south) +
            cornerHeight(west, north) + cornerHeight(east, north)) / 4;
        const [scaleX, scaleY, scaleZ] = type.resize;
        const [offsetX, offsetY, offsetZ] = type.offset;
        const contourLimit = type.contourLimit ?? 0;
        let minModelY = 0;
        if (contourLimit) {
            for (const modelId of modelIds) {
                const coordinates = scene.models[modelId].vertices;
                for (let i = 1; i < coordinates.length; i += 3) {
                    minModelY = Math.min(minModelY, Math.trunc(coordinates[i] * scaleY / 128) + offsetY);
                }
            }
        }
        const reverse = (angle + 2) % 4;
        let angles = [angle];
        switch (shape) {
            case 2: angles = [angle + 4, (angle + 1) % 4]; break;
            case 6: angles = [angle + 4]; break;
            case 7: angles = [reverse + 4]; break;
            case 8: angles = [angle + 4, reverse + 4]; break;
        }
        for (const orientation of angles) {
            for (const modelId of modelIds) {
                const mesh = scene.models[modelId];
                const points = [];
                const mirrored = type.mirror || (shape === 2 && orientation >= 4);
                for (let i = 0; i < mesh.vertices.length; i += 3) {
                    let mx = mesh.vertices[i];
                    const my = mesh.vertices[i + 1];
                    let mz = mesh.vertices[i + 2];
                    if (mirrored) mz = -mz;
                    if (shape >= 6 && shape <= 8) {
                        // Diagonal decorations turn and shift before their cardinal rotation.
                        [mx, mz] = [
                            Math.floor((mx + mz) * DIAGONAL_ROTATION) + 45,
                            Math.floor((mz - mx) * DIAGONAL_ROTATION) - 45,
                        ];
                    }
                    switch (orientation % 4) {
                        case 1: [mx, mz] = [mz, -mx]; break;
                        case 2: [mx, mz] = [-mx, -mz]; break;
                        case 3: [mx, mz] = [-mz, mx]; break;
                    }
                    mx = Math.trunc(mx * scaleX / 128) + offsetX;
                    mz = Math.trunc(mz * scaleZ / 128) + offsetZ;
                    if (shape === 11) {
                        // Diagonal scenery reuses shape 10 models with an extra eighth turn.
                        [mx, mz] = [
                            Math.floor((mx + mz) * DIAGONAL_ROTATION),
                            Math.floor((mz - mx) * DIAGONAL_ROTATION),
                        ];
                    }
                    points.push(cx + mx / 128 - 32,
                        base - (Math.trunc(my * scaleY / 128) + offsetY) / 128 - 1.5,
                        cz + mz / 128 - 32);
                }
                // The world Y flip reverses winding unless the model is also mirrored.
                const lighting = modelLights(mesh, points, mirrored ? 1 : -1, type.ambient, type.contrast);
                const contouredY = type.contourGround || contourLimit ? new Float64Array(points.length / 3) : null;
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
                const translucentFaces = [];
                for (let i = 0; i < mesh.faces.length; i += 4) {
                    if (mesh.hiddenFaces?.[i / 4]) continue;
                    const priority = mesh.facePriorities?.[i / 4] ?? 0;
                    const opacity = mesh.faceOpacities?.[i / 4] ?? 255;
                    const faceVertices = opacity < 255 ? [] : vertices;
                    const a = mesh.faces[i] * 3, b = mesh.faces[i + 1] * 3, c = mesh.faces[i + 2] * 3;
                    const color = mesh.faces[i + 3];
                    const material = mesh.materials[i / 4];
                    const textureId = material && (type.retexture[material[0]] ?? material[0]);
                    const layer = layers.get(textureId) ?? -1;
                    const face = [a, b, c];
                    const uvs = layer < 0 ? [[0, 0], [0, 0], [0, 0]] :
                        textureCoordinates(points, face, material.slice(1), mirrored);
                    for (const [vertex, index] of face.entries()) {
                        const light = lighting(i / 4, index / 3);
                        const textureShade = clampModelLight(light * 128) / 128;
                        const rgb = layer < 0 ? litModelColor(type.recolor[color] ?? color, light)
                            : [textureShade, textureShade, textureShade];
                        const packedLayer = layer + (priority & 7) / 8 + (255 - opacity) / 2048;
                        faceVertices.push(points[index], contouredY?.[index / 3] ?? points[index + 1],
                            points[index + 2], ...rgb, ...uvs[vertex], packedLayer);
                    }
                    if (opacity < 255) translucentFaces.push({ priority, vertices: faceVertices });
                }
                translucentFaces.sort((a, b) => a.priority - b.priority);
                for (const face of translucentFaces) translucentVertices.push(...face.vertices);
            }
        }
        const count = translucentVertices.length - translucentStart;
        if (onlyPlacement === null && (type.seqId ?? footprint.seqId) != null && (vertices.length > opaqueStart || count)) {
            animatedLocations.push({ index, opaqueStart, opaqueCount: vertices.length - opaqueStart,
                translucentStart, translucentCount: count });
        }
        if (count) {
            const center = [0, 0, 0];
            for (let i = translucentStart; i < translucentVertices.length; i += 9) {
                for (let axis = 0; axis < 3; axis++) center[axis] += translucentVertices[i + axis];
            }
            translucentLocations.push({ start: translucentStart, count, center: center.map(sum => sum * 9 / count) });
        }
    }
    const opaqueEnd = vertices.length;
    const geometry = new Float32Array(opaqueEnd + translucentVertices.length);
    geometry.set(vertices);
    geometry.set(translucentVertices, opaqueEnd);
    const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
    for (let vertex = 0; vertex < geometry.length; vertex += 9) {
        for (let axis = 0; axis < 3; axis++) {
            const value = geometry[vertex + axis];
            min[axis] = Math.min(min[axis], value);
            max[axis] = Math.max(max[axis], value);
        }
    }
    return { geometry, terrainEnd, opaqueEnd, translucentLocations, animatedLocations, bounds: geometry.length ? { min, max } : null };
}

export function frustumPlanes(matrix) {
    const planes = [];
    for (let axis = 0; axis < 3; axis++) {
        for (const sign of [-1, 1]) {
            planes.push([3, 7, 11, 15].map(index => matrix[index] + sign * matrix[index - 3 + axis]));
        }
    }
    return planes;
}

export function squareInFrustum(planes, { min, max }, offsetX, offsetZ) {
    for (const [x, y, z, w] of planes) {
        // The box is outside only if its corner furthest into this plane is outside.
        const distance = x * ((x < 0 ? min[0] : max[0]) + offsetX) +
            y * (y < 0 ? min[1] : max[1]) + z * ((z < 0 ? min[2] : max[2]) + offsetZ) + w;
        if (distance < -0.001) return false;
    }
    return true;
}

export function actorBounds(geometry) {
    let radiusSquared = 0, bottom = Infinity, top = -Infinity;
    for (let i = 0; i < geometry.length; i += 9) {
        const x = geometry[i], y = geometry[i + 1], z = geometry[i + 2];
        radiusSquared = Math.max(radiusSquared, x * x + z * z);
        bottom = Math.min(bottom, y);
        top = Math.max(top, y);
    }
    return { radius: Math.sqrt(radiusSquared), bottom, top };
}

export function actorInFrustum(planes, [offsetX, offsetY, offsetZ], first, second = first) {
    const radius = Math.max(first.radius, second.radius);
    const bottom = Math.min(first.bottom, second.bottom);
    const top = Math.max(first.top, second.top);
    return planes.every(([x, y, z, w]) =>
        x * offsetX + y * (offsetY + (y < 0 ? bottom : top)) + z * offsetZ + w +
        radius * Math.hypot(x, z) >= -0.001);
}

function makeProgram(gl) {
    const program = gl.createProgram();
    try {
        for (const [type, source] of [[gl.VERTEX_SHADER, VERTEX], [gl.FRAGMENT_SHADER, FRAGMENT]]) {
            const shader = gl.createShader(type);
            gl.shaderSource(shader, source);
            gl.compileShader(shader);
            if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
                gl.deleteShader(shader);
                throw new Error("WebGL could not compile the terrain shader.");
            }
            gl.attachShader(program, shader);
            gl.deleteShader(shader);
        }
        gl.linkProgram(program);
        if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error("WebGL could not link the terrain shader.");
        return program;
    } catch (error) {
        gl.deleteProgram(program);
        throw error;
    }
}

function makeTextureArray(gl, size) {
    const texture = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D_ARRAY, texture);
    // Cache 2777 has 216 texture definitions. WebGL 2 guarantees 256 layers.
    gl.texStorage3D(gl.TEXTURE_2D_ARRAY, Math.floor(Math.log2(size)) + 1, gl.RGBA8, size, size, 256);
    gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D_ARRAY, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    const anisotropy = gl.getExtension("EXT_texture_filter_anisotropic");
    if (anisotropy) {
        const max = gl.getParameter(anisotropy.MAX_TEXTURE_MAX_ANISOTROPY_EXT);
        gl.texParameterf(gl.TEXTURE_2D_ARRAY, anisotropy.TEXTURE_MAX_ANISOTROPY_EXT, Math.min(4, max));
    }
    return texture;
}

export function actorGeometry(meshes, scale = [128, 128], recolor = {}) {
    const vertices = [];
    for (const mesh of meshes) {
        const points = mesh.vertices.map((value, index) =>
            value * (index % 3 === 1 ? -scale[1] : scale[0]) / 16384);
        const lighting = modelLights(mesh, points, -1);
        for (let i = 0; i < mesh.faces.length; i += 4) {
            if (mesh.hiddenFaces?.[i / 4]) continue;
            const color = mesh.faces[i + 3];
            for (let corner = 0; corner < 3; corner++) {
                const vertex = mesh.faces[i + corner];
                const offset = vertex * 3;
                const rgb = litModelColor(recolor[color] ?? color, lighting(i / 4, vertex));
                vertices.push(points[offset], points[offset + 1], points[offset + 2], ...rgb, 0, 0, -1);
            }
        }
    }
    return new Float32Array(vertices);
}

export function pickTile(geometry, ray, closest) {
    const [ox, oy, oz] = ray.eye;
    const [dx, dy, dz] = ray.direction;
    // Terrain vertices occupy [-32, 32] on both horizontal axes.
    let enter = ray.near, exit = closest;
    for (const axis of [0, 2]) {
        const origin = ray.eye[axis], direction = ray.direction[axis];
        if (direction === 0) {
            if (origin < -32 || origin > 32) return undefined;
            continue;
        }
        const a = (-32 - origin) / direction, b = (32 - origin) / direction;
        enter = Math.max(enter, Math.min(a, b));
        exit = Math.min(exit, Math.max(a, b));
        if (enter > exit) return undefined;
    }
    let hit;
    for (let i = 0; i < geometry.length; i += 27) {
        const ax = geometry[i], ay = geometry[i + 1], az = geometry[i + 2];
        const ux = geometry[i + 9] - ax, uy = geometry[i + 10] - ay, uz = geometry[i + 11] - az;
        const vx = geometry[i + 18] - ax, vy = geometry[i + 19] - ay, vz = geometry[i + 20] - az;
        const px = dy * vz - dz * vy, py = dz * vx - dx * vz, pz = dx * vy - dy * vx;
        const determinant = ux * px + uy * py + uz * pz;
        if (Math.abs(determinant) < 1e-8) continue;
        const tx = ox - ax, ty = oy - ay, tz = oz - az;
        const u = (tx * px + ty * py + tz * pz) / determinant;
        if (u < 0 || u > 1) continue;
        const qx = ty * uz - tz * uy, qy = tz * ux - tx * uz, qz = tx * uy - ty * ux;
        const v = (dx * qx + dy * qy + dz * qz) / determinant;
        if (v < 0 || u + v > 1) continue;
        const depth = (vx * qx + vy * qy + vz * qz) / determinant;
        if (depth < ray.near || depth >= closest) continue;
        closest = depth;
        hit = [Math.floor(32 + ax + (ux + vx) / 3), Math.floor(32 + az + (uz + vz) / 3)];
    }
    return hit && { tile: hit, depth: closest };
}

export function actorPosition(actor, now) {
    if (!actor.from || now >= actor.ends) return actor;
    const progress = Math.max(0, (now - actor.started) / (actor.ends - actor.started));
    return {
        x: actor.from.x + (actor.x - actor.from.x) * progress,
        z: actor.from.z + (actor.z - actor.from.z) * progress,
    };
}

export function actorHeading(actor, now) {
    if (!actor.turn || now >= actor.turnEnds) return actor.heading;
    const progress = Math.max(0, (now - actor.turnStarted) / (actor.turnEnds - actor.turnStarted));
    return actor.turnFrom + actor.turn * progress;
}

function turnActor(previous, desired, now, speed, reducedMotion) {
    const turnFrom = actorHeading(previous, now);
    const heading = speed > 0 ? desired : turnFrom;
    const difference = heading - turnFrom;
    const turn = Math.atan2(Math.sin(difference), Math.cos(difference));
    const duration = !reducedMotion && speed > 0
        ? Math.abs(turn) / (TURN_RATE * speed) : 0;
    return { heading, turnFrom, turn, turnStarted: now, turnEnds: now + duration };
}

export function moveActor(previous, next, now, reducedMotion) {
    const speed = next.turnSpeed ?? 32;
    if (!previous || previous.level !== next.level) {
        const initial = { ...next, heading: NPC_DIRECTION_HEADINGS[next.direction] ?? 0, ends: now };
        return next.faceHeading === undefined ? initial
            : { ...initial, ...turnActor(initial, next.faceHeading, now, speed, reducedMotion) };
    }
    const dx = next.x - previous.x, dz = next.z - previous.z;
    if (!dx && !dz) {
        if (next.faceHeading === undefined || next.faceHeading === previous.heading || speed === 0) return previous;
        return { ...previous, ...next, ...turnActor(previous, next.faceHeading, now, speed, reducedMotion) };
    }
    const distance = Math.max(Math.abs(dx), Math.abs(dz));
    const gait = next.gait ?? (distance === 2 ? "run" : distance === 1 ? "walk" : "idle");
    if (distance > 2 || gait === "teleport") {
        return { ...next, heading: actorHeading(previous, now), ends: now };
    }

    const moveHeading = Math.atan2(dx, -dz);
    const facing = turnActor(previous, next.faceHeading ?? moveHeading, now, speed, reducedMotion);
    if (reducedMotion) return { ...next, ...facing, ends: now };
    const gaitSince = previous.gait === gait && now <= previous.ends + 100 ? previous.gaitSince : now;
    return { ...next, gait, gaitSince, moveHeading, ...facing, from: actorPosition(previous, now),
        started: now, ends: now + STEP_DURATION_MS + MOVEMENT_JITTER_MARGIN_MS };
}

export function npcStandingTrack(actor, heading, sequences) {
    const delta = actor.heading - heading;
    const yaw = Math.atan2(Math.sin(delta), Math.cos(delta));
    const step = (actor.turnSpeed ?? 32) * TURN_RATE * 20;
    if (!step || Math.abs(yaw) + 1e-9 < step) return "idle";
    const turn = yaw > 0 ? "turnLeft" : "turnRight";
    if (sequences.has(turn)) return turn;
    return sequences.has("walk") ? "walk" : "idle";
}

export function npcMovementTrack(actor, heading, sequences) {
    // Cache yaw increases in the opposite direction to WebGL heading.
    const difference = heading - actor.moveHeading;
    const yaw = Math.atan2(Math.sin(difference), Math.cos(difference));
    let suffix = "";
    if (yaw > Math.PI / 4 && yaw < 3 * Math.PI / 4) suffix = "Right";
    else if (yaw >= -3 * Math.PI / 4 && yaw < -Math.PI / 4) suffix = "Left";
    else if (Math.abs(yaw) > Math.PI / 4) suffix = "Back";
    const walk = sequences.has(`walk${suffix}`) ? `walk${suffix}` : "walk";
    const run = walk.replace("walk", "run");
    if (actor.gait === "run" && sequences.has(run)) return run;
    return sequences.has(walk) ? walk : "idle";
}

export function npcSequenceClock(previous, sequence, now, initialIdleOffset = 0) {
    if (previous?.sequence === sequence) return previous;
    return { sequence, started: now - (previous ? 0 : initialIdleOffset) };
}

export function samplePose(sequence, milliseconds) {
    const loopStart = sequence.loopStart ?? 0;
    let elapsed = Math.max(0, milliseconds);
    const loopDuration = sequence.loopDuration ?? sequence.duration;
    const maxLoops = Math.max(1, sequence.maxLoops ?? Infinity);
    if (loopStart && Number.isFinite(maxLoops)) {
        elapsed %= sequence.duration + (maxLoops - 1) * loopDuration;
    }
    let loops = 0;
    let index = 0;
    if (elapsed >= sequence.duration) {
        elapsed -= sequence.duration;
        loops = 1 + Math.floor(elapsed / loopDuration);
        elapsed %= loopDuration;
        index = loopStart;
    }
    while (elapsed >= sequence.durations[index]) elapsed -= sequence.durations[index++];
    const next = index + 1 < sequence.durations.length ? index + 1 :
        loops + 1 >= maxLoops ? 0 : loopStart;
    const frameDuration = sequence.durations[index];
    return { index, next, blend: elapsed / frameDuration, remaining: frameDuration - elapsed };
}

function animationTrack(durations, loopStart, maxLoops, buffers) {
    const duration = durations.reduce((sum, length) => sum + length, 0);
    const loopDuration = durations.slice(loopStart).reduce((sum, length) => sum + length, 0);
    return { durations, duration, loopStart, loopDuration, maxLoops, buffers, layouts: [] };
}

export function queueNpcPoseFrames(demand, sequence, sample, canBlend) {
    if (!sequence.buffers[sample.index]) demand.urgent.add(sample.index);
    if (!canBlend) return;
    if (!sequence.buffers[sample.next]) demand.upcoming.add(sample.next);
    const remaining = sequence.durations[sample.index] * (1 - sample.blend);
    const following = samplePose(sequence, sample.elapsed + remaining +
        sequence.durations[sample.next] + 0.001).index;
    if (!sequence.buffers[following]) demand.upcoming.add(following);
}

export function selectNpcPoseDemand(jobs) {
    let selected;
    let selectedPriority = -1;
    for (const job of jobs) {
        const priority = job.moving && job.urgent.size ? 3
            : job.warm.size ? 2 : job.urgent.size ? 1 : job.upcoming.size ? 0 : -1;
        if (priority < 0) continue;
        const load = job.workerLoad ?? 0;
        const selectedLoad = selected?.workerLoad ?? 0;
        if (priority > selectedPriority || (priority === selectedPriority &&
                (load < selectedLoad || (load === selectedLoad &&
                    (job.track.lastRequest ?? 0) < (selected.track.lastRequest ?? 0))))) {
            selected = job;
            selectedPriority = priority;
        }
    }
    return selected;
}

export function sceneUploadQueue(requestFrame = requestAnimationFrame, cancelFrame = cancelAnimationFrame) {
    const ordinary = [];
    const urgent = [];
    let frame;
    let servedUrgent = false;

    function release() {
        // Interleave urgent NPC uploads with ordinary work so region loading can still finish.
        const queue = urgent.length && (!ordinary.length || !servedUrgent) ? urgent : ordinary;
        servedUrgent = queue === urgent;
        const resolve = queue.shift();
        frame = ordinary.length || urgent.length ? requestFrame(release) : undefined;
        resolve();
    }

    return {
        next(priority = false) {
            return new Promise(resolve => {
                (priority ? urgent : ordinary).push(resolve);
                if (frame === undefined) {
                    servedUrgent = false;
                    frame = requestFrame(release);
                }
            });
        },
        dispose() {
            if (frame !== undefined) cancelFrame(frame);
            frame = undefined;
            for (const resolve of [...urgent.splice(0), ...ordinary.splice(0)]) resolve();
        },
    };
}

export function npcPoseFallback(current, following, previous, requested, walk, base) {
    return current ?? previous ?? following ?? requested.find(Boolean) ?? walk.find(Boolean) ?? base;
}

export function squareHeight(squares, level, x, z, fallback) {
    const square = squares.get(`${x >> 6},${z >> 6}`);
    if (square) return square.planes[level].heights[(x & 63) * 64 + (z & 63)] / 128;
    const localX = Math.max(0, Math.min(63, x - fallback.square[0] * 64));
    const localZ = Math.max(0, Math.min(63, z - fallback.square[1] * 64));
    return fallback.planes[level].heights[localX * 64 + localZ] / 128;
}

export function resolveScenery(scene, level, { varbits = {}, varps = {} }) {
    const plane = scene.planes[level];
    const variants = [];
    const flags = scene.planes[1]?.renderFlags;
    const locations = [];
    const mapLevels = level < 3 && flags ? [level, level + 1] : [level];
    for (const mapLevel of mapLevels) {
        for (const [id, x, z, shape, angle, baseModels, models] of scene.planes[mapLevel].locations) {
            const bridge = Boolean(flags?.[x * 64 + z] & 2);
            if (mapLevel !== level ? !bridge : level > 0 && bridge) continue;
            if (!models) {
                locations.push([id, x, z, shape, angle, baseModels, id, mapLevel]);
                continue;
            }
            const { varbit, varp, variants: choices, fallback } = scene.types[id].multiloc;
            const index = varbit !== null ? (varbits[varbit] ?? 0) : varp !== null ? (varps[varp] ?? 0) : -1;
            const target = choices[index] ?? fallback;
            variants.push(target);
            const modelIds = models[target];
            if (modelIds?.length) locations.push([target, x, z, shape, angle, modelIds, id, mapLevel]);
        }
    }
    return { plane: { ...plane, locations }, variantKey: JSON.stringify(variants) };
}

async function drawScene(canvas, center, position, readSquare, signal, worker, sceneryVars) {
    const [baseX, baseZ] = center.square.map(square => square * 64);
    const level = position.level;
    const centerKey = center.square.join(",");
    let squares = new Map([[centerKey, center]]);
    let activeSquares = squares;
    const recentSquares = new Map(squares);
    let terrainBytes = 0;
    const heightAt = (x, z, fallback, mapLevel) => squareHeight(squares, mapLevel, x, z, fallback);
    const layers = new Map();
    const assignedLayers = new Map();
    const textureScrolls = new Float32Array(512);
    let textureScrollsDirty = false;
    const avatar = actorGeometry(center.avatar);
    const gl = canvas.getContext("webgl2", { antialias: true });
    if (!gl) throw new Error("This browser could not start WebGL 2.");
    const program = makeProgram(gl);
    const avatarBuffer = gl.createBuffer();
    gl.useProgram(program);
    const textureSize = center.textureSize;
    const texture = makeTextureArray(gl, textureSize);
    const terrain = new Map();
    const layouts = new Map();
    const actorBufferBounds = new WeakMap();
    const attributes = [["point", 3, 0], ["color", 3, 12], ["texCoord", 2, 24], ["texLayer", 1, 32]]
        .map(([name, size, offset]) => [gl.getAttribLocation(program, name), size, offset]);

    const nextPoseAttributes = [["nextPoint", 3, 0], ["nextColor", 3, 12]]
        .map(([name, size, offset]) => [gl.getAttribLocation(program, name), size, offset]);

    function bindAttributes(buffer, descriptors) {
        gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
        for (const [attribute, size, offset] of descriptors) {
            gl.enableVertexAttribArray(attribute);
            gl.vertexAttribPointer(attribute, size, gl.FLOAT, false, 36, offset);
        }
    }

    function upload(target, data) {
        gl.bindBuffer(gl.ARRAY_BUFFER, target);
        gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
        if (!layouts.has(target)) {
            const layout = gl.createVertexArray();
            gl.bindVertexArray(layout);
            bindAttributes(target, attributes);
            gl.bindVertexArray(null);
            layouts.set(target, layout);
        }
    }

    function uploadActor(buffer, geometry) {
        actorBufferBounds.set(buffer, actorBounds(geometry));
        upload(buffer, geometry);
    }

    function releaseBuffer(buffer) {
        gl.deleteVertexArray(layouts.get(buffer));
        layouts.delete(buffer);
        gl.deleteBuffer(buffer);
    }

    const uploads = sceneUploadQueue();
    const nextUpload = uploads.next;

    function retainSquare(key, square) {
        recentSquares.delete(key);
        recentSquares.set(key, square);
    }

    function trimSquareCache(active) {
        for (const key of recentSquares.keys()) {
            if (recentSquares.size <= MAX_RESIDENT_SQUARES && terrainBytes <= MAX_TERRAIN_BYTES) break;
            if (active.has(key)) continue;
            recentSquares.delete(key);
            const mesh = terrain.get(key);
            if (!mesh) continue;
            releaseBuffer(mesh.buffer);
            terrainBytes -= mesh.bytes;
            terrain.delete(key);
        }
    }

    async function installSquare(key, scene, current) {
        const [mx, mz] = scene.square;
        const x = mx * 64, z = mz * 64;
        const edge = [[1, 0], [0, 1], [1, 1], [-1, 0], [0, -1], [-1, 1], [1, -1], [-1, -1]]
            .reduce((mask, [dx, dz], index) =>
                mask | (Number(recentSquares.has(`${mx + dx},${mz + dz}`)) << index), 0);
        const existing = terrain.get(key);
        const { plane, variantKey } = resolveScenery(scene, level, sceneryVars);
        // A cached mesh can already have better border samples than the current window.
        if (existing?.variantKey === variantKey && (existing.edge & edge) === edge) return;

        const textures = [];
        for (const [id, data] of Object.entries(scene.textures)) {
            const textureId = Number(id);
            if (layers.has(textureId)) continue;
            if (!assignedLayers.has(textureId)) {
                if (assignedLayers.size === 256) continue;
                assignedLayers.set(textureId, assignedLayers.size);
            }
            textures.push([textureId, data]);
        }
        const nextLayers = new Map(assignedLayers);
        const heights = new Map();
        for (const [id, neighbor] of recentSquares) {
            const [nx, nz] = neighbor.square;
            if (Math.abs(nx - mx) > 1 || Math.abs(nz - mz) > 1) continue;
            heights.set(id, { planes: neighbor.planes.map(({ heights }) => ({ heights })) });
        }
        const planes = scene.planes.slice();
        planes[level] = plane;
        const scrollingLayers = new Set();
        for (const id of Object.keys(scene.textureScrolls ?? {})) {
            const layer = nextLayers.get(Number(id));
            if (layer !== undefined) scrollingLayers.add(layer);
        }
        const { geometry, floor, bounds, opaqueEnd, translucentLocations, animatedLocations, scrollBounds,
            textures: decoded } = await worker.request("terrain", {
            scene: { square: scene.square, planes, types: scene.types, models: scene.models },
            level, layers: nextLayers, heights, textures, textureSize, scrollingLayers,
        });
        for (let start = 0; start < decoded.length; start += TEXTURES_PER_UPLOAD) {
            await nextUpload();
            if (!current()) return;
            for (const [id, levels] of decoded.slice(start, start + TEXTURES_PER_UPLOAD)) {
                if (layers.has(id)) continue;
                const layer = nextLayers.get(id);
                for (const [mip, rgba] of levels.entries()) {
                    const size = textureSize >> mip;
                    gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, mip, 0, 0, layer, size, size, 1,
                        gl.RGBA, gl.UNSIGNED_BYTE, rgba);
                }
                layers.set(id, layer);
                const scroll = scene.textureScrolls?.[id];
                if (scroll) {
                    textureScrolls.set(scroll, layer * 2);
                    textureScrollsDirty = true;
                }
            }
        }
        await nextUpload();
        if (!current()) return;

        // Keep the existing buffer drawable until the replacement is complete.
        const buffer = gl.createBuffer();
        let installed = false;
        try {
            if (geometry.length <= TERRAIN_UPLOAD_FLOATS) {
                upload(buffer, geometry);
            } else {
                upload(buffer, geometry.byteLength);
                for (let start = 0; start < geometry.length; start += TERRAIN_UPLOAD_FLOATS) {
                    if (start) await nextUpload();
                    if (!current()) return;
                    const chunk = geometry.subarray(start, start + TERRAIN_UPLOAD_FLOATS);
                    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
                    gl.bufferSubData(gl.ARRAY_BUFFER, start * Float32Array.BYTES_PER_ELEMENT, chunk);
                }
            }
            if (existing) releaseBuffer(existing.buffer);
            const bytes = geometry.byteLength + floor.byteLength;
            terrainBytes += bytes - (existing?.bytes ?? 0);
            const square = { x, z, edge, variantKey, buffer, opaqueEnd, translucentLocations, floor, bounds, bytes,
                scrollBounds, sceneryAnimations: [],
                sceneryStarts: animatedLocations.length ? new Map(existing?.sceneryStarts) : new Map() };
            terrain.set(key, square);
            installed = true;
            if (animatedLocations.length) {
                const animationScene = { square: scene.square, planes, types: scene.types, models: scene.models };
                void worker.request("scenery-animations", { scene: animationScene, level, layers: nextLayers, heights,
                    locations: animatedLocations, scrollingLayers }).then(tracks => {
                    if (signal.aborted || terrain.get(key) !== square) return;
                    const now = performance.now();
                    square.sceneryAnimations = tracks.map(track => {
                        const previousStart = square.sceneryStarts.get(track.key);
                        const timeline = animationTrack(track.durations, track.loopStart, null, []);
                        let phase = 0;
                        if (previousStart === undefined && track.looping && track.randomStart) {
                            const index = Math.floor(Math.random() * track.durations.length);
                            phase = track.durations.slice(0, index).reduce((sum, duration) => sum + duration, 0) +
                                Math.random() * track.durations[index];
                        }
                        return { ...track, timeline, started: previousStart ?? now - phase, shown: -1 };
                    });
                    square.sceneryStarts = new Map(square.sceneryAnimations.map(track => [track.key, track.started]));
                    for (const { bounds, usesScrollingTexture } of tracks) {
                        if (usesScrollingTexture && !square.scrollBounds) square.scrollBounds = structuredClone(bounds);
                        for (let axis = 0; axis < 3; axis++) {
                            if (usesScrollingTexture) {
                                square.scrollBounds.min[axis] = Math.min(square.scrollBounds.min[axis], bounds.min[axis]);
                                square.scrollBounds.max[axis] = Math.max(square.scrollBounds.max[axis], bounds.max[axis]);
                            }
                            square.bounds.min[axis] = Math.min(square.bounds.min[axis], bounds.min[axis]);
                            square.bounds.max[axis] = Math.max(square.bounds.max[axis], bounds.max[axis]);
                        }
                    }
                    if (readyToDraw) scheduleDraw();
                }).catch(error => {
                    if (!signal.aborted) console.warn("Could not prepare scenery animations", error);
                });
            }
        } finally {
            if (!installed) releaseBuffer(buffer);
        }
    }

    let frame;
    let idleTimer;
    let readyToDraw = false;
    try {
        await installSquare(centerKey, center, () => !signal.aborted);
        signal.throwIfAborted();
    } catch (error) {
        for (const mesh of terrain.values()) releaseBuffer(mesh.buffer);
        gl.deleteBuffer(avatarBuffer);
        gl.deleteTexture(texture);
        gl.deleteProgram(program);
        throw error;
    }
    uploadActor(avatarBuffer, avatar);
    const cameraUniform = gl.getUniformLocation(program, "viewProjection");
    const offsetUniform = gl.getUniformLocation(program, "offset");
    const facingUniform = gl.getUniformLocation(program, "facing");
    const poseBlendUniform = gl.getUniformLocation(program, "poseBlend");
    const textureScrollUniform = gl.getUniformLocation(program, "textureScrolls[0]");
    const texturePhaseUniform = gl.getUniformLocation(program, "texturePhase");

    function drawBuffer(target, count, start = 0) {
        gl.bindVertexArray(layouts.get(target));
        gl.drawArrays(gl.TRIANGLES, start / 9, count / 9);
    }

    const controls = installOrbit(canvas, scheduleDraw);
    let view;
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let local = moveActor(undefined, position, performance.now(), reducedMotion.matches);
    const animations = new Map();
    let windowKey;
    let windowRequest = 0;
    let pendingWindow;
    let preparingWindow = false;
    let disposed = false;
    let players = new Map();
    let npcs = new Map();
    let visibleNpcTypes = new Set();
    const npcMeshes = new Map();
    let nextNpcActor = 0;
    let loadingNpcAnimation = false;
    let loadingNpcModels = 0;
    let npcPoseBytes = 0;
    const loadingNpcPoses = new Set();
    let npcPoseRequestOrder = 0;
    const residentNpcPoses = new Map();
    const npcPoseDemand = new Map();
    const shownNpcPoses = new Map();
    const npcSequenceClocks = new Map();

    function releaseAnimation(animation) {
        for (const layout of animation.layouts) if (layout) gl.deleteVertexArray(layout);
        for (const buffer of animation.buffers) releaseBuffer(buffer);
    }

    function forgetActor(actor) {
        if (!disposed && !signal.aborted) void worker.request("forget-actor", actor).catch(() => {});
    }

    function releaseNpcPose(buffer, pose) {
        const { track, index, bytes } = pose;
        const affected = [index];
        if (index > 0) affected.push(index - 1);
        if (index === track.loopStart) affected.push(track.durations.length - 1);
        if (index === 0 || index === track.durations.length - 1) affected.push(track.durations.length);
        for (const frame of affected) {
            if (track.layouts[frame]) gl.deleteVertexArray(track.layouts[frame]);
            delete track.layouts[frame];
        }
        delete track.buffers[index];
        residentNpcPoses.delete(buffer);
        npcPoseBytes -= bytes;
        releaseBuffer(buffer);
    }

    function releaseNpc(entry) {
        if (entry.buffer) releaseBuffer(entry.buffer);
        for (const track of entry.animations.values()) {
            for (const buffer of track.buffers) {
                if (buffer) releaseNpcPose(buffer, residentNpcPoses.get(buffer));
            }
        }
        forgetActor(entry.actor);
    }

    function touchNpcPose(buffer) {
        const pose = residentNpcPoses.get(buffer);
        if (!pose) return;
        residentNpcPoses.delete(buffer);
        residentNpcPoses.set(buffer, pose);
    }

    function reserveNpcPoseSpace(bytes) {
        if (bytes > MAX_NPC_POSE_BYTES) return false;
        // Prefer evicting offscreen poses; if needed, replace the oldest visible pose.
        for (const keepVisible of [true, false]) {
            for (const [buffer, pose] of residentNpcPoses) {
                if (npcPoseBytes + bytes <= MAX_NPC_POSE_BYTES) return true;
                if (keepVisible && visibleNpcTypes.has(pose.type)) continue;
                releaseNpcPose(buffer, pose);
            }
        }
        return true;
    }

    async function loadSequence(actor, target, name, durations, loopStart, maxLoops, current) {
        const buffers = [];
        try {
            while (buffers.length < durations.length) {
                const geometries = await worker.request("actor-poses", { actor, name, start: buffers.length });
                for (const geometry of geometries) {
                    await nextUpload();
                    if (!current()) return;
                    const buffer = gl.createBuffer();
                    buffers.push(buffer);
                    uploadActor(buffer, geometry);
                }
            }
            target.set(name, animationTrack(durations, loopStart, maxLoops, buffers));
            scheduleDraw();
        } finally {
            if (!target.has(name)) {
                for (const buffer of buffers) releaseBuffer(buffer);
            }
        }
    }

    async function loadPlayerAnimations() {
        try {
            const sequences = await worker.request("player-animations", center.avatar);
            if (!sequences || disposed || signal.aborted) return;
            for (const { name, durations, loopStart, maxLoops } of sequences) {
                await loadSequence("player", animations, name, durations, loopStart, maxLoops,
                    () => !disposed && !signal.aborted);
                if (disposed || signal.aborted) return;
            }
        } catch (error) {
            if (!disposed && !signal.aborted) console.warn("Could not load player animations", error);
        } finally {
            forgetActor("player");
        }
    }

    function placeActor(offset, heading, planes, first, second = first) {
        if (planes && !actorInFrustum(planes, offset, actorBufferBounds.get(first),
            actorBufferBounds.get(second))) return false;
        gl.uniform3f(offsetUniform, ...offset);
        gl.uniform2f(facingUniform, Math.cos(heading), Math.sin(heading));
        return true;
    }

    function npcDemand(actor, mesh, name, track, now) {
        if (!mesh.animationReady || track.retryAt > now ||
            mesh.count * Float32Array.BYTES_PER_ELEMENT > MAX_NPC_POSE_BYTES) return undefined;
        let demand = npcPoseDemand.get(track);
        if (!demand) {
            demand = { type: actor.type, entry: mesh, name, track,
                urgent: new Set(), upcoming: new Set(), warm: new Set(), moving: false };
            npcPoseDemand.set(track, demand);
        }
        return demand;
    }

    function drawActor(actor, now, sequences, buffer, count, offset, planes, npcMesh) {
        const moving = now < actor.ends;
        const gait = moving ? actor.gait : "idle";
        const heading = actorHeading(actor, now);
        const name = npcMesh
            ? (moving ? npcMovementTrack(actor, heading, sequences) : npcStandingTrack(actor, heading, sequences))
            : gait === "run" && !sequences.has("run") ? "walk" : gait;
        const animation = !reducedMotion.matches && sequences.get(name);
        if (!animation) {
            if (placeActor(offset, heading, planes, buffer)) drawBuffer(buffer, count);
            return;
        }

        let elapsed;
        if (npcMesh) {
            const clock = npcSequenceClock(npcSequenceClocks.get(actor.id), animation.sequenceId ?? name,
                now, name === "idle" ? actor.id * 53 : 0);
            npcSequenceClocks.set(actor.id, clock);
            elapsed = now - clock.started;
        } else {
            elapsed = moving ? now - actor.gaitSince : now - actor.ends;
        }
        const { index, next, blend } = samplePose(animation, elapsed);
        const current = animation.buffers[index];
        const following = animation.buffers[next];
        if (npcMesh) {
            const demand = npcDemand(actor, npcMesh, name, animation, now);
            if (demand) {
                demand.moving ||= moving;
                const canBlend = npcMesh.count * Float32Array.BYTES_PER_ELEMENT * 2 <= MAX_NPC_POSE_BYTES;
                queueNpcPoseFrames(demand, animation, { index, next, blend, elapsed }, canBlend);
            }
            if (!current || !following) {
                const shown = shownNpcPoses.get(actor.id);
                const previous = shown?.track === animation && residentNpcPoses.has(shown.buffer)
                    ? shown.buffer : undefined;
                const fallback = npcPoseFallback(current, following, previous, animation.buffers,
                    moving ? (sequences.get("walk")?.buffers ?? []) : [], buffer);
                if (placeActor(offset, heading, planes, fallback)) {
                    if (fallback === current || fallback === following || animation.buffers.includes(fallback)) {
                        shownNpcPoses.set(actor.id, { track: animation, buffer: fallback });
                    }
                    touchNpcPose(fallback);
                    drawBuffer(fallback, count);
                }
                return;
            }
        }
        if (!placeActor(offset, heading, planes, current, following)) return;
        if (npcMesh) {
            shownNpcPoses.set(actor.id, { track: animation, buffer: current });
            touchNpcPose(current);
            touchNpcPose(following);
        }
        // The last pose can blend either into the loop tail or back to frame zero.
        const layoutIndex = next === 0 && animation.loopStart ? animation.durations.length : index;
        let layout = animation.layouts[layoutIndex];
        if (!layout) {
            layout = gl.createVertexArray();
            gl.bindVertexArray(layout);
            bindAttributes(current, attributes);
            bindAttributes(following, nextPoseAttributes);
            animation.layouts[layoutIndex] = layout;
        } else {
            gl.bindVertexArray(layout);
        }
        gl.uniform1f(poseBlendUniform, blend);
        gl.drawArrays(gl.TRIANGLES, 0, count / 9);
        gl.uniform1f(poseBlendUniform, 0);
        return Boolean(npcMesh && current !== following);
    }

    function loadVisibleNpcModels(now = performance.now()) {
        if (disposed || signal.aborted) return;
        const nearest = new Map();
        for (const npc of npcs.values()) {
            const entry = npcMeshes.get(npc.type);
            if (!entry || entry.buffer || entry.loading || entry.missing || entry.retryAt > now) continue;
            const distance = Math.max(Math.abs(npc.x - local.x), Math.abs(npc.z - local.z));
            nearest.set(npc.type, Math.min(distance, nearest.get(npc.type) ?? Infinity));
        }
        const available = MAX_NPC_MODEL_REQUESTS - loadingNpcModels;
        const ordered = [...nearest].sort((a, b) => a[1] - b[1]);
        for (const [type] of ordered.slice(0, available)) {
            const entry = npcMeshes.get(type);
            entry.loading = true;
            loadingNpcModels++;
            void loadNpc(type, entry);
        }
    }

    async function loadNpc(type, entry) {
        const current = () => !disposed && !signal.aborted && npcMeshes.get(type) === entry;
        try {
            const model = await worker.request("npc", { type, actor: entry.actor });
            if (!current()) return;
            if (!model) {
                entry.missing = true;
                return;
            }
            await nextUpload();
            if (!current()) return;
            entry.buffer = gl.createBuffer();
            entry.count = model.geometry.length;
            entry.size = model.size;
            entry.animated = model.animated;
            uploadActor(entry.buffer, model.geometry);
            scheduleDraw();
        } catch (error) {
            if (current()) {
                if (entry.buffer) {
                    releaseBuffer(entry.buffer);
                    entry.buffer = undefined;
                }
                entry.retryAt = performance.now() + NPC_MODEL_RETRY_MS;
                console.warn(`Could not load NPC model ${type}; will retry while visible`, error);
            }
        } finally {
            entry.loading = false;
            loadingNpcModels--;
            if (!current()) forgetActor(entry.actor);
            loadVisibleNpcModels();
            void loadVisibleNpcAnimations();
        }
    }

    async function loadVisibleNpcAnimations() {
        if (loadingNpcAnimation || disposed || signal.aborted) return;
        const now = performance.now();
        let type;
        let best = Infinity;
        for (const npc of npcs.values()) {
            const entry = npcMeshes.get(npc.type);
            if (!entry?.animated || entry.animationRequested || entry.animationRetryAt > now) continue;
            const distance = Math.max(Math.abs(npc.x - local.x), Math.abs(npc.z - local.z));
            const priority = distance + (now < npc.ends ? 0 : 128);
            if (priority >= best) continue;
            type = npc.type;
            best = priority;
        }
        if (type === undefined) return;
        const entry = npcMeshes.get(type);
        const current = () => !disposed && !signal.aborted && npcMeshes.get(type) === entry;
        entry.animationRequested = true;
        loadingNpcAnimation = true;
        try {
            const tracks = await worker.request("npc-animations", { type, actor: entry.actor });
            if (!current() || !visibleNpcTypes.has(type)) return;
            for (const { name, durations, loopStart, maxLoops, sequenceId } of tracks ?? []) {
                if (entry.animations.has(name)) continue;
                const track = animationTrack(durations, loopStart, maxLoops, []);
                track.sequenceId = sequenceId;
                entry.animations.set(name, track);
            }
            entry.animationReady = true;
            scheduleDraw();
        } catch (error) {
            if (current()) {
                entry.animationRequested = false;
                entry.animationRetryAt = performance.now() + NPC_MODEL_RETRY_MS;
                console.warn(`Could not load NPC animations ${type}; will retry while visible`, error);
            }
        } finally {
            if (!current() || !visibleNpcTypes.has(type)) {
                forgetActor(entry.actor);
                entry.animationRequested = false;
            }
            loadingNpcAnimation = false;
            void loadVisibleNpcAnimations();
        }
    }

    async function loadNpcPose() {
        if (loadingNpcPoses.size >= worker.poseConcurrency || disposed || signal.aborted) return;
        const eligible = [];
        for (const job of npcPoseDemand.values()) {
            const workerLoad = worker.poseWorkerLoad(job.entry.actor);
            if (workerLoad !== undefined && !loadingNpcPoses.has(job.track)) eligible.push({ ...job, workerLoad });
        }
        const demand = selectNpcPoseDemand(eligible);
        if (!demand) return;
        const { type, entry, name, urgent, upcoming, warm, track } = demand;
        track.lastRequest = ++npcPoseRequestOrder;
        const current = () => !disposed && !signal.aborted && visibleNpcTypes.has(type) &&
            npcMeshes.get(type) === entry && entry.animationReady;
        loadingNpcPoses.add(track);
        try {
            const indices = [...new Set([...urgent, ...warm, ...upcoming])]
                .filter(frame => !track.buffers[frame]).slice(0, NPC_POSES_PER_REQUEST);
            if (!indices.length) return;
            const geometries = await worker.request("npc-poses", { actor: entry.actor, name, indices });
            let uploadedBytes = NPC_POSE_UPLOAD_BYTES_PER_FRAME;
            for (const [frame, geometry] of geometries) {
                if (uploadedBytes + geometry.byteLength > NPC_POSE_UPLOAD_BYTES_PER_FRAME) {
                    const needed = urgent.has(frame) || npcPoseDemand.get(track)?.urgent.has(frame);
                    await nextUpload(needed);
                    uploadedBytes = 0;
                }
                if (!current()) return;
                const bytes = geometry.byteLength;
                if (!reserveNpcPoseSpace(bytes)) continue;
                const buffer = gl.createBuffer();
                try {
                    uploadActor(buffer, geometry);
                } catch (error) {
                    gl.deleteBuffer(buffer);
                    throw error;
                }
                track.buffers[frame] = buffer;
                if (frame === 0) track.firstPosePrepared = true;
                residentNpcPoses.set(buffer, { type, track, index: frame, bytes });
                npcPoseBytes += bytes;
                uploadedBytes += bytes;
                if (urgent.has(frame) || npcPoseDemand.get(track)?.urgent.has(frame)) scheduleDraw();
            }
        } catch (error) {
            if (current()) {
                track.retryAt = performance.now() + NPC_MODEL_RETRY_MS;
                console.warn(`Could not prepare NPC pose ${type}/${name}`, error);
            }
        } finally {
            loadingNpcPoses.delete(track);
            if (current()) scheduleDraw();
        }
    }

    async function prepareWindows() {
        if (preparingWindow) return;
        preparingWindow = true;
        try {
            while (pendingWindow && !disposed && !signal.aborted) {
                const { mx, mz, request } = pendingWindow;
                pendingWindow = undefined;
                const current = () => !disposed && !signal.aborted && request === windowRequest;
                try {
                    const incoming = await readWindow(mx, mz, readSquare, recentSquares);
                    if (!current()) continue;
                    if (!incoming.has(`${mx},${mz}`)) {
                        windowKey = undefined;
                        continue;
                    }
                    for (const [key, scene] of incoming) retainSquare(key, scene);
                    squares = new Map([...activeSquares, ...incoming]);
                    trimSquareCache(squares);
                    const ordered = [...incoming].sort(([, a], [, b]) =>
                        Math.hypot(a.square[0] - mx, a.square[1] - mz) -
                        Math.hypot(b.square[0] - mx, b.square[1] - mz));
                    let nextSquare = 0;
                    const builds = Array.from({ length: Math.min(worker.size, ordered.length) }, async () => {
                        while (current() && nextSquare < ordered.length) {
                            const [key, scene] = ordered[nextSquare++];
                            await installSquare(key, scene, current);
                            if (current()) scheduleDraw();
                        }
                    });
                    const results = await Promise.allSettled(builds);
                    const failed = results.find(result => result.status === "rejected");
                    if (failed) throw failed.reason;
                    if (!current()) continue;
                    activeSquares = incoming;
                    squares = incoming;
                    trimSquareCache(incoming);
                    scheduleDraw();
                } catch (error) {
                    if (current()) {
                        trimSquareCache(squares);
                        windowKey = undefined;
                        console.warn("Could not load neighboring map squares", error);
                    }
                }
            }
        } finally {
            preparingWindow = false;
        }
    }

    function streamWindow(next, refresh = false) {
        const mx = next.x >> 6, mz = next.z >> 6;
        const key = `${mx},${mz}`;
        if (!refresh && key === windowKey) return;
        windowKey = key;
        pendingWindow = { mx, mz, request: ++windowRequest };
        void prepareWindows();
    }

    function groundY(x, z) {
        const tileX = Math.floor(x + 0.5), tileZ = Math.floor(z + 0.5);
        const u = x + 0.5 - tileX, v = z + 0.5 - tileZ;
        const square = squares.get(`${tileX >> 6},${tileZ >> 6}`);
        const flags = square?.planes[1]?.renderFlags?.[(tileX & 63) * 64 + (tileZ & 63)];
        const mapLevel = level < 3 && (flags & 2) ? level + 1 : level;
        const fallback = square ?? center;
        const south = heightAt(tileX, tileZ, fallback, mapLevel) * (1 - u) +
            heightAt(tileX + 1, tileZ, fallback, mapLevel) * u;
        const north = heightAt(tileX, tileZ + 1, fallback, mapLevel) * (1 - u) +
            heightAt(tileX + 1, tileZ + 1, fallback, mapLevel) * u;
        return south * (1 - v) + north * v - 1.5;
    }

    function draw(now) {
        const position = actorPosition(local, now);
        const x = position.x - baseX, z = position.z - baseZ;
        const y = groundY(position.x, position.z);
        const target = [x - 31.5, y + 0.75, z - 31.5];
        view = cameraView(controls.orbit, target, canvas.width / canvas.height);
        gl.viewport(0, 0, canvas.width, canvas.height);
        gl.enable(gl.DEPTH_TEST);
        gl.clearColor(0.095, 0.13, 0.14, 1);
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        gl.uniformMatrix4fv(cameraUniform, false, view.matrix);
        if (textureScrollsDirty) {
            gl.uniform4fv(textureScrollUniform, textureScrolls);
            textureScrollsDirty = false;
        }
        // One scroll unit per 20 ms, with 128 units per repeat.
        gl.uniform1f(texturePhaseUniform, reducedMotion.matches ? 0 : (now % 2560) / 2560);
        gl.uniform2f(facingUniform, 1, 0);
        const planes = frustumPlanes(view.matrix);
        let animatedTextureVisible = false;
        let nextSceneryFrame = Infinity;
        const translucentDraws = [];
        for (const [key, square] of terrain) {
            if (!squares.has(key)) continue;
            if (Math.abs(position.x - square.x - 32) > 66 ||
                Math.abs(position.z - square.z - 32) > 66) continue;
            const offsetX = square.x - baseX, offsetZ = square.z - baseZ;
            if (!square.bounds || !squareInFrustum(planes, square.bounds, offsetX, offsetZ)) continue;
            for (const track of square.sceneryAnimations) {
                if (!squareInFrustum(planes, track.bounds, offsetX, offsetZ)) continue;
                // Time keeps advancing offscreen, so the first upload on re-entry is the current pose.
                const elapsed = now - track.started;
                const active = !reducedMotion.matches && (track.looping || elapsed < track.timeline.duration);
                const pose = active ? samplePose(track.timeline, elapsed) : null;
                const index = pose?.index ?? -1;
                if (pose) nextSceneryFrame = Math.min(nextSceneryFrame, now + pose.remaining);
                if (index === track.shown) continue;
                const data = index === -1 ? track.rest : track.frames[index];
                gl.bindBuffer(gl.ARRAY_BUFFER, square.buffer);
                const stride = Float32Array.BYTES_PER_ELEMENT;
                if (track.opaqueCount) gl.bufferSubData(gl.ARRAY_BUFFER, track.opaqueStart * stride,
                    data, 0, track.opaqueCount);
                if (track.translucentCount) gl.bufferSubData(gl.ARRAY_BUFFER,
                    (square.opaqueEnd + track.translucentStart) * stride, data, track.opaqueCount,
                    track.translucentCount);
                track.shown = index;
            }
            gl.uniform3f(offsetUniform, offsetX, 0, offsetZ);
            drawBuffer(square.buffer, square.opaqueEnd);
            for (const { start, count, center: [cx, cy, cz] } of square.translucentLocations) {
                // Clip W is the depth along the camera's forward axis. Its translation
                // is common to every placement, so it can be omitted from the sort.
                const depth = view.matrix[3] * (offsetX + cx) + view.matrix[7] * cy +
                    view.matrix[11] * (offsetZ + cz);
                translucentDraws.push({ buffer: square.buffer, offsetX, offsetZ, depth,
                    start: square.opaqueEnd + start, count });
            }
            animatedTextureVisible ||= square.scrollBounds !== null &&
                squareInFrustum(planes, square.scrollBounds, offsetX, offsetZ);
        }
        drawActor(local, now, animations, avatarBuffer, avatar.length, [target[0], y, target[2]]);
        for (const player of players.values()) {
            if (player.level !== level || !squares.has(`${player.x >> 6},${player.z >> 6}`)) continue;
            const at = actorPosition(player, now);
            const offset = [at.x - baseX - 31.5, groundY(at.x, at.z), at.z - baseZ - 31.5];
            drawActor(player, now, animations, avatarBuffer, avatar.length, offset, planes);
        }
        npcPoseDemand.clear();
        let interpolatingNpc = false;
        for (const npc of npcs.values()) {
            const mesh = npcMeshes.get(npc.type);
            if (!mesh?.buffer || npc.level !== level || !squares.has(`${npc.x >> 6},${npc.z >> 6}`)) continue;
            const center = (mesh.size - 1) / 2;
            const at = actorPosition(npc, now);
            const x = at.x + center, z = at.z + center;
            const offset = [x - baseX - 31.5, groundY(x, z), z - baseZ - 31.5];
            const walk = mesh.animations.get("walk");
            if (walk && !walk.firstPosePrepared && !reducedMotion.matches &&
                actorInFrustum(planes, offset, actorBufferBounds.get(mesh.buffer))) {
                npcDemand(npc, mesh, "walk", walk, now)?.warm.add(0);
            }
            if (drawActor(npc, now, mesh.animations, mesh.buffer, mesh.count, offset, planes, mesh)) {
                interpolatingNpc = true;
            }
        }
        if (translucentDraws.length) {
            translucentDraws.sort((a, b) => b.depth - a.depth);
            gl.uniform2f(facingUniform, 1, 0);
            gl.enable(gl.BLEND);
            gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
            for (const { buffer, offsetX, offsetZ, start, count } of translucentDraws) {
                gl.uniform3f(offsetUniform, offsetX, 0, offsetZ);
                drawBuffer(buffer, count, start);
            }
            gl.disable(gl.BLEND);
        }
        for (let slot = 0; slot < worker.poseConcurrency; slot++) void loadNpcPose();
        return { animatedTextureVisible, interpolatingNpc, nextSceneryFrame };
    }

    function animate(now) {
        frame = undefined;
        const { animatedTextureVisible, interpolatingNpc, nextSceneryFrame } = draw(now);
        if (interpolatingNpc || (animatedTextureVisible && !reducedMotion.matches) || now < local.ends ||
            [...players.values(), ...npcs.values()].some(actor => now < actor.ends || now < actor.turnEnds)) {
            scheduleDraw();
            return;
        }
        const actorsAnimate = !reducedMotion.matches && (animations.size ||
            [...npcs.values()].some(npc => npcMeshes.get(npc.type)?.animations.size));
        const next = Math.min(nextSceneryFrame, actorsAnimate ? now + 40 : Infinity);
        if (Number.isFinite(next)) idleTimer = setTimeout(scheduleDraw, Math.max(0, next - performance.now()));
    }
    function scheduleDraw() {
        clearTimeout(idleTimer);
        if (frame === undefined) frame = requestAnimationFrame(animate);
    }

    const resize = () => {
        const ratio = Math.min(window.devicePixelRatio, 2);
        canvas.width = Math.max(1, Math.round(canvas.clientWidth * ratio));
        canvas.height = Math.max(1, Math.round(canvas.clientHeight * ratio));
        scheduleDraw();
    };
    reducedMotion.addEventListener("change", scheduleDraw, { signal });
    readyToDraw = true;
    resize();
    const observer = new ResizeObserver(resize);
    observer.observe(canvas);
    void loadPlayerAnimations();
    streamWindow(position);

    return {
        covers(next) {
            return next.level === level;
        },
        update(next, now = performance.now()) {
            const updated = moveActor(local, next, now, reducedMotion.matches);
            if (updated === local) return;
            local = updated;
            scheduleDraw();
            streamWindow(next);
        },
        updateScenery(vars) {
            if (vars === sceneryVars) return;
            sceneryVars = vars;
            streamWindow(local, true);
        },
        updatePlayers(visible, now = performance.now()) {
            const next = new Map(visible.map(player => {
                const previous = players.get(player.id);
                const same = previous?.name === player.name ? previous : undefined;
                return [player.id, moveActor(same, player, now, reducedMotion.matches)];
            }));
            const changed = next.size !== players.size ||
                [...next].some(([id, actor]) => players.get(id) !== actor);
            players = next;
            if (changed) scheduleDraw();
        },
        updateNpcs(visible, now = performance.now()) {
            const next = new Map();
            const types = new Set();
            for (const npc of visible) {
                if (npc.level !== level) continue;
                const previous = npcs.get(npc.id);
                const same = previous?.type === npc.type ? previous : undefined;
                if (!same) {
                    shownNpcPoses.delete(npc.id);
                    npcSequenceClocks.delete(npc.id);
                }
                next.set(npc.id, moveActor(same, npc, now, reducedMotion.matches));
                types.add(npc.type);
            }
            const changed = next.size !== npcs.size ||
                [...next].some(([id, actor]) => npcs.get(id) !== actor);
            npcs = next;
            for (const id of shownNpcPoses.keys()) {
                if (!next.has(id)) shownNpcPoses.delete(id);
            }
            for (const id of npcSequenceClocks.keys()) {
                if (!next.has(id)) npcSequenceClocks.delete(id);
            }
            for (const type of visibleNpcTypes) {
                if (types.has(type)) continue;
                const entry = npcMeshes.get(type);
                if (entry?.animationReady) {
                    forgetActor(entry.actor);
                    entry.animationReady = false;
                    entry.animationRequested = false;
                }
            }
            visibleNpcTypes = types;
            for (const type of types) {
                const cached = npcMeshes.get(type);
                if (cached) {
                    npcMeshes.delete(type);
                    npcMeshes.set(type, cached);
                    continue;
                }
                const entry = { actor: ++nextNpcActor, animations: new Map() };
                npcMeshes.set(type, entry);
            }
            for (const [type, entry] of npcMeshes) {
                if (npcMeshes.size <= 64) break;
                if (types.has(type)) continue;
                releaseNpc(entry);
                npcMeshes.delete(type);
            }
            if (changed) scheduleDraw();
            loadVisibleNpcModels();
            void loadVisibleNpcAnimations();
        },
        tileAt(clientX, clientY) {
            const rect = canvas.getBoundingClientRect();
            const px = (clientX - rect.left) / rect.width * 2 - 1;
            const py = 1 - (clientY - rect.top) / rect.height * 2;
            let nearest;
            if (!view) return undefined;
            const ray = view.ray(px, py);
            let closest = ray.far;
            for (const [key, square] of terrain) {
                if (!squares.has(key)) continue;
                const [x, y, z] = ray.eye;
                const localRay = { ...ray, eye: [x + baseX - square.x, y, z + baseZ - square.z] };
                const hit = pickTile(square.floor, localRay, closest);
                if (!hit) continue;
                closest = hit.depth;
                nearest = { x: square.x + hit.tile[0], z: square.z + hit.tile[1] };
            }
            return nearest;
        },
        dispose() {
            disposed = true;
            worker.dispose();
            uploads.dispose();
            controls.dispose();
            clearTimeout(idleTimer);
            if (frame !== undefined) cancelAnimationFrame(frame);
            observer.disconnect();
            for (const square of terrain.values()) releaseBuffer(square.buffer);
            terrain.clear();
            recentSquares.clear();
            releaseBuffer(avatarBuffer);
            for (const animation of animations.values()) releaseAnimation(animation);
            for (const entry of npcMeshes.values()) releaseNpc(entry);
            npcMeshes.clear();
            gl.deleteTexture(texture);
            gl.deleteProgram(program);
        },
    };
}
