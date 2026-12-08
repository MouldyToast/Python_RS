import { publishMinimapView, registerMinimapData } from "./render/render/minimap.js";
import { GroundItemMeshes } from "./render/render/draw3.js";
import { buildNpcModelHighlightTriangles } from "./render/render/interact/highlight2.js";
import { OsrsClient } from "./game/OsrsClient.js";
import { loadInstanceScene, scheduleInstanceLocUpdate, clearInstance } from "./render/render/instance.js";
import { checkFrameInteractions, maskWorldImage } from "./render/render/frame/render.js";
import { NpcInstanceFlushController } from "./game/npc/NpcInstanceFlushController.js";
import { usesNpcPriorityPass, getNpcPriorityGeometry, getPainterIndices, drawNpcPriorityPass } from "./render/npc/NpcPriorityPass.js";
import { isMapWithinRenderDistance } from "./render/render/draw2.js";
import { createOverlay, projectOverlay } from "./ui/devoverlay/Overlay.js";
import { drawNpcCombatOverlays, ensureActorTileSelectionForFrame } from "./render/render/overlays4.js";
import { updateAnimatedLocs } from "./render/render/tick.js";
import { shouldRenderNpcFromMap, shouldRenderPlayerIndex } from "./render/render/tick2.js";
import { initTextures } from "./render/render/textures/setup.js";
import { resolveUnbatchedNpcGeometry } from "./render/render/anim/npc2.js";
import { createPlayerDrawBatch } from "./render/player/PlayerDrawBatch.js";
import { createPlayerRenderer } from "./render/player/PlayerRenderer.js";
import { ProjectileRenderer } from "./render/projectiles/ProjectileRenderer.js";
import { ProjectileManager } from "./render/projectiles/ProjectileManager.js";
import { GfxManager } from "./render/gfx/GfxManager.js";
import { GfxRenderer } from "./render/gfx/GfxRenderer.js";
import { SpotAnimGpuCache } from "./render/gfx/SpotAnimGpuCache.js";
import { createPlayerPoseTexture } from "./render/player/PlayerPoseTexture.js";
import { sampleActorStandingHeightForWorldTile } from "./game/scene/BridgeHeightSampler.js";
import { footprintHalf, npcFootprint, playerFootprint } from "./game/scene/ActorFootprint.js";
import { resolveHeightSamplePlaneForLocal } from "./game/scene/PlaneResolver.js";
import { SCENE_BORDER_SIZE, squareNpcInstances, createNpcRenderBundles, applySquareLocs } from "./render/loader/SdMapDataLoader.js";
import { HEIGHT_MAP_GLSL } from "./render/shaders/includes/height-map.js";
import { WebGLMapSquare } from "./render/WebGLMapSquare.js";
import {
    actorHeading, actorPosition, animationTrack, movePlayer, updateInteractionRotation,
} from "./scene_actor.js";
import { createNpcPoseCache } from "./render/npc/AsyncNpcPoseCache.js";
import { actorGeometry, resolveScenery, squareHeight } from "./scene_geometry.js";
import { RenderDataWorkerPool } from "./game/worker/RenderDataWorkerPool.js";
import { cancelPendingMapUploads, queueStreamMapData } from "./render/render/streaming.js";
import { queueLoadMap } from "./render/render/streaming2.js";
import { beginLocReloadBatch, loadLocMap } from "./render/render/map.js";
import { MapManager, loadMap } from "./game/MapManager.js";
import { cameraView, installOrbit, PROJECTION_DEPTH_OFFSET } from "./camera.js";

const TEXTURES_PER_UPLOAD = 4;
const MAX_NPC_MODEL_REQUESTS = 3;
const NPC_MODEL_RETRY_MS = 3000;
const TREE_FOLIAGE_TEXTURE = 8;
const ACTOR_GROUND_CLEARANCE_MODEL_UNITS = 10;
const TERRAIN_Y_ORIGIN = -1.5;
const HSL_TO_RGB = `vec3 hslToRgb(highp int hsl) {
    highp float hue = (float(hsl >> 10) + 0.5) / 64.0;
    highp float saturation = (float((hsl >> 7) & 7) + 0.5) / 8.0;
    highp float lightness = float(hsl & 127) / 128.0;
    highp vec3 k = mod(vec3(0.0, 8.0, 4.0) + hue * 12.0, 12.0);
    return lightness - saturation * min(lightness, 1.0 - lightness) *
        clamp(min(k - 3.0, 9.0 - k), -1.0, 1.0);
}`;
const VERTEX = `#version 300 es
layout(location=0) in highp uvec3 packedTerrain;
in vec3 point;
in vec3 color;
in vec2 texCoord;
in float texLayer;
in float vertexLabel;
in vec4 playerPlacement;
in vec3 playerGrounding;
uniform mat4 viewProjection;
uniform vec3 offset;
uniform int locGroundLayer;
uniform vec2 facing;
uniform vec2 projectilePitch;
uniform highp sampler2D playerPoseTexture;
uniform int playerPoseRow;
uniform bool playerInstanced;
uniform int actorKind;
uniform uint actorPlane;
uniform vec3 mapOrigin;
uniform vec3 cameraEye;
uniform float actorFootprintHalf;
uniform float actorElevation;
${HEIGHT_MAP_GLSL}
uniform vec4 textureScrolls[128];
uniform float texturePhase;
centroid out highp vec2 hslScreen;
out vec3 shade;
out vec2 uv;
flat out float layer;
flat out float opacity;
flat out float alphaCutOff;
${HSL_TO_RGB}

void main() {
    bool isPacked = packedTerrain.z != 0u;
    uint a = packedTerrain.x, b = packedTerrain.y, c = packedTerrain.z;
    int hsl = int((b >> 15u) & 65535u);
    vec3 position = point;
    if (isPacked) {
        position = (vec3(a >> 17u, b & 32767u, c >> 17u) - 16384.0) / 128.0 - vec3(32.0, 1.5, 32.0);
    }
    if (actorKind == 1 && playerPoseRow >= 0 && vertexLabel > 0.5) {
        int base = (int(vertexLabel) - 1) * 3;
        vec4 r0 = texelFetch(playerPoseTexture, ivec2(base, playerPoseRow), 0);
        vec4 r1 = texelFetch(playerPoseTexture, ivec2(base + 1, playerPoseRow), 0);
        vec4 r2 = texelFetch(playerPoseTexture, ivec2(base + 2, playerPoseRow), 0);
        // Label matrices use cache units with Y pointing down.
        vec3 axes = vec3(128.0, -128.0, 128.0);
        vec4 p = vec4(point * axes, 1.0);
        position = vec3(dot(r0, p), dot(r1, p), dot(r2, p)) / axes;
    }
    vec3 actorOffset = playerInstanced ? vec3(playerPlacement.x, 0.0, playerPlacement.y) : offset;
    vec2 actorFacing = playerInstanced ? playerPlacement.zw : facing;
    uint plane = playerInstanced ? uint(playerGrounding.x) : actorPlane;
    float footprint = playerInstanced ? playerGrounding.y : actorFootprintHalf;
    float elevation = playerInstanced ? playerGrounding.z : actorElevation;
    position.yz = mat2(projectilePitch.x, projectilePitch.y,
                       -projectilePitch.y, projectilePitch.x) * position.yz;
    vec3 oriented = vec3(position.x * actorFacing.x - position.z * actorFacing.y, position.y,
                         position.x * actorFacing.y + position.z * actorFacing.x);
    // Three priority bits followed by eight transparency bits fit within
    // the fractional layer even at the highest texture array index.
    layer = floor(texLayer);
    float faceBits = fract(texLayer) * 2048.0;
    float priority = isPacked ? float((c >> 6u) & 7u) : floor(faceBits / 256.0);
    opacity = (isPacked ? float((c >> 9u) & 255u) : 255.0 - mod(faceBits, 256.0)) / 255.0;

    if (actorKind == 0) {
        if (locGroundLayer > 0) {
            vec2 localXZ = (oriented.xz + actorOffset.xz - mapOrigin.xz) * 128.0;
            oriented.y += getHeightInterp(localXZ, uint(locGroundLayer - 1)) / 128.0;
        }
        gl_Position = viewProjection * vec4(oriented + actorOffset, 1.0);
        float bias = priority * 0.001;
        if (bias > 0.0 && gl_Position.w > bias) {
            gl_Position.z += ${PROJECTION_DEPTH_OFFSET} * bias / (gl_Position.w - bias);
        }
    } else {
        vec2 tilePos = (actorOffset.xz - mapOrigin.xz) * 128.0;
        float groundOffset = ${ACTOR_GROUND_CLEARANCE_MODEL_UNITS.toFixed(1)};
        vec3 localPos = oriented * 128.0 + vec3(tilePos.x, 0.0, tilePos.y);
        localPos.y += getActorFootprintHeight(tilePos, plane, footprint)
            + groundOffset + elevation;
        vec3 worldPos = mapOrigin + localPos / 128.0;
        vec3 eye = (cameraEye - mapOrigin) * 128.0;
        // Clip W is forward view distance in this perspective camera.
        vec3 forward = vec3(viewProjection[0].w, viewProjection[1].w, viewProjection[2].w);
        float bias = priority * 0.015 + (priority == 7.0 ? 0.01 : 0.0);
        vec3 depthOffset = forward * (bias + (actorKind == 2 ? float(plane) * 0.01 : 0.0));
        if (actorKind == 2) {
            // NPC priority changes view-space Z before tracing from the grounded vertex.
            // Move the ray's effective eye by the opposite shift in cache units.
            worldPos -= depthOffset;
            eye += depthOffset * 128.0;
        }
        vec3 floorPos = actorFloorViewPos(localPos, eye, plane, groundOffset);
        vec4 depthClip = viewProjection * vec4(mapOrigin + floorPos / 128.0 - depthOffset, 1.0);
        gl_Position = viewProjection * vec4(worldPos, 1.0);
        if (depthClip.w > 0.0) gl_Position.z = depthClip.z * gl_Position.w / depthClip.w;
    }
    // Float scenery and actors retain their existing colour attributes.
    shade = layer < 0.0 && color.r < 0.0 ? hslToRgb(int(-1.0 - color.r)) : color;
    hslScreen = vec2(-1.0, 1.0);
    uv = texCoord;
    if (isPacked) {
        bool textured = (b >> 31u) != 0u;
        layer = textured ? float((hsl >> 7) | int((c >> 5u & 1u) << 9u)) : -1.0;
        shade = textured ? vec3(float(hsl & 127) / 128.0) : pow(hslToRgb(hsl), vec3(0.8));
        hslScreen = vec2(float(hsl), 1.0) * gl_Position.w;
        uv = 16.0 - vec2(((a >> 11u) & 63u) | ((c & 31u) << 6u), a & 2047u) / 64.0;
    }
    alphaCutOff = 0.5;
    if (layer >= 0.0) {
        int textureIndex = int(layer);
        vec4 rates = textureScrolls[textureIndex / 2];
        vec2 scroll = textureIndex % 2 == 0 ? rates.xy : rates.zw;
        if (any(notEqual(scroll, vec2(0.0)))) alphaCutOff = 0.1;
        uv += scroll * texturePhase;
    }
}`;

