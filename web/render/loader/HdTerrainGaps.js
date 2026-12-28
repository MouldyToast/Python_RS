import { TILE_FACES } from "../../rs/scene/SceneTileModel.js";

const WATER_TEXTURES = new Set([1, 25, 91, 208]);

function isWaterTexture(texture) {
    return WATER_TEXTURES.has(texture) || (texture >= 130 && texture <= 189);
}

export function linkedWaterFillsGap(plane, tile) {
    const [, overlayTexture, shape, rotation] = plane.overlays[tile] ?? [null, null, -1, 0];
    return TILE_FACES[shape + 1][rotation].every(face =>
        isWaterTexture(face.overlay ? overlayTexture : plane.floorTextures[tile]));
}

export function isShoreline(shape, underlayColor, underlayTexture, overlayTexture) {
    return shape > 0 && underlayColor == null && underlayTexture == null &&
        isWaterTexture(overlayTexture);
}

function interpolateCorners([sw, se, ne, nw], s, t) {
    return (sw * (1 - s) + se * s) * (1 - t) + (nw * (1 - s) + ne * s) * t;
}

export function uncoveredGroundFaces(faces, plane, tile, heights, upperHeights, layers) {
    if (plane.present?.[tile] === 0) return faces;
    const [color, texture, shape, rotation] = plane.overlays[tile] ?? [null, null, -1, 0];
    const authoredFaces = TILE_FACES[shape + 1][rotation].filter(face => face.overlay
        ? color != null || layers.has(texture)
        : plane.colors[tile] != null || layers.has(plane.floorTextures[tile]));

    // FarScene submits forced ground at level zero. A later cap at equal
    // depth would overwrite it, even on an untextured or empty lower tile.
    return faces.filter(face => !authoredFaces.some(authored =>
        face.corners.every(corner => authored.corners.includes(corner)) &&
        face.samples.every(([s, t]) =>
            interpolateCorners(heights, s, t) === interpolateCorners(upperHeights, s, t))));
}

// TSPS's shoreline pass takes colours from nearby authored dry faces on the same plane.
export function nearestBankColor(px, pz, y, plane, lights, height, mapLevel, terrainCornerColor) {
    const size = Math.sqrt(lights.length) - 1;
    let best;
    let bestDistance = Infinity;
    for (let x = Math.max(0, Math.ceil(px - 2)); x <= Math.min(size - 1, Math.floor(px + 1)); x++) {
        for (let z = Math.max(0, Math.ceil(pz - 2)); z <= Math.min(size - 1, Math.floor(pz + 1)); z++) {
            const tile = x * size + z;
            const [overlayColor, overlayTexture, shape, rotation] = plane.overlays[tile] ?? [null, null, -1, 0];
            const first = x * (size + 1) + z;
            const corners = [first, first + size + 1, first + size + 2, first + 1];
            const heights = [height(x, z, mapLevel), height(x + 1, z, mapLevel),
                height(x + 1, z + 1, mapLevel), height(x, z + 1, mapLevel)];
            for (const face of TILE_FACES[shape + 1][rotation]) {
                const color = face.overlay ? overlayColor : plane.colors[tile];
                const texture = face.overlay ? overlayTexture : plane.floorTextures[tile];
                if (color == null || texture != null) continue;
                const hsl = face.overlay ? undefined : plane.underlayCorners?.[first];
                const rgb = [color >> 16 & 255, color >> 8 & 255, color & 255].map(value => value / 255);
                const shades = corners.map(index => {
                    const light = lights[index];
                    if (hsl != null) return terrainCornerColor(plane.underlayCorners[index] ?? hsl, light);
                    const brightness = Math.max(2, Math.min(126, light)) / 128;
                    return rgb.map(channel => channel * brightness);
                });
                for (const [i, [u, v]] of face.corners.entries()) {
                    const planar = (x + u - px) ** 2 + (z + v - pz) ** 2;
                    if (planar > 1) continue;
                    const [s, t] = face.samples[i];
                    const distance = planar + (interpolateCorners(heights, s, t) - y) ** 2;
                    if (distance >= bestDistance) continue;
                    bestDistance = distance;
                    best = rgb.map((_, channel) => interpolateCorners(shades.map(shade => shade[channel]), s, t));
                }
            }
        }
    }
    return best;
}

export function addHdTerrainGapTile(vertices, x, z, heights, hiddenFaces, shadeAt) {
    for (const face of hiddenFaces) {
        const points = face.corners.map(([u, v], index) => {
            const height = interpolateCorners(heights, ...face.samples[index]);
            return { u, v, height, shade: face.overlay ? undefined : shadeAt?.(x + u, z + v, height) };
        });
        const recovered = points.every(point => point.shade);
        for (const { u, v, height, shade } of points) {
            vertices.push(x + u - 32, height - 1.5, z + v - 32, ...(recovered ? shade : [0, 0, 0]), u, v, -1);
        }
    }
}

function isFloorOpening(plane, tile) {
    const overlay = plane.overlays[tile];
    if (overlay && overlay[0] == null && overlay[1] == null) return true;
    if (overlay && overlay[2] === 0) return false;
    return plane.colors[tile] == null && plane.floorTextures[tile] == null;
}

// Shaped tiles can have openings on either side of the overlay boundary.
// Authored faces still draw when the missing faces expose below-floor scenery.
export function findSceneryCutouts(scene, locations, renderModels) {
    const size = scene.size ?? 64;
    const openings = new Set();
    for (const placement of locations) {
        const [id, x, z, , angle, modelIds, baseId = id, mapLevel = 0] = placement;
        if (!modelIds.length) continue;
        const type = scene.types[id];
        const footprint = scene.types[baseId] ?? type;
        const [width, length] = angle % 2 ? [footprint.length, footprint.width] :
            [footprint.width, footprint.length];
        const plane = scene.planes[mapLevel];
        const cutouts = [];
        for (let tx = x; tx < Math.min(size, x + width); tx++) {
            for (let tz = z; tz < Math.min(size, z + length); tz++) {
                const tile = tx * size + tz;
                if (isFloorOpening(plane, tile)) cutouts.push(tile);
            }
        }
        if (!cutouts.length) continue;

        const scaleY = type.resize?.[1] ?? 128;
        const offsetY = type.offset?.[1] ?? 0;
        const belowFloor = renderModels ? renderModels.get(placement)?.parts.some(
            ({model}) => model.faceCount && model.verticesY.some(y => y > 0)) : modelIds.some(modelId => {
            const mesh = scene.models[modelId];
            if (!mesh?.faces.length) return false;
            for (let i = 1; i < mesh.vertices.length; i += 3) {
                if (Math.trunc(mesh.vertices[i] * scaleY / 128) + offsetY > 0) return true;
            }
            return false;
        });
        if (belowFloor) {
            for (const tile of cutouts) openings.add(mapLevel * size * size + tile);
        }
    }
    return openings;
}

export function terrainGapFaces(shape, rotation, faces, hasFloor) {
    if (shape > 0) return faces;
    return hasFloor ? [] : TILE_FACES[0][rotation];
}
