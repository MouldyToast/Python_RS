import { HEIGHT_MAP_SIZE, SCENE_BORDER_SIZE } from "../../render/loader/SdMapDataLoader.js";
import { resolveHeightSamplePlaneForLocal } from "./PlaneResolver.js";
import { Scene } from "../../rs/scene/Scene.js";
import { INSTANCE_SIZE } from "../../common/instance/InstanceTypes.js";
import { HEIGHT_MAP_LAYERS, MAX_LEVELS, TILE_SURFACE_PLAIN } from "./TileSurface.js";

function texel(data, layer, x, z) {
    const size = data.length === INSTANCE_SIZE ** 2 * HEIGHT_MAP_LAYERS ? INSTANCE_SIZE : HEIGHT_MAP_SIZE;
    const border = size === HEIGHT_MAP_SIZE ? SCENE_BORDER_SIZE : 0;
    const ix = Math.min(size - 1, Math.max(0, x + border));
    const iz = Math.min(size - 1, Math.max(0, z + border));
    return data[(layer * size + iz) * size + ix];
}

function sampleHeight(data, plane, x, z, triangulate = true) {
    const tx = Math.floor(x), tz = Math.floor(z);
    const u = x - tx, v = z - tz;
    const sw = texel(data, plane, tx, tz);
    const se = texel(data, plane, tx + 1, tz);
    const nw = texel(data, plane, tx, tz + 1);
    const ne = texel(data, plane, tx + 1, tz + 1);
    if (triangulate && (texel(data, plane + MAX_LEVELS, tx, tz) & 3) === TILE_SURFACE_PLAIN) {
        return u + v <= 1 ? sw + (se - sw) * u + (nw - sw) * v :
            ne + (nw - ne) * (1 - u) + (se - ne) * (1 - v);
    }
    return (sw * (1 - u) + se * u) * (1 - v) + (nw * (1 - u) + ne * u) * v;
}

// Rev243 client.qp uses the raw grid, including on triangulated floors.
// The height texture already has WebGL's positive-up sign.
export function sampleCameraHeight(meshes, plane, x, z) {
    const square = meshes?.get("instance") ?? meshes?.get(`${x >> 6},${z >> 6}`);
    if (!square?.heightMapTextureData?.length) return 0;
    const u = x - square.x, v = z - square.z;
    const size = square.size ?? Scene.MAP_SQUARE_SIZE;
    if (u < 0 || v < 0 || u >= size || v >= size) return 0;
    const level = resolveHeightSamplePlaneForLocal(square, plane, Math.floor(u), Math.floor(v));
    return sampleHeight(square.heightMapTextureData, level, u, v, false) * Scene.UNITS_TILE_HEIGHT_BASIS;
}

// Same owning square, height plane and footprint as the actor vertex shader.
export function sampleActorStandingHeightForWorldTile(square, plane, worldX, worldZ, halfSize) {
    const data = square.heightMapTextureData;
    const x = worldX - square.x, z = worldZ - square.z;
    const half = halfSize / 128;
    let height = sampleHeight(data, plane, x, z);
    if (halfSize > 0) {
        const lowX = x - half, highX = x + half, lowZ = z - half, highZ = z + half;
        height = Math.max(height,
            sampleHeight(data, plane, lowX, lowZ), sampleHeight(data, plane, highX, lowZ),
            sampleHeight(data, plane, lowX, highZ), sampleHeight(data, plane, highX, highZ));
        for (let i = Math.floor(lowX) + 1; i <= Math.floor(highX); i++) {
            for (let j = Math.floor(lowZ) + 1; j <= Math.floor(highZ); j++) {
                height = Math.max(height, texel(data, plane, i, j));
            }
        }
    }
    return height / 16;
}

// Same two diagonals and units as getHeightInterp in the scenery shader.
export function sampleLocVertexHeight(data, plane, x, z) {
    const tx = Math.floor(x), tz = Math.floor(z);
    const u = x - tx, v = z - tz;
    const sw = texel(data, plane, tx, tz);
    const se = texel(data, plane, tx + 1, tz);
    const nw = texel(data, plane, tx, tz + 1);
    const ne = texel(data, plane, tx + 1, tz + 1);
    const h0 = u + v <= 1 ? sw + (se - sw) * u + (nw - sw) * v
        : ne + (nw - ne) * (1 - u) + (se - ne) * (1 - v);
    const h1 = u <= v ? sw + (nw - sw) * v + (ne - nw) * u
        : sw + (se - sw) * u + (ne - se) * v;
    return Math.max(h0, h1) / 16;
}