const FRAGMENT = `#version 300 es
precision highp int;
precision mediump float;
centroid in highp vec2 hslScreen;
uniform bool smoothTerrain;
in vec3 shade;
in vec2 uv;
flat in float layer;
flat in float opacity;
flat in float alphaCutOff;
uniform highp sampler2DArray textures;
uniform highp sampler2DArray foliageTextures;
uniform float foliageLayer;
uniform int actorAlphaPass;
out vec4 pixel;
${HSL_TO_RGB}

void main() {
    vec2 uvDx = dFdx(uv), uvDy = dFdy(uv);
    if (opacity <= 0.0 || (actorAlphaPass == 1 && opacity < 1.0) ||
        (actorAlphaPass == 2 && opacity >= 1.0)) discard;
    if (layer < 0.0) {
        if (actorAlphaPass == 3 && opacity < 0.01) discard;
        vec3 rgb = shade;
        if (hslScreen.x >= 0.0) {
            if (!smoothTerrain) rgb = pow(hslToRgb(int(hslScreen.x / hslScreen.y + 0.02)), vec3(0.8));
            rgb = round(rgb * 255.0) / 255.0;
        }
        pixel = vec4(rgb, opacity);
    } else {
        // Keep the original UV gradients on both sides of material boundaries.
        vec4 texel = layer == foliageLayer
            ? textureGrad(foliageTextures, vec3(uv, layer), uvDx, uvDy)
            : textureGrad(textures, vec3(uv, layer), uvDx, uvDy);
        if (texel.a < (actorAlphaPass == 3 ? alphaCutOff : 0.5)) discard;
        pixel = vec4(texel.rgb * shade / texel.a, actorAlphaPass == 3 ? texel.a * opacity : opacity);
    }
}`;

async function readJson(url, signal) {
    const response = await fetch(url, { signal });
    if (!response.ok) throw new Error("Scene assets are unavailable.");
    return response.json();
}

let clientManifest;
let spriteCache;
let rendererAssets;
let seqTypeLoader;
let cacheAnimationLoaders;
let animationIndices;
let configGroups;
let mapFileIndex;
let startupWorker;
const startupPrograms = new WeakMap();

function createSceneWorker(signal) {
    const size = Math.max(1, Math.min(4, (navigator.hardwareConcurrency || 3) - 1));
    return RenderDataWorkerPool.create(size, signal);
}

export async function loadClientManifest() {
    const manifest = await readJson("/scene/manifest.json?indices");
    if (manifest.schema !== 5 || manifest.revision !== 243 || manifest.cache !== 2777) {
        throw new Error("Scene assets must use the revision-243 cache.");
    }

    return manifest;
}

export async function prepareSceneClient(renderer, report, client = new OsrsClient(), manifestRequest) {
    renderer.osrsClient = client;
    client.worldRenderer = renderer;
    report(1, "Checking scene assets…");
    const manifest = await (manifestRequest ?? loadClientManifest());
    report(2, "Starting renderer and workers…");
    const gl = renderer.canvas.getContext("webgl2", { antialias: true });
    if (!gl) throw new Error("WebGL 2 is unavailable.");
    const worker = createSceneWorker(new AbortController().signal);
    let program, hasNpcModel, npcTypeLoader;
    try {
        program = makeProgram(gl);
        ({rendererAssets, spriteCache, configGroups, animationIndices, mapFileIndex, cacheAnimationLoaders,
            seqTypeLoader, hasNpcModel, npcTypeLoader} = await client.initCache(manifest, worker));
    } catch (error) {
        if (program) gl.deleteProgram(program);
        worker.terminate();
        throw error;
    }
    clientManifest = manifest;
    startupWorker = worker;
    startupPrograms.set(gl, program);
    return {seqTypeLoader, hasNpcModel, npcTypeLoader};
}

// Instance destinations can have no terrain group in the map index.
export function hasLoginMapSquare(position) {
    return !mapFileIndex || mapFileIndex.getTerrainArchiveId(position.x >> 6, position.z >> 6) !== -1;
}

