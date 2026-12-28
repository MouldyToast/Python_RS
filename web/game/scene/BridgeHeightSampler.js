import { HEIGHT_MAP_SIZE, SCENE_BORDER_SIZE } from "../../render/loader/SdMapDataLoader.js";
import { INSTANCE_SIZE } from "../../common/instance/InstanceTypes.js";
import { HEIGHT_MAP_LAYERS, MAX_LEVELS, TILE_SURFACE_PLAIN } from "./TileSurface.js";

function texel(data, layer, x, z) {
    const size = data.length === INSTANCE_SIZE ** 2 * HEIGHT_MAP_LAYERS ? INSTANCE_SIZE : HEIGHT_MAP_SIZE;
    const border = size === HEIGHT_MAP_SIZE ? SCENE_BORDER_SIZE : 0;
    const ix = Math.min(size - 1, Math.max(0, x + border));
    const iz = Math.min(size - 1, Math.max(0, z + border));
    return data[(layer * size + iz) * size + ix];
}

function sampleActorHeight(data, plane, x, z) {
    const tx = Math.floor(x), tz = Math.floor(z);
    const u = x - tx, v = z - tz;
    const sw = texel(data, plane, tx, tz);
    const se = texel(data, plane, tx + 1, tz);
    const nw = texel(data, plane, tx, tz + 1);
    const ne = texel(data, plane, tx + 1, tz + 1);
    if (texel(data, plane + MAX_LEVELS, tx, tz) === TILE_SURFACE_PLAIN) {
        return u + v <= 1 ? sw + (se - sw) * u + (nw - sw) * v :
            ne + (nw - ne) * (1 - u) + (se - ne) * (1 - v);
    }
    return (sw * (1 - u) + se * u) * (1 - v) + (nw * (1 - u) + ne * u) * v;
}

// Same owning square, height plane and footprint as the actor vertex shader.
export function sampleActorStandingHeightForWorldTile(square, plane, worldX, worldZ, halfSize) {
    const data = square.heightMapTextureData;
    const x = worldX - square.x, z = worldZ - square.z;
    const half = halfSize / 128;
    let height = sampleActorHeight(data, plane, x, z);
    if (halfSize > 0) {
        const lowX = x - half, highX = x + half, lowZ = z - half, highZ = z + half;
        height = Math.max(height,
            sampleActorHeight(data, plane, lowX, lowZ), sampleActorHeight(data, plane, highX, lowZ),
            sampleActorHeight(data, plane, lowX, highZ), sampleActorHeight(data, plane, highX, highZ));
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
