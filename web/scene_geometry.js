import { playerFaces, playerFaceTransparency } from "./render/player/PlayerFaceOrder.js";
import { tileDrawPlane } from "./game/scene/TileRenderFlags.js";
import { Scene } from "./rs/scene/Scene.js";
import { getLocAnimationOverride, locOverridesBySlot } from "./rs/scene/LocOverride.js";
import { VertexBuffer } from "./render/buffer/VertexBuffer.js";
import { clampModelLight, faceColor } from "./rs/util/ColorUtil.js";
import { textureCoordinates } from "./rs/model/TextureMapper.js";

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

const actorLights = new WeakMap();

// Keep the exact same posed meshes and hidden-face gaps for upload and sorting.
// Only NPCs and effects need priority bands packed into the material.
export function buildPlayerGeometry(meshes, options) {
    const geometry = actorGeometry(meshes, undefined, undefined, {...options, player: true});
    let faceBias;
    if (meshes.some(mesh => mesh.faceBias)) {
        let vertex = 0;
        for (const mesh of meshes) {
            for (let i = 0; i < mesh.faces.length / 4; i++) {
                if (mesh.hiddenFaces?.[i]) continue;
                const bias = mesh.faceBias?.[i];
                if (bias) {
                    faceBias ??= new Uint8Array(geometry.length / 9);
                    faceBias.fill(bias, vertex, vertex + 3);
                }
                vertex += 3;
            }
        }
    }
    return {geometry, faces: playerFaces(meshes), faceBias};
}

export function actorGeometry(meshes, scale = [128, 128], recolor = {}, {
    ambient = 0, contrast = 0, restMeshes = meshes, layers, player = false,
} = {}) {
    const vertices = [];
    // TSPS ModelData.merge expands fixed priorities only when the merged
    // model needs per-face ordering.
    const mergedFacePriorities = !player && restMeshes.some(mesh => mesh.facePriorities != null ||
        (mesh.priority ?? 0) !== (restMeshes[0].priority ?? 0));
    // Match the bands of the merged model. Live NPCs and effects already
    // have one merged mesh, so they reuse the cached table across poses.
    let bands;
    if (mergedFacePriorities && !restMeshes.every(mesh => mesh.faceRenderLayers || mesh.renderLayer !== undefined)) {
        const priorities = restMeshes.length === 1 ? restMeshes[0].facePriorities :
            restMeshes.flatMap(mesh => Array.from({length: mesh.faces.length / 4},
                (_, i) => mesh.facePriorities?.[i] ?? mesh.priority ?? 0));
        bands = VertexBuffer.packedPriorities(priorities);
    }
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
            const face = i / 4;
            let priority = 0;
            if (!player) {
                const cachePriority = rest.facePriorities?.[face] ?? rest.priority ?? 0;
                const renderLayer = rest.faceRenderLayers?.[face] ?? rest.renderLayer;
                priority = renderLayer === undefined ? (bands?.[cachePriority & 255] ?? 0)
                    : Math.max(0, Math.min(7, renderLayer));
            }
            const definition = rest.materials?.[face];
            const layer = definition ? layers?.get(definition[0]) ?? -1 : -1;
            const transparency = player ? playerFaceTransparency(mesh, face) : 255 - (mesh.faceOpacities?.[face] ?? 255);
            const material = layer + (priority & 7) / 8 + transparency / 2048;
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
    const border = Scene.MAP_SQUARE_BORDER_SIZE;
    const span = Scene.MAP_SQUARE_SIZE + 2 * border;
    if (fallback?.terrainBorder) {
        const u = Math.floor(x) - fallback.square[0] * Scene.MAP_SQUARE_SIZE + border;
        const v = Math.floor(z) - fallback.square[1] * Scene.MAP_SQUARE_SIZE + border;
        if (u >= 0 && u < span && v >= 0 && v < span) {
            return fallback.terrainBorder[(level * span + v) * span + u] * Scene.UNITS_TILE_HEIGHT_BASIS / 128;
        }
    }
    const square = squares.get(`${x >> 6},${z >> 6}`);
    if (square) return square.planes[level].heights[(x & 63) * 64 + (z & 63)] / 128;
    const localX = Math.max(0, Math.min(63, x - fallback.square[0] * 64));
    const localZ = Math.max(0, Math.min(63, z - fallback.square[1] * 64));
    return fallback.planes[level].heights[localX * 64 + localZ] / 128;
}

export function sceneryVisibleOnLevel(scene, level, mapLevel, tile) {
    return tileDrawPlane(mapLevel, scene.planes[1]?.renderFlags?.[tile],
        scene.planes[mapLevel].renderFlags?.[tile]) === level;
}

export function resolveScenery(scene, level, {varbits = {}, varps = {}}, locAnimationOverrides = [], allPlanes = false, tracked, selected) {
    const overrides = locAnimationOverrides.length
        ? locOverridesBySlot({locAnimationOverrides}, scene.square[0] * 64, scene.square[1] * 64)
        : undefined;
    const plane = scene.planes[level];
    const variants = [];
    const locations = [];
    const mapLevels = allPlanes || level === 0 ? scene.planes.map((_, mapLevel) => mapLevel) :
        [level, level + 1].filter(mapLevel => mapLevel < scene.planes.length);
    for (const mapLevel of mapLevels) {
        for (const placement of scene.planes[mapLevel].locations) {
            const [id, x, z, shape, angle, baseModels, models] = placement;
            const tile = x * 64 + z;
            if (!allPlanes && !sceneryVisibleOnLevel(scene, level, mapLevel, tile)) continue;
            const bridge = !!(scene.planes[1]?.renderFlags?.[tile] & 2);
            const seqOverride = overrides && getLocAnimationOverride(overrides, id, x, z,
                mapLevel - Number(bridge), shape, angle);
            if (!models) {
                locations.push([id, x, z, shape, angle, baseModels, id, mapLevel]);
                if (seqOverride !== undefined) locations.at(-1).push(seqOverride);
                selected?.(placement, locations.at(-1));
                continue;
            }
            const { varbit, varp, variants: choices, fallback } = scene.types[id].multiloc;
            const index = varbit !== null ? (tracked?.getVarbit(varbit) ?? varbits[varbit] ?? 0)
                : varp !== null ? (tracked?.getVarp(varp) ?? varps[varp] ?? 0) : -1;
            const target = choices[index] ?? fallback;
            variants.push(target);
            const modelIds = models[target];
            if (modelIds?.length) {
                locations.push([target, x, z, shape, angle, modelIds, id, mapLevel]);
                if (seqOverride !== undefined) locations.at(-1).push(seqOverride);
                selected?.(placement, locations.at(-1));
            }
        }
    }
    return { plane: { ...plane, locations }, variantKey: JSON.stringify(variants) };
}