export async function loadScene(renderer, position, signal, sceneryVars, npcEcs, clientState) {
    signal.throwIfAborted();
    const x = Math.floor(position.x / 64);
    const z = Math.floor(position.z / 64);
    const manifest = clientManifest;
    const worker = startupWorker ?? createSceneWorker(signal);
    if (!startupWorker) await worker.initCache(animationIndices, [], manifest.transparentTextureIds, configGroups);
    startupWorker = undefined;
    async function readSquare(mx, mz, required = false, requestSignal) {
        const entry = manifest.squares?.[`${mx},${mz}`];
        const fromCache = manifest.source === "cache";
        if (!fromCache && (!entry || !new RegExp(`^${mx}-${mz}-[a-f0-9]{64}\\.json$`).test(entry.file))) {
            if (required) throw new Error(`Map square ${mx}, ${mz} has no export.`);
            return undefined;
        }
        if (fromCache && mapFileIndex.getTerrainArchiveId(mx, mz) === -1) {
            if (required) throw new Error(`Map square ${mx}, ${mz} has no terrain.`);
            return undefined;
        }
        const locRevision = renderer.locMapRevisions.get(`${mx},${mz}`) ?? 0;
        const locUpdates = renderer.getLocUpdates(mx, mz);
        const input = fromCache ? {square: [mx, mz], locUpdates} : {url: `/scene/${entry.file}`, required};
        const scene = await loadMap(() => worker.queueLoad("square", input, requestSignal), requestSignal);
        if (!scene) return undefined;
        if (scene.schema !== 5 || scene.revision !== 243 || scene.size !== 64 ||
            scene.square?.[0] !== mx || scene.square?.[1] !== mz) {
            throw new Error(`Scene export does not match map square ${mx}, ${mz}.`);
        }
        scene.locRevision = locRevision;
        return scene;
    }
    try {
        const center = rendererAssets ? undefined : await readSquare(x, z, true, signal);
        signal.throwIfAborted();
        return drawScene(renderer, center, rendererAssets ?? center, position, readSquare, signal, worker, sceneryVars, npcEcs, clientState);
    } catch (error) {
        worker.terminate();
        throw error;
    }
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
    let hasAlpha = false;
    for (let i = 0; i < geometry.length; i += 9) {
        const x = geometry[i], y = geometry[i + 1], z = geometry[i + 2];
        radiusSquared = Math.max(radiusSquared, x * x + z * z);
        bottom = Math.min(bottom, y);
        top = Math.max(top, y);
        const material = geometry[i + 8];
        hasAlpha ||= ((material - Math.floor(material)) * 2048) % 256 !== 0;
    }
    return { radius: Math.sqrt(radiusSquared), bottom, top, hasAlpha };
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

function drawScene(renderer, center, assets, position, readSquare, signal, worker, sceneryVars, npcEcs, clientState) {
    const { canvas } = renderer;
    const baseX = (position.x >> 6) * 64, baseZ = (position.z >> 6) * 64;
    const level = position.level;
    const heightAt = (x, z, fallback, mapLevel) => squareHeight(drawnSources(), mapLevel, x, z, fallback);
    const layers = new Map();
    const textureScrolls = new Float32Array(512);
    let textureScrollsDirty = false;
    const avatar = actorGeometry(assets.avatar);
    const gl = canvas.getContext("webgl2", { antialias: true });
    if (!gl) throw new Error("This browser could not start WebGL 2.");
    const prepared = startupPrograms.get(gl);
    startupPrograms.delete(gl);
    const program = prepared && gl.isProgram(prepared) ? prepared : makeProgram(gl);
    const combatOverlay = createOverlay(gl, signal, scheduleDraw, spriteCache);
    const smoothTerrain = new URLSearchParams(globalThis.location.search).get("smoothTerrain") === "1";
    const avatarBuffer = gl.createBuffer();
    gl.useProgram(program);
    gl.uniform1i(gl.getUniformLocation(program, "smoothTerrain"), Number(smoothTerrain));
    const packedAttribute = gl.getAttribLocation(program, "packedTerrain");
    gl.vertexAttribI4ui(packedAttribute, 0, 0, 0, 0);
    const textureSize = assets.textureSize;
    const { textureIdIndexMap, texture, repeatSampler, foliageSampler } = initTextures(gl, assets.textureIds, textureSize);
    gl.uniform1i(gl.getUniformLocation(program, "foliageTextures"), 1);
    const foliageLayerUniform = gl.getUniformLocation(program, "foliageLayer");
    const mapManager = new MapManager(center, {
        signal, parallelism: worker.size, readSquare, installSquare,
        releaseMesh: (mesh, replacement) => mesh.delete(replacement),
        onDraw: scheduleDraw,
        getLocRevision: key => renderer.locMapRevisions.get(key) ?? 0,
    });
    const { terrain, recentSquares } = mapManager;
    const instanceHost = { workerPool: worker, sceneryVars, installSquare, reloadLocGeometry, scheduleDraw,
        getLocUpdates: () => renderer.getLocUpdates(),
        onLocAnimationReady: overrides => renderer.onLocAnimationReady(overrides) };
    const drawnMeshes = () => instanceHost.instanceTerrain?.meshes ?? terrain;
    const drawnSources = () => instanceHost.instanceTerrain?.sources ?? mapManager.squares;
    const borderScenery = new WeakMap();
    const layouts = new Map();
    const actorBufferBounds = new WeakMap();
    const npcGeometry = new WeakMap();
    const displayedNpcPoses = new WeakMap();
    const playerLabels = new Map();
    const playerBatchLayouts = new Map();
    const labelAttribute = gl.getAttribLocation(program, "vertexLabel");
    const attributes = [["point", 3, 0], ["color", 3, 12], ["texCoord", 2, 24], ["texLayer", 1, 32]]
        .map(([name, size, offset]) => [gl.getAttribLocation(program, name), size, offset]);

    function bindAttributes(buffer, descriptors) {
        gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
        for (const [attribute, size, offset] of descriptors) {
            gl.enableVertexAttribArray(attribute);
            gl.vertexAttribPointer(attribute, size, gl.FLOAT, false, 36, offset);
        }
    }

    function upload(target, data, packed = false) {
        gl.bindBuffer(gl.ARRAY_BUFFER, target);
        gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
        if (!layouts.has(target)) {
            const layout = gl.createVertexArray();
            gl.bindVertexArray(layout);
            if (packed) {
                gl.enableVertexAttribArray(packedAttribute);
                gl.vertexAttribIPointer(packedAttribute, 3, gl.UNSIGNED_INT, 12, 0);
            } else bindAttributes(target, attributes);
            gl.bindVertexArray(null);
            layouts.set(target, layout);
        }
    }

    function bindPlayerLabels(labelBuffer) {
        gl.bindBuffer(gl.ARRAY_BUFFER, labelBuffer);
        gl.enableVertexAttribArray(labelAttribute);
        gl.vertexAttribPointer(labelAttribute, 1, gl.UNSIGNED_BYTE, false, 0, 0);
    }

    function playerBatchLayout(buffer) {
        let layout = playerBatchLayouts.get(buffer);
        if (layout) return layout;
        layout = gl.createVertexArray();
        gl.bindVertexArray(layout);
        bindAttributes(buffer, attributes);
        const labels = playerLabels.get(buffer);
        if (labels) bindPlayerLabels(labels);
        playerBatchLayouts.set(buffer, layout);
        return layout;
    }

    let painterBuffer, uploadedPainterIndices;
    function uploadActor(buffer, geometry, labels, opaqueEnd, npcType) {
        const painter = usesNpcPriorityPass(npcType) && opaqueEnd > 0 ? getNpcPriorityGeometry(geometry, opaqueEnd) : undefined;
        actorBufferBounds.set(buffer, { ...actorBounds(geometry), opaqueEnd, painter });
        if (npcType !== undefined) npcGeometry.set(buffer, geometry);
        upload(buffer, geometry);
        if (labels) {
            const labelBuffer = gl.createBuffer();
            playerLabels.set(buffer, labelBuffer);
            gl.bindVertexArray(layouts.get(buffer));
            gl.bindBuffer(gl.ARRAY_BUFFER, labelBuffer);
            gl.bufferData(gl.ARRAY_BUFFER, labels, gl.STATIC_DRAW);
            bindPlayerLabels(labelBuffer);
            gl.bindVertexArray(null);
        }
    }

    function releaseBuffer(buffer) {
        npcGeometry.delete(buffer);
        gl.deleteVertexArray(layouts.get(buffer));
        layouts.delete(buffer);
        if (playerBatchLayouts.has(buffer)) {
            gl.deleteVertexArray(playerBatchLayouts.get(buffer));
            playerBatchLayouts.delete(buffer);
        }
        if (playerLabels.has(buffer)) {
            gl.deleteBuffer(playerLabels.get(buffer));
            playerLabels.delete(buffer);
        }
        gl.deleteBuffer(buffer);
    }

    const uploads = sceneUploadQueue();
    const nextUpload = uploads.next;
    const uploadHost = {
        gl, nextUpload, releaseBuffer, mapsToLoad: [],
        createBuffer(data, packed = false) {
            const buffer = gl.createBuffer();
            if (!buffer) throw new Error("Could not allocate map geometry");
            try {
                upload(buffer, data, packed);
                return buffer;
            } catch (error) {
                releaseBuffer(buffer);
                throw error;
            }
        },
        createIndexBuffer(buffer, indices) {
            const indexBuffer = gl.createBuffer();
            if (!indexBuffer) throw new Error("Could not allocate map indices.");
            gl.bindVertexArray(layouts.get(buffer));
            try {
                gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, indexBuffer);
                gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, indices, gl.STATIC_DRAW);
                return indexBuffer;
            } catch (error) {
                gl.deleteBuffer(indexBuffer);
                throw error;
            } finally {
                gl.bindVertexArray(null);
            }
        },
        writeBuffer(buffer, bytes, offset) {
            gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
            gl.bufferSubData(gl.ARRAY_BUFFER, offset, bytes);
        },
    };


    function assignMaterial(id) {
        if (!assets.textureIds && !textureIdIndexMap.has(id) && textureIdIndexMap.size < 256) {
            textureIdIndexMap.set(id, textureIdIndexMap.size);
        }
        return textureIdIndexMap.get(id);
    }

    function uploadMaterial(id, levels, scrolls) {
        if (layers.has(id)) return;
        const layer = textureIdIndexMap.get(id);
        if (layer === undefined) return;
        for (const [mip, rgba] of levels.entries()) {
            const size = textureSize >> mip;
            gl.texSubImage3D(gl.TEXTURE_2D_ARRAY, mip, 0, 0, layer, size, size, 1,
                gl.RGBA, gl.UNSIGNED_BYTE, rgba);
        }
        layers.set(id, layer);
        const scroll = scrolls?.[id];
        if (scroll) {
            textureScrolls.set(scroll, layer * 2);
            textureScrollsDirty = true;
        }
    }

    async function uploadMaterials(decoded, scrolls, current) {
        for (let start = 0; start < decoded.length; start += TEXTURES_PER_UPLOAD) {
            await nextUpload();
            if (!current()) return;
            for (const [id, levels] of decoded.slice(start, start + TEXTURES_PER_UPLOAD)) {
                uploadMaterial(id, levels, scrolls);
            }
        }
    }

    function squareBuildInput(key, scene, instance, locSourceUpdate) {
        const [mx, mz] = scene.square;
        const neighbors = [[1, 0], [0, 1], [1, 1], [-1, 0], [0, -1], [-1, 1], [1, -1], [-1, -1]]
            .map(([dx, dz]) => (instance?.sources ?? recentSquares).get(`${mx + dx},${mz + dz}`));
        const edge = neighbors.reduce((mask, neighbor, index) => mask | (Number(!!neighbor) << index), 0);
        const overrides = instance
            ? (instance.locAnimationOverrides ?? []).filter(loc => (loc.x >> 6) === mx && (loc.y >> 6) === mz)
            : renderer.getLocUpdates(mx, mz).locAnimationOverrides;
        const { plane, variantKey: sceneryKey } = locSourceUpdate ? {plane: scene.planes[level]}
            : resolveScenery(scene, level, sceneryVars, instance ? [] : overrides);
        const variantKey = JSON.stringify([sceneryKey, scene.locRevision, neighbors.map(s => s?.locRevision), overrides]);
        const locAnimationOverrides = new Map(overrides
            .map(loc => [`${loc.x},${loc.y},${loc.level},${loc.shape},${loc.rotation}`, loc]));
        return {key, scene, level, plane, neighbors, edge, variantKey, locAnimationOverrides, minimapVars: sceneryVars,
            borderScenery, layers, assignMaterial, textureIdIndexMap, textureSize, smoothTerrain};
    }

    function installLocAnimations(square, tracks, data) {
        const previous = new Map(square.sceneryAnimations.map(track => [track.geometryKey, track]));
        const now = performance.now();
        const animations = tracks.map(track => {
            const prior = previous.get(track.geometryKey);
            if (track.resident) return {...prior, ...track};
            const previousStart = square.sceneryStarts.get(track.key);
            const timeline = animationTrack(track.durations, track.loopStart, null, []);
            let phase = 0;
            if (previousStart === undefined && track.looping && track.randomStart) {
                const index = Math.floor(Math.random() * track.durations.length);
                phase = track.durations.slice(0, index).reduce((sum, duration) => sum + duration, 0) +
                    Math.random() * track.durations[index];
            }
            return {...track, timeline, started: previousStart ??
                (track.preparedOrigin ? undefined : now - phase)};
        });
        return data ? square.refreshLocGeometry(data, animations) : square.installSceneryAnimations(animations);
    }

    const nextMapFrame = () => new Promise(resolve => requestAnimationFrame(resolve));

    async function reloadLocGeometry(key, scene, current, signal, square, locUpdate, instance, beforeApply = nextMapFrame, locRevision = scene.locRevision) {
        let locSourceUpdate;
        if (!instance && scene.locRevision !== locRevision) {
            const [mx, mz] = scene.square;
            if (clientManifest.source === "cache" && assets.textureIds) {
                locSourceUpdate = {locRevision, locUpdates: renderer.getLocUpdates(mx, mz),
                    sceneryVars, loadedTextureIds: new Set(layers.keys())};
            } else {
                scene = await readSquare(mx, mz, true, signal);
                if (!current() || !scene) return;
            }
        }
        const build = squareBuildInput(key, scene, instance, locSourceUpdate);
        const {result} = queueLoadMap(worker, {...build, locUpdate, locSourceUpdate, instance: !!instance, npcTypes: [],
            residentAnimations: new Set(square.sceneryAnimations.map(track => track.geometryKey))}, signal);
        const data = await result;
        if (!current()) return;
        await beforeApply();
        if (!current()) return;
        if (data.locSource) {
            scene = applySquareLocs(scene, data.locSource);
            build.variantKey = JSON.stringify([data.sceneryKey, scene.locRevision,
                build.neighbors.map(source => source?.locRevision), [...build.locAnimationOverrides.values()]]);
        }
        for (const [id, levels] of data.textures) uploadMaterial(id, levels, scene.textureScrolls);
        const bytes = loadLocMap(square, data, locUpdate, instance ? scene.locAnimations ?? [] : undefined,
            level, installLocAnimations);
        registerMinimapData(square, data);
        if (data.minimapIcons) renderer.osrsClient?.onWidgetRender?.();
        if (locUpdate !== "door") square.locGeometryRevision = (square.locGeometryRevision ?? 0) + 1;
        square.locAnimationOverrides = build.locAnimationOverrides;
        // Keep the resident terrain edge. A later terrain stream can install newly loaded borders.
        if (square.edge === build.edge) square.variantKey = build.variantKey;
        if (instance) square.bytes += bytes;
        else mapManager.addMeshBytes(key, square, bytes);
        renderer.onLocAnimationReady(build.locAnimationOverrides.values());
        scheduleDraw();
        return scene;
    }

    async function installSquare(key, scene, windowCurrent, windowSignal, playerChunkReady, instance) {
        const [mx, mz] = scene.square;
        const x = mx * 64, z = mz * 64;
        const existing = (instance?.meshes ?? terrain).get(key);
        const version = renderer.locReloadVersions?.get(key);
        const current = () => windowCurrent() && (instance || version === renderer.locReloadVersions?.get(key) &&
            (scene.locRevision ?? 0) === (renderer.locMapRevisions.get(key) ?? 0));
        if (!current()) {
            if (!instance && !existing && windowCurrent()) mapManager.update(local, true);
            return;
        }
        const build = squareBuildInput(key, scene, instance);
        const {edge, variantKey, locAnimationOverrides} = build;
        // Face visibility can change in either direction as border squares enter or leave.
        if (existing?.variantKey === variantKey && existing.edge === edge) return;

        const npcTypes = [];
        for (const { template, instances } of (instance ? [] : getSquareNpcBundles(scene))) {
            if (template && !template.buffer && !template.loading && !template.missing &&
                !(template.retryAt > performance.now())) npcTypes.push(instances[0].type);
        }
        const {result: built} = queueLoadMap(worker, {
            ...build, edgeChanged: existing?.edge !== edge, instance: !!instance, npcTypes,
        }, windowSignal);
        const staticFrames = npcTypes.map(type => {
            const entry = npcMeshes.get(type);
            entry.loading = true;
            loadingNpcModels++;
            return loadNpc(type, entry, built.then(square => square.npcModels.get(type)));
        });
        const data = await built;
        try {
            await Promise.all([uploadMaterials(data.textures, scene.textureScrolls, current), ...staticFrames]);
        } catch (error) {
            if (current()) throw error;
        }
        if (!current()) {
            if (!instance && !existing && windowCurrent()) mapManager.update(local, true);
            return;
        }
        let square;
        let installed = false;
        try {
            if (!await queueStreamMapData(uploadHost, data, current, playerChunkReady) || !current()) return;
            square = new WebGLMapSquare(uploadHost, data, existing);
            Object.assign(square, { x, z, edge, variantKey, locAnimationOverrides });
            registerMinimapData(square, data);
            if (data.sceneryTracks?.length) {
                square.bytes += installLocAnimations(square, data.sceneryTracks);
                square.updateLocBounds();
            }
            if (instance) {
                square.bytes += square.installInstanceLocTracks(scene.locAnimations ?? [], level);
                square.updateLocBounds();
                instance.meshes.set(key, square);
            } else {
                getSquareNpcBundles(scene);
                mapManager.setMesh(key, square);
            }
            installed = true;
            if (!instance) loadVisibleNpcModels();
            if (!instance) renderer.onLocAnimationReady(locAnimationOverrides.values());
        } finally {
            WebGLMapSquare.cancelPreparedLoad(data);
            if (!installed) square?.delete(existing);
            if (!installed && !instance && !existing && windowCurrent() && !current()) mapManager.update(local, true);
        }
    }

    let frame;
    let idleTimer;
    uploadActor(avatarBuffer, avatar);
    const cameraUniform = gl.getUniformLocation(program, "viewProjection");
    const actorKindUniform = gl.getUniformLocation(program, "actorKind");
    const actorPlaneUniform = gl.getUniformLocation(program, "actorPlane");
    const mapOriginUniform = gl.getUniformLocation(program, "mapOrigin");
    const cameraEyeUniform = gl.getUniformLocation(program, "cameraEye");
    const footprintHalfUniform = gl.getUniformLocation(program, "actorFootprintHalf");
    const elevationUniform = gl.getUniformLocation(program, "actorElevation");
    gl.uniform1i(gl.getUniformLocation(program, "u_heightMap"), 2);
    gl.uniform1i(gl.getUniformLocation(program, "u_sceneBorderSize"), SCENE_BORDER_SIZE);
    const locGroundLayer = gl.getUniformLocation(program, "locGroundLayer");
    const offsetUniform = gl.getUniformLocation(program, "offset");
    const facingUniform = gl.getUniformLocation(program, "facing");
    const projectilePitchUniform = gl.getUniformLocation(program, "projectilePitch");
    gl.uniform2f(projectilePitchUniform, 1, 0);
    const playerPoseRowUniform = gl.getUniformLocation(program, "playerPoseRow");
    const poseTexture = createPlayerPoseTexture(gl, gl.getUniformLocation(program, "playerPoseTexture"));
    const playerDrawBatch = createPlayerDrawBatch(gl, program);
    const actorAlphaPassUniform = gl.getUniformLocation(program, "actorAlphaPass");
    const textureScrollUniform = gl.getUniformLocation(program, "textureScrolls[0]");
    const texturePhaseUniform = gl.getUniformLocation(program, "texturePhase");

    function drawBuffer(target, count, start = 0) {
        gl.bindVertexArray(layouts.get(target));
        gl.drawArrays(gl.TRIANGLES, start / 9, count / 9);
    }

    const controls = installOrbit(canvas, scheduleDraw);
    let view;
    let local = movePlayer(undefined, position, performance.now());
    let disposed = false;
    let players = new Map();
    let npcs = new Map();
    const npcInstanceFlush = new NpcInstanceFlushController(worker);
    let npcInstances = [];
    let npcBundles = new WeakMap();
    let visibleNpcTypes = new Set();
    const npcMeshes = new Map();
    let nextNpcActor = 0;
    let loadingNpcModels = 0;
    const displayedNpcPoseOrders = new WeakMap();
    const completedNpcPoses = new WeakMap();
    const npcPoses = createNpcPoseCache({
        worker, isActive: () => !disposed && !signal.aborted,
        isVisible: type => visibleNpcTypes.has(type), getEntry: type => npcMeshes.get(type),
        uploadPose(geometry, opaqueEnd, type) {
            const buffer = gl.createBuffer();
            try {
                uploadActor(buffer, geometry, undefined, opaqueEnd, type);
            } catch (error) {
                gl.deleteBuffer(buffer);
                throw error;
            }
            return buffer;
        },
        releaseBuffer,
        onPoseReady(owner, track, buffer, order) {
            const npc = npcs.get(owner.id);
            if (!npc || npc.spawn !== owner.spawn || npc.type !== owner.type || npc.sequenceTrack?.delay === 0 ||
                npc.movementTrack?.seqId !== track.sequenceId) return;
            if ((displayedNpcPoseOrders.get(npc.spawn) ?? 0) >= order) return;
            completedNpcPoses.set(npc.spawn, { track, buffer, order });
        },
        onDraw: scheduleDraw,
    });

    function forgetActor(actor) {
        if (!disposed && !signal.aborted) void worker.queueLoad("forget-actor", actor).catch(() => {});
    }

    function releaseNpc(entry) {
        if (entry.buffer) releaseBuffer(entry.buffer);
        npcPoses.releaseEntry(entry);
        forgetActor(entry.actor);
    }

    const playerRenderer = createPlayerRenderer({
        worker, signal, seqTypeLoader, cacheAnimationLoaders, textureSize, defaultPlayer: { buffer: avatarBuffer, count: avatar.length },
        createBuffer: () => gl.createBuffer(), uploadActor, releaseBuffer,
        transparentTextures: new Set(clientManifest.transparentTextureIds),
        assignMaterial, uploadMaterials, poseTexture, scheduleDraw, getResidentNpcMovement: npcPoses.getResident,
    });
    const projectileManager = clientState?.projectileManager ?? new ProjectileManager();
    const gfxManager = clientState?.gfxManager ?? new GfxManager();
    const spotAnimCache = new SpotAnimGpuCache(worker, signal, textureSize,
        new Set(clientManifest.transparentTextureIds),
        { assign: assignMaterial, upload: uploadMaterials, layers },
        geometry => uploadHost.createBuffer(geometry), releaseBuffer, scheduleDraw);
    const groundItems = new GroundItemMeshes({worker, signal, textureSize, assignMaterial, uploadMaterials,
        upload: geometry => uploadHost.createBuffer(geometry), release: releaseBuffer, scheduleDraw});
    const projectileRenderer = new ProjectileRenderer(spotAnimCache);
    const gfxRenderer = new GfxRenderer(spotAnimCache);

    function placeActor(offset, heading, planes, first, second = first) {
        if (planes && !actorInFrustum(planes, offset, actorBufferBounds.get(first),
            actorBufferBounds.get(second))) return false;
        gl.uniform3f(offsetUniform, ...offset);
        gl.uniform2f(facingUniform, Math.cos(heading), Math.sin(heading));
        return true;
    }

    function actorGrounding(actor, offset, halfSize) {
        const tileX = Math.floor(offset[0] + baseX + 32), tileZ = Math.floor(offset[2] + baseZ + 32);
        const key = `${tileX >> 6},${tileZ >> 6}`;
        const square = drawnMeshes().get(key);
        const source = drawnSources().get(key);
        if (!square || !source) return;
        const plane = resolveHeightSamplePlaneForLocal(source, actor.level, tileX & 63, tileZ & 63);
        return { square, plane, halfSize, elevation: actor.elevation ?? 0 };
    }

    function bindActorSquare(square) {
        gl.activeTexture(gl.TEXTURE2);
        gl.bindTexture(gl.TEXTURE_2D_ARRAY, square.heightMapTexture);
        gl.activeTexture(gl.TEXTURE0);
        gl.uniform3f(mapOriginUniform, square.x - baseX - 32, TERRAIN_Y_ORIGIN, square.z - baseZ - 32);
    }

    function drawActor(actor, now, buffer, count, offset, planes, npcMesh, translucentDraws,
        poseRow = -1, { slot, alphaOnly = false } = {}) {
        const grounding = slot ?? actorGrounding(actor, offset,
            footprintHalf(npcMesh ? npcFootprint(actor) : playerFootprint(actor, now)));
        if (!grounding) return;
        const { square, plane, halfSize, elevation } = grounding;

        function drawGroundedPose(layout, start = 0, end = count, painter) {
            bindActorSquare(square);
            gl.uniform1i(actorKindUniform, npcMesh ? 2 : 1);
            gl.uniform1i(playerPoseRowUniform, poseRow);
            gl.uniform1ui(actorPlaneUniform, plane);
            gl.uniform1f(footprintHalfUniform, halfSize);
            gl.uniform1f(elevationUniform, elevation);
            gl.bindVertexArray(layout);
            if (painter) {
                const indices = getPainterIndices(painter, view.matrix, heading);
                painterBuffer ??= gl.createBuffer();
                gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, painterBuffer);
                if (uploadedPainterIndices !== indices) {
                    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, indices, gl.DYNAMIC_DRAW);
                    uploadedPainterIndices = indices;
                }
                drawNpcPriorityPass(gl, indices.length);
            } else {
                gl.drawArrays(gl.TRIANGLES, start / 9, (end - start) / 9);
            }
            gl.uniform1i(actorKindUniform, 0);
        }

        function drawPose(layout, first) {
            const bounds = actorBufferBounds.get(first);
            if (npcMesh) displayedNpcPoses.set(actor.spawn, first);
            const opaqueEnd = first === npcMesh?.buffer ? npcMesh.opaqueEnd : bounds.opaqueEnd;
            const splitAlpha = opaqueEnd === undefined ? bounds.hasAlpha : opaqueEnd < count;
            if (splitAlpha) {
                const matrix = view.matrix;
                const depth = matrix[3] * offset[0] + matrix[7] * offset[1] + matrix[11] * offset[2];
                translucentDraws.push({
                    depth, writeDepth: !!npcMesh,
                    draw() {
                        gl.uniform3f(offsetUniform, ...offset);
                        gl.uniform2f(facingUniform, Math.cos(heading), Math.sin(heading));
                        gl.uniform1i(actorAlphaPassUniform, opaqueEnd === undefined ? 2 : 3);
                        drawGroundedPose(layout, opaqueEnd ?? 0);
                        gl.uniform1i(actorAlphaPassUniform, 0);
                    },
                });
            }
            if (alphaOnly || opaqueEnd === 0) return;
            if (splitAlpha && opaqueEnd === undefined) gl.uniform1i(actorAlphaPassUniform, 1);
            const painter = npcMesh && usesNpcPriorityPass(actor.baseType ?? actor.modelType) &&
                (actor.worldViewId ?? -1) < 0 ? bounds.painter : undefined;
            drawGroundedPose(layout, 0, opaqueEnd ?? count, painter);
            if (splitAlpha) gl.uniform1i(actorAlphaPassUniform, 0);
        }
        const heading = slot?.heading ?? actorHeading(actor, now);
        const name = actor.movementName;
        if (npcMesh && actor.sequenceTrack && !actor.sequenceTrack.delay) {
            const action = playerRenderer.npcActions.getFrameGeometry(actor, now);
            if (action && placeActor(offset, heading, planes, action.buffer)) {
                playerRenderer.npcActions.rememberActionShown(actor, action, now);
                npcPoses.touch(action.buffer);
                count = action.count;
                drawPose(layouts.get(action.buffer), action.buffer);
            } else if (!action && buffer && placeActor(offset, heading, planes, buffer)) {
                drawPose(layouts.get(buffer), buffer);
            }
            return true;
        }
        const movement = npcMesh && resolveUnbatchedNpcGeometry(actor, npcMesh);
        if (!movement) {
            const fallback = npcMesh && playerRenderer.npcActions.getMovementFallback(actor, actor.movementTrack, now);
            if (fallback) {
                buffer = fallback.buffer;
                count = fallback.count;
                npcPoses.touch(buffer);
            }
            // A GPU pose can extend outside the rest geometry's CPU bounds.
            if (buffer && placeActor(offset, heading, poseRow >= 0 ? undefined : planes, buffer)) {
                drawPose(layouts.get(buffer), buffer);
            }
            return;
        }

        const { animation, sample: movementTime, current } = movement;
        const displayedOrder = displayedNpcPoseOrders.get(actor.spawn) ?? 0;
        const completed = completedNpcPoses.get(actor.spawn);
        const ready = completed?.track === animation && npcPoses.isResident(completed.buffer) &&
            completed.order > displayedOrder ? completed.buffer : undefined;
        const fallback = !current && !ready && playerRenderer.npcActions.getMovementFallback(actor, animation, now);
        const pose = current ?? ready ?? fallback?.buffer ?? buffer;
        if (pose && !placeActor(offset, heading, planes, pose)) return;
        npcPoses.queue(actor, npcMesh, name, animation, movementTime, now);
        if (!pose) return;
        if (current || ready) {
            playerRenderer.npcActions.rememberMovementShown(actor, animation, pose, now);
            displayedNpcPoseOrders.set(actor.spawn, npcPoses.markDisplayed(actor.spawn));
        }
        count = fallback?.count ?? npcPoses.getResident(pose)?.count ?? count;
        npcPoses.touch(pose);
        drawPose(layouts.get(pose), pose);
        return animation.durations.length > 1;
    }

    function drawNearbyPlayers(visiblePlayers, models, now, planes, translucentDraws) {
        const batches = new Map();
        for (const player of visiblePlayers) {
            const model = models.get(player);
            if (!model) continue;
            const at = actorPosition(player, now);
            const halfSize = footprintHalf(playerFootprint(player, now));
            const offset = [at.x - baseX - 31.5, groundY(at.x, at.z, halfSize), at.z - baseZ - 31.5];
            if (model.poseRow === undefined &&
                !actorInFrustum(planes, offset, actorBufferBounds.get(model.buffer))) continue;
            const grounding = actorGrounding(player, offset, halfSize);
            if (!grounding) continue;
            const { square } = grounding;
            let bySquare = batches.get(model);
            if (!bySquare) batches.set(model, bySquare = new Map());
            let slots = bySquare.get(square);
            if (!slots) bySquare.set(square, slots = []);
            slots.push({ player, offset, heading: actorHeading(player, now), ...grounding });
        }
        for (const [model, bySquare] of batches) {
            const { buffer, count, poseRow = -1 } = model;
            const { hasAlpha } = actorBufferBounds.get(buffer);
            for (const [square, slots] of bySquare) {
                if (slots.length === 1) {
                    const [slot] = slots;
                    drawActor(slot.player, now, buffer, count, slot.offset, undefined, undefined,
                        translucentDraws, poseRow, { slot });
                    continue;
                }
                bindActorSquare(square);
                gl.uniform1i(actorKindUniform, 1);
                gl.uniform1i(playerPoseRowUniform, poseRow);
                if (hasAlpha) gl.uniform1i(actorAlphaPassUniform, 1);
                playerDrawBatch.drawPlayerSlots(playerBatchLayout(buffer), slots, count / 9);
                gl.uniform1i(actorKindUniform, 0);
                if (hasAlpha) {
                    gl.uniform1i(actorAlphaPassUniform, 0);
                    for (const slot of slots) {
                        // Preserve terrain and actor depth ordering in the shared alpha pass.
                        drawActor(slot.player, now, buffer, count, slot.offset, undefined, undefined,
                            translucentDraws, poseRow, { slot, alphaOnly: true });
                    }
                }
            }
        }
    }

    function getSquareNpcBundles(scene) {
        let bundles = npcBundles.get(scene);
        if (!bundles) {
            const instances = squareNpcInstances(npcInstances, ...scene.square, level);
            bundles = createNpcRenderBundles(instances, npcMeshes);
            npcBundles.set(scene, bundles);
        }
        return bundles;
    }

    function* installedNpcBundles() {
        for (const [key, scene] of drawnSources()) {
            if (drawnMeshes().has(key)) yield* getSquareNpcBundles(scene);
        }
    }

    function loadVisibleNpcModels(now = performance.now()) {
        if (disposed || signal.aborted) return;
        const nearest = new Map();
        for (const { template, instances } of installedNpcBundles()) {
            if (template.buffer || template.loading || template.missing || template.retryAt > now) continue;
            for (const npc of instances) {
                const distance = Math.max(Math.abs(npc.x - local.x), Math.abs(npc.z - local.z));
                nearest.set(npc.type, Math.min(distance, nearest.get(npc.type) ?? Infinity));
            }
        }
        const available = Math.max(0, MAX_NPC_MODEL_REQUESTS - loadingNpcModels);
        const ordered = [...nearest].sort((a, b) => a[1] - b[1]);
        for (const [type] of ordered.slice(0, available)) {
            const entry = npcMeshes.get(type);
            entry.loading = true;
            loadingNpcModels++;
            void loadNpc(type, entry);
        }
    }

    async function loadNpc(type, entry, built) {
        const current = () => !disposed && !signal.aborted && npcMeshes.get(type) === entry;
        try {
            const model = await (built ?? worker.queueLoad("npc", { type, actor: entry.actor, textureSize, layers: textureIdIndexMap }));
            if (model?.skipped) return;
            if (model?.error) throw new Error(model.error);
            if (!current()) return;
            if (!model) {
                entry.animationReady = false;
                entry.missing = true;
                return;
            }
            let frame = model;
            if (model.textures.length) {
                entry.layers = new Map();
                for (const [id] of model.textures) {
                    const layer = assignMaterial(id);
                    if (layer !== undefined) entry.layers.set(id, layer);
                }
                [frame] = await Promise.all([
                    model.geometry ? model : worker.queueLoad("npc-geometry", { type, actor: entry.actor, layers: entry.layers }),
                    uploadMaterials(model.textures, model.textureScrolls, current),
                ]);
                if (!current()) return;
            }
            const { geometry, opaqueEnd } = frame;
            entry.opaqueEnd = opaqueEnd;
            entry.count = geometry.length;
            entry.materialsReady = true;
            entry.animationReady = model.animated;
            if (!built) {
                if (entry.animationReady) scheduleDraw();
                await nextUpload(visibleNpcTypes.has(type));
            }
            if (!current()) return;
            entry.buffer = gl.createBuffer();
            uploadActor(entry.buffer, geometry, undefined, opaqueEnd, type);
            scheduleDraw();
        } catch (error) {
            if (current() && error.name !== "AbortError") {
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
        }
    }

    function groundY(x, z, halfSize, plane = level) {
        const tileX = Math.floor(x + 0.5), tileZ = Math.floor(z + 0.5);
        const u = x + 0.5 - tileX, v = z + 0.5 - tileZ;
        const square = drawnSources().get(`${tileX >> 6},${tileZ >> 6}`);
        const mapLevel = resolveHeightSamplePlaneForLocal(square, plane, tileX & 63, tileZ & 63);
        const mesh = drawnMeshes().get(`${tileX >> 6},${tileZ >> 6}`);
        if (mesh && square) {
            return TERRAIN_Y_ORIGIN + sampleActorStandingHeightForWorldTile(mesh, mapLevel,
                x + 0.5, z + 0.5, halfSize) + (halfSize > 0 ? ACTOR_GROUND_CLEARANCE_MODEL_UNITS / 128 : 0);
        }
        const fallback = square ?? center;
        if (!fallback) return TERRAIN_Y_ORIGIN;
        const south = heightAt(tileX, tileZ, fallback, mapLevel) * (1 - u) +
            heightAt(tileX + 1, tileZ, fallback, mapLevel) * u;
        const north = heightAt(tileX, tileZ + 1, fallback, mapLevel) * (1 - u) +
            heightAt(tileX + 1, tileZ + 1, fallback, mapLevel) * u;
        return south * (1 - v) + north * v - 1.5;
    }

    function advanceNpcs(now) {
        npcEcs.updateClient(local, players, now);
    }

    function playerById(id) {
        return local.serverId === id ? local : players.get(id);
    }

    function resolveProjectileEndpoint({ tileX, tileY, plane, actor }, cycle, actorOnly = false) {
        const entity = actor?.kind === "npc" ? npcs.get(actor.serverId) :
            actor && playerById(actor.serverId);
        if (entity) {
            const at = actorPosition(entity, cycle * 20);
            const center = ((entity.size ?? 1) - 1) / 2;
            tileX = at.x + center;
            tileY = at.z + center;
        } else if (actorOnly) {
            return undefined;
        }
        return {
            x: (tileX + 0.5) * 128, y: (tileY + 0.5) * 128,
            ground: (TERRAIN_Y_ORIGIN - groundY(tileX, tileY, 0, plane)) * 128,
        };
    }

    function drawEffects(now, translucentDraws) {
        function drawPass(visual, model, pose, offset, start, end, alphaPass) {
            gl.uniform3f(offsetUniform, ...offset);
            gl.uniform2f(facingUniform, Math.cos(pose.yaw), -Math.sin(pose.yaw));
            gl.uniform2f(projectilePitchUniform, Math.cos(pose.pitch), Math.sin(pose.pitch));
            gl.uniform1i(actorAlphaPassUniform, alphaPass);
            drawBuffer(model.buffer, end - start, start);
            gl.uniform1i(actorAlphaPassUniform, 0);
            gl.uniform2f(projectilePitchUniform, 1, 0);
        }
        projectileRenderer.drawFrame(projectileManager, now, {
            resolve: resolveProjectileEndpoint, level, baseX, baseZ, heightOrigin: TERRAIN_Y_ORIGIN,
            matrix: view.matrix, translucentDraws, drawPass,
        });
        gfxRenderer.drawFrame(gfxManager, now, {
            actors: npcEcs.actors, matrix: view.matrix, translucentDraws, drawPass, playerById,
            playerPlacement(player, height) {
                if (player.level !== level) return;
                const { x, z } = actorPosition(player, now);
                const ground = groundY(x, z, footprintHalf(playerFootprint(player, now)));
                return {
                    offset: [x - baseX - 31.5, ground + height / 128, z - baseZ - 31.5],
                    yaw: -actorHeading(player, now),
                };
            },
            position(actor, height) {
                const npc = npcs.get(actor.id);
                if (!npc || npc.level !== level) return;
                const center = ((npc.size ?? 1) - 1) / 2;
                const at = actorPosition(npc, now), x = at.x + center, z = at.z + center;
                return [x - baseX - 31.5, groundY(x, z, 0) + height / 128, z - baseZ - 31.5];
            },
        });
    }

    function addLocAlphaDraws(geometry, offsetX, offsetZ, draws) {
        const matrix = view.matrix;
        for (const {start, count, center: [cx, cy, cz]} of geometry.translucentLocations) {
            const depth = matrix[3] * (offsetX + cx) + matrix[7] * cy + matrix[11] * (offsetZ + cz);
            draws.push({buffer: geometry.buffer, offsetX, offsetZ, depth, start: geometry.opaqueEnd + start, count});
        }
    }

    let interactionTime;
    function draw(now) {
        advanceNpcs(now);
        interactionTime = now;
        updateInteractionRotation(local, npcs, now);
        for (const player of players.values()) updateInteractionRotation(player, npcs, now);
        const position = actorPosition(local, now);
        publishMinimapView(renderer, drawnMeshes(), position, level, Math.PI - controls.orbit.yaw,
            players, npcEcs, now, instanceHost.instanceTerrain?.minimapMap);
        const x = position.x - baseX, z = position.z - baseZ;
        const y = groundY(position.x, position.z, footprintHalf(playerFootprint(local, now)));
        const target = [x - 31.5, y + 0.75, z - 31.5];
        view = cameraView(controls.orbit, target, canvas.width / canvas.height);
        gl.viewport(0, 0, canvas.width, canvas.height);
        gl.enable(gl.DEPTH_TEST);
        gl.depthFunc(gl.LEQUAL);
        gl.clearColor(0.095, 0.13, 0.14, 1);
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
        gl.uniformMatrix4fv(cameraUniform, false, view.matrix);
        const eye = view.ray(0, 0).eye;
        gl.uniform3fv(cameraEyeUniform, eye);
        gl.uniform1f(foliageLayerUniform, layers.get(TREE_FOLIAGE_TEXTURE) ?? -1);
        if (textureScrollsDirty) {
            gl.uniform4fv(textureScrollUniform, textureScrolls);
            textureScrollsDirty = false;
        }
        // One scroll unit per 20 ms, with 128 units per repeat.
        gl.uniform1f(texturePhaseUniform, (now % 2560) / 2560);
        gl.uniform2f(facingUniform, 1, 0);
        const planes = frustumPlanes(view.matrix);
        mapManager.updateVisibleMaps(drawnSources(), drawnMeshes(), position.x, position.z,
            square => squareInFrustum(planes, square.bounds, square.x - baseX, square.z - baseZ));
        const nextSceneryFrame = updateAnimatedLocs(renderer, now);
        checkFrameInteractions(renderer, view, baseX, baseZ, local.level);
        let animatedTextureVisible = false;
        const translucentDraws = [];
        // Keep back-face culling enabled for terrain and actor draws.
        gl.enable(gl.CULL_FACE);
        const firstSquare = drawnMeshes().values().next().value;
        if (firstSquare) {
            gl.activeTexture(gl.TEXTURE2);
            gl.bindTexture(gl.TEXTURE_2D_ARRAY, firstSquare.heightMapTexture);
            gl.activeTexture(gl.TEXTURE0);
        }
        for (const square of mapManager.visibleMaps) {
            const offsetX = square.x - baseX, offsetZ = square.z - baseZ;
            for (const track of square.sceneryAnimations) {
                if (!squareInFrustum(planes, track.bounds, offsetX, offsetZ)) continue;
                const index = track.frame;
                const frame = track.frames[index < 0 ? track.frames.length - 1 : track.poseIndices[index]];
                const [[first, count], [alphaFirst, alphaCount]] = frame;
                const [dx, dy, dz] = track.offset;
                gl.uniform3f(offsetUniform, offsetX + dx, dy, offsetZ + dz);
                if (count) {
                    if (track.groundPlane !== undefined) {
                        bindActorSquare(square);
                        gl.uniform1i(locGroundLayer, track.groundPlane + 1);
                    }
                    gl.bindVertexArray(layouts.get(track.buffer));
                    gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_INT, first);
                    if (track.groundPlane !== undefined) gl.uniform1i(locGroundLayer, 0);
                }
                if (alphaCount) {
                    const center = track.bounds.min.map((v, axis) => (v + track.bounds.max[axis]) / 2);
                    translucentDraws.push({buffer: track.buffer, offsetX: offsetX + dx, offsetY: dy, offsetZ: offsetZ + dz,
                        start: alphaFirst, count: alphaCount, indexed: true, square, groundPlane: track.groundPlane,
                        depth: view.matrix[3] * (offsetX + center[0]) + view.matrix[7] * center[1] +
                            view.matrix[11] * (offsetZ + center[2])});
                }
            }
            gl.uniform3f(offsetUniform, offsetX, 0, offsetZ);
            gl.bindVertexArray(layouts.get(square.terrainBuffer));
            if (square.indexCount) gl.drawElements(gl.TRIANGLES, square.indexCount, gl.UNSIGNED_INT, 0);
            for (const [start, count] of square.opaqueRanges) {
                if (count) drawBuffer(square.buffer, count, start);
            }
            if (square.doors?.buffer && square.doors.opaqueEnd) drawBuffer(square.doors.buffer, square.doors.opaqueEnd, 0);
            addLocAlphaDraws(square, offsetX, offsetZ, translucentDraws);
            if (square.doors?.buffer) addLocAlphaDraws(square.doors, offsetX, offsetZ, translucentDraws);
            for (const track of square.locTracks) {
                const frame = track.frames[track.frame < 0 ? track.baseFrame : track.frame];
                if (!frame) continue;
                const [x,y,z] = track.offset;
                const [[first,count],[alphaFirst,alphaCount]] = frame;
                gl.uniform3f(offsetUniform, offsetX+x, y, offsetZ+z);
                if (count) drawBuffer(track.buffer, count*9, first*9);
                if (alphaCount) translucentDraws.push({buffer:track.buffer, offsetX:offsetX+x, offsetY:y,
                    offsetZ:offsetZ+z, start:alphaFirst*9, count:alphaCount*9,
                    depth:view.matrix[3]*(offsetX+x)+view.matrix[7]*y+view.matrix[11]*(offsetZ+z)});
            }
            groundItems.rebuildGroundItemsForMap(square, local.level, (mesh, stack) => {
                const {x, y, level: rawPlane} = stack.tile;
                const localX = x - square.x, localZ = y - square.z;
                const plane = resolveHeightSamplePlaneForLocal(square, rawPlane, localX, localZ);
                const surface = square.getObjSurfaceHeight(plane, localX, localZ);
                const ground = groundY(x, y, 0, rawPlane) + surface / 128;
                const offsetX = x - baseX - 31.5, offsetZ = y - baseZ - 31.5;
                gl.uniform3f(offsetUniform, offsetX, ground, offsetZ);
                if (mesh.opaqueEnd) drawBuffer(mesh.buffer, mesh.opaqueEnd);
                if (mesh.opaqueEnd < mesh.count) {
                    translucentDraws.push({buffer: mesh.buffer, offsetX, offsetY: ground, offsetZ,
                        start: mesh.opaqueEnd, count: mesh.count - mesh.opaqueEnd,
                        depth: view.matrix[3] * offsetX + view.matrix[7] * ground + view.matrix[11] * offsetZ});
                }
            });
            animatedTextureVisible ||= square.scrollBounds !== null &&
                squareInFrustum(planes, square.scrollBounds, offsetX, offsetZ);
        }
        const nearbyPlayers = [...players.values()].filter(player => player.level === level);
        const playerX = position.x + 0.5, playerZ = position.z + 0.5;
        const visibleMaps = mapManager.collectRenderGridMapIds(eye[0] + baseX + 32, eye[2] + baseZ + 32, playerX, playerZ,
            instanceHost.instanceTerrain?.sources ?? mapManager.activeSquares, drawnMeshes())
            .map(key => drawnSources().get(key));
        const selection = ensureActorTileSelectionForFrame(local, nearbyPlayers, npcs,
            visibleMaps.flatMap(getSquareNpcBundles), now);
        const visiblePlayers = nearbyPlayers.filter(player => shouldRenderPlayerIndex(selection, player));
        const playerModels = playerRenderer.preparePoses([local, ...visiblePlayers], now);
        const localModel = playerModels.get(local);
        if (localModel) {
            drawActor(local, now, localModel.buffer, localModel.count,
                [target[0], y, target[2]], undefined, undefined, translucentDraws, localModel.poseRow);
        }
        drawNearbyPlayers(visiblePlayers, playerModels, now, planes, translucentDraws);
        let interpolatingNpc = false;
        for (const square of visibleMaps) {
            if (!isMapWithinRenderDistance(square.square, playerX, playerZ, MapManager.RENDER_DISTANCE_TILES)) continue;
            for (const { template: mesh, instances } of getSquareNpcBundles(square)) {
                if (!mesh?.buffer && !mesh?.animationReady) continue;
                for (const npc of instances) {
                    if (!shouldRenderNpcFromMap(selection, npc)) continue;
                    const center = (npc.size - 1) / 2;
                    const at = actorPosition(npc, now);
                    const x = at.x + center, z = at.z + center;
                    const offset = [x - baseX - 31.5, groundY(x, z, footprintHalf(npcFootprint(npc))), z - baseZ - 31.5];
                    const state = npcEcs.actors.get(npc.id);
                    if (state?.combatOverlays && state.spawn === npc.spawn) {
                        const height = actorBufferBounds.get(mesh.buffer)?.top ?? npc.size ?? 1;
                        drawNpcCombatOverlays(combatOverlay, state, Math.floor(now / 20),
                            h => projectOverlay(view.matrix, offset[0], offset[1]+h, offset[2], canvas.width, canvas.height), height);
                    }
                    if (drawActor(npc, now, mesh.buffer, mesh.count, offset, planes, mesh, translucentDraws)) {
                        interpolatingNpc = true;
                    }
                }
            }
        }
        drawEffects(now, translucentDraws);
        if (translucentDraws.length) {
            translucentDraws.sort((a, b) => b.depth - a.depth);
            gl.enable(gl.BLEND);
            gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
            for (const { buffer, offsetX, offsetY = 0, offsetZ, start, count, draw, writeDepth, indexed, square, groundPlane } of translucentDraws) {
                if (draw) {
                    gl.depthMask(!!writeDepth);
                    draw();
                    gl.depthMask(true);
                } else {
                    gl.uniform2f(facingUniform, 1, 0);
                    gl.uniform3f(offsetUniform, offsetX, offsetY, offsetZ);
                    if (indexed) {
                        if (groundPlane !== undefined) {
                            bindActorSquare(square);
                            gl.uniform1i(locGroundLayer, groundPlane + 1);
                        }
                        gl.bindVertexArray(layouts.get(buffer));
                        gl.drawElements(gl.TRIANGLES, count, gl.UNSIGNED_INT, start);
                        if (groundPlane !== undefined) gl.uniform1i(locGroundLayer, 0);
                    } else drawBuffer(buffer, count, start);
                }
            }
            gl.disable(gl.BLEND);
        }
        combatOverlay.flush(program, canvas.width, canvas.height);
        if (renderer.worldImageMasked) maskWorldImage(gl);
        return { animatedTextureVisible, interpolatingNpc, nextSceneryFrame };
    }

    function animate(now) {
        renderer.forceResize();
        frame = undefined;
        const { animatedTextureVisible, interpolatingNpc, nextSceneryFrame } = draw(now);
        spotAnimCache.endFrame();
        groundItems.endFrame();
        playerRenderer.endFrame();
        if (interpolatingNpc || animatedTextureVisible || projectileManager.projectiles.size || gfxManager.npcs.size || gfxManager.players.size || now <= local.ends ||
            [...players.values(), ...npcs.values()].some(actor => now <= actor.ends || now < actor.turnEnds)) {
            scheduleDraw();
            return;
        }
        const next = Math.min(nextSceneryFrame, now + 20);
        if (Number.isFinite(next)) idleTimer = setTimeout(scheduleDraw, Math.max(0, next - performance.now()));
    }
    function scheduleDraw() {
        clearTimeout(idleTimer);
        if (frame === undefined) frame = requestAnimationFrame(animate);
    }

    function npcCandidates() {
        const byMap = new Map();
        for (const npc of npcs.values()) {
            const active = npcEcs.actors.get(npc.id);
            if (active?.spawn !== npc.spawn || npc.level !== local.level || (npc.worldViewId ?? -1) >= 0) continue;
            const at = actorPosition(npc, interactionTime);
            const center = (npc.size - 1) / 2;
            const worldX = at.x + center + 0.5, worldZ = at.z + center + 0.5;
            const map = mapManager.getMapForWorldTile(worldX, worldZ);
            if (!map) continue;
            const buffer = displayedNpcPoses.get(npc.spawn);
            const halfSize = footprintHalf(npcFootprint(npc));
            const ground = groundY(worldX - 0.5, worldZ - 0.5, halfSize, npc.level) +
                ((halfSize > 0 ? 0 : ACTOR_GROUND_CLEARANCE_MODEL_UNITS) + (npc.elevation ?? 0)) / 128;
            const geometry = npcGeometry.get(buffer);
            const candidate = {npc, worldX, worldZ, ground,
                height: actorBufferBounds.get(npcMeshes.get(npc.type)?.buffer)?.top ?? 200 / 128,
                triangles: () => buildNpcModelHighlightTriangles(geometry, worldX, ground, worldZ,
                    actorHeading(npc, interactionTime))};
            const entries = byMap.get(map);
            if (entries) entries.push(candidate);
            else byMap.set(map, [candidate]);
        }
        return byMap;
    }

    function playerCandidates() {
        const visible = new Set(mapManager.visibleMaps);
        const candidates = [];
        for (const player of players.values()) {
            const at = actorPosition(player, interactionTime);
            const x = at.x + 0.5, z = at.z + 0.5;
            if (!visible.has(mapManager.getMapForWorldTile(x, z))) continue;
            const half = footprintHalf(playerFootprint(player, interactionTime));
            const ground = groundY(at.x, at.z, half, player.level) +
                ((half > 0 ? 0 : ACTOR_GROUND_CLEARANCE_MODEL_UNITS) + (player.elevation ?? 0)) / 128;
            candidates.push({player, x, z, ground, height: 1.8});
        }
        return candidates;
    }

    renderer.setMapManager(mapManager, scheduleDraw, npcCandidates, playerCandidates);
    renderer.refreshLocGeometry = batch => {
        if (disposed) return;
        if (instanceHost.instance) {
            void scheduleInstanceLocUpdate(instanceHost, batch)
                .catch(error => console.warn("Could not refresh instance locs", error));
        } else {
            void beginLocReloadBatch(batch, (key, request, beforeApply) =>
                mapManager.reloadLocGeometry(key, request, key => renderer.locReloadVersions.get(key),
                    (id, source, current, signal, square, group, locRevision) =>
                        reloadLocGeometry(id, source, current, signal, square, group, undefined, beforeApply, locRevision), local).catch(error => {
                    console.warn("Could not refresh loc geometry", error);
                }), nextMapFrame);
        }
    };
    renderer.canvasResizeListeners.add(scheduleDraw);
    scheduleDraw();
    playerRenderer.update(local, players);
    let sceneChanged = Promise.withResolvers();
    function changeScene() {
        sceneChanged.resolve();
        sceneChanged = Promise.withResolvers();
    }
    if (!clientState?.inInstance) mapManager.update(position);
    return {
        get minimapView() { return renderer.minimapView; },
        getCameraAngles() { return controls.getCameraAngles(); },
        setCameraAngles(pitch, yaw) { controls.setCameraAngles(pitch, yaw); },
        setNpcOwnerClient(client) {
            instanceHost.osrsClient = client;
        },
        instanceNpcOwner(x, z) {
            const meshes = instanceHost.instanceTerrain?.meshes;
            if (!meshes?.size) return undefined;
            const square = meshes.get([x >> 6,z >> 6].join(",")) ??
                (meshes.size === 1 ? meshes.values().next().value : undefined);
            return square && ((square.x >> 6) << 8 | (square.z >> 6));
        },
        refreshNpcOwners() {
            const visible = new Map();
            for (const [id, actor] of npcs) {
                const state = npcEcs.actors.get(id);
                if (state && state.spawn === actor.spawn) {
                    actor.ownerMapId = state.ownerMapId;
                    visible.set(id, actor);
                }
            }
            npcBundles = new WeakMap();
            this.updateNpcs(visible);
            npcInstanceFlush.scheduleFlush(npcInstances);
            scheduleDraw();
        },
        get instanceActive() {
            return Boolean(instanceHost.instance);
        },
        loadInstanceScene(templateChunks, regionX, regionY) {
            if (!instanceHost.instance) mapManager.suspend();
            const loading = loadInstanceScene(instanceHost, templateChunks, regionX, regionY);
            changeScene();
            return loading;
        },
        clearInstance() {
            clearInstance(instanceHost);
            changeScene();
            queueMicrotask(() => {
                if (!disposed && !instanceHost.instance) mapManager.update(local);
            });
        },
        async waitForInitialWorld() {
            while (!disposed) {
                const changed = sceneChanged.promise;
                const ready = instanceHost.instance?.ready.promise ?? mapManager.initialWindowReady;
                const result = await Promise.race([ready, changed]);
                if (changed === sceneChanged.promise) return result;
            }
            return false;
        },
        covers(next) {
            return next.level === level;
        },
        update(next, now = performance.now()) {
            const updated = movePlayer(local, next, now);
            const changed = updated !== local;
            local = updated;
            playerRenderer.update(local, players);
            if (!changed) return;
            scheduleDraw();
            if (!instanceHost.instance) mapManager.update(next);
        },
        updateScenery(vars) {
            if (vars === sceneryVars) return;
            sceneryVars = instanceHost.sceneryVars = vars;
            if (instanceHost.instance) {
                const {templateChunks, regionX, regionY} = instanceHost.instance;
                void loadInstanceScene(instanceHost, templateChunks, regionX, regionY)
                    .catch(error => console.warn("Could not refresh instance scenery", error));
            } else mapManager.update(local, true);
        },
        refreshGroundItemMeshes(store) {
            groundItems.updateGroundItemMeshes(store.getAllStacks(), store.types);
            scheduleDraw();
        },
        updatePlayers(visible, now = performance.now()) {
            const next = new Map(visible.map(player => {
                const previous = players.get(player.id);
                const same = previous?.name === player.name ? previous : undefined;
                return [player.id, movePlayer(same, player, now)];
            }));
            const changed = next.size !== players.size ||
                [...next].some(([id, actor]) => players.get(id) !== actor);
            players = next;
            playerRenderer.update(local, players);
            if (changed) scheduleDraw();
        },
        seqTypeLoader: playerRenderer.seqTypeLoader,
        advanceNpcs,
        resolveProjectileEndpoint,
        requestProjectileDraw: scheduleDraw,
        requestEffectDraw: scheduleDraw,
        updateNpcs(visible, now = performance.now()) {
            const next = new Map();
            const types = new Set();
            let instancesChanged = false;
            for (const npc of visible.values()) {
                if (npc.level !== level) continue;
                const previous = npcs.get(npc.id);
                instancesChanged ||= !previous || previous.type !== npc.type || previous.x !== npc.x ||
                    previous.z !== npc.z || previous.ownerMapId !== npc.ownerMapId || previous.worldViewId !== npc.worldViewId;
                next.set(npc.id, npc);
                if (!types.has(npc.type)) {
                    types.add(npc.type);
                    const entry = npcMeshes.get(npc.type) ?? {
                        actor: ++nextNpcActor, animations: new Map(),
                        animationReady: npc.hasModel !== false && !!npc.movementSet?.size,
                    };
                    npcMeshes.delete(npc.type);
                    npcMeshes.set(npc.type, entry);
                }
            }
            const changed = next.size !== npcs.size ||
                [...next].some(([id, actor]) => npcs.get(id) !== actor);
            if (changed) {
                npcInstances = Array.from(next.values());
                npcBundles = new WeakMap();
            }
            if (instancesChanged || next.size !== npcs.size) {
                npcInstanceFlush.scheduleFlush(npcInstances);
            }
            for (const [id, previous] of npcs) {
                const replacement = next.get(id);
                if (replacement?.spawn !== previous.spawn || replacement?.type !== previous.type) {
                    npcPoses.forgetActor(previous.spawn ?? previous);
                    playerRenderer.npcActions.release(previous);
                    completedNpcPoses.delete(previous.spawn);
                    displayedNpcPoseOrders.delete(previous.spawn);
                }
            }
            npcs = next;
            playerRenderer.npcActions.update(npcs, now);
            visibleNpcTypes = types;
            for (const [type, entry] of npcMeshes) {
                if (npcMeshes.size <= 64) break;
                if (types.has(type)) continue;
                releaseNpc(entry);
                npcMeshes.delete(type);
            }
            if (changed) scheduleDraw();
            loadVisibleNpcModels();
        },
        tileAt(clientX, clientY) {
            const ray = renderer.screenToRay(clientX, clientY);
            const tile = ray && renderer.computeTileAt(ray);
            return tile && {x: tile.x, z: tile.y};
        },
        dispose() {
            disposed = true;
            changeScene();
            clearInstance(instanceHost);
            npcInstanceFlush.clearLocal();
            worker.terminate();
            cancelPendingMapUploads(uploadHost);
            uploads.dispose();
            controls.dispose();
            clearTimeout(idleTimer);
            if (frame !== undefined) cancelAnimationFrame(frame);
            renderer.canvasResizeListeners.delete(scheduleDraw);
            if (renderer.mapManager === mapManager) {
                renderer.minimapView = undefined;
                renderer.refreshLocGeometry = undefined;
                renderer.setMapManager(undefined);
            }
            mapManager.dispose();
            combatOverlay.dispose();
            releaseBuffer(avatarBuffer);
            playerRenderer.dispose();
            spotAnimCache.dispose();
            groundItems.dispose();
            poseTexture.dispose();
            playerDrawBatch.dispose();
            if (painterBuffer) gl.deleteBuffer(painterBuffer);
            for (const entry of npcMeshes.values()) releaseNpc(entry);
            npcMeshes.clear();
            gl.deleteSampler(repeatSampler);
            gl.deleteSampler(foliageSampler);
            gl.deleteTexture(texture);
            gl.deleteProgram(program);
        },
    };
}
