import { compressPriority } from "./render/buffer/VertexBuffer.js";
import { sceneryModelLights } from "./rs/model/SceneryLighting.js";
import { mergeSceneNormals, scenerySharesNormals } from "./rs/scene/SceneNormals.js";
import { TILE_FACES } from "./floor.js";
import { embeddedWallDecorationShift, wallDecorationNudge, wallDecorationOffset } from "./rs/scene/WallDecorationOffset.js";
import { addHdTerrainGapTile, terrainGapFaces, nearestBankColor, isShoreline, findSceneryCutouts, linkedWaterFillsGap } from "./render/loader/HdTerrainGaps.js";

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

function clampModelLight(light) {
    return Math.max(2, Math.min(126, Math.floor(light)));
}

function adjustHslLight(packed, light) {
    return (packed & 0xff80) | clampModelLight(((packed & 127) * light) >> 7);
}

function terrainCornerColor(packed, light) {
    return faceColor(adjustHslLight(packed, light));
}

// Scene.calculateTileLights uses signed cache heights and truncates before adding ambient.
const TERRAIN_LIGHT_INTENSITY = (Math.trunc(Math.hypot(50, 10, 50)) * 768) >> 8;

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

export function makeGeometry(scene, level, layers, height, onlyPlacement = null, animationPoses = null) {
    const { locations } = scene.planes[level];
    const vertices = [];
    const bridgeFlags = scene.planes[1]?.renderFlags;
    const cornerSamplers = new Map();
    const gapVertices = [];
    const sceneryCutouts = level === 0 && onlyPlacement === null ? findSceneryCutouts(scene, locations) : null;
    const floorLevels = onlyPlacement !== null ? [] : [level];
    if (floorLevels.length && level < 3 && Object.values(bridgeFlags ?? {}).some(flags => flags & (level === 0 ? 10 : 2))) {
        floorLevels.push(level + 1);
    }
    // Draw the bridge surface before its linked ground when their heights coincide.
    if (level === 0) floorLevels.reverse();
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
        const lights = new Int32Array(65 * 65);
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
                const occlusion = (shadows[index - stride] >> 2) + (shadows[index - 1] >> 2) +
                    (shadows[index + stride] >> 3) + (shadows[index + 1] >> 3) +
                    (shadows[index] >> 1);
                lights[x * 65 + z] = 96 + directional - occlusion;
            }
        }
        for (let x = 0; x < 64; x++) {
            for (let z = 0; z < 64; z++) {
                const tile = x * 64 + z;
                const onBridge = Boolean(bridgeFlags?.[tile] & 2);
                const forcedGround = Boolean(bridgeFlags?.[tile] & 8);
                if (mapLevel !== level ? !onBridge && !(level === 0 && forcedGround)
                    : level > 0 && (onBridge || (level === 1 && forcedGround))) continue;
                const overlay = overlays[tile];
                const [overlayColor, overlayTexture, shape, rotation] = overlay ?? [null, null, -1, 0];
                const index = (x + 1) * stride + z + 1;
                const h00 = cornerHeights[index], h10 = cornerHeights[index + stride];
                const h11 = cornerHeights[index + stride + 1], h01 = cornerHeights[index + 1];
                const corner = x * 65 + z;
                const corners = [corner, corner + 65, corner + 66, corner + 1];
                const baseHsl = underlayCorners?.[corner];
                const hiddenFaces = [];
                let hasFloor = false;
                for (const face of TILE_FACES[shape + 1][rotation]) {
                    const layer = layers.get(face.overlay ? overlayTexture : floorTextures[tile]) ?? -1;
                    const color = face.overlay ? overlayColor : colors[tile];
                    const hasMaterial = color != null || (face.overlay ? overlayTexture : floorTextures[tile]) != null;
                    hasFloor ||= hasMaterial;
                    if (layer < 0 && color == null) {
                        if (!hasMaterial) hiddenFaces.push(face);
                        continue;
                    }
                    const rgb = layer < 0
                        ? [color >> 16 & 255, color >> 8 & 255, color & 255].map(value => value / 255)
                        : [1, 1, 1];
                    const [sw, se, ne, nw] = corners.map(index => {
                        const light = lights[index];
                        if (layer < 0 && !face.overlay && baseHsl != null) {
                            return terrainCornerColor(underlayCorners[index] ?? baseHsl, light);
                        }
                        // Older exports and RGB-only overlays use their authored RGB as the base.
                        const brightness = clampModelLight(light) / 128;
                        return rgb.map(channel => channel * brightness);
                    });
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
                if (level !== 0 || !hiddenFaces.length || sceneryCutouts.has(mapLevel * 4096 + tile)) continue;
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

                const tileHeights = [h00, h10, h11, h01];
                const shadeAt = isShoreline(shape, colors[tile], floorTextures[tile], overlayTexture)
                    ? (px, pz, y) => nearestBankColor(px, pz, y, scene.planes[mapLevel], lights, height, mapLevel, terrainCornerColor)
                    : undefined;
                addHdTerrainGapTile(gapVertices, x, z, tileHeights,
                    terrainGapFaces(shape, rotation, hiddenFaces, hasFloor), shadeAt);
            }
        }
        cornerSamplers.set(mapLevel, (x, z) => x >= -1 && x <= 65 && z >= -1 && z <= 65
            ? cornerHeights[(x + 1) * stride + z + 1] : height(x, z, mapLevel));
    }
    for (const value of gapVertices) vertices.push(value);
    const terrainEnd = vertices.length;
    const translucentVertices = [];
    const translucentLocations = [];
    const animatedLocations = [];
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
        const [id, x, z, shape, angle, modelIds, baseId = id, mapLevel = level] = placement;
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
        const animated = (type.seqId ?? footprint.seqId) != null;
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
        const contourLimit = type.contourLimit ?? 0;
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
                        switch (orientation % 4) {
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
                parts.push({
                    mesh, restMesh, points, restPoints, mirrored, contouredY, orientation, mergeYShift,
                    normals: shared ? lighting : null,
                    lighting: lighting.light,
                    hidden: shared ? new Set() : null,
                });
            }
        }
        return {
            parts, type, animated, x, z, level: mapLevel, floor: shape === 22, corner: shape === 2,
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
            if (sharesNormals(placement)) sharedPlacements.set(index, preparePlacement(placement, true));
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
                    if (sharesNormals(placement)) neighbors.push(preparePlacement(placement, true));
                }
            }
            for (const border of scene.normalBorders ?? []) {
                for (const placement of border.locations) neighbors.push(preparePlacement(placement, true, border));
            }
            mergeSceneNormals(neighbors);
        }
    }

    for (const [index, placement] of locations.entries()) {
        if (onlyPlacement !== null && index !== onlyPlacement) continue;
        const { parts, type, animated } = sharedPlacements.get(index) ?? preparePlacement(placement);
        // TSPS emits the underside of roof locs as a second winding.
        const shape = placement[3];
        const doubleSided = shape >= 12 && shape <= 21;
        const opaqueStart = vertices.length;
        const translucentStart = translucentVertices.length;
        for (const { mesh, restMesh, points, restPoints, mirrored, lighting, contouredY, hidden } of parts) {
            const translucentFaces = [];
            // TSPS ModelData.mirror swaps the first and third face indices after reflecting Z.
            const vertexOrder = mirrored ? [2, 1, 0] : [0, 1, 2];
            for (let i = 0; i < mesh.faces.length; i += 4) {
                if (mesh.hiddenFaces?.[i / 4] || hidden?.has(i / 4)) continue;
                const priority = mesh.facePriorities?.[i / 4] ?? 0;
                const opacity = mesh.faceOpacities?.[i / 4] ?? 255;
                // Animated alpha faces keep their buffer range even at full opacity.
                const translucent = opacity < 255 || (animated && mesh.hasFaceSkins);
                const faceVertices = translucent ? [] : vertices;
                const a = mesh.faces[i] * 3, b = mesh.faces[i + 1] * 3, c = mesh.faces[i + 2] * 3;
                const color = mesh.faces[i + 3];
                const packed = type.recolor[color] ?? color;
                // Cache alpha 254 is TSPS render type 3 for untextured faces.
                const constantShade = color === 128 && restMesh.faceOpacities?.[i / 4] === 2;
                const material = mesh.materials[i / 4];
                const textureId = material && (type.retexture[material[0]] ?? material[0]);
                const layer = layers.get(textureId) ?? -1;
                const face = [a, b, c];
                const uvs = layer < 0 ? [[0, 0], [0, 0], [0, 0]] :
                    textureCoordinates(restPoints, face, material.slice(1), mirrored);
                const faceStart = faceVertices.length;
                for (const vertex of vertexOrder) {
                    const index = face[vertex];
                    const light = lighting(i / 4, index / 3);
                    const textureShade = clampModelLight(light) / 128;
                    const litHsl = adjustHslLight(packed, light);
                    // A negative red component marks packed HSL in the existing colour slot.
                    const shade = layer < 0 ? [-1 - (constantShade ? 128 : litHsl), 0, 0]
                        : [textureShade, textureShade, textureShade];
                    const packedLayer = layer + (priority & 7) / 8 + (255 - opacity) / 2048;
                    faceVertices.push(points[index], contouredY?.[index / 3] ?? points[index + 1],
                        points[index + 2], ...shade, ...uvs[vertex], packedLayer);
                }
                if (doubleSided) {
                    for (const offset of [18, 9, 0]) {
                        const start = faceStart + offset;
                        faceVertices.push(...faceVertices.slice(start, start + 9));
                    }
                }
                if (translucent) translucentFaces.push({ priority, vertices: faceVertices });
            }
            translucentFaces.sort((a, b) => a.priority - b.priority);
            for (const face of translucentFaces) translucentVertices.push(...face.vertices);
        }
        const count = translucentVertices.length - translucentStart;
        if (onlyPlacement === null && animated && (vertices.length > opaqueStart || count)) {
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

export function resolveScenery(scene, level, { varbits = {}, varps = {} }) {
    const plane = scene.planes[level];
    const variants = [];
    const locations = [];
    const mapLevels = level === 0 ? scene.planes.map((_, mapLevel) => mapLevel) :
        [level, level + 1].filter(mapLevel => mapLevel < scene.planes.length);
    for (const mapLevel of mapLevels) {
        for (const [id, x, z, shape, angle, baseModels, models] of scene.planes[mapLevel].locations) {
            if (!sceneryVisibleOnLevel(scene, level, mapLevel, x * 64 + z)) continue;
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
